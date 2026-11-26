from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from backend.config import CATALOG_SIZE

# Deterministic synthetic organizations (purely fictional engineering labs)
ORGS_BY_DOMAIN: dict[str, list[str]] = {
    "Backend Systems": [
        "LatticeWorks Systems",
        "Basalt Storage",
        "Trellis Runtime",
        "DeltaShard",
        "Meridian Protocols",
    ],
    "AI/ML Infrastructure": [
        "AetherCompute",
        "VektorForge AI",
        "ArborML",
        "Granite Compute",
        "Cobalt Foundry",
    ],
    "Data & Search": [
        "QuarryDB Labs",
        "VergeSearch",
        "Prism Retrieval",
        "StrataFlow Data",
        "Siltstone Lakehouse",
    ],
    "Frontend Engineering": [
        "Kestrel Frontend",
        "Gossamer UI",
        "Tangent Systems",
        "SignalPath Labs",
    ],
    "Security": [
        "Cinder Security",
        "Flint Cryptography",
        "Obsidian Kernel",
        "Pyrite Edge",
    ],
    "DevTools": [
        "Bramble DevTools",
        "Cedar Compilers",
        "Anvil Tooling",
        "LoomMesh",
    ],
    "Cloud/Infra": [
        "Northstar Cloud",
        "Helios Telemetry",
        "Beacon Observability",
        "HarborMesh",
    ],
}

