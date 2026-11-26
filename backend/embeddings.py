from __future__ import annotations

import os
import re
import zlib
from dataclasses import dataclass
import httpx
import numpy as np

from backend.config import VECTOR_DIM

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9#+.-]{1,31}")

# Curated semantic synonym expansions bridge abbreviations and conceptual terminology
SYNONYM_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "k8s": ("kubernetes", "containers", "orchestration", "helm", "mesh"),
    "kubernetes": ("k8s", "containers", "orchestration", "cloud", "cluster"),
    "rag": ("retrieval", "semantic", "embeddings", "vector", "search", "llm"),
    "llm": ("transformer", "inference", "language", "model", "genai", "serving"),
    "ml": ("machine", "learning", "model", "training", "inference", "pytorch"),
    "ai": ("artificial", "intelligence", "ml", "llm", "embeddings", "neural"),
    "nlp": ("text", "language", "semantic", "retrieval", "tokenization", "search"),
    "ir": ("information", "retrieval", "ranking", "bm25", "search", "relevance"),
    "fts": ("fulltext", "lexical", "bm25", "search", "inverted", "index"),
    "fts5": ("fulltext", "sqlite", "lexical", "bm25", "search", "index"),
    "bm25": ("lexical", "fulltext", "keyword", "inverted", "ranking", "tf-idf"),
    "rrf": ("reciprocal", "rank", "fusion", "hybrid", "retrieval", "rerank"),
    "mmr": ("diversity", "marginal", "relevance", "rerank", "deduplication"),
    "vector": ("embedding", "dense", "cosine", "ann", "hnsw", "semantic"),
    "embeddings": ("vector", "dense", "semantic", "cosine", "representation"),
    "pgvector": ("postgres", "vector", "hnsw", "embeddings", "similarity"),
    "ts": ("typescript", "javascript", "frontend", "react", "web"),
    "py": ("python", "fastapi", "backend", "async"),
    "golang": ("go", "concurrency", "microservices", "backend", "grpc"),
    "go": ("golang", "concurrency", "microservices", "backend", "grpc"),
    "rust": ("systems", "memory", "low-latency", "tokio", "wasm", "performance"),
    "a11y": ("accessibility", "aria", "wcag", "keyboard", "screen-reader"),
    "ui": ("frontend", "interface", "components", "design-system", "react"),
    "ux": ("usability", "interaction", "frontend", "responsive", "workflow"),
    "db": ("database", "storage", "sql", "transactions", "btree", "lsm"),
    "sre": ("observability", "reliability", "telemetry", "latency", "prometheus"),
    "ebpf": ("kernel", "linux", "networking", "tracing", "security", "syscall"),
    "appsec": ("security", "vulnerability", "fuzzing", "audit", "cryptography"),
    "auth": ("authentication", "oauth", "oidc", "zero-trust", "identity"),
    "etl": ("pipeline", "ingestion", "lakehouse", "streaming", "data"),
    "cdc": ("streaming", "kafka", "replication", "events", "pipeline"),
    "gpu": ("cuda", "triton", "tensor", "kernel", "inference", "vllm"),
    "perf": ("performance", "latency", "throughput", "profiling", "optimization"),
    "oss": ("open-source", "bounty", "community", "maintainer", "contributor"),
}

