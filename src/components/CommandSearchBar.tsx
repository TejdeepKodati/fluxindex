import { useState } from "react";
import {
  Database,
  GitCompare,
  Key,
  ListFilter,
  Plus,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";
import type { ByokSettings, RetrievalMode } from "../types";

const PRESET_QUERIES = [
  "rust raft distributed wal",
  "rag vector reranking",
  "ebpf kernel sandbox",
  "react accessible ui",
  "cuda inference speculative",
];

interface CommandSearchBarProps {
  query: string;
  onQueryChange: (q: string) => void;
  mode: RetrievalMode;
  onModeChange: (m: RetrievalMode) => void;
  useMmr: boolean;
  onToggleMmr: () => void;
  mmrLambda: number;
  viewMode: "stream" | "compare";
  onViewModeChange: (v: "stream" | "compare") => void;
  onOpenMutate: () => void;
  onOpenMobileFilters: () => void;
  activeFilterCount: number;
  latencyMs: number | null;
  totalCandidates: number;
  activeDocs: number;
  generation: number;
  embedderMode: string;
  embedderNote?: string | null;
  isLoading: boolean;
  byok: ByokSettings;
  onByokChange: (next: ByokSettings) => void;
}

export function CommandSearchBar({
  query,
  onQueryChange,
  mode,
  onModeChange,
  useMmr,
  onToggleMmr,
  mmrLambda,
  viewMode,
  onViewModeChange,
  onOpenMutate,
  onOpenMobileFilters,
  activeFilterCount,
  latencyMs,
  totalCandidates,
  activeDocs,
  generation,
  embedderMode,
  embedderNote,
  isLoading,
  byok,
  onByokChange,
}: CommandSearchBarProps) {
  const [showByok, setShowByok] = useState(false);

  const modes: { id: RetrievalMode; label: string; hint: string }[] = [
    { id: "hybrid", label: "Hybrid RRF", hint: "Dense + FTS5 BM25 (k=60)" },
    { id: "dense", label: "Dense Semantic", hint: "256d cosine hypersphere" },
    { id: "lexical", label: "BM25 Lexical", hint: "SQLite FTS5 Porter index" },
  ];

  return (
    <section
      aria-label="Search Command Bar"
      className="bg-surface border-b border-hairline"
    >
      <div className="max-w-[1440px] mx-auto px-3 sm:px-5 py-3 space-y-2.5">
        {/* Primary Query Input + Segmented Retrieval Mode Switch */}
        <div className="flex flex-col lg:flex-row lg:items-center gap-2.5">
          <div className="relative flex-1 min-w-0">
            <Search
              className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              strokeWidth={1.85}
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => onQueryChange(e.target.value)}
              aria-label="Search indexed records"
              placeholder="Search skills, architecture, or semantic concepts (e.g. rag vector reranking)..."
              className="w-full h-10 pl-9 pr-9 rounded border border-hairline bg-canvas focus:bg-surface text-[14px] text-ink placeholder:text-muted transition-colors"
            />
            {query && (
              <button
                type="button"
                onClick={() => onQueryChange("")}
                aria-label="Clear search query"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded text-muted hover:text-ink hover:bg-inset"
              >
                <X className="w-3.5 h-3.5" strokeWidth={2} />
              </button>
            )}
          </div>

          {/* Segmented Mode Control */}
          <div
            role="radiogroup"
            aria-label="Retrieval Mode"
            className="inline-flex w-full lg:w-auto rounded border border-hairline bg-inset p-0.5 shrink-0"
          >
            {modes.map((m) => {
              const active = mode === m.id && viewMode === "stream";
              return (
                <button
                  key={m.id}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  title={m.hint}
                  onClick={() => {
                    onModeChange(m.id);
                    if (viewMode !== "stream") onViewModeChange("stream");
                  }}
                  className={`flex-1 lg:flex-initial px-2.5 sm:px-3 py-1.5 rounded-[3px] text-[12px] sm:text-[12.5px] font-medium transition-colors whitespace-nowrap ${
                    active
                      ? "bg-cobalt text-white shadow-sm"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  {m.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Action Strip + Quick Presets + Live Telemetry */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            {/* Mobile Filter Drawer Trigger */}
            <button
              type="button"
              onClick={onOpenMobileFilters}
              className="min-[900px]:hidden inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border border-hairline bg-surface hover:bg-inset text-[12px] font-medium text-ink"
            >
              <SlidersHorizontal className="w-3.5 h-3.5 text-cobalt" strokeWidth={1.85} />
              <span>Constraints</span>
              {activeFilterCount > 0 && (
                <span className="tabular-mono px-1.5 py-0.2 rounded bg-cobalt text-white text-[10.5px]">
                  {activeFilterCount}
                </span>
              )}
            </button>

            {/* MMR Diversity Toggle */}
            <button
              type="button"
              role="switch"
              aria-checked={useMmr}
              onClick={onToggleMmr}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border text-[12px] font-medium transition-colors ${
                useMmr
                  ? "border-teal bg-[#F0FDFA] text-[#115E59]"
                  : "border-hairline bg-surface text-muted hover:text-ink hover:bg-inset"
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" strokeWidth={1.85} />
              <span>MMR Diversity</span>
              {useMmr && (
                <span className="tabular-mono text-[11px] font-semibold">
                  λ={mmrLambda.toFixed(2)}
                </span>
              )}
            </button>

            {/* Compare Modes Toggle */}
            <button
              type="button"
              aria-pressed={viewMode === "compare"}
              onClick={() =>
                onViewModeChange(viewMode === "stream" ? "compare" : "stream")
              }
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border text-[12px] font-medium transition-colors ${
                viewMode === "compare"
                  ? "border-cobalt bg-[#EFF6FF] text-[#1E3A8A]"
                  : "border-hairline bg-surface text-muted hover:text-ink hover:bg-inset"
              }`}
            >
              {viewMode === "compare" ? (
                <ListFilter className="w-3.5 h-3.5" strokeWidth={1.85} />
              ) : (
                <GitCompare className="w-3.5 h-3.5" strokeWidth={1.85} />
              )}
              <span>{viewMode === "compare" ? "Back to Stream" : "Compare Modes"}</span>
            </button>

            {/* Mutate Index Trigger */}
            <button
              type="button"
              onClick={onOpenMutate}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border border-cobalt bg-cobalt hover:bg-[#1E40AF] text-white text-[12px] font-medium transition-colors"
            >
              <Plus className="w-3.5 h-3.5" strokeWidth={2} />
              <span>Mutate Index</span>
            </button>

            {/* Optional BYOK Embedder Config */}
            <button
              type="button"
              aria-expanded={showByok}
              onClick={() => setShowByok((s) => !s)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border text-[12px] font-medium transition-colors ${
                byok.provider !== "local" && byok.apiKey
                  ? "border-teal bg-[#F0FDFA] text-[#115E59]"
                  : "border-hairline bg-surface text-muted hover:text-ink hover:bg-inset"
              }`}
            >
              <Key className="w-3.5 h-3.5" strokeWidth={1.85} />
              <span className="hidden sm:inline">Embedder</span>
            </button>
          </div>

          {/* Live Query Telemetry */}
          <div className="flex flex-wrap items-center gap-2 tabular-mono text-[11.5px] text-muted">
            <span className="md:hidden inline-flex items-center gap-1 text-cobalt font-medium">
              <Database className="w-3 h-3" strokeWidth={1.85} />
              {activeDocs} · gen #{generation}
            </span>
            <span>
              {isLoading
                ? "scoring..."
                : latencyMs !== null
                ? `${latencyMs.toFixed(1)} ms`
                : "-- ms"}
            </span>
            <span className="text-hairline" aria-hidden="true">·</span>
            <span>{totalCandidates.toLocaleString()} eligible</span>
            <span className="hidden sm:inline text-hairline" aria-hidden="true">·</span>
            <span className="hidden sm:inline text-ink">{embedderMode}</span>
          </div>
        </div>

        {/* Query Preset Strip */}
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="tabular-mono text-[11px] uppercase tracking-wider text-muted mr-1">
            Probes:
          </span>
          {PRESET_QUERIES.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => onQueryChange(preset)}
              className={`tabular-mono text-[11px] px-2 py-0.5 rounded border transition-colors ${
                query.toLowerCase() === preset
                  ? "border-cobalt bg-[#EFF6FF] text-[#1E3A8A] font-medium"
                  : "border-hairline bg-canvas hover:bg-inset text-muted hover:text-ink"
              }`}
            >
              {preset}
            </button>
          ))}
        </div>

        {/* Optional BYOK Embedder Inline Bar */}
        {showByok && (
          <div className="p-2.5 rounded border border-hairline bg-inset flex flex-col sm:flex-row sm:items-center gap-2">
            <div className="text-[12px] font-medium text-ink shrink-0">
              Embedding Provider (BYOK):
            </div>
            <select
              aria-label="Embedding Provider"
              value={byok.provider}
              onChange={(e) =>
                onByokChange({
                  ...byok,
                  provider: e.target.value as ByokSettings["provider"],
                })
              }
              className="h-8 px-2 rounded border border-hairline bg-surface text-[12px] text-ink"
            >
              <option value="local">Local Semantic Vectorizer 256d (Default)</option>
              <option value="openai">OpenAI text-embedding-3-small (256d)</option>
              <option value="gemini">Gemini text-embedding-004 (256d)</option>
            </select>
            {byok.provider !== "local" && (
              <input
                type="password"
                value={byok.apiKey}
                onChange={(e) => onByokChange({ ...byok, apiKey: e.target.value })}
                placeholder={`Paste ${byok.provider.toUpperCase()} API key (kept in memory only)`}
                aria-label="Embedding API Key"
                className="flex-1 h-8 px-2.5 rounded border border-hairline bg-surface text-[12px] text-ink"
              />
            )}
            <span className="tabular-mono text-[11px] text-muted">
              {embedderNote || "Zero-cost deterministic 256d hypersphere runs locally by default."}
            </span>
          </div>
        )}
      </div>
    </section>
  );
}
