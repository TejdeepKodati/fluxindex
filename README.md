# FluxIndex

**Incremental Hybrid Semantic Search & Personalized Re-Ranking Engine**

FluxIndex is a full-stack retrieval workbench combining SQLite FTS5 lexical BM25 scoring, 256-dimensional dense vector cosine similarity, Reciprocal Rank Fusion (`RRF, k=60`), exponential freshness decay, online Rocchio/EMA feedback personalization, and Maximal Marginal Relevance (`MMR`) diversity re-ranking—with sub-millisecond incremental single-document upserts and tombstone expiration.

---

## Architecture Overview

```
Query + Constraints + Profile
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 1: Hard SQL Constraint Filtering (SQLite)          │
│   status='active', work_mode, seniority, domain,         │
│   compensation_usd >= min_comp, NOT LIKE exclusions      │
└─────────────────────────┬────────────────────────────────┘
                          │ Eligible Row IDs
          ┌───────────────┴───────────────┐
          ▼                               ▼
┌──────────────────────┐        ┌──────────────────────────┐
│ Stage 2A: Lexical    │        │ Stage 2B: Dense Semantic │
│ SQLite FTS5 BM25()   │        │ NumPy 256d Cosine ( @ )  │
│ (Porter + unicode61) │        │ Unit Hypersphere Vectors │
└─────────┬────────────┘        └────────────┬─────────────┘
          └───────────────┬──────────────────┘
                          ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 3: RRF (k=60) + Blend Weights + Freshness Decay    │
│   exp(-created_hours_ago / half_life_hours)              │
└─────────────────────────┬────────────────────────────────┘
                          ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 4: Personalized Re-Ranking                         │
│   Profile Skills Vector + Online Rocchio/EMA Centroid    │
└─────────────────────────┬────────────────────────────────┘
                          ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 5: Optional MMR Diversity Pass (tunable λ)         │
│   Greedy max-marginal relevance over top candidate pool  │
└──────────────────────────────────────────────────────────┘
```

### Key Technical Components

1. **Incremental Indexing (`backend/storage.py`)**:
   - Relational metadata (`documents`), inverted index (`docs_fts` FTS5 Porter/unicode61), raw `float32` vectors (`document_vectors`), mutation audit log (`index_events`), and personalization state (`user_profiles`, `feedback_events`) live in SQLite (or `/tmp/fluxindex.db` automatically in read-only Vercel serverless functions).
   - An in-memory `(N, 256)` NumPy matrix mirrors SQLite transactionally. Calling `POST /api/index/mutate` (`upsert`, `expire`, `restore`) updates **only the mutated row** in FTS5 and `self.matrix` without re-indexing the catalog, incrementing `index_generation` immediately.
   - `sql/postgres_schema.sql` provides the companion production DDL using PostgreSQL `tsvector` GIN + `pgvector` HNSW cosine indexing.

2. **256-Dim Dense Semantic Vectorizer + Optional BYOK Live Embeddings (`backend/embeddings.py`)**:
   - **Default (`Local Semantic Vectorizer 256d`)**: Deterministic zero-API-cost dense vectorizer blending curated technical concept signatures, domain synonym expansion (`rag -> retrieval semantic embeddings`, `k8s -> kubernetes`, `ebpf -> kernel syscall`), word unigrams/bigrams, and subword character 3/4-grams projected onto a 256-dim L2-normalized hypersphere.
   - **Optional Live API Embeddings**: Supply `OPENAI_API_KEY` or `GEMINI_API_KEY` via environment variables or UI BYOK headers (`X-Embedding-Provider`, `X-Embedding-Api-Key`) to score via OpenAI `text-embedding-3-small` (`dimensions=256`) or Gemini `text-embedding-004` (`outputDimensionality=256`), with automatic fallback to local 256d vectors if unreachable.

3. **Online Rocchio / EMA Personalization (`POST /api/profile/feedback`)**:
   - Saving or dismissing items updates the user's 256-dim preference centroid immediately via exponential moving average (positive attraction) and Rocchio negative push (dismissal repulsion), measurably shifting subsequent rankings.

4. **Precision Daylight Blueprint UI (`src/`)**:
   - Built with React, TypeScript, Tailwind CSS, and `lucide-react` icons on a Swiss catalog layout (`#F7F9FC` alabaster canvas, `#FFFFFF` workbench, `#CBD5E1` 1px hairlines, `Plus Jakarta Sans` + tabular `IBM Plex Mono`).
   - Features live mode switching (`Hybrid RRF`, `Dense Semantic`, `BM25 Lexical`), side-by-side 3-mode comparison (`POST /api/compare`), interactive stacked score breakdown drawer, and live index mutation / event telemetry.

---

## Local Development

### Prerequisites
- Python 3.12+
- Node.js 20+ and npm

### 1. Backend API
```bash
python -m pip install -r requirements.txt
uvicorn api.index:app --reload --port 8000
```

### 2. Frontend Workbench
```bash
npm install
npm run dev
```
Open `http://localhost:5173`. Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Production Frontend Build
```bash
npm run build
```

---

## Running Tests

```bash
pytest -v
```
The test suite (`tests/test_fluxindex.py`) verifies:
- Serverless `/tmp/fluxindex.db` fallback under `VERCEL=1`
- Cold-start deterministic seeding of 1,200 catalog records and `(1200, 256)` vector matrix
- 256-dim hypersphere normalization and semantic concept alignment
- Hybrid RRF, Dense Semantic, and FTS5 BM25 retrieval + hostile FTS query sanitization
- Hard SQL constraint filtering (`work_mode`, `seniority`, `min_comp`, keyword exclusions, tombstones)
- Live incremental upsert, version bumps, tombstone expiration, and restoration
- MMR diversity re-ranking penalties
- Online Rocchio/EMA personalization centroid rank shifts
- Side-by-side 3-mode comparison (`/api/compare`)

---

## Docker Usage

Launch the full stack (API, Vite UI, and PostgreSQL with `pgvector` schema initialized):
```bash
docker compose up --build
```
- API: `http://localhost:8000/api/health`
- Web UI: `http://localhost:5173`
- Postgres (`pgvector`): `localhost:5432`

---

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `FLUXINDEX_DB_PATH` | `./data/fluxindex.db` (or `/tmp/fluxindex.db` on Vercel) | SQLite database path |
| `OPENAI_API_KEY` | empty | Optional OpenAI `text-embedding-3-small` (256d) embeddings |
| `GEMINI_API_KEY` | empty | Optional Gemini `text-embedding-004` (256d) embeddings |
| `DATABASE_URL` | `postgresql://fluxindex:fluxindex@postgres:5432/fluxindex` | Standalone Postgres + pgvector connection string |
