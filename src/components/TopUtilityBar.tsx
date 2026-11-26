import { Layers } from "lucide-react";

interface TopUtilityBarProps {
  activeDocs: number;
  expiredDocs: number;
  generation: number;
  embedderMode: string;
}

export function TopUtilityBar({
  activeDocs,
  expiredDocs,
  generation,
  embedderMode,
}: TopUtilityBarProps) {
  const shortEmbedder = embedderMode.startsWith("Live API")
    ? embedderMode.replace("Live API Embeddings ", "Live ")
    : "Local 256d";

  return (
    <header className="sticky top-0 z-30 h-[52px] w-full bg-surface border-b border-hairline">
      <div className="max-w-[1440px] mx-auto h-full px-3 sm:px-5 flex items-center justify-between gap-2">
        {/* Left: Brand Title */}
        <div className="flex items-center gap-2 min-w-0 shrink-0">
          <span
            className="inline-flex items-center justify-center w-7 h-7 rounded border border-hairline bg-inset text-cobalt shrink-0"
            aria-hidden="true"
          >
            <Layers className="w-4 h-4" strokeWidth={1.85} />
          </span>
          <div className="flex items-baseline gap-2">
            <span className="font-bold text-[15px] sm:text-[16px] tracking-heading text-ink">
              FluxIndex
            </span>
            <span className="hidden sm:inline-block tabular-mono text-[11px] font-medium text-muted border border-hairline bg-canvas px-1.5 py-0.5 rounded">
              HYBRID IR
            </span>
          </div>
        </div>

        {/* Center: Live Index Generation & Count Telemetry (Desktop/Tablet) */}
        <div
          className="hidden md:flex items-center gap-2.5 px-3 py-1 rounded border border-hairline bg-canvas tabular-mono text-[12px] text-muted"
          aria-live="polite"
        >
          <span className="inline-flex items-center gap-1.5 text-ink font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-teal" aria-hidden="true" />
            {activeDocs.toLocaleString()} active
          </span>
          <span className="text-hairline" aria-hidden="true">|</span>
          <span>{expiredDocs} expired</span>
          <span className="text-hairline" aria-hidden="true">|</span>
          <span className="text-cobalt font-medium">gen #{generation}</span>
          <span className="text-hairline" aria-hidden="true">|</span>
          <span>{shortEmbedder}</span>
        </div>

        {/* Right: Required Credit Link */}
        <a
          href="https://github.com/TejdeepKodati/fluxindex"
          target="_blank"
          rel="noopener noreferrer"
          className="tabular-mono shrink-0 text-[11.5px] sm:text-[12px] font-medium text-muted hover:text-cobalt border border-hairline hover:border-cobalt bg-canvas px-2.5 py-1 rounded transition-colors whitespace-nowrap"
        >
          {"made with \u2665 by Tejdeep"}
        </a>
      </div>
    </header>
  );
}
