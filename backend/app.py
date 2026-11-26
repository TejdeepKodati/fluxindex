from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import DEFAULT_PROFILE_ID, VECTOR_DIM, is_serverless_env
from backend.embeddings import ActiveEmbedderConfig, EmbeddingService
from backend.models import (
    CompareResponse,
    DocumentRecord,
    FeedbackRequest,
    HealthResponse,
    IndexStatsResponse,
    MutateIndexRequest,
    MutateIndexResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    SearchRequest,
    SearchResponse,
)
from backend.search_engine import SearchEngine
from backend.storage import IndexStore


def create_app(db_path: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="FluxIndex API",
        version="1.0.0",
        description="Incremental Hybrid Semantic Search & Personalized Re-Ranking Engine",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    embedder = EmbeddingService()
    store = IndexStore(db_path=db_path, embedder=embedder)
    engine = SearchEngine(store=store)

    app.state.embedder = embedder
    app.state.store = store
    app.state.engine = engine

    def _resolve_embedder(
        x_embedding_provider: str | None = None,
        x_embedding_api_key: str | None = None,
        x_openai_api_key: str | None = None,
        x_gemini_api_key: str | None = None,
    ) -> ActiveEmbedderConfig:
        return embedder.resolve_config(
            header_provider=x_embedding_provider,
            header_api_key=x_embedding_api_key,
            header_openai_key=x_openai_api_key,
            header_gemini_key=x_gemini_api_key,
        )

    @app.get("/api/health", response_model=HealthResponse)
    def health(
        x_embedding_provider: Annotated[str | None, Header()] = None,
        x_embedding_api_key: Annotated[str | None, Header()] = None,
        x_openai_api_key: Annotated[str | None, Header()] = None,
        x_gemini_api_key: Annotated[str | None, Header()] = None,
    ) -> HealthResponse:
        cfg = _resolve_embedder(
            x_embedding_provider, x_embedding_api_key, x_openai_api_key, x_gemini_api_key
        )
        return HealthResponse(
            status="ok",
            index_generation=store.generation,
            active_docs=store.active_count,
            expired_docs=store.expired_count,
            total_docs=store.active_count + store.expired_count,
            vector_dim=VECTOR_DIM,
            embedder_mode=cfg.mode_label,
            db_path=str(store.db_path),
        )

    @app.get("/api/index/stats", response_model=IndexStatsResponse)
    def index_stats(
        limit: int = Query(default=12, ge=1, le=50),
        x_embedding_provider: Annotated[str | None, Header()] = None,
        x_embedding_api_key: Annotated[str | None, Header()] = None,
        x_openai_api_key: Annotated[str | None, Header()] = None,
        x_gemini_api_key: Annotated[str | None, Header()] = None,
    ) -> IndexStatsResponse:
        cfg = _resolve_embedder(
            x_embedding_provider, x_embedding_api_key, x_openai_api_key, x_gemini_api_key
        )
        domains, work_modes = store.get_breakdowns()
        events = store.get_recent_events(limit=limit)
        return IndexStatsResponse(
            index_generation=store.generation,
            active_docs=store.active_count,
            expired_docs=store.expired_count,
            total_docs=store.active_count + store.expired_count,
            vector_dim=VECTOR_DIM,
            embedder_mode=cfg.mode_label,
            domains_breakdown=domains,
            work_modes_breakdown=work_modes,
            recent_events=events,
        )

    @app.post("/api/search", response_model=SearchResponse)
    def search(
        req: SearchRequest,
        x_embedding_provider: Annotated[str | None, Header()] = None,
        x_embedding_api_key: Annotated[str | None, Header()] = None,
        x_openai_api_key: Annotated[str | None, Header()] = None,
        x_gemini_api_key: Annotated[str | None, Header()] = None,
    ) -> SearchResponse:
        cfg = _resolve_embedder(
            x_embedding_provider, x_embedding_api_key, x_openai_api_key, x_gemini_api_key
        )
        return engine.search(req, embedder_config=cfg)

    @app.post("/api/compare", response_model=CompareResponse)
    def compare(
        req: SearchRequest,
        x_embedding_provider: Annotated[str | None, Header()] = None,
        x_embedding_api_key: Annotated[str | None, Header()] = None,
        x_openai_api_key: Annotated[str | None, Header()] = None,
        x_gemini_api_key: Annotated[str | None, Header()] = None,
    ) -> CompareResponse:
        cfg = _resolve_embedder(
            x_embedding_provider, x_embedding_api_key, x_openai_api_key, x_gemini_api_key
        )
        return engine.compare(req, embedder_config=cfg)

    @app.post("/api/index/mutate", response_model=MutateIndexResponse)
    def mutate_index(req: MutateIndexRequest) -> MutateIndexResponse:
        if req.action == "upsert":
            if req.document is None:
                raise HTTPException(status_code=400, detail="`document` payload is required for upsert.")
            doc, event, latency_ms = store.mutate_upsert(req.document, override_doc_id=req.doc_id)
            return MutateIndexResponse(
                status="ok",
                action="upsert",
                doc_id=doc.id,
                index_generation=store.generation,
                reindexed_docs=1,
                mutation_latency_ms=latency_ms,
                active_docs=store.active_count,
                expired_docs=store.expired_count,
                event=event,
                document=doc,
            )

        target_id = (req.doc_id or (req.document.id if req.document else None) or "").strip()
        if not target_id:
            raise HTTPException(status_code=400, detail="`doc_id` is required for expire/restore.")

        target_status = "expired" if req.action == "expire" else "active"
        try:
            doc, event, latency_ms = store.mutate_status(target_id, target_status)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return MutateIndexResponse(
            status="ok",
            action=req.action,
            doc_id=doc.id,
            index_generation=store.generation,
            reindexed_docs=0,
            mutation_latency_ms=latency_ms,
            active_docs=store.active_count,
            expired_docs=store.expired_count,
            event=event,
            document=doc,
        )

    @app.get("/api/profile", response_model=ProfileResponse)
    def get_profile(profile_id: str = Query(default=DEFAULT_PROFILE_ID)) -> ProfileResponse:
        profile, _ = store.get_profile_and_centroid(profile_id)
        return profile

    @app.post("/api/profile", response_model=ProfileResponse)
    def update_profile(req: ProfileUpdateRequest) -> ProfileResponse:
        return store.update_profile(
            profile_id=req.profile_id,
            skills=req.skills,
            preferred_work_mode=req.preferred_work_mode,
        )

    @app.post("/api/profile/feedback", response_model=ProfileResponse)
    def post_feedback(req: FeedbackRequest) -> ProfileResponse:
        try:
            return store.apply_feedback(
                profile_id=req.profile_id,
                doc_id=req.doc_id,
                action=req.action,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/documents/{doc_id}", response_model=DocumentRecord)
    def get_document(doc_id: str) -> DocumentRecord:
        doc = store.get_document(doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")
        return doc

    @app.post("/api/embeddings/sync")
    def sync_live_embeddings(
        x_embedding_provider: Annotated[str | None, Header()] = None,
        x_embedding_api_key: Annotated[str | None, Header()] = None,
        x_openai_api_key: Annotated[str | None, Header()] = None,
        x_gemini_api_key: Annotated[str | None, Header()] = None,
    ) -> dict[str, object]:
        cfg = _resolve_embedder(
            x_embedding_provider, x_embedding_api_key, x_openai_api_key, x_gemini_api_key
        )
        if cfg.provider == "local" or not cfg.api_key:
            return {
                "status": "local",
                "embedder_mode": cfg.mode_label,
                "synced_docs": len(store.doc_ids),
                "index_generation": store.generation,
            }
        # Batch embed catalog in slices of 250 using live provider
        import numpy as np

        with store._lock:
            texts = [
                f"{store.docs_by_id[did]['title']} . {store.docs_by_id[did]['domain']} . "
                f"{' '.join(store.docs_by_id[did]['skills'])} . {store.docs_by_id[did]['description']}"  # type: ignore[arg-type]
                for did in store.doc_ids
            ]
        chunks = []
        note = None
        mode_used = cfg.mode_label
        for start in range(0, len(texts), 250):
            vecs, mode_used, chunk_note = embedder.embed_texts_live(texts[start : start + 250], cfg)
            if chunk_note:
                note = chunk_note
                break
            chunks.append(vecs)
        if note:
            return {
                "status": "fallback_local",
                "embedder_mode": mode_used,
                "note": note,
                "index_generation": store.generation,
            }
        full_mat = np.vstack(chunks)
        store.sync_live_vectors(cfg.provider, full_mat)
        return {
            "status": "synced",
            "embedder_mode": mode_used,
            "synced_docs": len(store.doc_ids),
            "index_generation": store.generation,
        }

    dist_dir = Path(__file__).resolve().parent.parent / "dist"
    if dist_dir.is_dir() and (dist_dir / "index.html").is_file() and not is_serverless_env():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
