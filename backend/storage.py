from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import numpy as np

from backend.config import DEFAULT_PROFILE_ID, SEED_VERSION, VECTOR_DIM, resolve_db_path
from backend.embeddings import EmbeddingService
from backend.models import (
    DocumentRecord,
    FeedbackAction,
    FeedbackEventRecord,
    IndexEventRecord,
    MutateDocumentPayload,
    ProfileResponse,
)
from backend.seed import generate_seed_catalog


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class IndexStore:
    """
    Thread-safe SQLite FTS5 + NumPy 256d vector store supporting sub-millisecond
    incremental single-document upserts and tombstone expiration.
    """

    def __init__(self, db_path: Path | None = None, embedder: EmbeddingService | None = None) -> None:
        self.db_path = db_path or resolve_db_path()
        self.embedder = embedder or EmbeddingService()
        self._lock = threading.RLock()

        # In-memory mirrors synced transactionally with SQLite
        self.doc_ids: list[str] = []
        self.id_to_row: dict[str, int] = {}
        self.docs_by_id: dict[str, dict[str, object]] = {}
        self.matrix: np.ndarray = np.zeros((0, VECTOR_DIM), dtype=np.float32)
        self.generation: int = 1
        self.vector_provider: str = "local"
        self.active_count: int = 0
        self.expired_count: int = 0

        self.ensure_initialized()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
            except sqlite3.OperationalError:
                conn.execute("PRAGMA journal_mode=DELETE;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ensure_initialized(self) -> None:
        with self._lock:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as conn:
                self._create_schema(conn)
                row = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()
                count = int(row["cnt"]) if row else 0
                if count == 0:
                    self._seed_initial_catalog(conn)
                else:
                    self._load_memory_cache(conn)

    @staticmethod
    def _create_schema(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                org TEXT NOT NULL,
                domain TEXT NOT NULL,
                category TEXT NOT NULL,
                location TEXT NOT NULL,
                work_mode TEXT NOT NULL,
                seniority TEXT NOT NULL,
                compensation_usd INTEGER NOT NULL,
                compensation_band TEXT NOT NULL,
                skills_json TEXT NOT NULL,
                description TEXT NOT NULL,
                created_hours_ago REAL NOT NULL,
                updated_at TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'active'
            );

            CREATE INDEX IF NOT EXISTS idx_documents_filter
                ON documents(status, work_mode, seniority, compensation_usd);

            CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                doc_id UNINDEXED,
                title,
                org,
                domain,
                skills_text,
                description,
                tokenize='porter unicode61'
            );

            CREATE TABLE IF NOT EXISTS document_vectors (
                doc_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
                dim INTEGER NOT NULL,
                vector_blob BLOB NOT NULL
            );

            CREATE TABLE IF NOT EXISTS index_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                doc_id TEXT NOT NULL,
                doc_title TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_profiles (
                profile_id TEXT PRIMARY KEY,
                skills_json TEXT NOT NULL,
                preferred_work_mode TEXT,
                centroid_blob BLOB,
                saved_ids_json TEXT NOT NULL,
                dismissed_ids_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS feedback_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id TEXT NOT NULL,
                doc_id TEXT NOT NULL,
                action TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS index_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

    def _seed_initial_catalog(self, conn: sqlite3.Connection) -> None:
        catalog = generate_seed_catalog()
        now_iso = _utc_now_iso()

        composite_texts = [
            f"{d['title']} . {d['title']} . {d['domain']} . "
            f"{' '.join(d['skills'])} . {' '.join(d['skills'])} . "  # type: ignore[arg-type]
            f"{d['org']} . {d['description']}"
            for d in catalog
        ]
        vectors = self.embedder.embed_batch_local(composite_texts)

        doc_rows = []
        fts_rows = []
        vec_rows = []
        for idx, d in enumerate(catalog):
            skills_list: list[str] = d["skills"]  # type: ignore[assignment]
            skills_json = json.dumps(skills_list)
            skills_text = " ".join(skills_list)
            doc_rows.append(
                (
                    d["id"],
                    d["title"],
                    d["org"],
                    d["domain"],
                    d["category"],
                    d["location"],
                    d["work_mode"],
                    d["seniority"],
                    d["compensation_usd"],
                    d["compensation_band"],
                    skills_json,
                    d["description"],
                    d["created_hours_ago"],
                    d["updated_at"],
                    d["version"],
                    d["status"],
                )
            )
            fts_rows.append(
                (
                    d["id"],
                    d["title"],
                    d["org"],
                    d["domain"],
                    skills_text,
                    d["description"],
                )
            )
            vec_rows.append((d["id"], VECTOR_DIM, vectors[idx].astype(np.float32).tobytes()))

        conn.executemany(
            """
            INSERT INTO documents (
                id, title, org, domain, category, location, work_mode, seniority,
                compensation_usd, compensation_band, skills_json, description,
                created_hours_ago, updated_at, version, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            doc_rows,
        )
        conn.executemany(
            "INSERT INTO docs_fts (doc_id, title, org, domain, skills_text, description) VALUES (?, ?, ?, ?, ?, ?)",
            fts_rows,
        )
        conn.executemany(
            "INSERT INTO document_vectors (doc_id, dim, vector_blob) VALUES (?, ?, ?)",
            vec_rows,
        )

        meta_rows = [
            ("generation", "1"),
            ("seed_version", SEED_VERSION),
            ("vector_dim", str(VECTOR_DIM)),
            ("vector_provider", "local"),
            ("last_mutated_at", now_iso),
        ]
        conn.executemany("INSERT OR REPLACE INTO index_meta (key, value) VALUES (?, ?)", meta_rows)

        conn.execute(
            """
            INSERT INTO index_events (generation, event_type, doc_id, doc_title, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (1, "seed", "catalog", f"Initial {len(catalog)}-doc index", "Seeded 1,200 docs into FTS5 + 256d vector matrix", now_iso),
        )

        default_skills = ["python", "rust", "search", "distributed-systems"]
        conn.execute(
            """
            INSERT OR IGNORE INTO user_profiles (
                profile_id, skills_json, preferred_work_mode, centroid_blob,
                saved_ids_json, dismissed_ids_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (DEFAULT_PROFILE_ID, json.dumps(default_skills), "remote", None, "[]", "[]", now_iso),
        )
        conn.commit()

        # Populate in-memory mirrors directly without redundant SQLite re-read
        self.generation = 1
        self.vector_provider = "local"
        self.doc_ids = []
        self.id_to_row = {}
        self.docs_by_id = {}
        self.matrix = vectors.astype(np.float32)
        active = 0
        expired = 0
        for idx, d in enumerate(catalog):
            doc_id = str(d["id"])
            self.doc_ids.append(doc_id)
            self.id_to_row[doc_id] = idx
            self.docs_by_id[doc_id] = dict(d)
            if d["status"] == "active":
                active += 1
            else:
                expired += 1
        self.active_count = active
        self.expired_count = expired

    def _load_memory_cache(self, conn: sqlite3.Connection) -> None:
        meta_rows = conn.execute("SELECT key, value FROM index_meta").fetchall()
        meta = {row["key"]: row["value"] for row in meta_rows}
        self.generation = int(meta.get("generation", "1"))
        self.vector_provider = meta.get("vector_provider", "local")

        doc_rows = conn.execute(
            """
            SELECT d.*, v.vector_blob
            FROM documents d
            JOIN document_vectors v ON d.id = v.doc_id
            ORDER BY d.id ASC
            """
        ).fetchall()

        n = len(doc_rows)
        self.doc_ids = []
        self.id_to_row = {}
        self.docs_by_id = {}
        self.matrix = np.empty((n, VECTOR_DIM), dtype=np.float32)

        active = 0
        expired = 0
        for idx, row in enumerate(doc_rows):
            doc_id = row["id"]
            skills = json.loads(row["skills_json"])
            status = row["status"]
            if status == "active":
                active += 1
            else:
                expired += 1

            self.doc_ids.append(doc_id)
            self.id_to_row[doc_id] = idx
            self.docs_by_id[doc_id] = {
                "id": doc_id,
                "title": row["title"],
                "org": row["org"],
                "domain": row["domain"],
                "category": row["category"],
                "location": row["location"],
                "work_mode": row["work_mode"],
                "seniority": row["seniority"],
                "compensation_usd": int(row["compensation_usd"]),
                "compensation_band": row["compensation_band"],
                "skills": skills,
                "description": row["description"],
                "created_hours_ago": float(row["created_hours_ago"]),
                "updated_at": row["updated_at"],
                "version": int(row["version"]),
                "status": status,
            }
            self.matrix[idx] = np.frombuffer(row["vector_blob"], dtype=np.float32)

        self.active_count = active
        self.expired_count = expired

    def _recount_statuses(self) -> None:
        active = 0
        expired = 0
        for doc in self.docs_by_id.values():
            if doc["status"] == "active":
                active += 1
            else:
                expired += 1
        self.active_count = active
        self.expired_count = expired

    def get_document(self, doc_id: str) -> DocumentRecord | None:
        with self._lock:
            doc = self.docs_by_id.get(doc_id)
            if not doc:
                return None
            return DocumentRecord(**doc)  # type: ignore[arg-type]

    def query_eligible_ids(
        self,
        work_modes: list[str],
        seniorities: list[str],
        domains: list[str],
        min_comp: int,
        excluded_keywords: list[str],
        include_expired: bool,
    ) -> list[str]:
        """Stage 1: Hard SQL constraint filtering over indexed documents."""
        clauses: list[str] = []
        params: list[object] = []

        if not include_expired:
            clauses.append("status = ?")
            params.append("active")

        if work_modes:
            placeholders = ",".join("?" for _ in work_modes)
            clauses.append(f"work_mode IN ({placeholders})")
            params.extend(work_modes)

        if seniorities:
            placeholders = ",".join("?" for _ in seniorities)
            clauses.append(f"seniority IN ({placeholders})")
            params.extend(seniorities)

        if domains:
            placeholders = ",".join("?" for _ in domains)
            clauses.append(f"domain IN ({placeholders})")
            params.extend(domains)

        if min_comp > 0:
            clauses.append("compensation_usd >= ?")
            params.append(min_comp)

        cleaned_excluded = [kw.strip().lower() for kw in excluded_keywords if kw.strip()]
        for kw in cleaned_excluded:
            like_pat = f"%{kw}%"
            clauses.append(
                "(LOWER(title) NOT LIKE ? AND LOWER(skills_json) NOT LIKE ? AND LOWER(description) NOT LIKE ? AND LOWER(org) NOT LIKE ?)"
            )
            params.extend([like_pat, like_pat, like_pat, like_pat])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT id FROM documents {where_sql} ORDER BY id ASC"

        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(sql, params).fetchall()
            return [str(r["id"]) for r in rows if r["id"] in self.id_to_row]

    def query_fts_bm25(self, fts_match_expr: str) -> dict[str, float]:
        """Run SQLite FTS5 weighted BM25 scoring and return raw positive magnitudes."""
        if not fts_match_expr:
            return {}
        sql = """
            SELECT doc_id, -bm25(docs_fts, 0.0, 3.0, 1.0, 1.5, 2.5, 1.0) AS score
            FROM docs_fts
            WHERE docs_fts MATCH ?
            ORDER BY score DESC
        """
        with self._lock:
            with self._connect() as conn:
                try:
                    rows = conn.execute(sql, (fts_match_expr,)).fetchall()
                except sqlite3.OperationalError:
                    return {}
            return {str(r["doc_id"]): max(0.0, float(r["score"])) for r in rows}

    def mutate_upsert(
        self, payload: MutateDocumentPayload, override_doc_id: str | None = None
    ) -> tuple[DocumentRecord, IndexEventRecord, float]:
        """
        Incrementally insert or update ONE document across SQLite, FTS5, and the
        in-memory NumPy matrix without re-indexing any other documents.
        """
        t0 = time.perf_counter()
        with self._lock:
            now_iso = _utc_now_iso()
            doc_id = (override_doc_id or payload.id or "").strip()
            if not doc_id:
                next_num = len(self.doc_ids) + 1
                while f"fx-{next_num:04d}" in self.docs_by_id:
                    next_num += 1
                doc_id = f"fx-{next_num:04d}"

            existing = self.docs_by_id.get(doc_id)
            version = (int(existing["version"]) + 1) if existing else 1
            skills_clean = [s.strip().lower() for s in payload.skills if s.strip()]
            skills_json = json.dumps(skills_clean)
            skills_text = " ".join(skills_clean)

            vec = self.embedder.embed_document_text(
                title=payload.title,
                domain=payload.domain,
                skills=skills_clean,
                description=payload.description,
                org=payload.org,
            )
            vec_blob = vec.astype(np.float32).tobytes()

            self.generation += 1
            new_gen = self.generation
            action_detail = (
                f"Incremental update v{version} (updated FTS5 + 1x256d vector row)"
                if existing
                else f"Incremental insert v1 (appended FTS5 + 1x256d vector row)"
            )

            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO documents (
                        id, title, org, domain, category, location, work_mode, seniority,
                        compensation_usd, compensation_band, skills_json, description,
                        created_hours_ago, updated_at, version, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                    ON CONFLICT(id) DO UPDATE SET
                        title = excluded.title,
                        org = excluded.org,
                        domain = excluded.domain,
                        category = excluded.category,
                        location = excluded.location,
                        work_mode = excluded.work_mode,
                        seniority = excluded.seniority,
                        compensation_usd = excluded.compensation_usd,
                        compensation_band = excluded.compensation_band,
                        skills_json = excluded.skills_json,
                        description = excluded.description,
                        created_hours_ago = excluded.created_hours_ago,
                        updated_at = excluded.updated_at,
                        version = excluded.version,
                        status = 'active'
                    """,
                    (
                        doc_id,
                        payload.title.strip(),
                        payload.org.strip(),
                        payload.domain.strip(),
                        payload.category,
                        payload.location.strip(),
                        payload.work_mode,
                        payload.seniority,
                        payload.compensation_usd,
                        payload.compensation_band.strip(),
                        skills_json,
                        payload.description.strip(),
                        payload.created_hours_ago,
                        now_iso,
                        version,
                    ),
                )

                conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
                conn.execute(
                    "INSERT INTO docs_fts (doc_id, title, org, domain, skills_text, description) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        doc_id,
                        payload.title.strip(),
                        payload.org.strip(),
                        payload.domain.strip(),
                        skills_text,
                        payload.description.strip(),
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO document_vectors (doc_id, dim, vector_blob) VALUES (?, ?, ?)
                    ON CONFLICT(doc_id) DO UPDATE SET vector_blob = excluded.vector_blob
                    """,
                    (doc_id, VECTOR_DIM, vec_blob),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('generation', ?)",
                    (str(new_gen),),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('last_mutated_at', ?)",
                    (now_iso,),
                )
                cur = conn.execute(
                    """
                    INSERT INTO index_events (generation, event_type, doc_id, doc_title, detail, created_at)
                    VALUES (?, 'upsert', ?, ?, ?, ?)
                    """,
                    (new_gen, doc_id, payload.title.strip(), action_detail, now_iso),
                )
                event_id = int(cur.lastrowid)
                conn.commit()

            # Incremental in-memory NumPy row update without touching other 1,199 rows
            doc_dict: dict[str, object] = {
                "id": doc_id,
                "title": payload.title.strip(),
                "org": payload.org.strip(),
                "domain": payload.domain.strip(),
                "category": payload.category,
                "location": payload.location.strip(),
                "work_mode": payload.work_mode,
                "seniority": payload.seniority,
                "compensation_usd": int(payload.compensation_usd),
                "compensation_band": payload.compensation_band.strip(),
                "skills": skills_clean,
                "description": payload.description.strip(),
                "created_hours_ago": float(payload.created_hours_ago),
                "updated_at": now_iso,
                "version": version,
                "status": "active",
            }
            self.docs_by_id[doc_id] = doc_dict

            if doc_id in self.id_to_row:
                row_idx = self.id_to_row[doc_id]
                self.matrix[row_idx] = vec
            else:
                row_idx = len(self.doc_ids)
                self.doc_ids.append(doc_id)
                self.id_to_row[doc_id] = row_idx
                self.matrix = np.vstack([self.matrix, vec.reshape(1, VECTOR_DIM)])

            self._recount_statuses()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

            event = IndexEventRecord(
                event_id=event_id,
                generation=new_gen,
                event_type="upsert",
                doc_id=doc_id,
                doc_title=str(doc_dict["title"]),
                detail=action_detail,
                created_at=now_iso,
            )
            return DocumentRecord(**doc_dict), event, latency_ms  # type: ignore[arg-type]

    def mutate_status(
        self, doc_id: str, target_status: str
    ) -> tuple[DocumentRecord, IndexEventRecord, float]:
        """Soft-delete tombstone (`expired`) or restore (`active`) in-place."""
        t0 = time.perf_counter()
        with self._lock:
            existing = self.docs_by_id.get(doc_id)
            if not existing:
                raise KeyError(f"Document '{doc_id}' not found")

            now_iso = _utc_now_iso()
            version = int(existing["version"]) + 1
            self.generation += 1
            new_gen = self.generation
            event_type = "expire" if target_status == "expired" else "restore"
            detail = (
                f"Tombstone soft-delete v{version} (excluded from active retrieval)"
                if target_status == "expired"
                else f"Restored tombstone v{version} to active retrieval"
            )

            with self._connect() as conn:
                conn.execute(
                    "UPDATE documents SET status = ?, version = ?, updated_at = ? WHERE id = ?",
                    (target_status, version, now_iso, doc_id),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('generation', ?)",
                    (str(new_gen),),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('last_mutated_at', ?)",
                    (now_iso,),
                )
                cur = conn.execute(
                    """
                    INSERT INTO index_events (generation, event_type, doc_id, doc_title, detail, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (new_gen, event_type, doc_id, str(existing["title"]), detail, now_iso),
                )
                event_id = int(cur.lastrowid)
                conn.commit()

            existing["status"] = target_status
            existing["version"] = version
            existing["updated_at"] = now_iso
            self._recount_statuses()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

            event = IndexEventRecord(
                event_id=event_id,
                generation=new_gen,
                event_type=event_type,
                doc_id=doc_id,
                doc_title=str(existing["title"]),
                detail=detail,
                created_at=now_iso,
            )
            return DocumentRecord(**existing), event, latency_ms  # type: ignore[arg-type]

    def sync_live_vectors(self, provider: str, vectors: np.ndarray) -> None:
        """Persist live-provider 256d vectors for all indexed docs cleanly."""
        with self._lock:
            if vectors.shape != self.matrix.shape:
                raise ValueError("Vector matrix shape mismatch")
            now_iso = _utc_now_iso()
            self.generation += 1
            with self._connect() as conn:
                rows = [
                    (vectors[idx].astype(np.float32).tobytes(), doc_id)
                    for idx, doc_id in enumerate(self.doc_ids)
                ]
                conn.executemany("UPDATE document_vectors SET vector_blob = ? WHERE doc_id = ?", rows)
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('vector_provider', ?)",
                    (provider,),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('generation', ?)",
                    (str(self.generation),),
                )
                conn.execute(
                    """
                    INSERT INTO index_events (generation, event_type, doc_id, doc_title, detail, created_at)
                    VALUES (?, 'upsert', 'catalog', 'Vector matrix sync', ?, ?)
                    """,
                    (self.generation, f"Synced 256d vectors using {provider} provider", now_iso),
                )
                conn.commit()
            self.matrix = vectors.astype(np.float32)
            self.vector_provider = provider

    def get_recent_events(self, limit: int = 12) -> list[IndexEventRecord]:
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM index_events ORDER BY event_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [
                IndexEventRecord(
                    event_id=int(r["event_id"]),
                    generation=int(r["generation"]),
                    event_type=str(r["event_type"]),
                    doc_id=str(r["doc_id"]),
                    doc_title=str(r["doc_title"]),
                    detail=str(r["detail"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]

    def get_breakdowns(self) -> tuple[dict[str, int], dict[str, int]]:
        domains: dict[str, int] = {}
        modes: dict[str, int] = {}
        with self._lock:
            for doc in self.docs_by_id.values():
                if doc["status"] != "active":
                    continue
                dom = str(doc["domain"])
                wm = str(doc["work_mode"])
                domains[dom] = domains.get(dom, 0) + 1
                modes[wm] = modes.get(wm, 0) + 1
        return domains, modes

    def get_profile_and_centroid(self, profile_id: str = DEFAULT_PROFILE_ID) -> tuple[ProfileResponse, np.ndarray | None]:
        with self._lock:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT * FROM user_profiles WHERE profile_id = ?", (profile_id,)
                ).fetchone()
                if not row:
                    now_iso = _utc_now_iso()
                    conn.execute(
                        """
                        INSERT INTO user_profiles (
                            profile_id, skills_json, preferred_work_mode, centroid_blob,
                            saved_ids_json, dismissed_ids_json, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (profile_id, "[]", None, None, "[]", "[]", now_iso),
                    )
                    conn.commit()
                    row = conn.execute(
                        "SELECT * FROM user_profiles WHERE profile_id = ?", (profile_id,)
                    ).fetchone()

                fb_rows = conn.execute(
                    "SELECT * FROM feedback_events WHERE profile_id = ? ORDER BY id DESC LIMIT 12",
                    (profile_id,),
                ).fetchall()
                cnt_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM feedback_events WHERE profile_id = ?",
                    (profile_id,),
                ).fetchone()

            centroid: np.ndarray | None = None
            if row["centroid_blob"] is not None:
                centroid = np.frombuffer(row["centroid_blob"], dtype=np.float32).copy()

            recent_fb = [
                FeedbackEventRecord(
                    id=int(r["id"]),
                    profile_id=str(r["profile_id"]),
                    doc_id=str(r["doc_id"]),
                    action=str(r["action"]),
                    created_at=str(r["created_at"]),
                )
                for r in fb_rows
            ]

            profile = ProfileResponse(
                profile_id=str(row["profile_id"]),
                skills=json.loads(row["skills_json"]),
                preferred_work_mode=row["preferred_work_mode"],
                saved_ids=json.loads(row["saved_ids_json"]),
                dismissed_ids=json.loads(row["dismissed_ids_json"]),
                centroid_active=centroid is not None and float(np.linalg.norm(centroid)) > 1e-6,
                feedback_count=int(cnt_row["cnt"]) if cnt_row else 0,
                updated_at=str(row["updated_at"]),
                recent_feedback=recent_fb,
            )
            return profile, centroid

    def update_profile(
        self, profile_id: str, skills: list[str], preferred_work_mode: str | None
    ) -> ProfileResponse:
        cleaned = []
        seen = set()
        for s in skills:
            norm = s.strip().lower()
            if norm and norm not in seen:
                seen.add(norm)
                cleaned.append(norm)

        with self._lock:
            # Ensure profile exists
            self.get_profile_and_centroid(profile_id)
            now_iso = _utc_now_iso()
            with self._connect() as conn:
                conn.execute(
                    """
                    UPDATE user_profiles
                    SET skills_json = ?, preferred_work_mode = ?, updated_at = ?
                    WHERE profile_id = ?
                    """,
                    (json.dumps(cleaned), preferred_work_mode, now_iso, profile_id),
                )
                conn.commit()
            profile, _ = self.get_profile_and_centroid(profile_id)
            return profile

    def apply_feedback(
        self, profile_id: str, doc_id: str, action: FeedbackAction
    ) -> ProfileResponse:
        """
        Update saved/dismissed sets and recompute the online Rocchio / EMA
        256-dim preference centroid immediately.
        """
        with self._lock:
            if doc_id not in self.id_to_row:
                raise KeyError(f"Document '{doc_id}' not found")

            profile, _ = self.get_profile_and_centroid(profile_id)
            saved = list(profile.saved_ids)
            dismissed = list(profile.dismissed_ids)

            if action == "save":
                if doc_id in dismissed:
                    dismissed.remove(doc_id)
                if doc_id not in saved:
                    saved.append(doc_id)
            elif action == "unsave":
                if doc_id in saved:
                    saved.remove(doc_id)
            elif action == "dismiss":
                if doc_id in saved:
                    saved.remove(doc_id)
                if doc_id not in dismissed:
                    dismissed.append(doc_id)
            elif action == "undismiss":
                if doc_id in dismissed:
                    dismissed.remove(doc_id)

            # Recompute Rocchio / EMA centroid over active positive & negative feedback
            centroid_vec = np.zeros(VECTOR_DIM, dtype=np.float32)
            ema_alpha = 0.42
            has_signal = False

            for s_id in saved:
                row_idx = self.id_to_row.get(s_id)
                if row_idx is None:
                    continue
                d_vec = self.matrix[row_idx]
                if not has_signal:
                    centroid_vec = d_vec.copy()
                    has_signal = True
                else:
                    centroid_vec = (1.0 - ema_alpha) * centroid_vec + ema_alpha * d_vec

            rocchio_beta = 0.30
            for d_id in dismissed:
                row_idx = self.id_to_row.get(d_id)
                if row_idx is None:
                    continue
                d_vec = self.matrix[row_idx]
                centroid_vec = centroid_vec - rocchio_beta * d_vec
                has_signal = True

            norm = float(np.linalg.norm(centroid_vec))
            centroid_blob: bytes | None = None
            if has_signal and norm > 1e-6:
                centroid_vec = (centroid_vec / norm).astype(np.float32)
                centroid_blob = centroid_vec.tobytes()

            now_iso = _utc_now_iso()
            with self._connect() as conn:
                conn.execute(
                    """
                    UPDATE user_profiles
                    SET saved_ids_json = ?, dismissed_ids_json = ?, centroid_blob = ?, updated_at = ?
                    WHERE profile_id = ?
                    """,
                    (json.dumps(saved), json.dumps(dismissed), centroid_blob, now_iso, profile_id),
                )
                conn.execute(
                    """
                    INSERT INTO feedback_events (profile_id, doc_id, action, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (profile_id, doc_id, action, now_iso),
                )
                conn.commit()

            updated, _ = self.get_profile_and_centroid(profile_id)
            return updated
