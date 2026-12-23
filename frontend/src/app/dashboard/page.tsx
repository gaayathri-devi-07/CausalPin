"use client";

import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDownRight,
  ArrowRight,
  BadgeCheck,
  CircleAlert,
  Clock3,
  Filter,
  LoaderCircle,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { api, type InvestigationListItem, type Scenario } from "@/lib/api";
import { useSessionUser } from "@/lib/use-session-user";

function DashboardContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const user = useSessionUser();
  const [runs, setRuns] = useState<InvestigationListItem[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [launchOpen, setLaunchOpen] = useState(false);
  const [signalText, setSignalText] = useState('{\n  "service": "checkout-api",\n  "metric": "error_rate",\n  "symptom": "Elevated error rate and request timeouts",\n  "symptoms": ["elevated error rate", "request timeouts"],\n  "domain": "backend",\n  "source": "custom_alert"\n}');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [investigations, scenarioData] = await Promise.all([api.investigations(), api.scenarios()]);
      setRuns(investigations.items);
      setScenarios(scenarioData.items);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load investigations.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => { void load(); }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const canLaunch = user !== null && user.role !== "auditor";
  const showLaunch = launchOpen || searchParams.get("launch") === "custom";
  const filtered = useMemo(() => runs.filter((run) => {
    const matchesText = `${run.title} ${run.service} ${run.run_id}`.toLowerCase().includes(query.toLowerCase());
    const matchesStatus = filter === "all" || run.status.toLowerCase().includes(filter);
    return matchesText && matchesStatus;
  }), [filter, query, runs]);

  async function submitCustom(event: React.FormEvent) {
    event.preventDefault();
    if (!canLaunch) return;
    setBusy(true);
    setError("");
    try {
      const signal = JSON.parse(signalText) as Record<string, unknown>;
      const result = await api.createInvestigation(signal);
      router.push(`/investigations/${encodeURIComponent(result.run_id)}`);
    } catch (caught) {
      setError(caught instanceof SyntaxError ? "Enter valid JSON for the alert signal." : caught instanceof Error ? caught.message : "Unable to launch the investigation.");
    } finally {
      setBusy(false);
    }
  }

  const verified = runs.filter((run) => run.signature_valid).length;
  const highConfidence = runs.filter((run) => run.confidence >= 0.8).length;

  return (
    <main className="page-stack">
      <section className="page-heading dashboard-heading">
        <div>
          <p className="eyebrow"><span className="eyebrow-index">INCIDENT INTELLIGENCE</span> / OVERVIEW</p>
          <h1 className="page-title">Control room<span className="title-period">.</span></h1>
          <p className="page-subtitle">A live view of incident signals, evidence quality, and verified conclusions.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-quiet" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>
          {canLaunch && <button className="button button-primary" onClick={() => setLaunchOpen(true)}><Plus size={16} /> Custom alert</button>}
        </div>
      </section>

      <section className="metric-grid" aria-label="Investigation summary">
        <article className="metric-card"><span className="metric-label">Investigations</span><strong>{loading ? "—" : runs.length.toString().padStart(2, "0")}</strong><small><span className="metric-dot" /> Total runs in local store</small></article>
        <article className="metric-card"><span className="metric-label">Signed reports</span><strong>{loading ? "—" : verified.toString().padStart(2, "0")}</strong><small><BadgeCheck size={13} className="text-green" /> Signature checks valid</small></article>
        <article className="metric-card"><span className="metric-label">High confidence</span><strong>{loading ? "—" : highConfidence.toString().padStart(2, "0")}</strong><small><ArrowDownRight size={13} /> Confidence ≥ 80%</small></article>
        <article className="metric-card metric-card-accent"><span className="metric-label">Replay scenarios</span><strong>{scenarios.length || 8}</strong><small><Sparkles size={13} /> Standalone; no database required</small></article>
      </section>

      <section className="panel recent-panel" id="history">
        <div className="panel-heading">
          <div><p className="eyebrow"><span className="eyebrow-index">RECENT ACTIVITY</span></p><h2>Investigation history</h2></div>
          <span className="subtle-count">{filtered.length} records</span>
        </div>
        <div className="table-toolbar">
          <label className="search-field"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search investigations…" aria-label="Search investigations" /></label>
          <label className="filter-field"><Filter size={15} /><select value={filter} onChange={(event) => setFilter(event.target.value)} aria-label="Filter by status"><option value="all">All statuses</option><option value="diagnosed">Diagnosed</option><option value="inconclusive">Inconclusive</option><option value="false_alarm">False alarm</option></select></label>
        </div>
        {error && <div className="inline-error" role="alert"><CircleAlert size={16} />{error}<button onClick={() => void load()}>Try again</button></div>}
        {loading ? <div className="loading-state"><LoaderCircle className="spin" /> Loading investigation history…</div>
          : filtered.length ? <div className="investigation-list">
            {filtered.map((run) => <Link className="investigation-row" href={`/investigations/${encodeURIComponent(run.run_id)}`} key={run.run_id}>
              <span className={`status-mark ${run.status.toLowerCase().replace(/[^a-z]+/g, "-")}`}><ShieldCheck size={16} /></span>
              <span className="run-primary"><strong>{run.title || "Untitled investigation"}</strong><small>{run.service} <span>·</span> {run.run_id.slice(0, 12)}</small></span>
              <span className={`status-pill ${run.status.toLowerCase().replace(/[^a-z]+/g, "-")}`}>{run.status.replaceAll("_", " ")}</span>
              <span className="run-confidence">{Math.round(run.confidence * 100)}%<small>confidence</small></span>
              <span className={`signature-mini ${run.signature_valid ? "valid" : "invalid"}`} title={run.signature_valid ? "Signature verified" : "Signature not verified"}><BadgeCheck size={16} /></span>
              <span className="run-date"><Clock3 size={13} />{new Date(run.created_at).toLocaleDateString()}</span>
              <ArrowRight size={16} className="row-arrow" />
            </Link>)}
          </div> : <div className="empty-state"><div className="empty-icon"><Search size={20} /></div><h3>No matching investigations</h3><p>Try a different search or launch a replay scenario to populate the history.</p><Link className="text-link" href="/scenarios">Explore scenarios <ArrowRight size={14} /></Link></div>}
      </section>

      <section className="quick-launch-section">
        <div className="section-title-row"><div><p className="eyebrow"><span className="eyebrow-index">READY TO REPLAY</span></p><h2>Start with a scenario</h2></div><Link className="text-link" href="/scenarios">All 8 scenarios <ArrowRight size={14} /></Link></div>
        <div className="quick-scenario-grid">{scenarios.slice(0, 4).map((scenario, index) => <Link key={scenario.id} className="quick-scenario" href="/scenarios">
          <span className="scenario-number">{String(index + 1).padStart(2, "0")}</span><strong>{scenario.title}</strong><small>{scenario.failure_classes[0]?.replaceAll("_", " ") ?? "Incident replay"}</small><ArrowRight size={15} />
        </Link>)}</div>
      </section>

      {showLaunch && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) { setLaunchOpen(false); router.replace("/dashboard"); } }}>
        <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="custom-alert-title">
          <button className="modal-close icon-button" onClick={() => { setLaunchOpen(false); router.replace("/dashboard"); }} aria-label="Close dialog">×</button>
          <p className="eyebrow"><span className="eyebrow-index">CUSTOM SIGNAL</span></p><h2 id="custom-alert-title">Investigate an alert</h2><p className="page-subtitle">Paste a JSON alert object. Replay mode routes it through Member 1 and the TrustGuard evidence pipeline.</p>
          <form onSubmit={(event) => void submitCustom(event)} className="custom-signal-form">
            <label htmlFor="signal-json">Alert JSON</label><textarea id="signal-json" value={signalText} onChange={(event) => setSignalText(event.target.value)} spellCheck={false} rows={9} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <div className="modal-actions"><button type="button" className="button button-quiet" onClick={() => { setLaunchOpen(false); router.replace("/dashboard"); }}>Cancel</button><button className="button button-primary" disabled={busy || !canLaunch}>{busy ? <><LoaderCircle className="spin" size={15} /> Running…</> : <><Sparkles size={15} /> Run investigation</>}</button></div>
          </form>
        </section>
      </div>}
    </main>
  );
}

export default function DashboardPage() {
  return <Suspense fallback={<div className="loading-state"><LoaderCircle className="spin" /> Loading control room…</div>}><DashboardContent /></Suspense>;
}