CONCEPT_CLUSTERS: dict[str, set[str]] = {
    "concept_search_ir": {
        "search", "retrieval", "ranking", "rerank", "reranking", "bm25", "rrf", "mmr",
        "lucene", "fts", "fts5", "hybrid", "semantic", "lexical", "relevance",
        "inverted", "tokenizer", "synonym", "query", "scoring", "precision", "recall",
    },
    "concept_vector_dense": {
        "vector", "vectors", "embedding", "embeddings", "cosine", "hnsw", "ann",
        "faiss", "pgvector", "dense", "centroid", "rocchio", "hypersphere", "similarity",
    },
    "concept_distributed": {
        "distributed", "consensus", "raft", "paxos", "replication", "sharding",
        "partition", "crdt", "etcd", "kafka", "fault-tolerant", "quorum", "gossip",
        "idempotent", "consistency", "eventual", "leader",
    },
    "concept_storage_db": {
        "database", "storage", "sqlite", "postgres", "postgresql", "duckdb",
        "lsm", "btree", "wal", "transactions", "acid", "mvcc", "compaction",
        "columnar", "parquet", "iceberg", "clickhouse", "rocksdb",
    },
    "concept_ml_inference": {
        "llm", "inference", "training", "gpu", "cuda", "triton", "vllm",
        "quantization", "tensor", "pytorch", "transformer", "fine-tuning",
        "rag", "mlops", "serving", "batching", "kv-cache", "speculative", "onnx",
    },
    "concept_systems_lowlevel": {
        "rust", "c++", "systems", "allocator", "memory", "kernel", "linux",
        "ebpf", "zero-copy", "simd", "io-uring", "lock-free", "concurrency",
        "tokio", "async", "grpc", "throughput", "p99", "low-latency",
    },
    "concept_backend_api": {
        "python", "fastapi", "go", "golang", "backend", "microservices",
        "api", "rest", "graphql", "websocket", "asyncio", "worker", "queue", "redis",
    },
    "concept_frontend_web": {
        "react", "typescript", "javascript", "css", "tailwind", "accessibility",
        "a11y", "wcag", "design-system", "vite", "dom", "rendering", "canvas",
        "webgl", "ui", "ux", "responsive", "aria",
    },
    "concept_security": {
        "security", "zero-trust", "oauth", "oidc", "cryptography", "enclave",
        "fuzzing", "sandbox", "audit", "vulnerability", "tls", "appsec", "rbac",
        "secrets", "attestation", "mtls",
    },
    "concept_cloud_obs": {
        "kubernetes", "k8s", "docker", "terraform", "observability", "opentelemetry",
        "prometheus", "grafana", "ci-cd", "serverless", "edge", "autoscaling",
        "mesh", "envoy", "helm", "deployment", "telemetry",
    },
    "concept_data_stream": {
        "spark", "flink", "kafka", "airflow", "dbt", "lakehouse", "warehouse",
        "pipeline", "ingestion", "etl", "cdc", "streaming", "analytics", "schema",
    },
    "concept_devtools": {
        "compiler", "linter", "cli", "sdk", "profiler", "debugger", "lsp",
        "ast", "bundler", "testing", "benchmark", "wasm", "toolchain", "build",
    },
}

_CONCEPT_SIGNATURES: dict[str, np.ndarray] = {}
for _concept in sorted(CONCEPT_CLUSTERS.keys()):
    _vec = np.zeros(VECTOR_DIM, dtype=np.float32)
    for _probe in range(12):
        _h = zlib.crc32(f"{_concept}:{_probe}".encode("utf-8"))
        _idx = _h & (VECTOR_DIM - 1)
        _sign = 1.0 if ((_h >> 9) & 1) else -1.0
        _vec[_idx] += _sign * (1.4 if _probe < 6 else 0.9)
    _norm = float(np.linalg.norm(_vec))
    if _norm > 0:
        _vec /= _norm
    _CONCEPT_SIGNATURES[_concept] = _vec

_TERM_TO_CONCEPTS: dict[str, list[str]] = {}
for _concept, _terms in CONCEPT_CLUSTERS.items():
    for _term in _terms:
        _TERM_TO_CONCEPTS.setdefault(_term, []).append(_concept)

_FEATURE_CACHE: dict[str, tuple[int, float, int, float]] = {}
_TOKEN_VEC_CACHE: dict[str, tuple[np.ndarray, list[tuple[str, float]]]] = {}
_TOKEN_SPLIT_CACHE: dict[str, list[str]] = {}


def _project_feature(feature: str) -> tuple[int, float, int, float]:
    cached = _FEATURE_CACHE.get(feature)
    if cached is not None:
        return cached
    h = zlib.crc32(feature.encode("utf-8"))
    i1 = h & 255
    s1 = 1.0 if ((h >> 8) & 1) else -1.0
    i2 = ((h >> 12) ^ (h >> 3)) & 255
    s2 = 1.0 if ((h >> 16) & 1) else -1.0
    res = (i1, s1, i2, s2)
    if len(_FEATURE_CACHE) < 60_000:
        _FEATURE_CACHE[feature] = res
    return res


