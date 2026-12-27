"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRight,
  CheckCircle2,
  CircleAlert,
  FlaskConical,
  LoaderCircle,
  LockKeyhole,
  Play,
} from "lucide-react";

import { OfflinePanel, useAPIStatus } from "@/components/api-status";
import { api, type Scenario } from "@/lib/api";
import { useSessionUser } from "@/lib/use-session-user";

const groups = [
  { id: "all", label: "All scenarios" },
  { id: "frontend", label: "Frontend & Client" },
  { id: "backend", label: "Backend & Infra" },
  { id: "data", label: "Data & SQL" },
  { id: "compliance", label: "Compliance" },
  { id: "triage", label: "Triage & Gaps" },
  { id: "security", label: "Security" },
];

const scenarioGroup: Record<string, string> = {
  "1": "backend",
  "2": "data",
  "3": "data",
  "4": "compliance",
  "5": "backend",
  "6": "triage",
  "7": "triage",
  "8": "security",
};

function ScenariosContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const user = useSessionUser();
  const { connected, checking } = useAPIStatus();
  const selectedGroup = searchParams.get("group") ?? "all";
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [running, setRunning] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!connected) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setScenarios((await api.scenarios()).items);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Unable to load scenarios.",
      );
    } finally {
      setLoading(false);
    }
  }, [connected]);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  const validGroup = groups.some((group) => group.id === selectedGroup)
    ? selectedGroup
    : "all";
  const filtered = useMemo(
    () =>
      scenarios.filter(
        (scenario) =>
          validGroup === "all" || scenarioGroup[scenario.id] === validGroup,
      ),
    [scenarios, validGroup],
  );

  const canRunScenarios = user !== null && user.role !== "auditor";

  async function runScenario(scenario: Scenario) {
    if (!canRunScenarios) return;
    setRunning(scenario.id);
    setError("");
    try {
      const result = await api.runScenario(scenario.id, "replay");
      router.push(`/investigations/${encodeURIComponent(result.run_id)}`);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Scenario replay failed.",
      );
    } finally {
      setRunning(null);
    }
  }

  return (
    <main className="page-stack">
      <section className="page-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-index">REPLAY LIBRARY</span> / SCENARIOS
          </p>
          <h1 className="page-title">
            Failure, made legible<span className="title-period">.</span>
          </h1>
          <p className="page-subtitle">
            Eight deterministic incidents exercise the evidence pipeline—without
            PostgreSQL or external model calls.
          </p>
        </div>
        <div className="replay-badge">
          <span className="live-dot" /> REPLAY MODE <small>Standalone</small>
        </div>
      </section>
      <section className="scenario-results">
        <nav
          className="scenario-filter-pills"
          aria-label="Filter scenarios by issue group"
        >
          {groups.map((group) => (
            <button
              key={group.id}
              className={`scenario-filter-pill ${validGroup === group.id ? "active" : ""}`}
              aria-pressed={validGroup === group.id}
              onClick={() => {
                const url =
                  group.id === "all"
                    ? "/scenarios"
                    : `/scenarios?group=${group.id}`;
                router.replace(url);
              }}
            >
              {group.label}
            </button>
          ))}
        </nav>
        <div className="scenario-result-heading">
          <div>
            <p className="eyebrow">
              <span className="eyebrow-index">
                {validGroup === "all"
                  ? "ALL SCENARIOS"
                  : groups
                      .find((group) => group.id === validGroup)
                      ?.label.toUpperCase()}
              </span>
            </p>
            <h2>
              {filtered.length} replay{filtered.length === 1 ? "" : "s"}
            </h2>
          </div>
          <span className="subtle-count">Triage Engine × TrustGuard</span>
        </div>
        {error && connected && (
          <div className="inline-error" role="alert">
            <CircleAlert size={16} />
            {error}
            <button onClick={() => void load()}>Try again</button>
          </div>
        )}
        {checking || loading ? (
          <div className="loading-state">
            <LoaderCircle className="spin" /> Loading scenarios…
          </div>
        ) : !connected ? (
          <OfflinePanel title="Scenario library is unavailable offline." />
        ) : filtered.length ? (
          <div className="scenario-card-grid">
            {filtered.map((scenario) => {
              const canRun = canRunScenarios;
              return (
                <article className="scenario-card" key={scenario.id}>
                  <div className="scenario-card-top">
                    <span className="scenario-number">
                      SCENARIO {scenario.id.padStart(2, "0")}
                    </span>
                    <span className="scenario-icon">
                      <FlaskConical size={17} />
                    </span>
                  </div>
                  <h3>{scenario.title}</h3>
                  <p className="scenario-class">
                    {scenario.failure_classes
                      .map((item) => item.replaceAll("_", " "))
                      .join(" · ") || "Replay fixture"}
                  </p>
                  <div className="scenario-card-footer">
                    <span className="mini-status">
                      <CheckCircle2 size={13} /> Evidence-backed replay
                    </span>
                    <button
                      className="button button-primary run-button"
                      disabled={!canRun || running === scenario.id}
                      onClick={() => void runScenario(scenario)}
                    >
                      {running === scenario.id ? (
                        <LoaderCircle className="spin" size={14} />
                      ) : canRun ? (
                        <Play size={14} />
                      ) : (
                        <LockKeyhole size={14} />
                      )}
                      {running === scenario.id
                        ? "Running"
                        : canRun
                          ? "Run replay"
                          : "View only"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        ) : error ? (
          <div className="empty-state">
            <div className="empty-icon">
              <FlaskConical size={20} />
            </div>
            <h3>Scenarios could not be loaded</h3>
            <p>Retry the request to check this group.</p>
            <button className="button button-quiet" onClick={() => void load()}>
              Try again
            </button>
          </div>
        ) : (
          <div className="empty-state">
            <div className="empty-icon">
              <FlaskConical size={20} />
            </div>
            <h3>No scenarios match this group</h3>
            <button
              className="text-link"
              onClick={() => router.replace("/scenarios")}
            >
              Show all scenarios <ArrowRight size={14} />
            </button>
          </div>
        )}
      </section>
    </main>
  );
}

export default function ScenariosPage() {
  return (
    <Suspense
      fallback={
        <div className="loading-state">
          <LoaderCircle className="spin" /> Loading scenario library…
        </div>
      }
    >
      <ScenariosContent />
    </Suspense>
  );
}
