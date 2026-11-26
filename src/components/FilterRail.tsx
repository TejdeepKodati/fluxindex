import { useState } from "react";
import { Plus, RotateCcw, SlidersHorizontal, X } from "lucide-react";
import type {
  ProfileResponse,
  SearchWeights,
  SeniorityLevel,
  WorkMode,
} from "../types";

const DOMAINS = [
  "Backend Systems",
  "AI/ML Infrastructure",
  "Data & Search",
  "Frontend Engineering",
  "Security",
  "DevTools",
  "Cloud/Infra",
];

interface FilterRailProps {
  profile: ProfileResponse | null;
  onUpdateSkills: (skills: string[]) => void;
  workModes: WorkMode[];
  onToggleWorkMode: (wm: WorkMode) => void;
  seniorities: SeniorityLevel[];
  onToggleSeniority: (s: SeniorityLevel) => void;
  domains: string[];
  onToggleDomain: (d: string) => void;
  minComp: number;
  onMinCompChange: (val: number) => void;
  excludedText: string;
  onExcludedTextChange: (txt: string) => void;
  includeExpired: boolean;
  onIncludeExpiredChange: (val: boolean) => void;
  weights: SearchWeights;
  onWeightsChange: (w: SearchWeights) => void;
  useMmr: boolean;
  mmrLambda: number;
  onMmrLambdaChange: (val: number) => void;
  onResetAll: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function FilterRail({
  profile,
  onUpdateSkills,
  workModes,
  onToggleWorkMode,
  seniorities,
  onToggleSeniority,
  domains,
  onToggleDomain,
  minComp,
  onMinCompChange,
  excludedText,
  onExcludedTextChange,
  includeExpired,
  onIncludeExpiredChange,
  weights,
  onWeightsChange,
  useMmr,
  mmrLambda,
  onMmrLambdaChange,
  onResetAll,
  mobileOpen,
  onCloseMobile,
}: FilterRailProps) {
  const [skillInput, setSkillInput] = useState("");
  const skills = profile?.skills ?? [];

  const addSkill = () => {
    const clean = skillInput.trim().toLowerCase();
    if (!clean) return;
    if (!skills.includes(clean)) {
      onUpdateSkills([...skills, clean]);
    }
    setSkillInput("");
  };

  const removeSkill = (target: string) => {
    onUpdateSkills(skills.filter((s) => s !== target));
  };

  const railContent = (
    <div className="divide-y divide-hairline text-[13px]">
      {/* Header */}
      <div className="px-4 py-3 flex items-center justify-between bg-surface">
        <div className="flex items-center gap-2 font-semibold text-ink tracking-heading">
          <SlidersHorizontal className="w-4 h-4 text-cobalt" strokeWidth={1.85} />
          <span>Constraints & Weights</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onResetAll}
            title="Reset all filters and weights"
            className="inline-flex items-center gap-1 text-[11.5px] font-medium text-muted hover:text-cobalt px-1.5 py-0.5 rounded hover:bg-inset"
          >
            <RotateCcw className="w-3 h-3" strokeWidth={2} />
            <span>Reset</span>
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close constraints drawer"
            className="min-[900px]:hidden p-1 rounded text-muted hover:text-ink hover:bg-inset"
          >
            <X className="w-4 h-4" strokeWidth={2} />
          </button>
        </div>
      </div>

      {/* Section 1: User Profile Skills + Rocchio Centroid */}
      <div className="p-4 space-y-2.5 bg-surface">
        <div className="flex items-center justify-between">
          <span className="text-[12px] font-semibold text-ink">
            Profile Skills Vector
          </span>
          <span
            className={`tabular-mono text-[10.5px] px-1.5 py-0.5 rounded border ${
              profile?.centroid_active
                ? "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59] font-medium"
                : "border-hairline bg-canvas text-muted"
            }`}
          >
            {profile?.centroid_active
              ? `Rocchio (${profile.saved_ids.length}+ / ${profile.dismissed_ids.length}-)`
              : "Rocchio idle"}
          </span>
        </div>

        <div className="flex gap-1.5">
          <input
            type="text"
            value={skillInput}
            onChange={(e) => setSkillInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addSkill();
              }
            }}
            aria-label="Add target skill"
            placeholder="Add skill (e.g. ebpf)"
            className="flex-1 min-w-0 h-8 px-2.5 rounded border border-hairline bg-canvas focus:bg-surface text-[12px] text-ink"
          />
          <button
            type="button"
            onClick={addSkill}
            aria-label="Add skill tag"
            className="h-8 px-2.5 rounded border border-hairline bg-inset hover:bg-cobalt hover:text-white hover:border-cobalt text-ink transition-colors"
          >
            <Plus className="w-3.5 h-3.5" strokeWidth={2} />
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {skills.length === 0 ? (
            <span className="text-[11.5px] text-muted">
              No profile skills set. Save results to steer the Rocchio centroid.
            </span>
          ) : (
            skills.map((skill) => (
              <span
                key={skill}
                className="inline-flex items-center gap-1 tabular-mono text-[11px] px-2 py-0.5 rounded border border-[#BFDBFE] bg-[#EFF6FF] text-[#1E3A8A]"
              >
                {skill}
                <button
                  type="button"
                  onClick={() => removeSkill(skill)}
                  aria-label={`Remove skill ${skill}`}
                  className="hover:text-crimson"
                >
                  <X className="w-3 h-3" strokeWidth={2} />
                </button>
              </span>
            ))
          )}
        </div>
      </div>

      {/* Section 2: Hard SQL Constraints */}
      <div className="p-4 space-y-3 bg-canvas/70">
        <div className="text-[12px] font-semibold text-ink">
          Hard SQL Constraints
        </div>

        {/* Work Mode */}
        <div className="space-y-1.5">
          <span className="text-[11.5px] font-medium text-muted block">
            Work Mode
          </span>
          <div className="grid grid-cols-3 gap-1.5">
            {(["remote", "hybrid", "onsite"] as WorkMode[]).map((wm) => {
              const active = workModes.includes(wm);
              return (
                <button
                  key={wm}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onToggleWorkMode(wm)}
                  className={`py-1 rounded border text-[11.5px] font-medium capitalize transition-colors ${
                    active
                      ? "border-cobalt bg-cobalt text-white"
                      : "border-hairline bg-surface text-muted hover:text-ink"
                  }`}
                >
                  {wm}
                </button>
              );
            })}
          </div>
        </div>

        {/* Seniority */}
        <div className="space-y-1.5">
          <span className="text-[11.5px] font-medium text-muted block">
            Seniority Band
          </span>
          <div className="grid grid-cols-3 gap-1.5">
            {(["intern", "junior", "mid"] as SeniorityLevel[]).map((sen) => {
              const active = seniorities.includes(sen);
              return (
                <button
                  key={sen}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onToggleSeniority(sen)}
                  className={`py-1 rounded border text-[11.5px] font-medium capitalize transition-colors ${
                    active
                      ? "border-cobalt bg-cobalt text-white"
                      : "border-hairline bg-surface text-muted hover:text-ink"
                  }`}
                >
                  {sen}
                </button>
              );
            })}
          </div>
        </div>

        {/* Min Comp */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[11.5px]">
            <label htmlFor="min-comp-range" className="font-medium text-muted">
              Min Compensation
            </label>
            <span className="tabular-mono font-medium text-ink">
              {minComp === 0 ? "Any" : `$${(minComp / 1000).toFixed(0)}k+`}
            </span>
          </div>
          <input
            id="min-comp-range"
            type="range"
            min={0}
            max={180000}
            step={10000}
            value={minComp}
            onChange={(e) => onMinCompChange(Number(e.target.value))}
            className="fx-slider"
          />
        </div>

        {/* Excluded Keywords */}
        <div className="space-y-1">
          <label
            htmlFor="excluded-kw-input"
            className="text-[11.5px] font-medium text-muted block"
          >
            Exclude Keywords (comma-separated)
          </label>
          <input
            id="excluded-kw-input"
            type="text"
            value={excludedText}
            onChange={(e) => onExcludedTextChange(e.target.value)}
            placeholder="e.g. java, cuda"
            className="w-full h-8 px-2.5 rounded border border-hairline bg-surface text-[12px] text-ink"
          />
        </div>

        {/* Domain Filter */}
        <div className="space-y-1.5">
          <span className="text-[11.5px] font-medium text-muted block">
            Technical Domain
          </span>
          <div className="flex flex-wrap gap-1">
            {DOMAINS.map((dom) => {
              const active = domains.includes(dom);
              return (
                <button
                  key={dom}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onToggleDomain(dom)}
                  className={`px-2 py-0.5 rounded border text-[11px] transition-colors ${
                    active
                      ? "border-cobalt bg-[#EFF6FF] text-[#1E3A8A] font-medium"
                      : "border-hairline bg-surface text-muted hover:text-ink"
                  }`}
                >
                  {dom}
                </button>
              );
            })}
          </div>
        </div>

        {/* Include Expired Tombstones */}
        <label className="flex items-center gap-2 pt-1 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={includeExpired}
            onChange={(e) => onIncludeExpiredChange(e.target.checked)}
            className="w-4 h-4 rounded border-hairline text-crimson focus:ring-cobalt"
          />
          <span className="text-[12px] text-ink">
            Include expired tombstones
          </span>
        </label>
      </div>

      {/* Section 3: Fusion & Personalization Weight Sliders */}
      <div className="p-4 space-y-3 bg-surface">
        <div className="text-[12px] font-semibold text-ink">
          Fusion & Re-Ranking Weights
        </div>

        {(
          [
            { key: "w_semantic", label: "Dense Semantic (256d)", color: "text-teal" },
            { key: "w_lexical", label: "Lexical BM25 (FTS5)", color: "text-cobalt" },
            { key: "w_freshness", label: "Freshness Decay", color: "text-amber" },
            { key: "w_profile", label: "Personalization (Rocchio)", color: "text-teal" },
          ] as const
        ).map((item) => (
          <div key={item.key} className="space-y-1">
            <div className="flex items-center justify-between text-[11.5px]">
              <label htmlFor={`slider-${item.key}`} className="font-medium text-muted">
                {item.label}
              </label>
              <span className={`tabular-mono font-semibold ${item.color}`}>
                {weights[item.key].toFixed(2)}
              </span>
            </div>
            <input
              id={`slider-${item.key}`}
              type="range"
              min={0}
              max={1.5}
              step={0.05}
              value={weights[item.key]}
              onChange={(e) =>
                onWeightsChange({
                  ...weights,
                  [item.key]: Number(e.target.value),
                })
              }
              className="fx-slider"
            />
          </div>
        ))}

        {useMmr && (
          <div className="space-y-1 pt-2 border-t border-hairline">
            <div className="flex items-center justify-between text-[11.5px]">
              <label htmlFor="slider-mmr-lambda" className="font-medium text-muted">
                MMR Relevance vs Diversity (λ)
              </label>
              <span className="tabular-mono font-semibold text-teal">
                {mmrLambda.toFixed(2)}
              </span>
            </div>
            <input
              id="slider-mmr-lambda"
              type="range"
              min={0.2}
              max={1.0}
              step={0.05}
              value={mmrLambda}
              onChange={(e) => onMmrLambdaChange(Number(e.target.value))}
              className="fx-slider"
            />
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Static 280px Rail */}
      <aside
        aria-label="Search constraints and weights"
        className="hidden min-[900px]:block w-[280px] shrink-0 border-r border-hairline bg-surface"
      >
        {railContent}
      </aside>

      {/* Mobile Accessible Filter Drawer (<900px) */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 min-[900px]:hidden flex"
          role="dialog"
          aria-modal="true"
          aria-label="Search constraints and personalization weights"
        >
          <div
            className="fixed inset-0 bg-ink/35"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-[320px] h-full bg-surface border-r border-hairline overflow-y-auto shadow-xl">
            {railContent}
          </div>
        </div>
      )}
    </>
  );
}
