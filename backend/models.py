from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

RetrievalMode = Literal["hybrid", "dense", "lexical"]
WorkMode = Literal["remote", "hybrid", "onsite"]
SeniorityLevel = Literal["intern", "junior", "mid"]
DocCategory = Literal["role", "fellowship", "bounty", "project"]
DocStatus = Literal["active", "expired"]
MutationAction = Literal["upsert", "expire", "restore"]
FeedbackAction = Literal["save", "dismiss", "unsave", "undismiss"]


class SearchWeights(BaseModel):
    w_semantic: float = Field(default=0.42, ge=0.0, le=2.0)
    w_lexical: float = Field(default=0.33, ge=0.0, le=2.0)
    w_freshness: float = Field(default=0.12, ge=0.0, le=2.0)
    w_profile: float = Field(default=0.13, ge=0.0, le=2.0)


class SearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    mode: RetrievalMode = Field(default="hybrid")
    top_k: int = Field(default=20, ge=1, le=100)
    work_modes: list[WorkMode] = Field(default_factory=list)
    seniorities: list[SeniorityLevel] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    min_comp: int = Field(default=0, ge=0, le=1_000_000)
    excluded_keywords: list[str] = Field(default_factory=list)
    include_expired: bool = Field(default=False)
    use_mmr: bool = Field(default=False)
    mmr_lambda: float = Field(default=0.65, ge=0.1, le=1.0)
    half_life_hours: float = Field(default=168.0, ge=6.0, le=2160.0)
    weights: SearchWeights = Field(default_factory=SearchWeights)
    profile_id: str = Field(default="default")
    profile_skills_override: list[str] | None = Field(default=None)


class ScoreBreakdown(BaseModel):
    total_score: float
    semantic_score: float
    lexical_score: float
    freshness_score: float
    profile_affinity: float
    mmr_penalty: float
    semantic_contrib: float
    lexical_contrib: float
    freshness_contrib: float
    profile_contrib: float
    rrf_score: float
    semantic_rank: int | None = None
    bm25_rank: int | None = None


class DocumentRecord(BaseModel):
    id: str
    title: str
    org: str
    domain: str
    category: DocCategory
    location: str
    work_mode: WorkMode
    seniority: SeniorityLevel
    compensation_usd: int
    compensation_band: str
    skills: list[str]
    description: str
    created_hours_ago: float
    updated_at: str
    version: int
    status: DocStatus


class RankedSearchHit(BaseModel):
    rank: int
    document: DocumentRecord
    breakdown: ScoreBreakdown
    matched_skills: list[str]
    why_ranked: str
    is_saved: bool = False
    is_dismissed: bool = False


class SearchResponse(BaseModel):
    query: str
    mode: RetrievalMode
    use_mmr: bool
    mmr_lambda: float
    latency_ms: float
    index_generation: int
    embedder_mode: str
    embedder_note: str | None = None
    total_candidates: int
    active_docs: int
    expired_docs: int
    results: list[RankedSearchHit]


class CompareHit(BaseModel):
    rank: int
    document: DocumentRecord
    total_score: float
    semantic_score: float
    lexical_score: float
    freshness_score: float
    profile_affinity: float
    delta_vs_hybrid: int | None = None
    hybrid_rank: int | None = None
    matched_skills: list[str]


class CompareResponse(BaseModel):
    query: str
    latency_ms: float
    index_generation: int
    embedder_mode: str
    hybrid: list[CompareHit]
    dense: list[CompareHit]
    lexical: list[CompareHit]


class MutateDocumentPayload(BaseModel):
    id: str | None = Field(default=None, max_length=64)
    title: str = Field(..., min_length=2, max_length=180)
    org: str = Field(..., min_length=2, max_length=120)
    domain: str = Field(default="Backend Systems", min_length=2, max_length=80)
    category: DocCategory = Field(default="role")
    location: str = Field(default="Remote / Global", min_length=2, max_length=120)
    work_mode: WorkMode = Field(default="remote")
    seniority: SeniorityLevel = Field(default="junior")
    compensation_usd: int = Field(default=135000, ge=0, le=1_000_000)
    compensation_band: str = Field(default="$125k - $145k")
    skills: list[str] = Field(default_factory=list)
    description: str = Field(..., min_length=8, max_length=2500)
    created_hours_ago: float = Field(default=0.1, ge=0.0, le=8760.0)


class MutateIndexRequest(BaseModel):
    action: MutationAction
    doc_id: str | None = Field(default=None, max_length=64)
    document: MutateDocumentPayload | None = Field(default=None)


class IndexEventRecord(BaseModel):
    event_id: int
    generation: int
    event_type: str
    doc_id: str
    doc_title: str
    detail: str
    created_at: str


class MutateIndexResponse(BaseModel):
    status: str
    action: MutationAction
    doc_id: str
    index_generation: int
    reindexed_docs: int
    mutation_latency_ms: float
    active_docs: int
    expired_docs: int
    event: IndexEventRecord
    document: DocumentRecord


class ProfileUpdateRequest(BaseModel):
    profile_id: str = Field(default="default")
    skills: list[str] = Field(default_factory=list)
    preferred_work_mode: WorkMode | None = Field(default=None)


class FeedbackRequest(BaseModel):
    profile_id: str = Field(default="default")
    doc_id: str
    action: FeedbackAction


class FeedbackEventRecord(BaseModel):
    id: int
    profile_id: str
    doc_id: str
    action: str
    created_at: str


class ProfileResponse(BaseModel):
    profile_id: str
    skills: list[str]
    preferred_work_mode: WorkMode | None
    saved_ids: list[str]
    dismissed_ids: list[str]
    centroid_active: bool
    feedback_count: int
    updated_at: str
    recent_feedback: list[FeedbackEventRecord] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    index_generation: int
    active_docs: int
    expired_docs: int
    total_docs: int
    vector_dim: int
    embedder_mode: str
    db_path: str


class IndexStatsResponse(BaseModel):
    index_generation: int
    active_docs: int
    expired_docs: int
    total_docs: int
    vector_dim: int
    embedder_mode: str
    domains_breakdown: dict[str, int]
    work_modes_breakdown: dict[str, int]
    recent_events: list[IndexEventRecord]
