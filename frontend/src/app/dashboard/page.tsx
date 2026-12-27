"use client";

import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import {
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ArrowRight,
  BadgeCheck,
  CircleAlert,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { OfflinePanel, useAPIStatus } from "@/components/api-status";
import {
  api,
  formatInvestigationMode,
  type InvestigationListItem,
} from "@/lib/api";
import { useSessionUser } from "@/lib/use-session-user";

function DashboardContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const user = useSessionUser();
  const { connected, checking } = useAPIStatus();
  const [runs, setRuns] = useState<InvestigationListItem[]>([]);
  const [scenarioCount, setScenarioCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [launchOpen, setLaunchOpen] = useState(false);
  const [signalText, setSignalText] = useState(
    '{\n  "service": "orders-platform",\n  "metric": "data_freshness",\n  "symptom": "The order rollup is stale"\n}',
  );
  const [mode, setMode] = useState<"replay" | "observed" | "live" | "ollama">(
    "replay",
  );
  const [uploadedName, setUploadedName] = useState("");
  const [busy, setBusy] = useState(false);
  const modalRef = useRef<HTMLElement>(null);

  const load = useCallback(async () => {
    if (!connected) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [investigations, scenarios] = await Promise.all([
        api.investigations(),
        api.scenarios(),
      ]);
      setRuns(investigations.items);
      setScenarioCount(scenarios.items.length);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load the control room.",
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

  const canLaunch =
    user !== null && user.role !== "auditor" && user.role !== "explorer";
  const showLaunch = launchOpen || searchParams.get("launch") === "custom";
  const recentRuns = useMemo(() => runs.slice(0, 5), [runs]);

  useEffect(() => {
    if (!showLaunch) return;
    const previous =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    modalRef.current
      ?.querySelector<HTMLElement>("select, textarea, input, button")
      ?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setLaunchOpen(false);
        router.replace("/dashboard");
      }
      if (event.key !== "Tab" || !modalRef.current) return;
      const controls = [
        ...modalRef.current.querySelectorAll<HTMLElement>(
          "button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])",
        ),
      ];
      if (!controls.length) return;
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      previous?.focus();
    };
  }, [showLaunch, router]);

  async function submitCustom(event: React.FormEvent) {
    event.preventDefault();
    if (!canLaunch) return;
    setBusy(true);
    setError("");
    try {
      const parsed = JSON.parse(signalText) as Record<string, unknown>;
      const signal =
        parsed.signal &&
        typeof parsed.signal === "object" &&
        !Array.isArray(parsed.signal)
          ? (parsed.signal as Record<string, unknown>)
          : parsed;
      if (
        typeof signal.service !== "string" ||
        typeof signal.metric !== "string" ||
        typeof signal.symptom !== "string"
      ) {
        throw new Error("Provide service, metric, and symptom in the signal.");
      }
      const result = await api.createInvestigation(signal, mode);
      router.push(`/investigations/${encodeURIComponent(result.run_id)}`);
    } catch (caught) {
      setError(
        caught instanceof SyntaxError
          ? "Enter valid JSON for the alert signal."
          : caught instanceof Error
            ? caught.message
            : "Unable to launch the investigation.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function loadBundle(file: File | undefined) {
    if (!file) return;
    if (file.size > 512_000) {
      setError("Bundle must be smaller than 512 KB.");
      return;
    }
    try {
      const text = await file.text();
      const parsed = JSON.parse(text) as Record<string, unknown>;
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
        throw new Error("The bundle must be a JSON object.");
      setSignalText(JSON.stringify(parsed, null, 2));
      setUploadedName(file.name);
      if (
        parsed.mode === "replay" ||
        parsed.mode === "observed" ||
        parsed.mode === "live" ||
        parsed.mode === "ollama"
      )
        setMode(parsed.mode);
      setError("");
    } catch {
      setError("Upload a valid JSON incident bundle.");
    }
  }

  const kpis = [
    {
      label: "Investigations",
      value: connected ? runs.length : "—",
      note: "Stored investigation runs",
      icon: ShieldCheck,
    },
    {
      label: "Signed reports",
      value: connected ? runs.filter((run) => run.signature_valid).length : "—",
      note: "Signature verified",
      icon: BadgeCheck,
    },
    {
      label: "High confidence",
      value: connected
        ? runs.filter((run) => run.confidence >= 0.8).length
        : "—",
      note: "Confidence at or above 80%",
      icon: Sparkles,
    },
    {
      label: "Replay scenarios",
      value: connected ? (scenarioCount ?? "—") : "—",
      note: "Standalone scenario fixtures",
      icon: RefreshCw,
    },
  ];

  return (
    <main className="page-stack">
      <section className="page-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-index">INCIDENT INTELLIGENCE</span> /
            OVERVIEW
          </p>
          <h1 className="page-title">
            Control Room<span className="title-period">.</span>
          </h1>
          <p className="page-subtitle">
            A concise view of incident signals, evidence quality, and verified
            conclusions.
          </p>
        </div>
        <button
          className="button button-quiet"
          onClick={() => void load()}
          disabled={loading || !connected}
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh
        </button>
      </section>

      <section className="metric-grid" aria-label="Investigation summary">
        {kpis.map(({ label, value, note, icon: Icon }) => (
          <article className="metric-card" key={label}>
            <span className="metric-label">{label}</span>
            <strong>{loading && connected ? "…" : value}</strong>
            <small>
              <Icon size={13} /> {note}
            </small>
          </article>
        ))}
      </section>

      <section className="panel recent-panel" id="history">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">
              <span className="eyebrow-index">RECENT ACTIVITY</span>
            </p>
            <h2>Recent Investigations</h2>
          </div>
          <Link className="text-link" href="/history">
            View full history <ArrowRight size={14} />
          </Link>
        </div>
        {checking || loading ? (
          <div className="loading-state">
            <LoaderCircle className="spin" /> Loading recent investigations…
          </div>
        ) : !connected ? (
          <OfflinePanel title="Recent runs are unavailable offline." />
        ) : error ? (
          <div className="inline-error" role="alert">
            <CircleAlert size={16} />
            {error}
            <button onClick={() => void load()}>Try again</button>
          </div>
        ) : recentRuns.length ? (
          <div className="investigation-list">
            {recentRuns.map((run) => (
              <Link
                className="investigation-row"
                href={`/investigations/${encodeURIComponent(run.run_id)}`}
                key={run.run_id}
              >
                <span
                  className={`status-mark ${run.status.toLowerCase().replace(/[^a-z]+/g, "-")}`}
                >
                  <ShieldCheck size={16} />
                </span>
                <span className="run-primary">
                  <strong>{run.title || "Untitled investigation"}</strong>
                  <small>
                    {run.service} <span>·</span> {run.run_id.slice(0, 12)}
                  </small>
                </span>
                <span
                  className={`status-pill ${run.status.toLowerCase().replace(/[^a-z]+/g, "-")}`}
                >
                  {run.status.replaceAll("_", " ")}
                </span>
                <span className="mode-pill">
                  {formatInvestigationMode(run.mode)}
                </span>
                <span className="run-confidence">
                  {Math.round(run.confidence * 100)}%<small>confidence</small>
                </span>
                <span
                  className={`signature-mini ${run.signature_valid ? "valid" : "invalid"}`}
                  title={
                    run.signature_valid
                      ? "Signature verified"
                      : "Signature not verified"
                  }
                >
                  <BadgeCheck size={16} />
                </span>
                <ArrowRight size={16} className="row-arrow" />
              </Link>
            ))}
          </div>
        ) : (
          <div className="empty-state">
            <div className="empty-icon">
              <ShieldCheck size={20} />
            </div>
            <h3>No investigations yet</h3>
            <p>
              Run a replay from the scenario library to add an evidence-backed
              result.
            </p>
            <Link className="text-link" href="/scenarios">
              Open Scenario Library <ArrowRight size={14} />
            </Link>
          </div>
        )}
      </section>

      {showLaunch && (
        <div
          className="modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setLaunchOpen(false);
              router.replace("/dashboard");
            }
          }}
        >
          <section
            ref={modalRef}
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="custom-alert-title"
            aria-describedby="custom-alert-description"
          >
            <button
              className="modal-close icon-button"
              onClick={() => {
                setLaunchOpen(false);
                router.replace("/dashboard");
              }}
              aria-label="Close dialog"
            >
              ×
            </button>
            <p className="eyebrow">
              <span className="eyebrow-index">REAL DATA INTAKE</span>
            </p>
            <h2 id="custom-alert-title">Investigate an alert</h2>
            <p id="custom-alert-description" className="page-subtitle">
              Import an exported incident bundle or investigate telemetry
              already collected in PostgreSQL. Missing evidence produces an
              inconclusive result.
            </p>
            <form
              onSubmit={(event) => void submitCustom(event)}
              className="custom-signal-form"
            >
              <label htmlFor="investigation-mode">Evidence source</label>
              <select
                id="investigation-mode"
                value={mode}
                onChange={(event) => setMode(event.target.value as typeof mode)}
                className="rounded-lg border border-border bg-background p-3 text-sm"
              >
                <option value="replay">Imported JSON evidence bundle</option>
                <option value="observed">
                  Observed PostgreSQL telemetry · local correlator
                </option>
                <option value="live">
                  Observed PostgreSQL telemetry · configured AI model
                </option>
                <option value="ollama">
                  Observed PostgreSQL telemetry · local Ollama
                </option>
              </select>
              <label htmlFor="bundle-file">Import JSON bundle</label>
              <input
                id="bundle-file"
                type="file"
                accept=".json,application/json"
                onChange={(event) => void loadBundle(event.target.files?.[0])}
                className="w-full rounded-lg border border-border bg-background p-3 text-sm"
              />
              {uploadedName && (
                <p className="text-xs text-muted-foreground">
                  Loaded {uploadedName}
                </p>
              )}
              <label htmlFor="signal-json">Alert or bundle JSON</label>
              <textarea
                id="signal-json"
                value={signalText}
                onChange={(event) => setSignalText(event.target.value)}
                spellCheck={false}
                rows={10}
              />
              <p className="text-xs text-muted-foreground">
                Bundle mode reads matching records from the{" "}
                <code>evidence</code> array. Observed and live modes query the
                restricted database account; they never use practice fixtures.
              </p>
              {error && (
                <p className="form-error" role="alert">
                  {error}
                </p>
              )}
              <div className="modal-actions">
                <button
                  type="button"
                  className="button button-quiet"
                  onClick={() => {
                    setLaunchOpen(false);
                    router.replace("/dashboard");
                  }}
                >
                  Cancel
                </button>
                <button
                  className="button button-primary"
                  disabled={busy || !canLaunch}
                >
                  {busy ? (
                    <>
                      <LoaderCircle className="spin" size={15} /> Running…
                    </>
                  ) : (
                    <>
                      <Sparkles size={15} /> Run investigation
                    </>
                  )}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </main>
  );
}

export default function DashboardPage() {
  return (
    <Suspense
      fallback={
        <div className="loading-state">
          <LoaderCircle className="spin" /> Loading control room…
        </div>
      }
    >
      <DashboardContent />
    </Suspense>
  );
}
