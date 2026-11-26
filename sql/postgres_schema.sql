-- FluxIndex Production PostgreSQL + pgvector Schema
-- Enables hybrid full-text search (GIN tsvector) + HNSW dense vector similarity + live incremental mutation telemetry

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    org TEXT NOT NULL,
    domain TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('role', 'fellowship', 'bounty', 'project')),
    location TEXT NOT NULL,
    work_mode TEXT NOT NULL CHECK (work_mode IN ('remote', 'hybrid', 'onsite')),
    seniority TEXT NOT NULL CHECK (seniority IN ('intern', 'junior', 'mid')),
    compensation_usd INTEGER NOT NULL DEFAULT 0,
    compensation_band TEXT NOT NULL,
    skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    skills_text TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    created_hours_ago DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'expired')),
    search_tsv TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('english', COALESCE(title, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(skills_text, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(domain, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(org, '')), 'C') ||
        setweight(to_tsvector('english', COALESCE(description, '')), 'D')
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_documents_tsv ON documents USING GIN (search_tsv);
CREATE INDEX IF NOT EXISTS idx_documents_constraints ON documents (status, work_mode, seniority, compensation_usd);

CREATE TABLE IF NOT EXISTS document_vectors (
    doc_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    dim INTEGER NOT NULL DEFAULT 256,
    embedding vector(256) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_document_vectors_hnsw
    ON document_vectors USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE TABLE IF NOT EXISTS index_events (
    event_id BIGSERIAL PRIMARY KEY,
    generation BIGINT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('seed', 'upsert', 'expire', 'restore')),
    doc_id TEXT NOT NULL,
    doc_title TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_index_events_generation ON index_events (generation DESC);

CREATE TABLE IF NOT EXISTS user_profiles (
    profile_id TEXT PRIMARY KEY,
    skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_work_mode TEXT,
    centroid vector(256),
    saved_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    dismissed_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS feedback_events (
    id BIGSERIAL PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES user_profiles(profile_id) ON DELETE CASCADE,
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    action TEXT NOT NULL CHECK (action IN ('save', 'dismiss', 'unsave', 'undismiss')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
