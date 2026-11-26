import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import type { CompareHit, CompareResponse } from "../types";

interface CompareModesViewProps {
  data: CompareResponse | null;
  isLoading: boolean;
  onSelectDocId: (docId: string) => void;
}

function DeltaBadge({ delta }: { delta: number | null }) {
  if (delta === null) {
    return (
      <span className="tabular-mono text-[10px] px-1.5 py-0.5 rounded border border-hairline bg-inset text-muted">
        outside top-8
      </span>
    );
  }
  if (delta === 0) {
    return (
      <span className="inline-flex items-center gap-0.5 tabular-mono text-[10px] px-1.5 py-0.5 rounded border border-hairline bg-canvas text-muted">
        <Minus className="w-2.5 h-2.5" strokeWidth={2} />
        same
      </span>
    );
  }
  if (delta > 0) {
    return (
      <span className="inline-flex items-center gap-0.5 tabular-mono text-[10px] px-1.5 py-0.5 rounded border border-[#99F6E4] bg-[#F0FDFA] text-[#115E59] font-medium">
        <ArrowUp className="w-2.5 h-2.5" strokeWidth={2} />
        +{delta} vs Hybrid
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-0.5 tabular-mono text-[10px] px-1.5 py-0.5 rounded border border-[#FDE68A] bg-[#FFFBEB] text-[#92400E] font-medium">
      <ArrowDown className="w-2.5 h-2.5" strokeWidth={2} />
      {delta} vs Hybrid
    </span>
  );
}

export function CompareModesView({
  data,
  isLoading,
  onSelectDocId,
}: CompareModesViewProps) {
  if (isLoading && !data) {
    return (
      <div className="p-8 border border-hairline bg-surface rounded text-center text-[13px] text-muted tabular-mono">
        Evaluating Hybrid RRF vs Dense 256d vs FTS5 BM25...
      </div>
    );
  }

  if (!data) {
    return null;
  }

  const columns: {
    key: string;
    title: string;
    subtitle: string;
    accent: string;
    hits: CompareHit[];
    showDelta: boolean;
  }[] = [
    {
      key: "hybrid",
      title: "Hybrid RRF (k=60)",
      subtitle: "Fuses Dense rank + FTS5 BM25 + Freshness + Profile",
      accent: "border-t-cobalt",
      hits: data.hybrid,
      showDelta: false,
    },
    {
      key: "dense",
      title: "Dense Semantic (256d)",
      subtitle: "Unit-hypersphere cosine similarity via NumPy",
      accent: "border-t-teal",
      hits: data.dense,
      showDelta: true,
    },
    {
      key: "lexical",
      title: "BM25 Lexical (FTS5)",
      subtitle: "Porter-stemmed SQLite inverted index match",
      accent: "border-t-amber",
      hits: data.lexical,
      showDelta: true,
    },
  ];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 border border-hairline bg-surface rounded text-[12px]">
        <div>
          <span className="font-semibold text-ink">Side-by-Side Retrieval Diagnostic</span>
          <span className="text-muted ml-2">
            Inspect how Hybrid RRF reconciles semantic concept matches with exact lexical hits.
          </span>
        </div>
        <span className="tabular-mono text-[11.5px] text-muted">
          3-way eval in {data.latency_ms.toFixed(1)} ms · gen #{data.index_generation}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        {columns.map((col) => (
          <div
            key={col.key}
            className={`border border-hairline border-t-[3px] ${col.accent} rounded bg-surface overflow-hidden`}
          >
            <div className="px-3.5 py-2.5 bg-inset/65 border-b border-hairline">
              <div className="font-semibold text-[13.5px] text-ink tracking-heading">
                {col.title}
              </div>
              <div className="text-[11.5px] text-muted">{col.subtitle}</div>
            </div>

            <div className="divide-y divide-hairline">
              {col.hits.length === 0 ? (
                <div className="p-4 text-[12px] text-muted">
                  No matching documents for this mode.
                </div>
              ) : (
                col.hits.map((hit) => (
                  <button
                    key={hit.document.id}
                    type="button"
                    onClick={() => onSelectDocId(hit.document.id)}
                    className="w-full text-left px-3.5 py-2.5 hover:bg-canvas transition-colors space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="tabular-mono text-[11.5px] font-semibold text-cobalt">
                        #{hit.rank} · {hit.document.id}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {col.showDelta && <DeltaBadge delta={hit.delta_vs_hybrid} />}
                        <span className="tabular-mono text-[11.5px] font-semibold text-ink">
                          {hit.total_score.toFixed(3)}
                        </span>
                      </div>
                    </div>
                    <div className="text-[13px] font-semibold text-ink leading-snug line-clamp-2">
                      {hit.document.title}
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-muted">
                      <span>
                        {hit.document.org} · {hit.document.work_mode}
                      </span>
                      <span className="tabular-mono">
                        cos {hit.semantic_score.toFixed(2)} · lex {hit.lexical_score.toFixed(2)}
                      </span>
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
