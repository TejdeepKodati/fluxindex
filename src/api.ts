import type {
  ByokSettings,
  CompareResponse,
  FeedbackAction,
  HealthResponse,
  IndexStatsResponse,
  MutateIndexRequest,
  MutateIndexResponse,
  ProfileResponse,
  SearchRequest,
  SearchResponse,
  WorkMode,
} from "./types";

function buildHeaders(byok?: ByokSettings): HeadersInit {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (byok && byok.provider !== "local" && byok.apiKey.trim()) {
    headers["X-Embedding-Provider"] = byok.provider;
    headers["X-Embedding-Api-Key"] = byok.apiKey.trim();
  }
  return headers;
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data.detail) detail = data.detail;
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function fetchHealth(byok?: ByokSettings): Promise<HealthResponse> {
  const res = await fetch("/api/health", { headers: buildHeaders(byok) });
  return handleJson<HealthResponse>(res);
}

export async function fetchIndexStats(byok?: ByokSettings): Promise<IndexStatsResponse> {
  const res = await fetch("/api/index/stats?limit=14", { headers: buildHeaders(byok) });
  return handleJson<IndexStatsResponse>(res);
}

export async function runSearch(
  req: SearchRequest,
  byok?: ByokSettings,
  signal?: AbortSignal
): Promise<SearchResponse> {
  const res = await fetch("/api/search", {
    method: "POST",
    headers: buildHeaders(byok),
    body: JSON.stringify(req),
    signal,
  });
  return handleJson<SearchResponse>(res);
}

export async function runCompare(
  req: SearchRequest,
  byok?: ByokSettings,
  signal?: AbortSignal
): Promise<CompareResponse> {
  const res = await fetch("/api/compare", {
    method: "POST",
    headers: buildHeaders(byok),
    body: JSON.stringify(req),
    signal,
  });
  return handleJson<CompareResponse>(res);
}

export async function mutateIndex(req: MutateIndexRequest): Promise<MutateIndexResponse> {
  const res = await fetch("/api/index/mutate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  return handleJson<MutateIndexResponse>(res);
}

export async function fetchProfile(): Promise<ProfileResponse> {
  const res = await fetch("/api/profile?profile_id=default");
  return handleJson<ProfileResponse>(res);
}

export async function updateProfile(
  skills: string[],
  preferredWorkMode: WorkMode | null
): Promise<ProfileResponse> {
  const res = await fetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile_id: "default",
      skills,
      preferred_work_mode: preferredWorkMode,
    }),
  });
  return handleJson<ProfileResponse>(res);
}

export async function sendFeedback(
  docId: string,
  action: FeedbackAction
): Promise<ProfileResponse> {
  const res = await fetch("/api/profile/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile_id: "default",
      doc_id: docId,
      action,
    }),
  });
  return handleJson<ProfileResponse>(res);
}
