export type RetrievalMode = "hybrid" | "dense" | "lexical";
export type WorkMode = "remote" | "hybrid" | "onsite";
export type SeniorityLevel = "intern" | "junior" | "mid";
export type DocCategory = "role" | "fellowship" | "bounty" | "project";
export type DocStatus = "active" | "expired";
export type MutationAction = "upsert" | "expire" | "restore";
export type FeedbackAction = "save" | "dismiss" | "unsave" | "undismiss";

export interface SearchWeights {
  w_semantic: number;
  w_lexical: number;
  w_freshness: number;
  w_profile: number;
}

export interface SearchRequest {
  query: string;
  mode: RetrievalMode;
  top_k: number;
  work_modes: WorkMode[];
  seniorities: SeniorityLevel[];
  domains: string[];
  min_comp: number;
  excluded_keywords: string[];
  include_expired: boolean;
  use_mmr: boolean;
  mmr_lambda: number;
  half_life_hours: number;
  weights: SearchWeights;
  profile_id: string;
  profile_skills_override?: string[] | null;
}

export interface ScoreBreakdown {
  total_score: number;
  semantic_score: number;
  lexical_score: number;
  freshness_score: number;
  profile_affinity: number;
  mmr_penalty: number;
  semantic_contrib: number;
  lexical_contrib: number;
  freshness_contrib: number;
  profile_contrib: number;
  rrf_score: number;
  semantic_rank: number | null;
  bm25_rank: number | null;
}

export interface DocumentRecord {
  id: string;
  title: string;
  org: string;
  domain: string;
  category: DocCategory;
  location: string;
  work_mode: WorkMode;
  seniority: SeniorityLevel;
  compensation_usd: number;
  compensation_band: string;
  skills: string[];
  description: string;
  created_hours_ago: number;
  updated_at: string;
  version: number;
  status: DocStatus;
}

export interface RankedSearchHit {
  rank: number;
  document: DocumentRecord;
  breakdown: ScoreBreakdown;
  matched_skills: string[];
  why_ranked: string;
  is_saved: boolean;
  is_dismissed: boolean;
}

export interface SearchResponse {
  query: string;
  mode: RetrievalMode;
  use_mmr: boolean;
  mmr_lambda: number;
  latency_ms: number;
  index_generation: number;
  embedder_mode: string;
  embedder_note?: string | null;
  total_candidates: number;
  active_docs: number;
  expired_docs: number;
  results: RankedSearchHit[];
}

export interface CompareHit {
  rank: number;
  document: DocumentRecord;
  total_score: number;
  semantic_score: number;
  lexical_score: number;
  freshness_score: number;
  profile_affinity: number;
  delta_vs_hybrid: number | null;
  hybrid_rank: number | null;
  matched_skills: string[];
}

export interface CompareResponse {
  query: string;
  latency_ms: number;
  index_generation: number;
  embedder_mode: string;
  hybrid: CompareHit[];
  dense: CompareHit[];
  lexical: CompareHit[];
}

export interface IndexEventRecord {
  event_id: number;
  generation: number;
  event_type: string;
  doc_id: string;
  doc_title: string;
  detail: string;
  created_at: string;
}

export interface MutateDocumentPayload {
  id?: string;
  title: string;
  org: string;
  domain: string;
  category: DocCategory;
  location: string;
  work_mode: WorkMode;
  seniority: SeniorityLevel;
  compensation_usd: number;
  compensation_band: string;
  skills: string[];
  description: string;
  created_hours_ago: number;
}

export interface MutateIndexRequest {
  action: MutationAction;
  doc_id?: string;
  document?: MutateDocumentPayload;
}

export interface MutateIndexResponse {
  status: string;
  action: MutationAction;
  doc_id: string;
  index_generation: number;
  reindexed_docs: number;
  mutation_latency_ms: number;
  active_docs: number;
  expired_docs: number;
  event: IndexEventRecord;
  document: DocumentRecord;
}

export interface FeedbackEventRecord {
  id: number;
  profile_id: string;
  doc_id: string;
  action: string;
  created_at: string;
}

export interface ProfileResponse {
  profile_id: string;
  skills: string[];
  preferred_work_mode: WorkMode | null;
  saved_ids: string[];
  dismissed_ids: string[];
  centroid_active: boolean;
  feedback_count: number;
  updated_at: string;
  recent_feedback: FeedbackEventRecord[];
}

export interface HealthResponse {
  status: string;
  index_generation: number;
  active_docs: number;
  expired_docs: number;
  total_docs: number;
  vector_dim: number;
  embedder_mode: string;
  db_path: string;
}

export interface IndexStatsResponse {
  index_generation: number;
  active_docs: number;
  expired_docs: number;
  total_docs: number;
  vector_dim: number;
  embedder_mode: string;
  domains_breakdown: Record<string, number>;
  work_modes_breakdown: Record<string, number>;
  recent_events: IndexEventRecord[];
}

export interface ByokSettings {
  provider: "local" | "openai" | "gemini";
  apiKey: string;
}
