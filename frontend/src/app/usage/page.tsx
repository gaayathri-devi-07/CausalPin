"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  CircleAlert,
  Clock3,
  ExternalLink,
  Gauge,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { OfflinePanel, useAPIStatus } from "@/components/api-status";
import { api, type UsageReport } from "@/lib/api";

export default function UsagePage() {
  const { connected, checking } = useAPIStatus();
  const [usage, setUsage] = useState<UsageReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    if (!connected) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setUsage(await api.usageReport());
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load usage report.",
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

  const cards = usage
    ? [
        {
          label: "Investigation runs",
          value: usage.total_runs,
          caption: "Stored local runs",
          icon: Activity,
        },
        {
          label: "Tool calls",
          value: usage.total_tool_calls,
          caption: "Across all investigations",
          icon: Gauge,
        },
        {
          label: "Triage tokens saved",
          value: usage.total_tokens_saved_by_triage.toLocaleString(),
          caption: "Reported by the usage manifest",
          icon: Sparkles,
        },
        {
          label: "External services",
          value: usage.external_services.length,
          caption: "Connected service types",
          icon: ExternalLink,
        },
      ]
    : [];

  return (
    <main className="page-stack">
      <section className="page-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-index">OPERATIONS</span> / USAGE
          </p>
          <h1 className="page-title">
            Usage & estimates<span className="title-period">.</span>
          </h1>
          <p className="page-subtitle">
            Aggregated run and model usage manifest from the local investigation
            store.
          </p>
        </div>
        <button
          className="button button-quiet"
          onClick={() => void load()}
          disabled={loading}
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh
        </button>
      </section>
      {error && connected && (
        <div className="inline-error" role="alert">
          <CircleAlert size={16} />
          {error}
          <button onClick={() => void load()}>Try again</button>
        </div>
      )}
      {checking || loading ? (
        <div className="loading-state">
          <LoaderCircle className="spin" /> Loading usage report…
        </div>
      ) : !connected ? (
        <OfflinePanel title="Usage estimates are unavailable offline." />
      ) : error ? (
        <div className="empty-state">
          <div className="empty-icon">
            <Gauge size={20} />
          </div>
          <h3>Usage report could not be loaded</h3>
          <button className="button button-quiet" onClick={() => void load()}>
            Try again
          </button>
        </div>
      ) : (
        usage && (
          <>
            <section className="metric-grid usage-metric-grid">
              {cards.map(({ label, value, caption, icon: Icon }) => (
                <article className="metric-card" key={label}>
                  <span className="metric-label">{label}</span>
                  <strong>{value}</strong>
                  <small>
                    <Icon size={13} /> {caption}
                  </small>
                </article>
              ))}
            </section>
            <section className="usage-detail-grid">
              <article className="panel usage-panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">
                      <span className="eyebrow-index">MODEL FOOTPRINT</span>
                    </p>
                    <h2>Models used</h2>
                  </div>
                  <ShieldCheck size={17} className="muted-icon" />
                </div>
                {usage.models_used.length ? (
                  <div className="chip-list">
                    {usage.models_used.map((model) => (
                      <span className="data-chip" key={model}>
                        {model}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="muted-copy">
                    No model calls recorded. Replay investigations are
                    deterministic and offline.
                  </p>
                )}
              </article>
              <article className="panel usage-panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">
                      <span className="eyebrow-index">SERVICE CONNECTIONS</span>
                    </p>
                    <h2>External services</h2>
                  </div>
                  <Clock3 size={17} className="muted-icon" />
                </div>
                {usage.external_services.length ? (
                  <div className="service-list">
                    {usage.external_services.map((service) => (
                      <div key={service}>
                        <span className="service-dot" />
                        <span>{service}</span>
                        <span className="service-status">Recorded</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="muted-copy">
                    No external services used. Replay mode runs without
                    credentials or PostgreSQL.
                  </p>
                )}
              </article>
            </section>
            <div className="estimate-note">
              <Sparkles size={16} />
              <p>
                <strong>Replay figures are estimates.</strong> Token and cost
                numbers shown for replay mode are estimated, not metered
                provider usage. See <code>submission/round1/USAGE.md</code> for
                the full declaration.
              </p>
            </div>
          </>
        )
      )}
    </main>
  );
}