DOMAIN_TRACKS: dict[str, list[dict[str, object]]] = {
    "Backend Systems": [
        {
            "title_stem": "Distributed Consensus & Raft Log Engine",
            "skills": ["rust", "raft", "distributed-systems", "wal", "tokio", "grpc"],
            "summary": "Design fault-tolerant state machine replication, log compaction, and deterministic simulation tests for low-latency cluster metadata.",
        },
        {
            "title_stem": "High-Throughput Event Broker & Partition Router",
            "skills": ["go", "kafka", "grpc", "concurrency", "sharding", "linux"],
            "summary": "Build zero-allocation message framing, consumer-group rebalancing, and backpressure-aware partitioning across multi-AZ brokers.",
        },
        {
            "title_stem": "Async Storage Engine & MVCC Compaction",
            "skills": ["rust", "lsm", "io-uring", "sqlite", "storage", "transactions"],
            "summary": "Implement lock-free memtable flushes, snapshot isolation, and adaptive SSTable compaction schedules under heavy write churn.",
        },
        {
            "title_stem": "Idempotent Billing & Workflow Orchestrator",
            "skills": ["python", "fastapi", "postgres", "asyncio", "redis", "api"],
            "summary": "Architect deterministic saga execution, durable outbox queues, and idempotency keys for high-volume transactional workloads.",
        },
        {
            "title_stem": "Zero-Copy Wire Protocol & Connection Pooler",
            "skills": ["c++", "linux", "networking", "epoll", "memory", "low-latency"],
            "summary": "Optimize TCP multiplexing, slab memory allocators, and p99 tail latency across persistent microservice meshes.",
        },
    ],
    "AI/ML Infrastructure": [
        {
            "title_stem": "LLM Serving Runtime & Continuous Batching",
            "skills": ["python", "cuda", "vllm", "inference", "kv-cache", "pytorch"],
            "summary": "Engineer paged attention kernels, dynamic batch scheduling, and speculative decoding pipelines for multi-tenant model serving.",
        },
        {
            "title_stem": "INT4/FP8 Weight Quantization & Triton Kernels",
            "skills": ["triton", "cuda", "quantization", "tensor", "onnx", "gpu"],
            "summary": "Develop fused dequantization matrix multiplication kernels and calibration benchmarks preserving reasoning accuracy under memory budgets.",
        },
        {
            "title_stem": "Evaluation Harness & RAG Grounding Pipeline",
            "skills": ["python", "rag", "embeddings", "reranking", "mlops", "fastapi"],
            "summary": "Create automated retrieval faithfulness evaluations, semantic chunking ablations, and latency-tracked grounding APIs.",
        },
        {
            "title_stem": "Distributed Gradient Checkpointing & Trainer",
            "skills": ["pytorch", "distributed-systems", "nccl", "ml", "profiling", "linux"],
            "summary": "Scale pipeline parallelism, asynchronous checkpoint streaming, and tensor-parallel communication overlap across GPU clusters.",
        },
        {
            "title_stem": "Feature Store & Online Embedding Cache",
            "skills": ["go", "redis", "vector", "mlops", "grpc", "low-latency"],
            "summary": "Serve sub-5ms feature hydration and incremental vector refreshes for real-time personalization and ranking inference.",
        },
    ],
    "Data & Search": [
        {
            "title_stem": "Hybrid BM25 + HNSW Vector Retrieval Engine",
            "skills": ["rust", "bm25", "hnsw", "vector", "rrf", "search"],
            "summary": "Combine inverted-index lexical scoring, quantized dense graph traversal, and reciprocal rank fusion with live segment merges.",
        },
        {
            "title_stem": "Incremental FTS5 Indexer & Personalized Re-Ranker",
            "skills": ["python", "sqlite", "fts5", "numpy", "mmr", "ranking"],
            "summary": "Implement sub-millisecond incremental upserts, Rocchio online feedback centroids, and MMR diversity re-ranking.",
        },
        {
            "title_stem": "Columnar Lakehouse Query Planner & Iceberg Compactor",
            "skills": ["duckdb", "iceberg", "parquet", "sql", "c++", "etl"],
            "summary": "Accelerate predicate pushdown, vectorized parquet scans, and partition pruning for petabyte analytical lakehouses.",
        },
        {
            "title_stem": "Streaming CDC Ingestion & Real-Time Materializer",
            "skills": ["flink", "kafka", "cdc", "clickhouse", "streaming", "sql"],
            "summary": "Build exactly-once change-data-capture pipelines updating search indices and analytical rollups within seconds of writes.",
        },
        {
            "title_stem": "Semantic Query Understanding & Synonym Graph",
            "skills": ["nlp", "embeddings", "pgvector", "postgres", "python", "relevance"],
            "summary": "Train query intent classifiers, domain acronym expansion graphs, and learning-to-rank calibration metrics.",
        },
    ],
    "Frontend Engineering": [
        {
            "title_stem": "Accessible Design System & Keyboard Command Palette",
            "skills": ["react", "typescript", "accessibility", "aria", "css", "design-system"],
            "summary": "Craft WCAG-compliant primitives, deterministic focus management, and zero-layout-shift data tables with crisp daylight typography.",
        },
        {
            "title_stem": "High-Density Search Workbench & Telemetry Canvas",
            "skills": ["react", "typescript", "vite", "tailwind", "ui", "performance"],
            "summary": "Build virtualized ranked streams, interactive score-breakdown drawers, and instant state synchronization without frame drops.",
        },
        {
            "title_stem": "WebGL Graph Explorer & Vector Neighborhood Inspector",
            "skills": ["typescript", "webgl", "canvas", "wasm", "react", "ux"],
            "summary": "Render 50,000+ projected embedding points at 60fps with spatial quadtree hit-testing and smooth camera transitions.",
        },
        {
            "title_stem": "Local-First Sync Engine & Conflict-Free Editor",
            "skills": ["typescript", "crdt", "indexeddb", "react", "wasm", "offline"],
            "summary": "Implement deterministic CRDT state synchronization and optimistic UI mutations over WebSockets and IndexedDB.",
        },
    ],
    "Security": [
        {
            "title_stem": "eBPF Syscall Sandbox & Runtime Anomaly Detector",
            "skills": ["ebpf", "rust", "linux", "security", "kernel", "sandbox"],
            "summary": "Trace container process trees in kernel space and block privilege escalation chains with minimal CPU overhead.",
        },
        {
            "title_stem": "Zero-Trust Workload Attestation & mTLS Control Plane",
            "skills": ["go", "zero-trust", "mtls", "oidc", "cryptography", "oauth"],
            "summary": "Automate short-lived X.509 SPIFFE identities, policy-as-code authorization, and hardware-backed secret rotation.",
        },
        {
            "title_stem": "Coverage-Guided Protocol Fuzzer & Memory Auditor",
            "skills": ["rust", "fuzzing", "c++", "appsec", "llvm", "audit"],
            "summary": "Uncover parser edge cases, integer overflows, and deserialization bugs across network-facing binary decoders.",
        },
        {
            "title_stem": "Confidential Compute Enclave & Attested Key Vault",
            "skills": ["cryptography", "enclave", "rust", "tls", "security", "secrets"],
            "summary": "Build remote attestation verifiers and threshold key sealing flows protecting tenant embeddings in untrusted hosts.",
        },
    ],
    "DevTools": [
        {
            "title_stem": "Incremental Typechecker & Language Server Protocol",
            "skills": ["rust", "lsp", "compiler", "ast", "wasm", "cli"],
            "summary": "Deliver sub-20ms IDE diagnostics using salsa-style incremental query memoization and parallel module parsing.",
        },
        {
            "title_stem": "Deterministic Replay Debugger & Trace Visualizer",
            "skills": ["typescript", "rust", "profiler", "debugger", "devtools", "cli"],
            "summary": "Capture lightweight execution snapshots enabling time-travel stepping across concurrent async tasks.",
        },
        {
            "title_stem": "Hermetic Build Cache & Remote Execution Runner",
            "skills": ["go", "bazel", "grpc", "docker", "ci-cd", "benchmark"],
            "summary": "Deduplicate build artifacts via content-addressable storage and schedule sandboxed compilation actions cleanly.",
        },
        {
            "title_stem": "API Contract Diffing & Schema Evolution Linter",
            "skills": ["python", "typescript", "openapi", "ast", "sdk", "testing"],
            "summary": "Detect breaking wire changes across Protobuf, JSON Schema, and OpenAPI definitions directly inside pull requests.",
        },
    ],
    "Cloud/Infra": [
        {
            "title_stem": "OpenTelemetry Collector & High-Cardinality Tail Sampler",
            "skills": ["go", "opentelemetry", "prometheus", "observability", "telemetry", "kubernetes"],
            "summary": "Process millions of spans per second with adaptive latency-based tail sampling and streaming metric aggregation.",
        },
        {
            "title_stem": "Kubernetes Custom Scheduler & GPU Topology Aware Bin-Packer",
            "skills": ["kubernetes", "go", "docker", "autoscaling", "gpu", "cloud"],
            "summary": "Place inference and batch workloads using NVLink topology hints, spot interruption forecasts, and SLA budgets.",
        },
        {
            "title_stem": "Edge Envoy Filter & Adaptive Rate Limiter",
            "skills": ["rust", "wasm", "envoy", "mesh", "serverless", "networking"],
            "summary": "Compile hot-reloadable WebAssembly proxy filters enforcing token-bucket quotas and zero-downtime canary routing.",
        },
        {
            "title_stem": "Multi-Region Terraform Drift Engine & Infra Graph",
            "skills": ["terraform", "python", "cloud", "iam", "deployment", "ci-cd"],
            "summary": "Reconcile live infrastructure state graphs, surface blast-radius diffs, and enforce guardrails prior to apply.",
        },
    ],
}