def _get_token_contribution(tok: str) -> tuple[np.ndarray, list[tuple[str, float]]]:
    """Return cached 256-dim unigram+synonym+ngram vector and concept hits for `tok`."""
    cached = _TOKEN_VEC_CACHE.get(tok)
    if cached is not None:
        return cached

    buf = [0.0] * VECTOR_DIM
    concepts: list[tuple[str, float]] = []

    i1, s1, i2, s2 = _project_feature(f"w:{tok}")
    buf[i1] += 1.35 * s1
    buf[i2] += 0.75 * s2

    for concept in _TERM_TO_CONCEPTS.get(tok, ()):
        concepts.append((concept, 1.0))

    for syn in SYNONYM_EXPANSIONS.get(tok, ()):
        si1, ss1, si2, ss2 = _project_feature(f"w:{syn}")
        buf[si1] += 0.55 * ss1
        buf[si2] += 0.30 * ss2
        for concept in _TERM_TO_CONCEPTS.get(syn, ()):
            concepts.append((concept, 0.55))

    if len(tok) >= 4:
        padded = f"<{tok}>"
        max_len = len(padded)
        for n in (3, 4):
            for pos in range(max_len - n + 1):
                ng = f"c{n}:{padded[pos:pos + n]}"
                ci1, cs1, ci2, cs2 = _project_feature(ng)
                buf[ci1] += 0.24 * cs1
                buf[ci2] += 0.14 * cs2

    arr = np.array(buf, dtype=np.float32)
    result = (arr, concepts)
    if len(_TOKEN_VEC_CACHE) < 25_000:
        _TOKEN_VEC_CACHE[tok] = result
    return result


def extract_normalized_tokens(text: str) -> list[str]:
    """Extract normalized domain tokens including split hyphenated tokens."""
    raw = TOKEN_RE.findall(text.lower())
    out: list[str] = []
    for tok in raw:
        out.append(tok)
        if "-" in tok:
            parts = _TOKEN_SPLIT_CACHE.get(tok)
            if parts is None:
                parts = [p for p in tok.split("-") if len(p) >= 2]
                if len(_TOKEN_SPLIT_CACHE) < 10_000:
                    _TOKEN_SPLIT_CACHE[tok] = parts
            out.extend(parts)
    return out


