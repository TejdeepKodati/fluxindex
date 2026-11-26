import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  fetchIndexStats,
  fetchProfile,
  mutateIndex,
  runCompare,
  runSearch,
  sendFeedback,
  updateProfile,
} from "./api";
import { CommandSearchBar } from "./components/CommandSearchBar";
import { CompareModesView } from "./components/CompareModesView";
import { FilterRail } from "./components/FilterRail";
import { MutateIndexDrawer } from "./components/MutateIndexDrawer";
import { RankedResultStream } from "./components/RankedResultStream";
import { ScoreBreakdownDrawer } from "./components/ScoreBreakdownDrawer";
import { TopUtilityBar } from "./components/TopUtilityBar";
import type {
  ByokSettings,
  CompareResponse,
  DocumentRecord,
  FeedbackAction,
  IndexEventRecord,
  MutateIndexRequest,
  ProfileResponse,
  RankedSearchHit,
  RetrievalMode,
  SearchRequest,
  SearchResponse,
  SearchWeights,
  SeniorityLevel,
  WorkMode,
} from "./types";

const DEFAULT_WEIGHTS: SearchWeights = {
  w_semantic: 0.42,
  w_lexical: 0.33,
  w_freshness: 0.12,
  w_profile: 0.13,
};

export default function App() {
  const [query, setQuery] = useState("rust raft distributed wal");
  const [mode, setMode] = useState<RetrievalMode>("hybrid");
  const [useMmr, setUseMmr] = useState(false);
  const [mmrLambda, setMmrLambda] = useState(0.65);
  const [viewMode, setViewMode] = useState<"stream" | "compare">("stream");

  // Hard SQL constraints
  const [workModes, setWorkModes] = useState<WorkMode[]>([]);
  const [seniorities, setSeniorities] = useState<SeniorityLevel[]>([]);
  const [domains, setDomains] = useState<string[]>([]);
  const [minComp, setMinComp] = useState(0);
  const [excludedText, setExcludedText] = useState("");
  const [includeExpired, setIncludeExpired] = useState(false);

  // Fusion & personalization weights
  const [weights, setWeights] = useState<SearchWeights>(DEFAULT_WEIGHTS);
  const [byok, setByok] = useState<ByokSettings>({ provider: "local", apiKey: "" });

  // Index & profile state
  const [profile, setProfile] = useState<ProfileResponse | null>(null);
  const [searchData, setSearchData] = useState<SearchResponse | null>(null);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [recentEvents, setRecentEvents] = useState<IndexEventRecord[]>([]);
  const [generation, setGeneration] = useState(1);
  const [activeDocs, setActiveDocs] = useState(1150);
  const [expiredDocs, setExpiredDocs] = useState(50);
  const [embedderMode, setEmbedderMode] = useState("Local Semantic Vectorizer 256d");

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Drawers & selection
  const [selectedHit, setSelectedHit] = useState<RankedSearchHit | null>(null);
  const [mutateOpen, setMutateOpen] = useState(false);
  const [prefillDoc, setPrefillDoc] = useState<DocumentRecord | null>(null);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [mutatingId, setMutatingId] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const excludedKeywords = useMemo(
    () =>
      excludedText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    [excludedText]
  );

  const activeFilterCount = useMemo(() => {
    return (
      workModes.length +
      seniorities.length +
      domains.length +
      (minComp > 0 ? 1 : 0) +
      excludedKeywords.length +
      (includeExpired ? 1 : 0)
    );
  }, [workModes, seniorities, domains, minComp, excludedKeywords, includeExpired]);

  const buildSearchPayload = useCallback(
    (): SearchRequest => ({
      query,
      mode,
      top_k: 24,
      work_modes: workModes,
      seniorities,
      domains,
      min_comp: minComp,
      excluded_keywords: excludedKeywords,
      include_expired: includeExpired,
      use_mmr: useMmr,
      mmr_lambda: mmrLambda,
      half_life_hours: 168,
      weights,
      profile_id: "default",
    }),
    [
      query,
      mode,
      workModes,
      seniorities,
      domains,
      minComp,
      excludedKeywords,
      includeExpired,
      useMmr,
      mmrLambda,
      weights,
    ]
  );

  const refreshStatsAndProfile = useCallback(async () => {
    try {
      const [stats, prof] = await Promise.all([
        fetchIndexStats(byok),
        fetchProfile(),
      ]);
      setGeneration(stats.index_generation);
      setActiveDocs(stats.active_docs);
      setExpiredDocs(stats.expired_docs);
      setEmbedderMode(stats.embedder_mode);
      setRecentEvents(stats.recent_events);
      setProfile(prof);
    } catch {
      // handled cleanly by active search view
    }
  }, [byok]);

  useEffect(() => {
    void refreshStatsAndProfile();
  }, [refreshStatsAndProfile]);

  const executeRetrieval = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoading(true);
    setError(null);

    const payload = buildSearchPayload();
    try {
      if (viewMode === "compare") {
        const comp = await runCompare(payload, byok, controller.signal);
        setCompareData(comp);
        setGeneration(comp.index_generation);
        setEmbedderMode(comp.embedder_mode);
      } else {
        const res = await runSearch(payload, byok, controller.signal);
        setSearchData(res);
        setGeneration(res.index_generation);
        setActiveDocs(res.active_docs);
        setExpiredDocs(res.expired_docs);
        setEmbedderMode(res.embedder_mode);
        setSelectedHit((prev) => {
          if (!prev) return null;
          return res.results.find((r) => r.document.id === prev.document.id) ?? null;
        });
      }
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to execute search");
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false);
      }
    }
  }, [buildSearchPayload, viewMode, byok]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void executeRetrieval();
    }, 120);
    return () => window.clearTimeout(timer);
  }, [executeRetrieval]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (mutateOpen) setMutateOpen(false);
        else if (mobileFiltersOpen) setMobileFiltersOpen(false);
        else if (selectedHit) setSelectedHit(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mutateOpen, mobileFiltersOpen, selectedHit]);

  const handleUpdateSkills = async (nextSkills: string[]) => {
    try {
      const updated = await updateProfile(
        nextSkills,
        profile?.preferred_work_mode ?? null
      );
      setProfile(updated);
      void executeRetrieval();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update skills");
    }
  };

  const handleFeedback = async (docId: string, action: FeedbackAction) => {
    try {
      const updated = await sendFeedback(docId, action);
      setProfile(updated);
      void executeRetrieval();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save feedback");
    }
  };

  const handleMutate = async (req: MutateIndexRequest) => {
    const res = await mutateIndex(req);
    setGeneration(res.index_generation);
    setActiveDocs(res.active_docs);
    setExpiredDocs(res.expired_docs);
    await refreshStatsAndProfile();
    await executeRetrieval();
    return res;
  };

  const handleExpireOrRestore = async (
    docId: string,
    action: "expire" | "restore"
  ) => {
    setMutatingId(docId);
    try {
      await handleMutate({ action, doc_id: docId });
    } finally {
      setMutatingId(null);
    }
  };

  const handleResetAll = () => {
    setWorkModes([]);
    setSeniorities([]);
    setDomains([]);
    setMinComp(0);
    setExcludedText("");
    setIncludeExpired(false);
    setWeights(DEFAULT_WEIGHTS);
    setUseMmr(false);
    setMmrLambda(0.65);
  };

  const toggleWorkMode = (wm: WorkMode) => {
    setWorkModes((prev) =>
      prev.includes(wm) ? prev.filter((x) => x !== wm) : [...prev, wm]
    );
  };

  const toggleSeniority = (sen: SeniorityLevel) => {
    setSeniorities((prev) =>
      prev.includes(sen) ? prev.filter((x) => x !== sen) : [...prev, sen]
    );
  };

  const toggleDomain = (dom: string) => {
    setDomains((prev) =>
      prev.includes(dom) ? prev.filter((x) => x !== dom) : [...prev, dom]
    );
  };

  const handleSelectCompareDoc = (docId: string) => {
    setViewMode("stream");
    const found = searchData?.results.find((r) => r.document.id === docId) ?? null;
    if (found) setSelectedHit(found);
  };

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      <TopUtilityBar
        activeDocs={activeDocs}
        expiredDocs={expiredDocs}
        generation={generation}
        embedderMode={embedderMode}
      />

      <CommandSearchBar
        query={query}
        onQueryChange={setQuery}
        mode={mode}
        onModeChange={setMode}
        useMmr={useMmr}
        onToggleMmr={() => setUseMmr((v) => !v)}
        mmrLambda={mmrLambda}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
        onOpenMutate={() => {
          setPrefillDoc(null);
          setMutateOpen(true);
        }}
        onOpenMobileFilters={() => setMobileFiltersOpen(true)}
        activeFilterCount={activeFilterCount}
        latencyMs={
          viewMode === "compare"
            ? compareData?.latency_ms ?? null
            : searchData?.latency_ms ?? null
        }
        totalCandidates={searchData?.total_candidates ?? activeDocs}
        activeDocs={activeDocs}
        generation={generation}
        embedderMode={embedderMode}
        embedderNote={searchData?.embedder_note}
        isLoading={isLoading}
        byok={byok}
        onByokChange={setByok}
      />

      <main className="flex-1 max-w-[1440px] w-full mx-auto flex items-stretch">
        <FilterRail
          profile={profile}
          onUpdateSkills={handleUpdateSkills}
          workModes={workModes}
          onToggleWorkMode={toggleWorkMode}
          seniorities={seniorities}
          onToggleSeniority={toggleSeniority}
          domains={domains}
          onToggleDomain={toggleDomain}
          minComp={minComp}
          onMinCompChange={setMinComp}
          excludedText={excludedText}
          onExcludedTextChange={setExcludedText}
          includeExpired={includeExpired}
          onIncludeExpiredChange={setIncludeExpired}
          weights={weights}
          onWeightsChange={setWeights}
          useMmr={useMmr}
          mmrLambda={mmrLambda}
          onMmrLambdaChange={setMmrLambda}
          onResetAll={handleResetAll}
          mobileOpen={mobileFiltersOpen}
          onCloseMobile={() => setMobileFiltersOpen(false)}
        />

        <div className="flex-1 min-w-0 p-3 sm:p-5 flex gap-4 items-start">
          <div className="flex-1 min-w-0 space-y-3">
            {viewMode === "compare" ? (
              <CompareModesView
                data={compareData}
                isLoading={isLoading}
                onSelectDocId={handleSelectCompareDoc}
              />
            ) : (
              <RankedResultStream
                hits={searchData?.results ?? []}
                selectedDocId={selectedHit?.document.id ?? null}
                onSelectHit={(hit) => setSelectedHit(hit)}
                onFeedback={handleFeedback}
                mode={mode}
                isLoading={isLoading}
                error={error}
                onResetFilters={handleResetAll}
              />
            )}
          </div>

          {viewMode === "stream" && (
            <ScoreBreakdownDrawer
              hit={selectedHit}
              onClose={() => setSelectedHit(null)}
              onFeedback={handleFeedback}
              onExpireOrRestore={handleExpireOrRestore}
              onEditDocument={(doc) => {
                setPrefillDoc(doc);
                setMutateOpen(true);
              }}
              mutatingId={mutatingId}
            />
          )}
        </div>
      </main>

      <MutateIndexDrawer
        open={mutateOpen}
        onClose={() => setMutateOpen(false)}
        prefillDoc={prefillDoc}
        events={recentEvents}
        onMutate={handleMutate}
        onQueryShortcut={(q) => setQuery(q)}
      />
    </div>
  );
}