ROLE_QUALIFIERS = [
    ("role", "Fellowship Track", "Junior Engineer"),
    ("role", "Core Systems", "Engineer"),
    ("fellowship", "Research Fellowship", "Fellow"),
    ("bounty", "Open-Source Bounty", "Contributor Bounty"),
    ("project", "Applied Lab", "Systems Builder"),
    ("role", "Platform Team", "Developer"),
]

LOCATIONS_BY_MODE: dict[str, list[str]] = {
    "remote": [
        "Remote / Global",
        "Remote / North America",
        "Remote / US & EU",
        "Remote / Distributed",
    ],
    "hybrid": [
        "San Francisco, CA (Hybrid)",
        "New York, NY (Hybrid)",
        "Seattle, WA (Hybrid)",
        "Austin, TX (Hybrid)",
        "Boston, MA (Hybrid)",
        "Toronto, ON (Hybrid)",
    ],
    "onsite": [
        "San Francisco, CA",
        "New York, NY",
        "Seattle, WA",
        "Cambridge, MA",
        "Zurich, CH",
    ],
}

WORK_MODES = ("remote", "remote", "hybrid", "onsite")
SENIORITIES = ("intern", "junior", "mid")

# Flagship realistic anchor items (indices 0..11) for crisp benchmark & demo clarity
ANCHOR_RECORDS: list[dict[str, object]] = [
    {
        "title": "Hybrid Search & Vector Retrieval Intern",
        "org": "VergeSearch",
        "domain": "Data & Search",
        "category": "role",
        "location": "Remote / North America",
        "work_mode": "remote",
        "seniority": "intern",
        "compensation_usd": 98000,
        "compensation_band": "$47/hr ($98k eq.)",
        "skills": ["python", "rust", "sqlite", "fts5", "bm25", "vector", "rrf", "search"],
        "description": "Build incremental FTS5 lexical indexing, 256d cosine vector search, reciprocal rank fusion, and MMR diversity controls for sub-25ms retrieval.",
        "created_hours_ago": 1.5,
        "status": "active",
    },
    {
        "title": "Distributed Raft Storage Fellowship",
        "org": "LatticeWorks Systems",
        "domain": "Backend Systems",
        "category": "fellowship",
        "location": "Remote / Global",
        "work_mode": "remote",
        "seniority": "junior",
        "compensation_usd": 124000,
        "compensation_band": "$10,300/mo stipend",
        "skills": ["rust", "raft", "distributed-systems", "wal", "storage", "consensus"],
        "description": "Implement linearizable Raft leader leases, snapshot streaming, and deterministic fault-injection testing for an embedded transactional log.",
        "created_hours_ago": 3.0,
        "status": "active",
    },
    {
        "title": "Semantic Reranking & RAG Evaluation Engineer",
        "org": "Prism Retrieval",
        "domain": "AI/ML Infrastructure",
        "category": "role",
        "location": "San Francisco, CA (Hybrid)",
        "work_mode": "hybrid",
        "seniority": "mid",
        "compensation_usd": 178000,
        "compensation_band": "$165k - $192k",
        "skills": ["python", "embeddings", "rag", "reranking", "pgvector", "fastapi", "llm"],
        "description": "Design online Rocchio feedback loops, cross-encoder distillation pipelines, and real-time hybrid search latency telemetry.",
        "created_hours_ago": 5.2,
        "status": "active",
    },
    {
        "title": "Accessible Search Console Frontend Engineer",
        "org": "Kestrel Frontend",
        "domain": "Frontend Engineering",
        "category": "role",
        "location": "Remote / US & EU",
        "work_mode": "remote",
        "seniority": "junior",
        "compensation_usd": 134000,
        "compensation_band": "$125k - $145k",
        "skills": ["react", "typescript", "accessibility", "aria", "tailwind", "ui"],
        "description": "Craft precision Swiss-grid diagnostic tables, keyboard-first filter rails, and zero-layout-shift score inspection drawers.",
        "created_hours_ago": 4.0,
        "status": "active",
    },
    {
        "title": "eBPF Runtime Telemetry & Sandbox Bounty",
        "org": "Obsidian Kernel",
        "domain": "Security",
        "category": "bounty",
        "location": "Remote / Global",
        "work_mode": "remote",
        "seniority": "mid",
        "compensation_usd": 68000,
        "compensation_band": "$14,000 fixed bounty",
        "skills": ["ebpf", "rust", "linux", "security", "kernel", "sandbox"],
        "description": "Ship ring-buffer syscall verification hooks detecting unauthorized namespace escapes with under 1% tail latency impact.",
        "created_hours_ago": 8.5,
        "status": "active",
    },
    {
        "title": "CUDA Speculative Decoding Kernel Engineer",
        "org": "AetherCompute",
        "domain": "AI/ML Infrastructure",
        "category": "role",
        "location": "Seattle, WA",
        "work_mode": "onsite",
        "seniority": "mid",
        "compensation_usd": 195000,
        "compensation_band": "$180k - $210k",
        "skills": ["cuda", "triton", "pytorch", "inference", "vllm", "gpu"],
        "description": "Optimize tree-attention verification kernels and continuous batch KV-cache paging for multi-GPU transformer serving.",
        "created_hours_ago": 11.0,
        "status": "active",
    },
    {
        "title": "OpenTelemetry Tail Sampling Pipeline Engineer",
        "org": "Helios Telemetry",
        "domain": "Cloud/Infra",
        "category": "role",
        "location": "New York, NY (Hybrid)",
        "work_mode": "hybrid",
        "seniority": "junior",
        "compensation_usd": 148000,
        "compensation_band": "$138k - $158k",
        "skills": ["go", "opentelemetry", "kubernetes", "prometheus", "telemetry", "grpc"],
        "description": "Build streaming trace aggregation nodes routing p99 latency anomalies and index mutation events across distributed clusters.",
        "created_hours_ago": 6.5,
        "status": "active",
    },
    {
        "title": "Incremental Rust Compiler Diagnostics Intern",
        "org": "Cedar Compilers",
        "domain": "DevTools",
        "category": "role",
        "location": "Remote / Distributed",
        "work_mode": "remote",
        "seniority": "intern",
        "compensation_usd": 94000,
        "compensation_band": "$45/hr ($94k eq.)",
        "skills": ["rust", "compiler", "lsp", "ast", "wasm", "devtools"],
        "description": "Accelerate salsa incremental dependency invalidation and sub-15ms inline error spans in language server builds.",
        "created_hours_ago": 14.0,
        "status": "active",
    },
    {
        "title": "Zero-Trust SPIFFE Attestation Bounty",
        "org": "Cinder Security",
        "domain": "Security",
        "category": "bounty",
        "location": "Remote / Global",
        "work_mode": "remote",
        "seniority": "junior",
        "compensation_usd": 52000,
        "compensation_band": "$9,500 fixed bounty",
        "skills": ["go", "zero-trust", "mtls", "oidc", "cryptography", "auth"],
        "description": "Implement hardware TPM workload attestation plugins and automated short-lived certificate rotation tests.",
        "created_hours_ago": 19.0,
        "status": "active",
    },
    {
        "title": "DuckDB Iceberg Vectorized Scan Intern",
        "org": "Siltstone Lakehouse",
        "domain": "Data & Search",
        "category": "role",
        "location": "Boston, MA (Hybrid)",
        "work_mode": "hybrid",
        "seniority": "intern",
        "compensation_usd": 96000,
        "compensation_band": "$46/hr ($96k eq.)",
        "skills": ["c++", "duckdb", "iceberg", "parquet", "sql", "storage"],
        "description": "Add SIMD dictionary-encoded filter pushdown and deletion-vector pruning to analytical table scans.",
        "created_hours_ago": 22.0,
        "status": "active",
    },
    {
        "title": "Legacy Search Index Tombstone Demo (Expired)",
        "org": "QuarryDB Labs",
        "domain": "Data & Search",
        "category": "role",
        "location": "San Francisco, CA",
        "work_mode": "onsite",
        "seniority": "mid",
        "compensation_usd": 162000,
        "compensation_band": "$150k - $175k",
        "skills": ["lucene", "java", "search", "bm25", "sharding"],
        "description": "Archived search cluster maintenance role retained as a tombstone record to verify live exclusion filtering.",
        "created_hours_ago": 520.0,
        "status": "expired",
    },
    {
        "title": "FastAPI Async Streaming Gateway Engineer",
        "org": "Trellis Runtime",
        "domain": "Backend Systems",
        "category": "role",
        "location": "Remote / North America",
        "work_mode": "remote",
        "seniority": "junior",
        "compensation_usd": 142000,
        "compensation_band": "$132k - $152k",
        "skills": ["python", "fastapi", "asyncio", "postgres", "redis", "api"],
        "description": "Architect low-overhead server-sent event streams, circuit breakers, and backpressure controls for real-time telemetry APIs.",
        "created_hours_ago": 2.4,
        "status": "active",
    },
]

