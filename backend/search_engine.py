from __future__ import annotations

import math
import re
import time

import numpy as np

from backend.config import RRF_K
from backend.embeddings import ActiveEmbedderConfig, extract_normalized_tokens
from backend.models import (
    CompareHit,
    CompareResponse,
    DocumentRecord,
    RankedSearchHit,
    RetrievalMode,
    ScoreBreakdown,
    SearchRequest,
    SearchResponse,
)
from backend.storage import IndexStore

FTS_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")


def _build_fts_query(query: str) -> str:
    """Convert arbitrary user input into a safe FTS5 MATCH expression."""
    tokens = [t.lower() for t in FTS_TOKEN_RE.findall(query) if len(t) >= 2]
    if not tokens:
        single = [t.lower() for t in FTS_TOKEN_RE.findall(query) if t]
        tokens = single
    if not tokens:
        return ""
    # Deduplicate preserving order
    unique: list[str] = []
    seen = set()
    for t in tokens:
        if t not in seen:
            seen.add(t)
            unique.append(f'"{t}"')
    return " OR ".join(unique)


class SearchEngine:
    """
    Multi-stage Incremental Hybrid Semantic Search & Personalized Re-Ranking Engine.
    """

    def __init__(self, store: IndexStore) -> None:
        self.store = store

    def search(
        self,
        req: SearchRequest,
        embedder_config: ActiveEmbedderConfig | None = None,
    ) -> SearchResponse:
        t0 = time.perf_counter()
        embedder_cfg = embedder_config or ActiveEmbedderConfig(provider="local")
        embedder_mode = embedder_cfg.mode_label
        embedder_note: str | None = None

        query_clean = req.query.strip()
        eligible_ids = self.store.query_eligible_ids(
            work_modes=list(req.work_modes),
            seniorities=list(req.seniorities),
            domains=list(req.domains),
            min_comp=req.min_comp,
            excluded_keywords=list(req.excluded_keywords),
            include_expired=req.include_expired,
        )

        if not eligible_ids:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return SearchResponse(
                query=req.query,
                mode=req.mode,
                use_mmr=req.use_mmr,
                mmr_lambda=req.mmr_lambda,
                latency_ms=latency_ms,
                index_generation=self.store.generation,
                embedder_mode=embedder_mode,
                embedder_note=embedder_note,
                total_candidates=0,
                active_docs=self.store.active_count,
                expired_docs=self.store.expired_count,
                results=[],
            )

        with self.store._lock:
            row_indices = [self.store.id_to_row[doc_id] for doc_id in eligible_ids]
            sub_matrix = self.store.matrix[row_indices].copy()
            docs_snapshot = [self.store.docs_by_id[doc_id] for doc_id in eligible_ids]
            gen_snapshot = self.store.generation
            active_snap = self.store.active_count
            expired_snap = self.store.expired_count
            stored_provider = self.store.vector_provider

        num_eligible = len(eligible_ids)

        # Stage 2A: Lexical BM25 via SQLite FTS5
        fts_expr = _build_fts_query(query_clean)
        raw_bm25 = self.store.query_fts_bm25(fts_expr) if fts_expr else {}
        eligible_bm25: list[tuple[int, float]] = []
        for idx, doc_id in enumerate(eligible_ids):
            score = raw_bm25.get(doc_id, 0.0)
            if score > 0.0:
                eligible_bm25.append((idx, score))
        eligible_bm25.sort(key=lambda pair: -pair[1])

        bm25_ranks: dict[int, int] = {}
        bm25_norm = np.zeros(num_eligible, dtype=np.float32)
        max_bm25 = eligible_bm25[0][1] if eligible_bm25 else 0.0
        for rank_idx, (cand_idx, raw_val) in enumerate(eligible_bm25, start=1):
            bm25_ranks[cand_idx] = rank_idx
            sat = raw_val / (raw_val + 3.0)
            rel = (raw_val / max_bm25) if max_bm25 > 0.0 else 0.0
            bm25_norm[cand_idx] = float(0.55 * rel + 0.45 * sat)

        # Stage 2B: Dense Semantic Cosine Similarity (256-dim NumPy matrix dot product)
        semantic_scores = np.zeros(num_eligible, dtype=np.float32)
        semantic_ranks: dict[int, int] = {}

        if query_clean:
            if embedder_cfg.provider != "local" and embedder_cfg.api_key:
                if stored_provider == embedder_cfg.provider:
                    q_vecs, embedder_mode, embedder_note = self.store.embedder.embed_texts_live(
                        [query_clean], embedder_cfg
                    )
                    if embedder_note is None:
                        raw_cos = sub_matrix @ q_vecs[0]
                    else:
                        q_local = self.store.embedder.embed_query_local(query_clean)
                        raw_cos = sub_matrix @ q_local
                else:
                    # Live-provider top-40 candidate rerank in consistent live vector space
                    q_local = self.store.embedder.embed_query_local(query_clean)
                    local_cos = sub_matrix @ q_local
                    pre_scores = 0.6 * np.maximum(local_cos, 0.0) + 0.4 * bm25_norm
                    top_rerank_idx = np.argsort(-pre_scores)[: min(36, num_eligible)]
                    rerank_texts = [query_clean] + [
                        f"{docs_snapshot[i]['title']} . {docs_snapshot[i]['domain']} . "
                        f"{' '.join(docs_snapshot[i]['skills'])} . {docs_snapshot[i]['description']}"  # type: ignore[arg-type]
                        for i in top_rerank_idx
                    ]
                    live_vecs, embedder_mode, embedder_note = self.store.embedder.embed_texts_live(
                        rerank_texts, embedder_cfg
                    )
                    if embedder_note is None and live_vecs.shape[0] == len(rerank_texts):
                        raw_cos = np.maximum(local_cos, 0.0) * 0.25
                        q_live = live_vecs[0]
                        cand_live = live_vecs[1:]
                        live_cos = cand_live @ q_live
                        for pos, orig_idx in enumerate(top_rerank_idx):
                            raw_cos[orig_idx] = max(0.0, float(live_cos[pos]))
                        embedder_note = f"Live top-{len(top_rerank_idx)} vector rescoring active."
                    else:
                        raw_cos = local_cos
            else:
                q_local = self.store.embedder.embed_query_local(query_clean)
                raw_cos = sub_matrix @ q_local

            semantic_scores = np.clip(raw_cos, 0.0, 1.0).astype(np.float32)
            sem_order = np.argsort(-raw_cos)
            for rank_idx, cand_idx in enumerate(sem_order, start=1):
                semantic_ranks[int(cand_idx)] = rank_idx
        else:
            embedder_mode = self.store.embedder.local.mode_label

        # Stage 4 setup: Personalized user profile + online Rocchio/EMA feedback centroid
        profile, centroid_vec = self.store.get_profile_and_centroid(req.profile_id)
        effective_skills = (
            [s.strip().lower() for s in req.profile_skills_override if s.strip()]
            if req.profile_skills_override is not None
            else list(profile.skills)
        )
        profile_skill_set = set(effective_skills)
        saved_set = set(profile.saved_ids)
        dismissed_set = set(profile.dismissed_ids)

        skills_vec: np.ndarray | None = None
        if effective_skills:
            skills_vec = self.store.embedder.embed_query_local(" ".join(effective_skills))

        user_vec: np.ndarray | None = None
        if skills_vec is not None and centroid_vec is not None:
            combined = 0.45 * skills_vec + 0.55 * centroid_vec
            norm = float(np.linalg.norm(combined))
            user_vec = (combined / norm).astype(np.float32) if norm > 1e-6 else skills_vec
        elif centroid_vec is not None:
            user_vec = centroid_vec
        elif skills_vec is not None:
            user_vec = skills_vec

        profile_cos = (
            np.clip(sub_matrix @ user_vec, 0.0, 1.0)
            if user_vec is not None
            else np.zeros(num_eligible, dtype=np.float32)
        )

        # Stage 3 + 4: RRF Fusion, Freshness Decay, Personalization Re-Ranking
        query_tokens = set(extract_normalized_tokens(query_clean))
        w = req.weights
        half_life = req.half_life_hours

        candidates: list[dict[str, object]] = []
        for idx in range(num_eligible):
            doc = docs_snapshot[idx]
            doc_id = str(doc["id"])
            doc_skills: list[str] = doc["skills"]  # type: ignore[assignment]
            doc_skills_set = {s.lower() for s in doc_skills}

            sem_score = float(semantic_scores[idx])
            lex_score = float(bm25_norm[idx])
            sem_rank = semantic_ranks.get(idx)
            lex_rank = bm25_ranks.get(idx)

            hours_ago = float(doc["created_hours_ago"])
            freshness = math.exp(-hours_ago / half_life)

            skill_overlap = (
                len(doc_skills_set & profile_skill_set) / max(len(profile_skill_set), 1)
                if profile_skill_set
                else 0.0
            )
            prof_aff = min(1.0, max(0.0, 0.68 * float(profile_cos[idx]) + 0.32 * skill_overlap))

            # Mild work-mode preference nudge if set in profile and no contradicting filter
            if profile.preferred_work_mode and doc["work_mode"] == profile.preferred_work_mode:
                prof_aff = min(1.0, prof_aff + 0.06)

            is_saved = doc_id in saved_set
            is_dismissed = doc_id in dismissed_set
            dismiss_penalty = 0.25 if is_dismissed else 0.0
            if is_dismissed:
                prof_aff = max(0.0, prof_aff - 0.30)

            # Textbook RRF(k=60) score
            rrf_raw = 0.0
            if sem_rank is not None:
                rrf_raw += 1.0 / (RRF_K + sem_rank)
            if lex_rank is not None:
                rrf_raw += 1.0 / (RRF_K + lex_rank)

            # Scaled RRF components (rank #1 -> 1.0)
            scaled_rrf_sem = ((RRF_K + 1.0) / (RRF_K + sem_rank)) if sem_rank is not None else 0.0
            scaled_rrf_lex = ((RRF_K + 1.0) / (RRF_K + lex_rank)) if lex_rank is not None else 0.0

            if req.mode == "dense":
                sem_contrib = max(w.w_semantic, 0.72) * sem_score
                lex_contrib = 0.0
                fresh_contrib = 0.08 * w.w_freshness * freshness
                prof_contrib = 0.28 * w.w_profile * prof_aff
            elif req.mode == "lexical":
                sem_contrib = 0.0
                lex_contrib = max(w.w_lexical, 0.78) * lex_score
                fresh_contrib = 0.08 * w.w_freshness * freshness
                prof_contrib = 0.16 * w.w_profile * prof_aff
            else:
                # Hybrid RRF fusion + configurable weights
                if query_clean:
                    sem_signal = 0.58 * scaled_rrf_sem + 0.42 * sem_score
                    lex_signal = 0.58 * scaled_rrf_lex + 0.42 * lex_score
                else:
                    sem_signal = 0.0
                    lex_signal = 0.0
                sem_contrib = w.w_semantic * sem_signal
                lex_contrib = w.w_lexical * lex_signal
                fresh_contrib = w.w_freshness * freshness
                prof_contrib = w.w_profile * prof_aff

            pre_mmr_score = max(
                0.0,
                sem_contrib + lex_contrib + fresh_contrib + prof_contrib - dismiss_penalty,
            )

            matched_skills = [
                s
                for s in doc_skills
                if s.lower() in query_tokens or s.lower() in profile_skill_set
            ]

            candidates.append(
                {
                    "idx": idx,
                    "doc": doc,
                    "doc_id": doc_id,
                    "pre_mmr_score": pre_mmr_score,
                    "sem_score": sem_score,
                    "lex_score": lex_score,
                    "freshness": freshness,
                    "prof_aff": prof_aff,
                    "sem_contrib": sem_contrib,
                    "lex_contrib": lex_contrib,
                    "fresh_contrib": fresh_contrib,
                    "prof_contrib": prof_contrib,
                    "rrf_raw": rrf_raw,
                    "sem_rank": sem_rank,
                    "lex_rank": lex_rank,
                    "matched_skills": matched_skills,
                    "is_saved": is_saved,
                    "is_dismissed": is_dismissed,
                }
            )

        candidates.sort(key=lambda c: (-float(c["pre_mmr_score"]), str(c["doc_id"])))

        # Stage 5: Optional Maximal Marginal Relevance (MMR) Diversity Re-ranking
        selected: list[tuple[dict[str, object], float]] = []
        if req.use_mmr and len(candidates) > 1:
            pool_n = min(len(candidates), max(req.top_k * 4, 48))
            pool = candidates[:pool_n]
            pool_vecs = np.array([sub_matrix[int(c["idx"])] for c in pool], dtype=np.float32)
            max_rel = max(float(pool[0]["pre_mmr_score"]), 1e-6)
            rel_norm = np.array([float(c["pre_mmr_score"]) / max_rel for c in pool], dtype=np.float32)

            remaining = list(range(pool_n))
            chosen_indices: list[int] = []
            lam = req.mmr_lambda

            while remaining and len(chosen_indices) < req.top_k:
                if not chosen_indices:
                    best_pos = 0
                    chosen_idx = remaining.pop(best_pos)
                    chosen_indices.append(chosen_idx)
                    selected.append((pool[chosen_idx], 0.0))
                    continue

                sel_vecs = pool_vecs[chosen_indices]
                rem_vecs = pool_vecs[remaining]
                sim_matrix = rem_vecs @ sel_vecs.T
                max_sims = np.clip(sim_matrix.max(axis=1), 0.0, 1.0)
                mmr_scores = lam * rel_norm[remaining] - (1.0 - lam) * max_sims

                best_pos = int(np.argmax(mmr_scores))
                redundancy = float(max_sims[best_pos])
                penalty = round((1.0 - lam) * redundancy * max_rel, 4)
                chosen_idx = remaining.pop(best_pos)
                chosen_indices.append(chosen_idx)
                selected.append((pool[chosen_idx], penalty))
        else:
            for c in candidates[: req.top_k]:
                selected.append((c, 0.0))

        hits: list[RankedSearchHit] = []
        for rank_num, (c, mmr_pen) in enumerate(selected, start=1):
            total = max(0.0, float(c["pre_mmr_score"]) - mmr_pen)
            doc_rec = DocumentRecord(**c["doc"])  # type: ignore[arg-type]
            breakdown = ScoreBreakdown(
                total_score=round(total, 4),
                semantic_score=round(float(c["sem_score"]), 4),
                lexical_score=round(float(c["lex_score"]), 4),
                freshness_score=round(float(c["freshness"]), 4),
                profile_affinity=round(float(c["prof_aff"]), 4),
                mmr_penalty=round(mmr_pen, 4),
                semantic_contrib=round(float(c["sem_contrib"]), 4),
                lexical_contrib=round(float(c["lex_contrib"]), 4),
                freshness_contrib=round(float(c["fresh_contrib"]), 4),
                profile_contrib=round(float(c["prof_contrib"]), 4),
                rrf_score=round(float(c["rrf_raw"]), 6),
                semantic_rank=c["sem_rank"],  # type: ignore[arg-type]
                bm25_rank=c["lex_rank"],  # type: ignore[arg-type]
            )
            why = self._explain_hit(req.mode, breakdown, c["matched_skills"], doc_rec, bool(c["is_saved"]))  # type: ignore[arg-type]
            hits.append(
                RankedSearchHit(
                    rank=rank_num,
                    document=doc_rec,
                    breakdown=breakdown,
                    matched_skills=list(c["matched_skills"]),  # type: ignore[arg-type]
                    why_ranked=why,
                    is_saved=bool(c["is_saved"]),
                    is_dismissed=bool(c["is_dismissed"]),
                )
            )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return SearchResponse(
            query=req.query,
            mode=req.mode,
            use_mmr=req.use_mmr,
            mmr_lambda=req.mmr_lambda,
            latency_ms=latency_ms,
            index_generation=gen_snapshot,
            embedder_mode=embedder_mode,
            embedder_note=embedder_note,
            total_candidates=num_eligible,
            active_docs=active_snap,
            expired_docs=expired_snap,
            results=hits,
        )

    def compare(
        self,
        req: SearchRequest,
        embedder_config: ActiveEmbedderConfig | None = None,
    ) -> CompareResponse:
        """Compare Hybrid RRF vs Dense Semantic vs BM25 Lexical side-by-side (top-8)."""
        t0 = time.perf_counter()
        base_req = req.model_copy(update={"top_k": 8})

        hybrid_res = self.search(base_req.model_copy(update={"mode": "hybrid"}), embedder_config)
        dense_res = self.search(base_req.model_copy(update={"mode": "dense"}), embedder_config)
        lexical_res = self.search(base_req.model_copy(update={"mode": "lexical"}), embedder_config)

        hybrid_rank_map = {h.document.id: h.rank for h in hybrid_res.results}

        def to_compare_hits(hits: list[RankedSearchHit], is_hybrid: bool) -> list[CompareHit]:
            out: list[CompareHit] = []
            for h in hits:
                h_rank = hybrid_rank_map.get(h.document.id)
                delta = 0 if is_hybrid else ((h_rank - h.rank) if h_rank is not None else None)
                out.append(
                    CompareHit(
                        rank=h.rank,
                        document=h.document,
                        total_score=h.breakdown.total_score,
                        semantic_score=h.breakdown.semantic_score,
                        lexical_score=h.breakdown.lexical_score,
                        freshness_score=h.breakdown.freshness_score,
                        profile_affinity=h.breakdown.profile_affinity,
                        delta_vs_hybrid=delta,
                        hybrid_rank=h_rank,
                        matched_skills=h.matched_skills,
                    )
                )
            return out

        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return CompareResponse(
            query=req.query,
            latency_ms=total_ms,
            index_generation=hybrid_res.index_generation,
            embedder_mode=hybrid_res.embedder_mode,
            hybrid=to_compare_hits(hybrid_res.results, is_hybrid=True),
            dense=to_compare_hits(dense_res.results, is_hybrid=False),
            lexical=to_compare_hits(lexical_res.results, is_hybrid=False),
        )

    @staticmethod
    def _explain_hit(
        mode: RetrievalMode,
        b: ScoreBreakdown,
        matched_skills: list[str],
        doc: DocumentRecord,
        is_saved: bool,
    ) -> str:
        parts: list[str] = []
        if mode != "lexical" and b.semantic_score > 0.05:
            rank_txt = f" (#{b.semantic_rank})" if b.semantic_rank else ""
            parts.append(f"Dense cos {b.semantic_score:.2f}{rank_txt}")
        if mode != "dense" and b.bm25_rank is not None:
            parts.append(f"FTS5 BM25 #{b.bm25_rank}")
        if matched_skills:
            parts.append(f"Skills: {', '.join(matched_skills[:3])}")
        if b.profile_affinity >= 0.35:
            parts.append(f"Profile affinity {int(round(b.profile_affinity * 100))}%")
        if b.freshness_score >= 0.70:
            parts.append(f"{int(round(b.freshness_score * 100))}% fresh")
        if b.mmr_penalty > 0.0:
            parts.append(f"MMR -{b.mmr_penalty:.3f}")
        if is_saved:
            parts.append("Saved seed")
        if not parts:
            parts.append(f"Catalog baseline ({doc.domain}, {doc.work_mode})")
        return " | ".join(parts)