class LocalSemanticEmbedder:
    """
    Deterministic 256-dim dense semantic vectorizer combining:
    1. Curated domain concept cluster projections + synonym expansion
    2. Word unigram/bigram sparse CountSketch projection
    3. Subword character 3-gram & 4-gram morphological hashing
    Projected onto the 256-dim unit hypersphere.
    """

    dim: int = VECTOR_DIM
    mode_label: str = "Local Semantic Vectorizer 256d"

    def embed_one(self, text: str) -> np.ndarray:
        if not text or not text.strip():
            return np.zeros(VECTOR_DIM, dtype=np.float32)

        tokens = extract_normalized_tokens(text)
        if not tokens:
            return np.zeros(VECTOR_DIM, dtype=np.float32)

        n_tok = len(tokens)
        tok_vecs: list[np.ndarray] = []
        matched_concepts: dict[str, float] = {}
        bg_updates: list[tuple[int, float, int, float]] = []

        for idx, tok in enumerate(tokens):
            tok_vec, tok_concepts = _get_token_contribution(tok)
            tok_vecs.append(tok_vec)
            for concept, weight in tok_concepts:
                matched_concepts[concept] = matched_concepts.get(concept, 0.0) + weight

            if idx + 1 < n_tok:
                bg_updates.append(_project_feature(f"bg:{tok}_{tokens[idx + 1]}"))

        vec = np.add.reduce(tok_vecs) if len(tok_vecs) > 1 else tok_vecs[0].copy()

        if bg_updates:
            bg_buf = [0.0] * VECTOR_DIM
            for bi1, bs1, bi2, bs2 in bg_updates:
                bg_buf[bi1] += 0.90 * bs1
                bg_buf[bi2] += 0.45 * bs2
            vec = vec + np.array(bg_buf, dtype=np.float32)

        for concept, strength in matched_concepts.items():
            capped = min(strength, 3.5)
            vec = vec + (1.65 * capped) * _CONCEPT_SIGNATURES[concept]

        norm = float(np.linalg.norm(vec))
        if norm > 1e-12:
            vec /= norm
        return vec

    def embed_batch(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, VECTOR_DIM), dtype=np.float32)
        mat = np.empty((len(texts), VECTOR_DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            mat[i] = self.embed_one(text)
        return mat


@dataclass
class ActiveEmbedderConfig:
    provider: str  # "local" | "openai" | "gemini"
    api_key: str | None = None
    mode_label: str = "Local Semantic Vectorizer 256d"


class EmbeddingService:
    """Facade supporting deterministic 256d local vectors plus optional live OpenAI/Gemini embeddings."""

    def __init__(self) -> None:
        self.local = LocalSemanticEmbedder()

    def resolve_config(
        self,
        header_provider: str | None = None,
        header_api_key: str | None = None,
        header_openai_key: str | None = None,
        header_gemini_key: str | None = None,
    ) -> ActiveEmbedderConfig:
        provider = (header_provider or "").strip().lower()
        key = (header_api_key or "").strip()

        if header_openai_key and header_openai_key.strip():
            return ActiveEmbedderConfig(
                provider="openai",
                api_key=header_openai_key.strip(),
                mode_label="Live API Embeddings (OpenAI)",
            )
        if header_gemini_key and header_gemini_key.strip():
            return ActiveEmbedderConfig(
                provider="gemini",
                api_key=header_gemini_key.strip(),
                mode_label="Live API Embeddings (Gemini)",
            )
        if key and provider in ("openai", "gemini"):
            label = "Live API Embeddings (OpenAI)" if provider == "openai" else "Live API Embeddings (Gemini)"
            return ActiveEmbedderConfig(provider=provider, api_key=key, mode_label=label)

        env_openai = os.environ.get("OPENAI_API_KEY", "").strip()
        if env_openai:
            return ActiveEmbedderConfig(
                provider="openai",
                api_key=env_openai,
                mode_label="Live API Embeddings (OpenAI)",
            )

        env_gemini = os.environ.get("GEMINI_API_KEY", "").strip()
        if env_gemini:
            return ActiveEmbedderConfig(
                provider="gemini",
                api_key=env_gemini,
                mode_label="Live API Embeddings (Gemini)",
            )

        return ActiveEmbedderConfig(
            provider="local",
            api_key=None,
            mode_label=self.local.mode_label,
        )

    def embed_document_text(self, title: str, domain: str, skills: list[str], description: str, org: str = "") -> np.ndarray:
        """Build weighted canonical document text for semantic vectorization."""
        skills_str = " ".join(skills)
        composite = f"{title} . {title} . {domain} . {skills_str} . {skills_str} . {org} . {description}"
        return self.local.embed_one(composite)

    def embed_batch_local(self, texts: list[str]) -> np.ndarray:
        return self.local.embed_batch(texts)

    def embed_query_local(self, query: str) -> np.ndarray:
        return self.local.embed_one(query)

    def embed_texts_live(self, texts: list[str], config: ActiveEmbedderConfig) -> tuple[np.ndarray, str, str | None]:
        """Attempt live OpenAI/Gemini 256d embedding with automatic local fallback on failure."""
        if config.provider == "local" or not config.api_key:
            return self.local.embed_batch(texts), self.local.mode_label, None

        try:
            if config.provider == "openai":
                vecs = self._call_openai(texts, config.api_key)
                return vecs, config.mode_label, None
            if config.provider == "gemini":
                vecs = self._call_gemini(texts, config.api_key)
                return vecs, config.mode_label, None
        except Exception as exc:
            return (
                self.local.embed_batch(texts),
                self.local.mode_label,
                f"Live provider unavailable ({type(exc).__name__}); active Local Semantic Vectorizer 256d.",
            )

        return self.local.embed_batch(texts), self.local.mode_label, None

    @staticmethod
    def _normalize_matrix(arr: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        return (arr / np.maximum(norms, 1e-12)).astype(np.float32)

    def _call_openai(self, texts: list[str], api_key: str) -> np.ndarray:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "text-embedding-3-small", "input": texts, "dimensions": VECTOR_DIM},
            )
            resp.raise_for_status()
            payload = resp.json()
            ordered = sorted(payload["data"], key=lambda x: x["index"])
            arr = np.array([row["embedding"] for row in ordered], dtype=np.float32)
            return self._normalize_matrix(arr)

    def _call_gemini(self, texts: list[str], api_key: str) -> np.ndarray:
        results: list[list[float]] = []
        url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:batchEmbedContents?key={api_key}"
        requests_payload = [
            {
                "model": "models/text-embedding-004",
                "content": {"parts": [{"text": txt}]},
                "outputDimensionality": VECTOR_DIM,
            }
            for txt in texts
        ]
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json={"requests": requests_payload})
            resp.raise_for_status()
            payload = resp.json()
            for emb in payload["embeddings"]:
                results.append(emb["values"])
        arr = np.array(results, dtype=np.float32)
        return self._normalize_matrix(arr)