SPECIALTY_FOCUS = [
    "Sub-20ms Tail Latency",
    "Zero-Downtime Index Merges",
    "Deterministic Simulation",
    "Multi-Tenant Isolation",
    "Incremental State Sync",
    "Vector Quantization",
    "Streaming Telemetry",
    "Memory-Safe Parsers",
    "Adaptive Ranking Controls",
    "Edge Caching & Routing",
    "High-Density UI Primitives",
    "Lock-Free Queues",
]

EXTRA_STACK_TAGS = [
    "benchmarking",
    "telemetry",
    "ci-cd",
    "testing",
    "observability",
    "linux",
    "docker",
    "profiling",
    "open-source",
    "reliability",
    "schema",
    "async",
]


def _format_compensation(category: str, seniority: str, rng: random.Random) -> tuple[int, str]:
    if category == "bounty":
        bounty = rng.randrange(3000, 18500, 500)
        # Normalize comparison USD floor meaningfully while showing exact bounty
        annualized = 45000 + bounty * 3
        return annualized, f"${bounty:,} fixed bounty"
    if category == "fellowship":
        monthly = rng.randrange(7500, 11500, 250)
        return monthly * 12, f"${monthly:,}/mo stipend"
    if seniority == "intern":
        hourly = rng.randint(38, 60)
        annualized = hourly * 2080
        return annualized, f"${hourly}/hr (${annualized // 1000}k eq.)"
    if seniority == "junior":
        low = rng.randrange(112, 148, 4)
        high = low + rng.randrange(14, 26, 2)
        return ((low + high) // 2) * 1000, f"${low}k - ${high}k"
    low = rng.randrange(150, 198, 4)
    high = low + rng.randrange(18, 34, 2)
    return ((low + high) // 2) * 1000, f"${low}k - ${high}k"


def generate_seed_catalog(total: int = CATALOG_SIZE) -> list[dict[str, object]]:
    """Deterministically generate `total` (default 1,200) distinct technical catalog records."""
    rng = random.Random(20261126)
    now = datetime(2026, 11, 26, 10, 0, 0, tzinfo=timezone.utc)
    domains = list(DOMAIN_TRACKS.keys())
    records: list[dict[str, object]] = []

    for idx in range(total):
        doc_id = f"fx-{idx + 1:04d}"
        if idx < len(ANCHOR_RECORDS):
            anchor = ANCHOR_RECORDS[idx]
            hours_ago = float(anchor["created_hours_ago"])  # type: ignore[arg-type]
            updated_at = (now - timedelta(hours=hours_ago)).isoformat()
            records.append(
                {
                    "id": doc_id,
                    "title": anchor["title"],
                    "org": anchor["org"],
                    "domain": anchor["domain"],
                    "category": anchor["category"],
                    "location": anchor["location"],
                    "work_mode": anchor["work_mode"],
                    "seniority": anchor["seniority"],
                    "compensation_usd": anchor["compensation_usd"],
                    "compensation_band": anchor["compensation_band"],
                    "skills": list(anchor["skills"]),  # type: ignore[arg-type]
                    "description": anchor["description"],
                    "created_hours_ago": hours_ago,
                    "updated_at": updated_at,
                    "version": 1,
                    "status": anchor["status"],
                }
            )
            continue

        domain = domains[idx % len(domains)]
        tracks = DOMAIN_TRACKS[domain]
        track = tracks[(idx // len(domains)) % len(tracks)]
        orgs = ORGS_BY_DOMAIN[domain]
        org = orgs[(idx + rng.randint(0, len(orgs) - 1)) % len(orgs)]

        cat_choice, _, role_label = ROLE_QUALIFIERS[(idx + rng.randint(0, 2)) % len(ROLE_QUALIFIERS)]
        seniority = SENIORITIES[idx % len(SENIORITIES)]
        if cat_choice == "fellowship" and seniority == "mid":
            seniority = "junior"

        work_mode = WORK_MODES[(idx + rng.randint(0, 3)) % len(WORK_MODES)]
        location = rng.choice(LOCATIONS_BY_MODE[work_mode])
        focus = SPECIALTY_FOCUS[(idx * 7 + rng.randint(0, 5)) % len(SPECIALTY_FOCUS)]
        comp_usd, comp_band = _format_compensation(cat_choice, seniority, rng)

        base_skills = list(track["skills"])  # type: ignore[arg-type]
        extra_skill = EXTRA_STACK_TAGS[(idx + rng.randint(0, 4)) % len(EXTRA_STACK_TAGS)]
        if extra_skill not in base_skills:
            base_skills.append(extra_skill)

        # Spread ages realistically: recent items (0.5h..72h) and older tail (72h..720h)
        if idx % 5 == 0:
            hours_ago = round(rng.uniform(0.5, 36.0), 1)
        elif idx % 3 == 0:
            hours_ago = round(rng.uniform(24.0, 180.0), 1)
        else:
            hours_ago = round(rng.uniform(48.0, 700.0), 1)

        # ~4% tombstoned/expired records across catalog (~48-50 total)
        status = "expired" if (idx % 25 == 24) else "active"
        if status == "expired":
            hours_ago = round(rng.uniform(240.0, 720.0), 1)

        cohort_code = f"#{((idx // 7) % 97) + 10}"
        if cat_choice == "bounty":
            title = f"{track['title_stem']} -- {focus} ({role_label} {cohort_code})"
        elif cat_choice == "fellowship":
            title = f"{track['title_stem']} {role_label} ({focus}, {cohort_code})"
        else:
            seniority_tag = {"intern": "Intern", "junior": "Junior", "mid": "Mid-Level"}[seniority]
            title = f"{seniority_tag} {track['title_stem']} ({focus})"

        description = (
            f"{track['summary']} Focus area: {focus.lower()} with {org} "
            f"supporting {work_mode} engineering workflows ({domain}, batch {cohort_code})."
        )
        updated_at = (now - timedelta(hours=hours_ago)).isoformat()

        records.append(
            {
                "id": doc_id,
                "title": title,
                "org": org,
                "domain": domain,
                "category": cat_choice,
                "location": location,
                "work_mode": work_mode,
                "seniority": seniority,
                "compensation_usd": comp_usd,
                "compensation_band": comp_band,
                "skills": base_skills,
                "description": description,
                "created_hours_ago": hours_ago,
                "updated_at": updated_at,
                "version": 1,
                "status": status,
            }
        )

    return records
