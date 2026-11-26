import {
  Bookmark,
  Edit3,
  EyeOff,
  RotateCcw,
  Trash2,
  X,
} from "lucide-react";
import type { DocumentRecord, FeedbackAction, RankedSearchHit } from "../types";

interface ScoreBreakdownDrawerProps {
  hit: RankedSearchHit | null;
  onClose: () => void;
  onFeedback: (docId: string, action: FeedbackAction) => void;
  onExpireOrRestore: (docId: string, action: "expire" | "restore") => void;
  onEditDocument: (doc: DocumentRecord) => void;
  mutatingId: string | null;
}

export function ScoreBreakdownDrawer({
  hit,
  onClose,
  onFeedback,
  onExpireOrRestore,
  onEditDocument,
  mutatingId,
}: ScoreBreakdownDrawerProps) {
  if (!hit) return null;

  const { document: doc, breakdown: b } = hit;
  const isExpired = doc.status === "expired";
  const isBusy = mutatingId === doc.id;

  const contribTotal = Math.max(
    b.semantic_contrib + b.lexical_contrib + b.freshness_contrib + b.profile_contrib,
    1e-6
  );

  const factors = [
    {
      name: "Dense Semantic (256d)",
      raw: b.semantic_score,
      contrib: b.semantic_contrib,
      pct: (b.semantic_contrib / contribTotal) * 100,
      meta: b.semantic_rank ? `Cos rank #${b.semantic_rank}` : "No query",
      barColor: "bg-teal",
      textColor: "text-teal",
    },
    {
      name: "Lexical BM25 (FTS5)",
      raw: b.lexical_score,
      contrib: b.lexical_contrib,
      pct: (b.lexical_contrib / contribTotal) * 100,
      meta: b.bm25_rank ? `BM25 rank #${b.bm25_rank}` : "No exact token hit",
      barColor: "bg-cobalt",
      textColor: "text-cobalt",
    },
    {
      name: "Freshness Decay",
      raw: b.freshness_score,
      contrib: b.freshness_contrib,
      pct: (b.freshness_contrib / contribTotal) * 100,
      meta: `Age ${doc.created_hours_ago.toFixed(1)}h`,
      barColor: "bg-amber",
      textColor: "text-amber",
    },
    {
      name: "Personalization (Rocchio)",
      raw: b.profile_affinity,
      contrib: b.profile_contrib,
      pct: (b.profile_contrib / contribTotal) * 100,
      meta: `${hit.matched_skills.length} matched skills`,
      barColor: "bg-[#0284C7]",
      textColor: "text-[#0284C7]",
    },
  ];

  const panelBody = (
    <div className="flex flex-col h-full bg-surface">
      {/* Header */}
      <div className="px-4 py-3 border-b border-hairline flex items-start justify-between gap-2 bg-inset/50">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5 tabular-mono text-[11px] text-muted">
            <span className="font-semibold text-cobalt">Rank #{hit.rank}</span>
            <span>·</span>
            <span>{doc.id}</span>
            <span>·</span>
            <span>v{doc.version}</span>
            <span
              className={`px-1.5 py-0.5 rounded border font-semibold uppercase ${
                isExpired
                  ? "border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239]"
                  : "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59]"
              }`}
            >
              {doc.status}
            </span>
          </div>
          <h2 className="mt-1 text-[15px] font-bold text-ink tracking-heading leading-snug">
            {doc.title}
          </h2>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close score breakdown panel"
          className="p-1.5 rounded border border-hairline bg-surface text-muted hover:text-ink"
        >
          <X className="w-4 h-4" strokeWidth={2} />
        </button>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 overflow-y-auto divide-y divide-hairline">
        {/* Stacked Contribution Telemetry */}
        <div className="p-4 space-y-3">
          <div className="flex items-baseline justify-between">
            <span className="text-[12px] font-semibold text-ink">
              Score Composition Breakdown
            </span>
            <span className="tabular-mono text-[16px] font-bold text-cobalt">
              {b.total_score.toFixed(4)}
            </span>
          </div>

          {/* Stacked Bar */}
          <div className="w-full h-3 rounded bg-inset overflow-hidden flex border border-hairline">
            {factors.map((f) => (
              <div
                key={f.name}
                style={{ width: `${Math.max(f.pct, 0)}%` }}
                className={`${f.barColor} h-full`}
                title={`${f.name}: +${f.contrib.toFixed(4)}`}
              />
            ))}
          </div>

          <div className="space-y-2">
            {factors.map((f) => (
              <div
                key={f.name}
                className="flex items-center justify-between text-[12px] py-1 border-b border-hairline/60 last:border-b-0"
              >
                <div>
                  <div className="flex items-center gap-1.5 font-medium text-ink">
                    <span className={`w-2 h-2 rounded-sm ${f.barColor}`} />
                    <span>{f.name}</span>
                  </div>
                  <div className="tabular-mono text-[11px] text-muted pl-3.5">
                    {f.meta} · raw {f.raw.toFixed(3)}
                  </div>
                </div>
                <div className={`tabular-mono font-semibold ${f.textColor}`}>
                  +{f.contrib.toFixed(4)}
                </div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2 pt-1 tabular-mono text-[11px]">
            <div className="p-2 rounded border border-hairline bg-canvas">
              <div className="text-muted">RRF (k=60)</div>
              <div className="font-semibold text-ink mt-0.5">
                {b.rrf_score.toFixed(5)}
              </div>
            </div>
            <div className="p-2 rounded border border-hairline bg-canvas">
              <div className="text-muted">MMR Diversity Penalty</div>
              <div
                className={`font-semibold mt-0.5 ${
                  b.mmr_penalty > 0 ? "text-amber" : "text-ink"
                }`}
              >
                {b.mmr_penalty > 0 ? `-${b.mmr_penalty.toFixed(4)}` : "0.0000"}
              </div>
            </div>
          </div>
        </div>

        {/* Document Record Details */}
        <div className="p-4 space-y-2.5 text-[12.5px]">
          <div className="grid grid-cols-2 gap-y-1.5 gap-x-3 text-[12px]">
            <div>
              <span className="text-muted">Organization:</span>{" "}
              <span className="font-medium text-ink">{doc.org}</span>
            </div>
            <div>
              <span className="text-muted">Domain:</span>{" "}
              <span className="font-medium text-ink">{doc.domain}</span>
            </div>
            <div>
              <span className="text-muted">Work Mode:</span>{" "}
              <span className="font-medium text-ink capitalize">{doc.work_mode}</span>
            </div>
            <div>
              <span className="text-muted">Seniority:</span>{" "}
              <span className="font-medium text-ink capitalize">{doc.seniority}</span>
            </div>
            <div className="col-span-2">
              <span className="text-muted">Location:</span>{" "}
              <span className="font-medium text-ink">{doc.location}</span>
            </div>
            <div className="col-span-2">
              <span className="text-muted">Compensation:</span>{" "}
              <span className="tabular-mono font-semibold text-ink">
                {doc.compensation_band}
              </span>
            </div>
          </div>

          <p className="text-[13px] leading-relaxed text-ink pt-1">
            {doc.description}
          </p>

          <div className="flex flex-wrap gap-1 pt-1">
            {doc.skills.map((skill) => {
              const isMatch = hit.matched_skills.includes(skill);
              return (
                <span
                  key={skill}
                  className={`tabular-mono text-[11px] px-2 py-0.5 rounded border ${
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
        </div>

        {/* Live Index & Feedback Actions */}
        <div className="p-4 space-y-2 bg-canvas/70">
          <div className="text-[12px] font-semibold text-ink">
            Live Index & Personalization Controls
          </div>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => onFeedback(doc.id, hit.is_saved ? "unsave" : "save")}
              className={`inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded border text-[12px] font-medium transition-colors ${
                hit.is_saved
                  ? "border-teal bg-[#F0FDFA] text-[#115E59]"
                  : "border-hairline bg-surface text-ink hover:border-teal"
              }`}
            >
              <Bookmark className="w-3.5 h-3.5" strokeWidth={1.9} />
              <span>{hit.is_saved ? "Saved in Centroid" : "Save (Boost Similar)"}</span>
            </button>
            <button
              type="button"
              onClick={() =>
                onFeedback(doc.id, hit.is_dismissed ? "undismiss" : "dismiss")
              }
              className={`inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded border text-[12px] font-medium transition-colors ${
                hit.is_dismissed
                  ? "border-crimson bg-[#FFF1F2] text-[#9F1239]"
                  : "border-hairline bg-surface text-ink hover:border-crimson"
              }`}
            >
              <EyeOff className="w-3.5 h-3.5" strokeWidth={1.9} />
              <span>{hit.is_dismissed ? "Undo Dismiss" : "Dismiss"}</span>
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2 pt-1">
            <button
              type="button"
              onClick={() => onEditDocument(doc)}
              className="inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded border border-hairline bg-surface hover:border-cobalt hover:text-cobalt text-[12px] font-medium text-ink"
            >
              <Edit3 className="w-3.5 h-3.5" strokeWidth={1.9} />
              <span>Edit & Re-Upsert</span>
            </button>

            <button
              type="button"
              disabled={isBusy}
              onClick={() =>
                onExpireOrRestore(doc.id, isExpired ? "restore" : "expire")
              }
              className={`inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded border text-[12px] font-medium transition-colors ${
                isExpired
                  ? "border-teal bg-teal text-white hover:bg-[#0D5F59]"
                  : "border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239] hover:bg-crimson hover:text-white"
              }`}
            >
              {isExpired ? (
                <>
                  <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.9} />
                  <span>{isBusy ? "Restoring..." : "Restore Active"}</span>
                </>
              ) : (
                <>
                  <Trash2 className="w-3.5 h-3.5" strokeWidth={1.9} />
                  <span>{isBusy ? "Expiring..." : "Expire Tombstone"}</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Right Inspector Pane */}
      <aside
        aria-label="Selected result score breakdown"
        className="hidden xl:block w-[390px] shrink-0 border-l border-hairline bg-surface rounded-r overflow-hidden border-t border-b border-r"
      >
        {panelBody}
      </aside>

      {/* Tablet/Mobile Slide-Over Drawer (<1280px) */}
      <div
        className="fixed inset-0 z-40 xl:hidden flex justify-end"
        role="dialog"
        aria-modal="true"
        aria-label="Score Breakdown and Telemetry Drawer"
      >
        <div
          className="fixed inset-0 bg-ink/35"
          onClick={onClose}
          aria-hidden="true"
        />
        <div className="relative z-10 w-full max-w-[440px] h-full border-l border-hairline shadow-xl">
          {panelBody}
        </div>
      </div>
    </>
  );
}
