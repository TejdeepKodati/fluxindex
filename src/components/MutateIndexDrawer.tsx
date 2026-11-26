import { useEffect, useState } from "react";
import { Activity, Check, Plus, RotateCcw, Trash2, X } from "lucide-react";
import type {
  DocCategory,
  DocumentRecord,
  IndexEventRecord,
  MutateIndexRequest,
  MutateIndexResponse,
  SeniorityLevel,
  WorkMode,
} from "../types";

interface MutateIndexDrawerProps {
  open: boolean;
  onClose: () => void;
  prefillDoc: DocumentRecord | null;
  events: IndexEventRecord[];
  onMutate: (req: MutateIndexRequest) => Promise<MutateIndexResponse>;
  onQueryShortcut: (q: string) => void;
}

const DOMAINS = [
  "Backend Systems",
  "AI/ML Infrastructure",
  "Data & Search",
  "Frontend Engineering",
  "Security",
  "DevTools",
  "Cloud/Infra",
];

export function MutateIndexDrawer({
  open,
  onClose,
  prefillDoc,
  events,
  onMutate,
  onQueryShortcut,
}: MutateIndexDrawerProps) {
  const [tab, setTab] = useState<"upsert" | "tombstone" | "events">("upsert");
  const [docId, setDocId] = useState("");
  const [title, setTitle] = useState("");
  const [org, setOrg] = useState("VergeSearch");
  const [domain, setDomain] = useState("Data & Search");
  const [category, setCategory] = useState<DocCategory>("role");
  const [workMode, setWorkMode] = useState<WorkMode>("remote");
  const [seniority, setSeniority] = useState<SeniorityLevel>("junior");
  const [location, setLocation] = useState("Remote / Global");
  const [compUsd, setCompUsd] = useState(145000);
  const [compBand, setCompBand] = useState("$135k - $155k");
  const [skillsCsv, setSkillsCsv] = useState("rust, fts5, vector, rrf, search");
  const [description, setDescription] = useState("");

  const [tombstoneId, setTombstoneId] = useState("fx-0001");
  const [submitting, setSubmitting] = useState(false);
  const [feedbackBanner, setFeedbackBanner] = useState<MutateIndexResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (prefillDoc) {
      setTab("upsert");
      setDocId(prefillDoc.id);
      setTitle(prefillDoc.title);
      setOrg(prefillDoc.org);
      setDomain(prefillDoc.domain);
      setCategory(prefillDoc.category);
      setWorkMode(prefillDoc.work_mode);
      setSeniority(prefillDoc.seniority);
      setLocation(prefillDoc.location);
      setCompUsd(prefillDoc.compensation_usd);
      setCompBand(prefillDoc.compensation_band);
      setSkillsCsv(prefillDoc.skills.join(", "));
      setDescription(prefillDoc.description);
      setTombstoneId(prefillDoc.id);
    }
  }, [prefillDoc]);

  if (!open) return null;

  const loadSamplePayload = () => {
    const suffix = Math.floor(100 + Math.random() * 899);
    setDocId("");
    setTitle(`Incremental Vector Segment Compactor Engineer #${suffix}`);
    setOrg("QuarryDB Labs");
    setDomain("Data & Search");
    setCategory("role");
    setWorkMode("remote");
    setSeniority("junior");
    setLocation("Remote / Global");
    setCompUsd(152000);
    setCompBand("$142k - $162k");
    setSkillsCsv("rust, sqlite, fts5, hnsw, rrf, mmr");
    setDescription(
      "Architect sub-millisecond incremental index upserts, live HNSW delta segments, and deterministic Rocchio preference re-ranking."
    );
    setErrorMsg(null);
  };

  const submitUpsert = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSubmitting(true);
    try {
      const skills = skillsCsv
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      const res = await onMutate({
        action: "upsert",
        doc_id: docId.trim() || undefined,
        document: {
          id: docId.trim() || undefined,
          title: title.trim(),
          org: org.trim(),
          domain,
          category,
          location: location.trim(),
          work_mode: workMode,
          seniority,
          compensation_usd: Number(compUsd) || 120000,
          compensation_band: compBand.trim() || "$120k",
          skills,
          description: description.trim(),
          created_hours_ago: 0.05,
        },
      });
      setFeedbackBanner(res);
      setDocId(res.doc_id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Mutation failed");
    } finally {
      setSubmitting(false);
    }
  };

  const submitTombstone = async (action: "expire" | "restore") => {
    if (!tombstoneId.trim()) return;
    setErrorMsg(null);
    setSubmitting(true);
    try {
      const res = await onMutate({
        action,
        doc_id: tombstoneId.trim(),
      });
      setFeedbackBanner(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Tombstone update failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label="Live Incremental Index Mutation Drawer"
    >
      <div
        className="fixed inset-0 bg-ink/40"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="relative z-10 w-full max-w-[500px] h-full bg-surface border-l border-hairline flex flex-col shadow-2xl">
        {/* Header */}
        <div className="px-4 py-3 border-b border-hairline flex items-center justify-between bg-inset/60">
          <div>
            <h2 className="text-[15px] font-bold text-ink tracking-heading">
              Incremental Index Mutator
            </h2>
            <p className="text-[12px] text-muted">
              Update FTS5 + 1x256d NumPy row in place without re-indexing the catalog.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close mutation drawer"
            className="p-1.5 rounded border border-hairline bg-surface text-muted hover:text-ink"
          >
            <X className="w-4 h-4" strokeWidth={2} />
          </button>
        </div>

        {/* Mode Tabs */}
        <div className="px-4 pt-2.5 border-b border-hairline flex gap-4 bg-surface text-[12.5px] font-medium">
          {(
            [
              { id: "upsert", label: "Upsert Document" },
              { id: "tombstone", label: "Expire / Restore" },
              { id: "events", label: `Event Log (${events.length})` },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`pb-2.5 border-b-2 transition-colors ${
                tab === t.id
                  ? "border-cobalt text-cobalt"
                  : "border-transparent text-muted hover:text-ink"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Status Banner */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {feedbackBanner && (
            <div className="p-3 rounded border border-[#99F6E4] bg-[#F0FDFA] text-[#115E59] text-[12px] space-y-1">
              <div className="flex items-center justify-between font-semibold">
                <span className="inline-flex items-center gap-1.5">
                  <Check className="w-4 h-4" strokeWidth={2} />
                  {feedbackBanner.action.toUpperCase()} committed ({feedbackBanner.doc_id})
                </span>
                <span className="tabular-mono">
                  gen #{feedbackBanner.index_generation} · {feedbackBanner.mutation_latency_ms}ms
                </span>
              </div>
              <div className="tabular-mono text-[11px]">
                Re-indexed rows: {feedbackBanner.reindexed_docs} · Active:{" "}
                {feedbackBanner.active_docs} · Expired: {feedbackBanner.expired_docs}
              </div>
              {feedbackBanner.action !== "expire" && (
                <button
                  type="button"
                  onClick={() => {
                    onQueryShortcut(feedbackBanner.document.title.split(" ").slice(0, 3).join(" "));
                    onClose();
                  }}
                  className="mt-1 underline font-medium text-[#0F766E] hover:text-cobalt"
                >
                  Search this record immediately
                </button>
              )}
            </div>
          )}

          {errorMsg && (
            <div className="p-3 rounded border border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239] text-[12px]">
              {errorMsg}
            </div>
          )}

          {tab === "upsert" && (
            <form onSubmit={submitUpsert} className="space-y-3 text-[12.5px]">
              <div className="flex items-center justify-between">
                <span className="text-[12px] text-muted">
                  Leave ID blank to insert a new record, or specify an existing ID (e.g. fx-0001) to update in place.
                </span>
                <button
                  type="button"
                  onClick={loadSamplePayload}
                  className="shrink-0 px-2 py-1 rounded border border-hairline bg-inset hover:border-cobalt text-[11.5px] font-medium text-cobalt"
                >
                  Load Sample
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Document ID (optional)
                  </label>
                  <input
                    type="text"
                    value={docId}
                    onChange={(e) => setDocId(e.target.value)}
                    placeholder="Auto (e.g. fx-1201)"
                    className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink tabular-mono text-[12px]"
                  />
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Organization
                  </label>
                  <input
                    type="text"
                    required
                    value={org}
                    onChange={(e) => setOrg(e.target.value)}
                    className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11.5px] font-medium text-muted mb-1">
                  Title
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Incremental Vector Search Architect"
                  className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink text-[12px]"
                />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Domain
                  </label>
                  <select
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    className="w-full h-8 px-2 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  >
                    {DOMAINS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Category
                  </label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value as DocCategory)}
                    className="w-full h-8 px-2 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  >
                    <option value="role">role</option>
                    <option value="fellowship">fellowship</option>
                    <option value="bounty">bounty</option>
                    <option value="project">project</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Work Mode
                  </label>
                  <select
                    value={workMode}
                    onChange={(e) => setWorkMode(e.target.value as WorkMode)}
                    className="w-full h-8 px-2 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  >
                    <option value="remote">remote</option>
                    <option value="hybrid">hybrid</option>
                    <option value="onsite">onsite</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Seniority
                  </label>
                  <select
                    value={seniority}
                    onChange={(e) => setSeniority(e.target.value as SeniorityLevel)}
                    className="w-full h-8 px-2 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  >
                    <option value="intern">intern</option>
                    <option value="junior">junior</option>
                    <option value="mid">mid</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Location
                  </label>
                  <input
                    type="text"
                    required
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink text-[12px]"
                  />
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Comp Band
                  </label>
                  <input
                    type="text"
                    required
                    value={compBand}
                    onChange={(e) => setCompBand(e.target.value)}
                    className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink tabular-mono text-[12px]"
                  />
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-muted mb-1">
                    Comp USD
                  </label>
                  <input
                    type="number"
                    required
                    min={0}
                    value={compUsd}
                    onChange={(e) => setCompUsd(Number(e.target.value))}
                    className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink tabular-mono text-[12px]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11.5px] font-medium text-muted mb-1">
                  Skills (comma-separated)
                </label>
                <input
                  type="text"
                  value={skillsCsv}
                  onChange={(e) => setSkillsCsv(e.target.value)}
                  className="w-full h-8 px-2.5 rounded border border-hairline bg-canvas text-ink tabular-mono text-[12px]"
                />
              </div>

              <div>
                <label className="block text-[11.5px] font-medium text-muted mb-1">
                  Description
                </label>
                <textarea
                  required
                  rows={3}
                  minLength={8}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Technical requirements and systems architecture scope..."
                  className="w-full p-2.5 rounded border border-hairline bg-canvas text-ink text-[12px]"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full h-9 inline-flex items-center justify-center gap-1.5 rounded bg-cobalt hover:bg-[#1E40AF] text-white font-medium text-[13px] transition-colors"
              >
                <Plus className="w-4 h-4" strokeWidth={2} />
                <span>{submitting ? "Updating Index..." : "Commit Incremental Upsert"}</span>
              </button>
            </form>
          )}

          {tab === "tombstone" && (
            <div className="space-y-3 text-[12.5px]">
              <p className="text-muted">
                Tombstoning immediately excludes a record from active retrieval without rebuilding the 256d NumPy matrix. Restoring reactivates it immediately.
              </p>
              <div>
                <label className="block text-[11.5px] font-medium text-muted mb-1">
                  Target Document ID
                </label>
                <input
                  type="text"
                  value={tombstoneId}
                  onChange={(e) => setTombstoneId(e.target.value)}
                  placeholder="e.g. fx-0001 or fx-0011"
                  className="w-full h-9 px-3 rounded border border-hairline bg-canvas text-ink tabular-mono text-[12.5px]"
                />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => submitTombstone("expire")}
                  className="h-9 inline-flex items-center justify-center gap-1.5 rounded border border-[#FECDD3] bg-[#FFF1F2] hover:bg-crimson text-[#9F1239] hover:text-white font-medium transition-colors"
                >
                  <Trash2 className="w-4 h-4" strokeWidth={1.9} />
                  <span>Expire Tombstone</span>
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => submitTombstone("restore")}
                  className="h-9 inline-flex items-center justify-center gap-1.5 rounded border border-teal bg-teal hover:bg-[#0D5F59] text-white font-medium transition-colors"
                >
                  <RotateCcw className="w-4 h-4" strokeWidth={1.9} />
                  <span>Restore Active</span>
                </button>
              </div>
            </div>
          )}

          {tab === "events" && (
            <div className="border border-hairline rounded divide-y divide-hairline">
              {events.length === 0 ? (
                <div className="p-4 text-[12px] text-muted">No mutation events logged yet.</div>
              ) : (
                events.map((ev) => (
                  <div key={ev.event_id} className="p-3 space-y-1 text-[12px]">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <Activity className="w-3.5 h-3.5 text-cobalt" strokeWidth={1.9} />
                        <span className="tabular-mono font-semibold text-ink">
                          gen #{ev.generation}
                        </span>
                        <span
                          className={`tabular-mono text-[10.5px] uppercase px-1.5 py-0.5 rounded border font-semibold ${
                            ev.event_type === "expire"
                              ? "border-[#FECDD3] bg-[#FFF1F2] text-[#9F1239]"
                              : ev.event_type === "upsert" || ev.event_type === "restore"
                              ? "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59]"
                              : "border-hairline bg-inset text-muted"
                          }`}
                        >
                          {ev.event_type}
                        </span>
                      </div>
                      <span className="tabular-mono text-[11px] text-muted">
                        {ev.doc_id}
                      </span>
                    </div>
                    <div className="font-medium text-ink">{ev.doc_title}</div>
                    <div className="tabular-mono text-[11px] text-muted">{ev.detail}</div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
