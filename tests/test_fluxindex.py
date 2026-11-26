from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import VECTOR_DIM, resolve_db_path
from backend.embeddings import LocalSemanticEmbedder
from backend.storage import IndexStore


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "test_fluxindex.db"
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_vercel_serverless_db_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FLUXINDEX_DB_PATH", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    resolved = resolve_db_path()
    assert resolved == Path("/tmp/fluxindex.db")


def test_cold_start_seed_speed_and_counts(tmp_path: Path) -> None:
    db_file = tmp_path / "bench.db"
    t0 = time.perf_counter()
    store = IndexStore(db_path=db_file)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert store.active_count + store.expired_count == 1200
    assert store.active_count > 1100
    assert store.expired_count >= 40
    assert store.matrix.shape == (1200, VECTOR_DIM)
    assert elapsed_ms < 2000.0  # typically ~100-350ms


def test_local_embedder_hypersphere_and_semantics() -> None:
    emb = LocalSemanticEmbedder()
    v1 = emb.embed_one("rag vector retrieval embeddings")
    v2 = emb.embed_one("semantic search ranking cosine similarity")
    v_unrelated = emb.embed_one("css design system accessibility aria keyboard")

    assert v1.shape == (VECTOR_DIM,)
    assert abs(float(np.linalg.norm(v1)) - 1.0) < 1e-4
    sim_related = float(v1 @ v2)
    sim_unrelated = float(v1 @ v_unrelated)
    assert sim_related > sim_unrelated + 0.15


