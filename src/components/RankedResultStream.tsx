import { Bookmark, ChevronRight, EyeOff, RotateCcw } from "lucide-react";
import type { FeedbackAction, RankedSearchHit, RetrievalMode } from "../types";

interface RankedResultStreamProps {
  hits: RankedSearchHit[];
  selectedDocId: string | null;
  onSelectHit: (hit: RankedSearchHit) => void;
  onFeedback: (docId: string, action: FeedbackAction) => void;
  mode: RetrievalMode;
  isLoading: boolean;
  error: string | null;
  onResetFilters: () => void;
}

function formatAge(hours: number): string {
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))}m ago`;
  if (hours < 48) return `${hours.toFixed(hours < 10 ? 1 : 0)}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export function RankedResultStream({
  hits,
  selectedDocId,
  onSelectHit,
  onFeedback,
  mode,
  isLoading,
  error,
  onResetFilters,
}: RankedResultStreamProps) {
  if (error) {
    return (
      <div className="p-6 border border-[#FECDD3] bg-[#FFF1F2] rounded text-[#9F1239] text-[13px]">
        <div className="font-semibold">Search execution error</div>
        <p className="mt-1 tabular-mono text-[12px]">{error}</p>
      </div>
    );
  }

  if (!isLoading && hits.length === 0) {
    return (
      <div className="p-8 border border-hairline bg-surface rounded text-center space-y-2.5">
        <div className="text-[15px] font-semibold text-ink">
          No indexed documents satisfied the current hard SQL constraints
        </div>
        <p className="text-[13px] text-muted max-w-md mx-auto">
          Try relaxing work-mode, compensation floor, excluded keywords, or enabling expired tombstones.
        </p>
        <button
          type="button"
          onClick={onResetFilters}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-cobalt text-cobalt hover:bg-[#EFF6FF] text-[12.5px] font-medium"
        >
          <RotateCcw className="w-3.5 h-3.5" strokeWidth={2} />
          <span>Clear Constraints</span>
        </button>
      </div>
    );
  }

  return (
    <div className="border border-hairline rounded bg-surface overflow-hidden">
      {/* Column Header Strip */}
      <div className="hidden sm:flex items-center justify-between px-4 py-2 bg-inset border-b border-hairline tabular-mono text-[11px] uppercase tracking-wider text-muted">
        <div className="flex items-center gap-4">
          <span className="w-8">Rank</span>
          <span>Catalog Entry & Retrieval Rationale</span>
        </div>
        <div className="flex items-center gap-6">
          <span className="w-32 text-right">Factor Telemetry</span>
          <span className="w-20 text-right">Feedback</span>
        </div>
      </div>

      {/* Hairline-Divided Ranked Rows */}
      <div className="divide-y divide-hairline">
        {hits.map((hit) => {
          const { document: doc, breakdown: b } = hit;
          const isSelected = selectedDocId === doc.id;
          const isExpired = doc.status === "expired";

          const contribSum = Math.max(
            b.semantic_contrib + b.lexical_contrib + b.freshness_contrib + b.profile_contrib,
            1e-6
          );
          const semPct = (b.semantic_contrib / contribSum) * 100;
          const lexPct = (b.lexical_contrib / contribSum) * 100;
          const freshPct = (b.freshness_contrib / contribSum) * 100;
          const profPct = (b.profile_contrib / contribSum) * 100;

          return (
            <article
              key={doc.id}
              className={`relative transition-colors ${
                isSelected
                  ? "bg-[#EFF6FF]/55 border-l-[3px] border-l-cobalt"
                  : isExpired
                  ? "bg-[#FFF1F2]/40 hover:bg-[#FFF1F2]/70"
                  : hit.is_dismissed
                  ? "opacity-60 hover:opacity-90 hover:bg-canvas"
                  : "hover:bg-canvas"
              }`}
            >
              <div className="px-3 sm:px-4 py-3 flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                {/* Left: Rank + Content */}
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => onSelectHit(hit)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectHit(hit);
                    }
                  }}
                  aria-label={`Inspect score breakdown for ${doc.title}`}
                  className="flex-1 min-w-0 flex items-start gap-2.5 sm:gap-3.5 text-left cursor-pointer rounded"
                >
                  {/* Rank Badge */}
                  <div className="w-8 shrink-0 pt-0.5">
                    <span
                      className={`tabular-mono text-[13px] font-semibold ${
                        hit.rank <= 3 ? "text-cobalt" : "text-muted"
                      }`}
                    >
                      #{String(hit.rank).padStart(2, "0")}
                    </span>
                    <div className="tabular-mono text-[10px] text-muted mt-0.5">
                      {doc.id}
                    </div>
                  </div>

                  {/* Main Entry Details */}
                  <div className="flex-1 min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <h3 className="text-[14px] sm:text-[14.5px] font-semibold text-ink tracking-heading leading-snug">
                        {doc.title}
                      </h3>
                      {isExpired && (
                        <span className="tabular-mono text-[10.5px] font-semibold px-1.5 py-0.5 rounded border border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239]">
                          EXPIRED TOMBSTONE
                        </span>
                      )}
                      {doc.version > 1 && (
                        <span className="tabular-mono text-[10.5px] font-semibold px-1.5 py-0.5 rounded border border-[#99F6E4] bg-[#F0FDFA] text-[#115E59]">
                          LIVE v{doc.version}
                        </span>
                      )}
                    </div>

                    {/* Metadata Line */}
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12px] text-muted">
                      <span className="font-medium text-ink">{doc.org}</span>
                      <span aria-hidden="true">·</span>
                      <span className="capitalize">{doc.work_mode}</span>
                      <span aria-hidden="true">·</span>
                      <span className="capitalize">{doc.seniority}</span>
                      <span aria-hidden="true">·</span>
                      <span>{doc.domain}</span>
                      <span aria-hidden="true">·</span>
                      <span className="tabular-mono font-medium text-ink">
                        {doc.compensation_band}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span className="tabular-mono">{formatAge(doc.created_hours_ago)}</span>
                    </div>

                    {/* Skill Chips */}
                    <div className="flex flex-wrap items-center gap-1">
                      {doc.skills.slice(0, 7).map((skill) => {
                        const isMatch = hit.matched_skills.includes(skill);
                        return (
                          <span
                            key={skill}
                            className={`tabular-mono text-[10.5px] px-1.5 py-0.5 rounded border ${
                              isMatch
                                ? "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59] font-medium"
                                : "border-hairline bg-canvas text-muted"
                            }`}
                          >
                            {skill}
                          </span>
                        );
                      })}
                    </div>

                    {/* Why Ranked Trace */}
                    <p className="tabular-mono text-[11px] text-muted truncate">
                      {hit.why_ranked}
                    </p>
                  </div>
                </div>

                {/* Right: Tabular Score Telemetry + Feedback Controls */}
                <div className="flex sm:flex-col items-center sm:items-end justify-between sm:justify-start gap-2 shrink-0 pl-10 sm:pl-0">
                  <div className="flex items-center gap-3">
                    <div className="text-left sm:text-right">
                      <div className="flex items-baseline sm:justify-end gap-1.5">
                        <span className="tabular-mono text-[15px] font-bold text-cobalt">
                          {b.total_score.toFixed(3)}
                        </span>
                        <span className="tabular-mono text-[10.5px] uppercase text-muted">
                          {mode}
                        </span>
                      </div>
                      {/* Micro Stacked Factor Bar */}
                      <div
                        className="w-28 h-1.5 rounded-full bg-inset overflow-hidden flex mt-1"
                        title={`Semantic ${b.semantic_contrib.toFixed(3)} | Lexical ${b.lexical_contrib.toFixed(3)} | Freshness ${b.freshness_contrib.toFixed(3)} | Profile ${b.profile_contrib.toFixed(3)}`}
                      >
                        <div style={{ width: `${semPct}%` }} className="bg-teal h-full" />
                        <div style={{ width: `${lexPct}%` }} className="bg-cobalt h-full" />
                        <div style={{ width: `${freshPct}%` }} className="bg-amber h-full" />
                        <div style={{ width: `${profPct}%` }} className="bg-[#0284C7] h-full" />
                      </div>
                      <div className="tabular-mono text-[10.5px] text-muted mt-1 space-x-1.5">
                        <span>cos {b.semantic_score.toFixed(2)}</span>
                        <span>bm25 {b.bm25_rank ? `#${b.bm25_rank}` : "--"}</span>
                        {b.mmr_penalty > 0 && (
                          <span className="text-amber">-{b.mmr_penalty.toFixed(2)}</span>
                        )}
                      </div>
                    </div>

                    {/* Action Buttons */}
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() =>
                          onFeedback(doc.id, hit.is_saved ? "unsave" : "save")
                        }
                        aria-label={hit.is_saved ? `Unsave ${doc.title}` : `Save ${doc.title} to preference centroid`}
                        title={hit.is_saved ? "Saved in preference centroid" : "Save (boost similar items)"}
                        className={`p-1.5 rounded border transition-colors ${
                          hit.is_saved
                            ? "border-teal bg-[#F0FDFA] text-teal"
                            : "border-hairline bg-surface text-muted hover:text-teal hover:border-teal"
                        }`}
                      >
                        <Bookmark
                          className="w-3.5 h-3.5"
                          strokeWidth={1.9}
                          fill={hit.is_saved ? "currentColor" : "none"}
                        />
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          onFeedback(doc.id, hit.is_dismissed ? "undismiss" : "dismiss")
                        }
                        aria-label={hit.is_dismissed ? `Restore dismissed ${doc.title}` : `Dismiss ${doc.title}`}
                        title={hit.is_dismissed ? "Restore dismissed item" : "Dismiss (demote similar items)"}
                        className={`p-1.5 rounded border transition-colors ${
                          hit.is_dismissed
                            ? "border-crimson bg-[#FFF1F2] text-crimson"
                            : "border-hairline bg-surface text-muted hover:text-crimson hover:border-crimson"
                        }`}
                      >
                        <EyeOff className="w-3.5 h-3.5" strokeWidth={1.9} />
                      </button>
                      <button
                        type="button"
                        onClick={() => onSelectHit(hit)}
                        aria-label={`Open breakdown for ${doc.title}`}
                        className={`p-1.5 rounded border transition-colors ${
                          isSelected
                            ? "border-cobalt bg-cobalt text-white"
                            : "border-hairline bg-surface text-muted hover:text-cobalt hover:border-cobalt"
                        }`}
                      >
                        <ChevronRight className="w-3.5 h-3.5" strokeWidth={2} />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
