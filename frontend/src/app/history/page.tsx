"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  ArrowUpDown,
  BadgeCheck,
  CircleAlert,
  LoaderCircle,
  Search,
  ShieldCheck,
} from "lucide-react";

import { OfflinePanel, useAPIStatus } from "@/components/api-status";
import { CustomSelect } from "@/components/custom-select";
import {
  api,
  formatInvestigationMode,
  type InvestigationListItem,
} from "@/lib/api";

type SortField = "title" | "status" | "confidence" | "created_at";
type SortDirection = "asc" | "desc";

const statusOptions = [
  { value: "all", label: "All statuses" },
  { value: "diagnosed", label: "Diagnosed" },
  { value: "inconclusive", label: "Inconclusive" },
  { value: "false_alarm", label: "False alarm" },
];

function SortHeader({
  field,
  children,
  sortField,
  sortDirection,
  onSort,
}: {
  field: SortField;
  children: React.ReactNode;
  sortField: SortField;
  sortDirection: SortDirection;
  onSort: (field: SortField) => void;
}) {
  const Icon =
    sortField !== field
      ? ArrowUpDown
      : sortDirection === "asc"
        ? ArrowUp
        : ArrowDown;
  return (
    <button className="sort-button" onClick={() => onSort(field)}>
      {children}
      <Icon size={12} />
    </button>
  );
}

export default function HistoryPage() {
  const { connected, checking } = useAPIStatus();
  const [runs, setRuns] = useState<InvestigationListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [sortField, setSortField] = useState<SortField>("created_at");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");

  const load = useCallback(async () => {
    if (!connected) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setRuns((await api.investigations()).items);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load investigation history.",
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

  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase();
    return runs
      .filter((run) => {
        const matchesSearch =
          !search ||
          `${run.title} ${run.service} ${run.run_id}`
            .toLowerCase()
            .includes(search);
        const normalizedStatus = run.status.toLowerCase();
        const matchesStatus =
          status === "all" ||
          normalizedStatus === status ||
          (status === "inconclusive" &&
            normalizedStatus.includes("inconclusive"));
        return matchesSearch && matchesStatus;
      })
      .sort((left, right) => {
        const multiplier = sortDirection === "asc" ? 1 : -1;
        if (sortField === "confidence")
          return (left.confidence - right.confidence) * multiplier;
        if (sortField === "created_at")
          return (
            (Date.parse(left.created_at) - Date.parse(right.created_at)) *
            multiplier
          );
        return left[sortField].localeCompare(right[sortField]) * multiplier;
      });
  }, [query, runs, sortDirection, sortField, status]);

  function sortBy(field: SortField) {
    if (sortField === field)
      setSortDirection((direction) => (direction === "asc" ? "desc" : "asc"));
    else {
      setSortField(field);
      setSortDirection(
        field === "created_at" || field === "confidence" ? "desc" : "asc",
      );
    }
  }

  return (
    <main className="page-stack">
      <section className="page-heading">
        <div>
          <p className="eyebrow">
            <span className="eyebrow-index">WORKSPACE</span> / HISTORY
          </p>
          <h1 className="page-title">
            Investigation History<span className="title-period">.</span>
          </h1>
          <p className="page-subtitle">
            Search, filter, and sort every stored investigation run.
          </p>
        </div>
        <span className="subtle-count">
          {connected ? `${filtered.length} runs` : "API unavailable"}
        </span>
      </section>
      <section className="panel history-panel">
        <div className="history-toolbar">
          <label className="search-field">
            <Search size={15} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search title, service, or run ID"
              aria-label="Search investigations"
            />
          </label>
          <CustomSelect
            value={status}
            options={statusOptions}
            onChange={setStatus}
            label="Filter by status"
          />
        </div>
        {error && connected && (
          <div className="inline-error history-error" role="alert">
            <CircleAlert size={16} />
            {error}
            <button onClick={() => void load()}>Try again</button>
          </div>
        )}
        {checking || loading ? (
          <div className="loading-state">
            <LoaderCircle className="spin" /> Loading investigation history…
          </div>
        ) : !connected ? (
          <OfflinePanel title="Investigation history is unavailable offline." />
        ) : error ? (
          <div className="empty-state">
            <div className="empty-icon">
              <ShieldCheck size={20} />
            </div>
            <h3>History could not be loaded</h3>
            <button className="button button-quiet" onClick={() => void load()}>
              Try again
            </button>
          </div>
        ) : filtered.length ? (
          <div className="history-table-wrap">
            <table className="history-table">
              <thead>
                <tr>
                  <th>
                    <SortHeader
                      field="title"
                      sortField={sortField}
                      sortDirection={sortDirection}
                      onSort={sortBy}
                    >
                      Investigation
                    </SortHeader>
                  </th>
                  <th>
                    <SortHeader
                      field="status"
                      sortField={sortField}
                      sortDirection={sortDirection}
                      onSort={sortBy}
                    >
                      Status
                    </SortHeader>
                  </th>
                  <th>Mode</th>
                  <th>
                    <SortHeader
                      field="confidence"
                      sortField={sortField}
                      sortDirection={sortDirection}
                      onSort={sortBy}
                    >
                      Confidence
                    </SortHeader>
                  </th>
                  <th>Report seal</th>
                  <th>
                    <SortHeader
                      field="created_at"
                      sortField={sortField}
                      sortDirection={sortDirection}
                      onSort={sortBy}
                    >
                      Created
                    </SortHeader>
                  </th>
                  <th aria-label="Open run" />
                </tr>
              </thead>
              <tbody>
                {filtered.map((run) => (
                  <tr key={run.run_id}>
                    <td>
                      <Link
                        className="history-run-link"
                        href={`/investigations/${encodeURIComponent(run.run_id)}`}
                      >
                        <strong>{run.title || "Untitled investigation"}</strong>
                        <small>
                          {run.service} · {run.run_id}
                        </small>
                      </Link>
                    </td>
                    <td>
                      <span
                        className={`status-pill ${run.status.toLowerCase().replace(/[^a-z]+/g, "-")}`}
                      >
                        {run.status.replaceAll("_", " ")}
                      </span>
                    </td>
                    <td>
                      <span className="mode-pill">
                        {formatInvestigationMode(run.mode)}
                      </span>
                    </td>
                    <td>
                      <span className="history-confidence">
                        {Math.round(run.confidence * 100)}%
                      </span>
                    </td>
                    <td>
                      <span
                        className={`history-signature ${run.signature_valid ? "valid" : "invalid"}`}
                      >
                        <BadgeCheck size={14} />
                        {run.signature_valid ? "Verified" : "Unchecked"}
                      </span>
                    </td>
                    <td className="history-date">
                      {Number.isNaN(Date.parse(run.created_at))
                        ? "—"
                        : new Date(run.created_at).toLocaleString()}
                    </td>
                    <td>
                      <Link
                        className="history-open"
                        href={`/investigations/${encodeURIComponent(run.run_id)}`}
                        aria-label={`Open ${run.title}`}
                      >
                        →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state">
            <div className="empty-icon">
              <Search size={20} />
            </div>
            <h3>
              {runs.length
                ? "No matching investigations"
                : "No investigations yet"}
            </h3>
            <p>
              {runs.length
                ? "Adjust the search or status filter to see other runs."
                : "Replay a scenario to populate the investigation history."}
            </p>
            <Link className="text-link" href="/scenarios">
              Open Scenario Library <ArrowRight size={13} />
            </Link>
          </div>
        )}
      </section>
    </main>
  );
}