def test_health_and_stats_endpoints(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    h = health.json()
    assert h["status"] == "ok"
    assert h["total_docs"] == 1200
    assert h["vector_dim"] == 256
    assert h["embedder_mode"] == "Local Semantic Vectorizer 256d"

    stats = client.get("/api/index/stats")
    assert stats.status_code == 200
    s = stats.json()
    assert s["index_generation"] == 1
    assert len(s["domains_breakdown"]) == 7
    assert len(s["recent_events"]) >= 1


def test_hybrid_dense_lexical_modes_and_fts_safety(client: TestClient) -> None:
    for mode in ("hybrid", "dense", "lexical"):
        resp = client.post(
            "/api/search",
            json={"query": "rust raft distributed wal", "mode": mode, "top_k": 10},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] == mode
        assert len(data["results"]) > 0
        top_hit = data["results"][0]
        if mode == "dense":
            assert top_hit["breakdown"]["lexical_contrib"] == 0.0
            assert top_hit["breakdown"]["semantic_score"] > 0.2
        elif mode == "lexical":
            assert top_hit["breakdown"]["semantic_contrib"] == 0.0
            assert top_hit["breakdown"]["bm25_rank"] == 1
        else:
            assert top_hit["breakdown"]["rrf_score"] > 0.0

    # Ensure hostile FTS5 syntax characters never throw 500
    weird = client.post(
        "/api/search",
        json={"query": 'AND OR NOT () : * "rust" ???', "mode": "hybrid", "top_k": 5},
    )
    assert weird.status_code == 200


def test_hard_sql_constraints(client: TestClient) -> None:
    resp = client.post(
        "/api/search",
        json={
            "query": "search systems",
            "work_modes": ["remote"],
            "seniorities": ["intern"],
            "min_comp": 90000,
            "excluded_keywords": ["compiler"],
            "include_expired": False,
            "top_k": 30,
        },
    )
    assert resp.status_code == 200
    hits = resp.json()["results"]
    assert len(hits) > 0
    for hit in hits:
        doc = hit["document"]
        assert doc["work_mode"] == "remote"
        assert doc["seniority"] == "intern"
        assert doc["compensation_usd"] >= 90000
        assert doc["status"] == "active"
        blob = f"{doc['title']} {doc['description']} {' '.join(doc['skills'])}".lower()
        assert "compiler" not in blob

    # Expired tombstone doc fx-0011 should only appear when include_expired=True
    res_active = client.post(
        "/api/search",
        json={"query": "Legacy Search Index Tombstone Demo", "include_expired": False, "top_k": 10},
    ).json()
    assert all(h["document"]["id"] != "fx-0011" for h in res_active["results"])

    res_inc = client.post(
        "/api/search",
        json={"query": "Legacy Search Index Tombstone Demo", "include_expired": True, "top_k": 10},
    ).json()
    assert any(h["document"]["id"] == "fx-0011" for h in res_inc["results"])


def test_incremental_upsert_expire_and_restore(client: TestClient) -> None:
    # Insert unique live record incrementally
    unique_token = "quantumzigmatrix99"
    upsert_resp = client.post(
        "/api/index/mutate",
        json={
            "action": "upsert",
            "document": {
                "id": "fx-live-9001",
                "title": f"Principal {unique_token} Retrieval Architect",
                "org": "VergeSearch",
                "domain": "Data & Search",
                "category": "role",
                "location": "Remote / Global",
                "work_mode": "remote",
                "seniority": "mid",
                "compensation_usd": 190000,
                "compensation_band": "$180k - $200k",
                "skills": ["rust", "fts5", unique_token, "mmr"],
                "description": f"Live incremental upsert verifying {unique_token} retrieval without full re-index.",
                "created_hours_ago": 0.05,
            },
        },
    )
    assert upsert_resp.status_code == 200
    m = upsert_resp.json()
    assert m["reindexed_docs"] == 1
    assert m["index_generation"] == 2
    assert m["document"]["id"] == "fx-live-9001"
    assert m["document"]["version"] == 1

    # Immediately ranks #1 on both hybrid & lexical
    search_resp = client.post(
        "/api/search",
        json={"query": unique_token, "mode": "hybrid", "top_k": 5},
    ).json()
    assert search_resp["index_generation"] == 2
    assert search_resp["results"][0]["document"]["id"] == "fx-live-9001"

    # Incremental update on same ID bumps version & updates text
    upsert2 = client.post(
        "/api/index/mutate",
        json={
            "action": "upsert",
            "document": {
                "id": "fx-live-9001",
                "title": f"Updated {unique_token} Vector Architect",
                "org": "VergeSearch",
                "domain": "Data & Search",
                "category": "role",
                "location": "Remote / Global",
                "work_mode": "remote",
                "seniority": "mid",
                "compensation_usd": 195000,
                "compensation_band": "$185k - $205k",
                "skills": ["rust", "fts5", unique_token],
                "description": f"Updated v2 description for {unique_token}.",
                "created_hours_ago": 0.02,
            },
        },
    ).json()
    assert upsert2["document"]["version"] == 2
    assert upsert2["index_generation"] == 3

    # Expire tombstone removes from active search immediately
    exp_resp = client.post(
        "/api/index/mutate",
        json={"action": "expire", "doc_id": "fx-live-9001"},
    )
    assert exp_resp.status_code == 200
    assert exp_resp.json()["document"]["status"] == "expired"

    after_exp = client.post(
        "/api/search",
        json={"query": unique_token, "mode": "hybrid", "top_k": 5},
    ).json()
    assert all(h["document"]["id"] != "fx-live-9001" for h in after_exp["results"])

    # Restore brings it back
    rest_resp = client.post(
        "/api/index/mutate",
        json={"action": "restore", "doc_id": "fx-live-9001"},
    )
    assert rest_resp.status_code == 200
    assert rest_resp.json()["document"]["status"] == "active"

    after_rest = client.post(
        "/api/search",
        json={"query": unique_token, "mode": "hybrid", "top_k": 5},
    ).json()
    assert after_rest["results"][0]["document"]["id"] == "fx-live-9001"


def test_mmr_diversity_reranking(client: TestClient) -> None:
    no_mmr = client.post(
        "/api/search",
        json={"query": "rust storage raft", "use_mmr": False, "top_k": 10},
    ).json()
    with_mmr = client.post(
        "/api/search",
        json={"query": "rust storage raft", "use_mmr": True, "mmr_lambda": 0.55, "top_k": 10},
    ).json()

    assert any(h["breakdown"]["mmr_penalty"] > 0.0 for h in with_mmr["results"][1:])
    ids_no = [h["document"]["id"] for h in no_mmr["results"]]
    ids_mmr = [h["document"]["id"] for h in with_mmr["results"]]
    # MMR alters candidate ordering by penalizing near-duplicate items
    assert ids_no != ids_mmr


def test_rocchio_personalization_feedback_shifts_rankings(client: TestClient) -> None:
    # Clear profile skills so feedback centroid signal is cleanly isolated
    client.post(
        "/api/profile",
        json={"profile_id": "default", "skills": [], "preferred_work_mode": None},
    )

    # Baseline search for broad systems engineering query
    base_res = client.post(
        "/api/search",
        json={
            "query": "rust linux systems",
            "weights": {"w_semantic": 0.25, "w_lexical": 0.20, "w_freshness": 0.05, "w_profile": 0.90},
            "top_k": 15,
        },
    ).json()
    base_ranks = {h["document"]["id"]: h["rank"] for h in base_res["results"]}

    # Save two Security/eBPF items (`fx-0005` is eBPF Runtime Telemetry & Sandbox Bounty)
    fb1 = client.post(
        "/api/profile/feedback",
        json={"profile_id": "default", "doc_id": "fx-0005", "action": "save"},
    )
    assert fb1.status_code == 200
    assert fb1.json()["centroid_active"] is True
    assert "fx-0005" in fb1.json()["saved_ids"]

    # Also dismiss a non-security item if present in top 5
    dismiss_target = next(
        (h["document"]["id"] for h in base_res["results"] if h["document"]["domain"] != "Security"),
        "fx-0002",
    )
    fb2 = client.post(
        "/api/profile/feedback",
        json={"profile_id": "default", "doc_id": dismiss_target, "action": "dismiss"},
    )
    assert fb2.status_code == 200
    assert dismiss_target in fb2.json()["dismissed_ids"]

    after_res = client.post(
        "/api/search",
        json={
            "query": "rust linux systems",
            "weights": {"w_semantic": 0.25, "w_lexical": 0.20, "w_freshness": 0.05, "w_profile": 0.90},
            "top_k": 15,
        },
    ).json()
    after_ids = [h["document"]["id"] for h in after_res["results"]]
    assert "fx-0005" in after_ids
    # Saved item's domain items get boosted & dismissed item drops or exits top results
    after_ranks = {h["document"]["id"]: h["rank"] for h in after_res["results"]}
    if dismiss_target in base_ranks and dismiss_target in after_ranks:
        assert after_ranks[dismiss_target] > base_ranks[dismiss_target]
    assert after_res["results"][0]["breakdown"]["profile_affinity"] > 0.35


def test_compare_modes_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/compare",
        json={"query": "rag semantic reranking embeddings", "top_k": 8},
    )
    assert resp.status_code == 200
    comp = resp.json()
    assert len(comp["hybrid"]) == 8
    assert len(comp["dense"]) == 8
    assert len(comp["lexical"]) == 8
    assert all(hit["delta_vs_hybrid"] == 0 for hit in comp["hybrid"])
