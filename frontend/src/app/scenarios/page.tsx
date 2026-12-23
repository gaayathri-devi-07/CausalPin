"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, CheckCircle2, CircleAlert, FlaskConical, LoaderCircle, LockKeyhole, Play } from "lucide-react";

import { api, type Scenario } from "@/lib/api";
import { useSessionUser } from "@/lib/use-session-user";

const groups = [
  { id: "all", label: "All scenarios", description: "Eight replay-ready incidents" },
  { id: "frontend", label: "Frontend & Client", description: "User-facing symptoms and app failures" },
  { id: "backend", label: "Backend & Infra", description: "Services, infrastructure, and dependencies" },
  { id: "data", label: "Data & SQL Pipeline", description: "Transformation, consistency, and data lineage" },
  { id: "compliance", label: "Compliance & Cold Chain", description: "Temperature excursions and regulatory review" },
  { id: "triage", label: "Triage & Gaps", description: "False alarms and incomplete evidence" },
  { id: "security", label: "Security & TrustGuard", description: "Quarantined untrusted content" },
];

const scenarioGroup: Record<string, string> = {
  "1": "backend", "2": "data", "3": "data", "4": "compliance",
  "5": "backend", "6": "triage", "7": "triage", "8": "security",
};

function ScenariosContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const user = useSessionUser();
  const selectedGroup = searchParams.get("group") ?? "all";
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [running, setRunning] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setScenarios((await api.scenarios()).items); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to load scenarios."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => { void load(); }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  const validGroup = groups.some((group) => group.id === selectedGroup) ? selectedGroup : "all";
  const filtered = useMemo(() => scenarios.filter((scenario) => validGroup === "all" || scenarioGroup[scenario.id] === validGroup), [scenarios, validGroup]);

  const canRunScenarios = user !== null && user.role !== "auditor";

  async function runScenario(scenario: Scenario) {
    if (!canRunScenarios) return;
    setRunning(scenario.id);
    setError("");
    try {
      const result = await api.runScenario(scenario.id, "replay");
      router.push(`/investigations/${encodeURIComponent(result.run_id)}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Scenario replay failed.");
    } finally { setRunning(null); }
  }

  return <main className="page-stack">
    <section className="page-heading">
      <div><p className="eyebrow"><span className="eyebrow-index">REPLAY LIBRARY</span> / SCENARIOS</p><h1 className="page-title">Failure, made legible<span className="title-period">.</span></h1><p className="page-subtitle">Eight deterministic incidents exercise the evidence pipeline—without PostgreSQL or external model calls.</p></div>
      <div className="replay-badge"><span className="live-dot" /> REPLAY MODE <small>Standalone</small></div>
    </section>
    <div className="scenario-layout">
      <aside className="scenario-filters"><p className="eyebrow"><span className="eyebrow-index">ISSUE GROUPS</span></p>{groups.map((group) => <button key={group.id} className={`scenario-filter ${validGroup === group.id ? "active" : ""}`} onClick={() => { const url = group.id === "all" ? "/scenarios" : `/scenarios?group=${group.id}`; router.replace(url); }}><span>{group.label}</span><small>{group.description}</small></button>)}</aside>
      <section className="scenario-results">
        <div className="scenario-result-heading"><div><p className="eyebrow"><span className="eyebrow-index">{validGroup === "all" ? "ALL SCENARIOS" : groups.find((group) => group.id === validGroup)?.label.toUpperCase()}</span></p><h2>{filtered.length} replay{filtered.length === 1 ? "" : "s"}</h2></div><span className="subtle-count">Member 1 × TrustGuard</span></div>
        {error && <div className="inline-error" role="alert"><CircleAlert size={16} />{error}<button onClick={() => void load()}>Try again</button></div>}
        {loading ? <div className="loading-state"><LoaderCircle className="spin" /> Loading scenarios…</div> : filtered.length ? <div className="scenario-card-grid">{filtered.map((scenario) => {
          const canRun = canRunScenarios;
          return <article className="scenario-card" key={scenario.id}>
            <div className="scenario-card-top"><span className="scenario-number">SCENARIO {scenario.id.padStart(2, "0")}</span><span className="scenario-icon"><FlaskConical size={17} /></span></div>
            <h3>{scenario.title}</h3>
            <p className="scenario-class">{scenario.failure_classes.map((item) => item.replaceAll("_", " ")).join(" · ") || "Replay fixture"}</p>
            <div className="scenario-card-footer"><span className="mini-status"><CheckCircle2 size={13} /> Evidence-backed replay</span><button className="button button-primary run-button" disabled={!canRun || running === scenario.id} onClick={() => void runScenario(scenario)}>{running === scenario.id ? <LoaderCircle className="spin" size={14} /> : canRun ? <Play size={14} /> : <LockKeyhole size={14} />}{running === scenario.id ? "Running" : canRun ? "Run replay" : "View only"}</button></div>
          </article>;
        })}</div> : <div className="empty-state"><div className="empty-icon"><FlaskConical size={20} /></div><h3>No scenarios in this group</h3><Link className="text-link" href="/scenarios">Show all scenarios <ArrowRight size={14} /></Link></div>}
      </section>
    </div>
  </main>;
}

export default function ScenariosPage() {
  return <Suspense fallback={<div className="loading-state"><LoaderCircle className="spin" /> Loading scenario library…</div>}><ScenariosContent /></Suspense>;
}
