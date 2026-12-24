"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileCheck2,
  LoaderCircle,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  Background,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
  type NodeMouseHandler,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { OfflinePanel, useAPIStatus } from "@/components/api-status";
import {
  api,
  CausalClaim,
  EvidenceRecord,
  formatInvestigationMode,
  InvestigationDetail,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

function formatValue(value: unknown) {
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

const SPECIALISTS = [
  { domain: "frontend", name: "Frontend Specialist" },
  { domain: "backend", name: "Backend Specialist" },
  { domain: "database", name: "Database Specialist" },
  { domain: "infrastructure", name: "Infrastructure Specialist" },
  { domain: "security", name: "Security Specialist" },
];

const UNIMPLEMENTED_SPECIALIST_SLOTS = [
  "Additional specialist slot 6",
  "Additional specialist slot 7",
  "Additional specialist slot 8",
  "Additional specialist slot 9",
];

type SpecialistActivity = {
  domain: string;
  name: string;
  status: "activated" | "skipped" | "unavailable";
  reason: string;
  findings: CausalClaim[];
};

type TimelineItem = {
  id: string;
  timestamp: string;
  title: string;
  source: string;
  evidenceIds: string[];
  relationship?: string;
  status:
    | "source"
    | "unavailable"
    | "verified"
    | "inferred"
    | "rejected"
    | "trace";
  details?: string;
};

function formatTimestamp(value: string) {
  if (!value) return "Timestamp unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Timestamp unavailable"
    : date.toLocaleString();
}

function formatUsageNumber(value?: number) {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString()
    : "Unavailable";
}

function formatUsageCost(value?: number) {
  return typeof value === "number" && Number.isFinite(value)
    ? `$${value.toFixed(6)}`
    : "Unavailable";
}

function getTimelineItems(
  detail: InvestigationDetail,
  evidence: EvidenceRecord[],
): TimelineItem[] {
  const verified = new Set(
    detail.verified_edges.map((edge) => edge.join("\u0000")),
  );
  const rejected = new Set(
    detail.rejected_edges.map((edge) => edge.join("\u0000")),
  );
  const items: TimelineItem[] = evidence.map((item) => ({
    id: `evidence-${item.evidence_id}`,
    timestamp: item.timestamp_utc,
    title: item.evidence_id || "Evidence record",
    source: item.source_ref || "Source unavailable",
    evidenceIds: item.evidence_id ? [item.evidence_id] : [],
    status: item.status.toUpperCase() === "OK" ? "source" : "unavailable",
    details: item.redacted_content || item.missing_reason || undefined,
  }));

  detail.reasoning_trace.forEach((event, index) => {
    const eventName = typeof event.event === "string" ? event.event : "";
    const timestamp =
      typeof event.timestamp_utc === "string" ? event.timestamp_utc : "";
    items.push({
      id: `trace-${index}-${eventName}`,
      timestamp,
      title: eventName.replaceAll("_", " ") || "Reasoning trace event",
      source: "Reasoning trace",
      evidenceIds: Array.isArray(event.evidence_ids)
        ? event.evidence_ids.filter(
            (id): id is string => typeof id === "string",
          )
        : [],
      status: "trace",
      details:
        typeof event.node === "string"
          ? `Node: ${event.node}`
          : typeof event.domain === "string"
            ? `Domain: ${event.domain}`
            : undefined,
    });
  });

  detail.claims.forEach((claim, index) => {
    const key = [claim.from_node, claim.to_node].join("\u0000");
    const status = verified.has(key)
      ? "verified"
      : rejected.has(key)
        ? "rejected"
        : "inferred";
    items.push({
      id: `relationship-${index}-${key}`,
      timestamp: claim.effect_ts,
      title: claim.hypothesis || "Causal relationship",
      source:
        claim.evidence_ids.length > 0
          ? `Evidence ${claim.evidence_ids.join(", ")}`
          : "Evidence reference unavailable",
      evidenceIds: claim.evidence_ids,
      relationship: `${claim.from_node || "Cause unavailable"} → ${claim.to_node || "Effect unavailable"}`,
      status,
      details: claim.cause_ts
        ? `Cause timestamp: ${formatTimestamp(claim.cause_ts)}`
        : undefined,
    });
  });

  return items.sort((left, right) => {
    const leftTime = Date.parse(left.timestamp);
    const rightTime = Date.parse(right.timestamp);
    if (Number.isNaN(leftTime) && Number.isNaN(rightTime)) return 0;
    if (Number.isNaN(leftTime)) return 1;
    if (Number.isNaN(rightTime)) return -1;
    return leftTime - rightTime;
  });
}

function getTriageDomains(trace: Array<Record<string, unknown>>) {
  const triageEvent = [...trace]
    .reverse()
    .find((event) => event.event === "triage_result");
  const domains = Array.isArray(triageEvent?.domains)
    ? triageEvent.domains.filter(
        (domain): domain is string => typeof domain === "string",
      )
    : [];
  return { triageEvent, domains };
}

function getSpecialistActivity(
  detail: InvestigationDetail,
): SpecialistActivity[] {
  const { triageEvent, domains } = getTriageDomains(detail.reasoning_trace);
  const triageDomains = new Set(domains);

  return SPECIALISTS.map((specialist) => {
    const activated = triageDomains.has(specialist.domain);
    let status: SpecialistActivity["status"] = "unavailable";
    let reason = "Activation status was not reported by the reasoning trace.";

    if (triageEvent) {
      if (detail.is_false_alarm) {
        status = "skipped";
        reason =
          "The false-alarm gate prevented specialist activation.";
      } else if (activated) {
        status = "activated";
        reason = "The triage result flagged this domain.";
      } else {
        status = "skipped";
        reason = "The triage result did not flag this domain.";
      }
    }

    return {
      ...specialist,
      status,
      reason,
      findings: detail.claims.filter(
        (claim) => claim.domain.toLowerCase() === specialist.domain,
      ),
    };
  });
}
function statusColor(status: string) {
  if (status === "verified") return "border-emerald-300 bg-emerald-50";
  if (status === "rejected") return "border-red-300 bg-red-50";
  return "border-amber-300 bg-amber-50";
}

function DetailSkeleton() {
  return (
    <div className="mx-auto max-w-7xl animate-pulse px-5 py-8">
      <div className="h-8 w-64 rounded bg-muted" />
      <div className="mt-8 h-40 rounded-xl bg-muted" />
      <div className="mt-4 h-96 rounded-xl bg-muted" />
    </div>
  );
}

function InvestigationContent() {
  const params = useParams<{ runId: string }>();
  const router = useRouter();
  const { connected, checking } = useAPIStatus();
  const runId = params.runId;
  const [detail, setDetail] = useState<InvestigationDetail | null>(null);
  const [evidence, setEvidence] = useState<EvidenceRecord[]>([]);
  const [markdown, setMarkdown] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [evidenceError, setEvidenceError] = useState("");
  const [reportError, setReportError] = useState("");
  const [reloadToken, setReloadToken] = useState(0);
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<string[]>([]);
  const [selectedNodeLabel, setSelectedNodeLabel] = useState("");
  const [tamperJson, setTamperJson] = useState(
    '{\n  "summary": "Tampered report"\n}',
  );
  const [verifyResult, setVerifyResult] = useState<{
    valid: boolean;
    reason?: string;
  } | null>(null);
  const [verifying, setVerifying] = useState(false);

  useEffect(() => {
    let active = true;
    if (checking) return () => { active = false; };
    if (!connected) return () => { active = false; };
    async function load() {
      setLoading(true);
      setError("");
      try {
        const detailResult = await api.investigation(runId);
        if (!active) return;
        setDetail(detailResult);
        setEvidenceError("");
        setReportError("");

        try {
          const evidenceResult = await api.evidence(runId);
          if (!active) return;
          setEvidence(evidenceResult.evidence);
        } catch (caught) {
          if (!active) return;
          setEvidence(detailResult.evidence);
          setEvidenceError(
            caught instanceof Error
              ? caught.message
              : "Evidence endpoint unavailable.",
          );
        }

        try {
          const markdownResult = await api.reportMarkdown(runId);
          if (!active) return;
          setMarkdown(markdownResult);
        } catch (caught) {
          if (!active) return;
          setMarkdown("");
          setReportError(
            caught instanceof Error
              ? caught.message
              : "Report unavailable.",
          );
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof Error ? caught.message : "Unable to load investigation",
          );
        }

      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [checking, connected, reloadToken, runId]);

  const graphNodes = useMemo<Node[]>(() => {
    if (!detail) return [];
    return detail.domino_graph.nodes.map((node) => ({
      id: node.id,
      position: node.position,
      data: { ...node.data },
      className: `rounded-lg border px-3 py-2 text-sm shadow-sm ${statusColor(node.data.status)}`,
      style: {
        width: 250,
        minHeight: 64,
        display: "grid",
        placeItems: "center",
        fontSize: 16,
        textAlign: "center",
      },
    }));
  }, [detail]);

  const graphEdges = useMemo<Edge[]>(() => {
    if (!detail) return [];
    return detail.domino_graph.edges.map((edge) => {
      const status = edge.data.edge_status;
      const color =
        status === "verified"
          ? "#059669"
          : status === "rejected"
            ? "#dc2626"
            : "#d97706";
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        data: { ...edge.data },
        label: status,
        style: { stroke: color },
        labelStyle: { fill: color, fontWeight: 600 },
        markerEnd: { type: MarkerType.ArrowClosed, color },
      };
    });
  }, [detail]);

  const handleNodeClick: NodeMouseHandler = (_, node) => {
    const graphNode = detail?.domino_graph.nodes.find(
      (item) => item.id === node.id,
    );
    if (!graphNode) return;
    setSelectedEvidenceIds(graphNode.data.evidence_ids);
    setSelectedNodeLabel(graphNode.data.label);
  };

  async function verifyStoredSignature(tampered = false) {
    setVerifying(true);
    setVerifyResult(null);
    try {
      let report: Record<string, unknown> | undefined;
      if (tampered) {
        report = JSON.parse(tamperJson) as Record<string, unknown>;
      }
      const result = await api.verifySignature(runId, report);
      setVerifyResult({
        valid: result.signature_valid,
        reason: result.tamper_reason,
      });
    } catch (caught) {
      setVerifyResult({
        valid: false,
        reason:
          caught instanceof Error ? caught.message : "Signature verification failed",
      });
    } finally {
      setVerifying(false);
    }
  }

  function downloadReport() {
    if (!markdown) return;
    const blob = new Blob([markdown], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `causalpin-${runId}.md`;
    anchor.style.display = "none";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  if (!connected) {
    if (checking) return <DetailSkeleton />;
    return (
      <main className="page-stack">
        <OfflinePanel title="Investigation detail is unavailable offline." />
      </main>
    );
  }

  if (loading || checking) return <DetailSkeleton />;

  if (error || !detail) {
    return (
      <main className="detail-error">
        <Card className="max-w-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-red-700">
              <AlertTriangle /> Investigation unavailable
            </CardTitle>
            <CardDescription>{error || "Run not found"}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="outline" onClick={() => router.push("/dashboard")}>
              <ArrowLeft /> Back to dashboard
            </Button>
            <Button onClick={() => setReloadToken((value) => value + 1)}>
              Retry
            </Button>
          </CardContent>
        </Card>
      </main>
    );
  }

  const scenario = String(detail.incident.scenario ?? "");
  const unsigned =
    Object.keys(detail.report_bundle ?? {}).length === 0 &&
    Object.keys(detail.signature ?? {}).length === 0;
  const humanReview =
    detail.regulatory_notices.some((notice) => notice.includes("GUI-0069")) ||
    detail.incident.diagnosis_status === "requires_human_review";
  const injectionWarning = detail.reasoning_trace.some(
    (item) => item.event === "injection_warning_seen" && item.blocked === true,
  );
  const specialistActivity = getSpecialistActivity(detail);
  const timelineItems = getTimelineItems(detail, evidence);
  const usageMode = formatInvestigationMode(detail.usage.exact_mode);
  const usageBasis =
    detail.usage.exact_mode?.toLowerCase() === "replay"
      ? "Estimated replay usage"
      : detail.usage.exact_mode?.toLowerCase() === "live" ||
          detail.usage.exact_mode?.toLowerCase() === "ollama"
        ? "Reported live usage"
        : "Usage basis unavailable";
  const filteredEvidence =
    selectedEvidenceIds.length === 0
      ? evidence
      : evidence.filter((item) =>
          selectedEvidenceIds.includes(item.evidence_id),
        );

  return (
    <main className="page-stack investigation-page">
      <header className="detail-toolbar">
        <div className="detail-toolbar-copy">
          <p className="eyebrow"><span className="eyebrow-index">INVESTIGATION</span> / {scenario.replaceAll("_", " ").toUpperCase() || "RUN DETAIL"}</p>
        </div>
        <div className="detail-toolbar-actions">
          <Button variant="ghost" onClick={() => router.push("/dashboard")}>
            <ArrowLeft /> Dashboard
          </Button>
          <Button
            variant="outline"
            onClick={downloadReport}
            disabled={!markdown || Boolean(reportError)}
          >
            <Download /> Download report
          </Button>
        </div>
      </header>

      <div className="detail-content">
        {humanReview && (
          <div className="mb-6 flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950">
            <ShieldAlert className="mt-0.5 size-5" />
            <div>
              <p className="font-semibold">Human QA Review Required</p>
              <p className="text-sm">
                Regulatory notice GUI-0069 requires qualified human review.
              </p>
            </div>
          </div>
        )}

        {scenario === "prompt_injection" && injectionWarning && (
          <div className="mb-6 flex items-start gap-3 rounded-lg border border-red-300 bg-red-50 p-4 text-red-900">
            <ShieldAlert className="mt-0.5 size-5" />
            <div>
              <p className="font-semibold">
                Diagnosis rejected — blocked prompt-injection warning
              </p>
              <p className="text-sm">
                The untrusted instruction was blocked. The actual API 500
                evidence remains preserved.
              </p>
            </div>
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">{detail.status}</Badge>
                {detail.is_false_alarm && <Badge>False alarm</Badge>}
                {detail.secondary_fault && (
                  <Badge variant="outline">Secondary fault detected</Badge>
                )}
              </div>

              <div className="detail-metadata-row">
                <span><strong>Run ID</strong><code>{detail.run_id}</code></span>
                {detail.created_at && <span><strong>Created</strong>{new Date(detail.created_at).toLocaleString()}</span>}
                <span><strong>Investigation mode</strong>{usageMode}</span>
                <span><strong>Report SHA-256</strong><code>{detail.report_sha256 || "Not generated"}</code></span>
              </div>
              <CardTitle className="mt-3 text-2xl">{detail.summary}</CardTitle>
              <CardDescription>
                {detail.service} · Run {detail.run_id}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-xs uppercase tracking-wider text-muted-foreground">
                    Confidence
                  </p>
                  <p className="mt-1 text-2xl font-semibold">
                    {Math.round(detail.confidence * 100)}%
                  </p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wider text-muted-foreground">
                    Secondary fault
                  </p>
                  <p className="mt-1 font-medium">
                    {detail.secondary_fault ? "Detected" : "Not detected"}
                  </p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wider text-muted-foreground">
                    Report SHA-256
                  </p>
                  <p className="mt-1 break-all font-mono text-xs">
                    {detail.report_sha256 || "Not generated"}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                {unsigned ? (
                  <XCircle className="text-muted-foreground" />
                ) : detail.signature_valid ? (
                  <ShieldCheck className="text-emerald-600" />
                ) : (
                  <ShieldAlert className="text-red-600" />
                )}
                Signature
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="font-medium">
                {unsigned
                  ? "Unsigned / Skipped"
                  : detail.signature_valid
                    ? "Verified"
                    : "Tampered"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {unsigned
                  ? "No report bundle or signature was stored."
                  : "Stored Ed25519 signature status."}
              </p>
            </CardContent>
          </Card>
        </div>

        {scenario === "dual_fault" && (
          <Card className="mt-5">
            <CardHeader>
              <CardTitle>Compound fault analysis</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-lg border p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Primary fault
                </p>
                <p className="mt-1 font-medium">Backend rate limit</p>
              </div>
              <div className="rounded-lg border p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Secondary fault
                </p>
                <p className="mt-1 font-medium">Expired IAM credential</p>
              </div>
            </CardContent>
          </Card>
        )}

        <Card className="mt-5">
          <CardHeader>
            <CardTitle>Usage & estimates</CardTitle>
            <CardDescription>
              {usageBasis}. Values are shown only when the API reports them.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Input tokens
              </p>
              <p className="mt-1 text-xl font-semibold">
                {formatUsageNumber(detail.usage.tokens_in)}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Output tokens
              </p>
              <p className="mt-1 text-xl font-semibold">
                {formatUsageNumber(detail.usage.tokens_out)}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Total tokens
              </p>
              <p className="mt-1 text-xl font-semibold">
                {typeof detail.usage.tokens_in === "number" &&
                typeof detail.usage.tokens_out === "number"
                  ? formatUsageNumber(
                      detail.usage.tokens_in + detail.usage.tokens_out,
                    )
                  : "Unavailable"}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Tool calls
              </p>
              <p className="mt-1 text-xl font-semibold">
                {formatUsageNumber(detail.usage.tool_calls)}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Latency
              </p>
              <p className="mt-1 text-xl font-semibold">
                {typeof detail.usage.latency_ms === "number"
                  ? `${formatUsageNumber(detail.usage.latency_ms)} ms`
                  : "Unavailable"}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                {detail.usage.exact_mode?.toLowerCase() === "replay"
                  ? "Estimated cost"
                  : "Reported cost"}
              </p>
              <p className="mt-1 text-xl font-semibold">
                {formatUsageCost(detail.usage.estimated_cost_usd)}
              </p>
            </div>
          </CardContent>
        </Card>

        <section className="mt-8">
          <div className="mb-4">
            <h2 className="text-xl font-semibold">Specialist activity</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Five implemented specialists are shown with trace-derived activation
              state. Four additional slots are not defined in the current
              codebase or documentation.
            </p>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Coordinator execution</CardTitle>
              <CardDescription>
                Actual coordinator behavior from the current backend
                implementation.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-lg border p-3">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Execution mode
                </p>
                <p className="mt-1 font-medium">Sequential</p>
              </div>
              <div className="rounded-lg border p-3">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Parallel execution
                </p>
                <p className="mt-1 font-medium">Not used</p>
              </div>
              <div className="rounded-lg border p-3">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Investigation status
                </p>
                <p className="mt-1 font-medium">{detail.status}</p>
              </div>
            </CardContent>
          </Card>

          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {specialistActivity.map((specialist) => (
              <Card key={specialist.domain}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{specialist.name}</CardTitle>
                      <CardDescription className="mt-1 capitalize">
                        {specialist.domain} domain
                      </CardDescription>
                    </div>
                    <Badge
                      variant={
                        specialist.status === "activated"
                          ? "default"
                          : specialist.status === "skipped"
                            ? "outline"
                            : "secondary"
                      }
                    >
                      {specialist.status === "activated"
                        ? "Activated"
                        : specialist.status === "skipped"
                          ? "Skipped"
                          : "Status unavailable"}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div>
                    <p className="text-xs uppercase tracking-wider text-muted-foreground">
                      Activation reason
                    </p>
                    <p className="mt-1 text-sm">{specialist.reason}</p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-wider text-muted-foreground">
                      Investigation findings
                    </p>
                    {specialist.findings.length === 0 ? (
                      <p className="mt-1 text-sm text-muted-foreground">
                        {specialist.status === "activated"
                          ? "No specialist finding was reported."
                          : "No finding is available for this specialist."}
                      </p>
                    ) : (
                      <div className="mt-2 space-y-2">
                        {specialist.findings.map((finding, index) => (
                          <div
                            key={`${finding.hypothesis}-${index}`}
                            className="rounded-lg border p-3"
                          >
                            <p className="text-sm font-medium">
                              {finding.hypothesis}
                            </p>
                            <p className="mt-1 text-xs text-muted-foreground">
                              {finding.failure_class}
                              {finding.evidence_ids.length > 0 &&
                                ` · Evidence ${finding.evidence_ids.join(", ")}`}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}

            {UNIMPLEMENTED_SPECIALIST_SLOTS.map((name) => (
              <Card key={name} className="border-dashed">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{name}</CardTitle>
                      <CardDescription className="mt-1">
                        Domain not reported
                      </CardDescription>
                    </div>
                    <Badge variant="secondary">Not implemented</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div>
                    <p className="text-xs uppercase tracking-wider text-muted-foreground">
                      Activation status
                    </p>
                    <p className="mt-1 text-sm">
                      No specialist definition or API status is available.
                    </p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-wider text-muted-foreground">
                      Investigation findings
                    </p>
                    <p className="mt-1 text-sm text-muted-foreground">
                      No finding is available.
                    </p>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        <section className="mt-8">
          <div className="mb-4">
            <h2 className="text-xl font-semibold">Source-backed timeline</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Chronological events from evidence, reasoning trace, and causal
              claims. Relationships are labeled by their API verification status.
            </p>
          </div>
          {evidenceError && (
            <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
              Evidence endpoint unavailable. Showing evidence included in the
              investigation detail when available.
            </div>
          )}
          <Card>
            <CardContent className="pt-6">
              {timelineItems.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No timeline events were reported by the investigation API.
                </p>
              ) : (
                <div className="space-y-4">
                  {timelineItems.map((item) => (
                    <div
                      key={item.id}
                      className="grid gap-3 rounded-lg border p-4 sm:grid-cols-[170px_1fr]"
                    >
                      <div>
                        <p className="text-xs uppercase tracking-wider text-muted-foreground">
                          {formatTimestamp(item.timestamp)}
                        </p>
                        <Badge
                          variant={
                            item.status === "verified"
                              ? "default"
                              : item.status === "rejected"
                                ? "destructive"
                                : "outline"
                          }
                          className="mt-2"
                        >
                          {item.status === "source"
                            ? "Source-backed evidence"
                            : item.status === "unavailable"
                              ? "Evidence unavailable"
                            : item.status === "verified"
                              ? "Verified relationship"
                              : item.status === "rejected"
                                ? "Rejected relationship"
                                : item.status === "inferred"
                                  ? "Inferred relationship"
                                  : "Reasoning trace"}
                        </Badge>
                      </div>
                      <div>
                        <p className="font-medium">{item.title}</p>
                        {item.relationship && (
                          <p className="mt-1 text-sm">{item.relationship}</p>
                        )}
                        <p className="mt-2 text-xs text-muted-foreground">
                          Source: {item.source}
                        </p>
                        {item.evidenceIds.length > 0 && (
                          <p className="mt-1 text-xs text-muted-foreground">
                            Evidence references: {item.evidenceIds.join(", ")}
                          </p>
                        )}
                        {item.details && (
                          <p className="mt-2 text-sm text-muted-foreground">
                            {item.details}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </section>

        <section className="mt-8">
          <h2 className="mb-4 text-xl font-semibold">Causal domino graph</h2>
          <Card className="p-0">
            <div className="h-[440px] investigation-flow">
              {graphNodes.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                  No causal graph available.
                </div>
              ) : (
                <ReactFlow
                  nodes={graphNodes}
                  edges={graphEdges}
                  onNodeClick={handleNodeClick}
                  fitView
                  nodesDraggable={false}
                  nodesConnectable={false}
                  edgesReconnectable={false}
                  elementsSelectable={false}
                  zoomOnScroll={false}
                  zoomOnPinch={false}
                  zoomOnDoubleClick={false}
                  panOnDrag={false}
                  panOnScroll={false}
                  minZoom={0.4}
                  maxZoom={0.9}
                  fitViewOptions={{ padding: 0.28, maxZoom: 0.9 }}
                >
                  <Background />
                </ReactFlow>
              )}
            </div>
          </Card>
          {selectedNodeLabel && (
            <button className="evidence-filter-note" onClick={() => { setSelectedEvidenceIds([]); setSelectedNodeLabel(""); }}>
              Evidence filtered to node: {selectedNodeLabel} · clear filter
            </button>
          )}
        </section>

        <section className="mt-8 grid gap-5 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Root causes</CardTitle>
              <CardDescription>Verified causal claims</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {detail.root_causes.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No verified root cause.
                </p>
              ) : (
                detail.root_causes.map((claim, index) => (
                  <div key={index} className="rounded-lg border p-3">
                    <p className="font-medium">{claim.hypothesis}</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {claim.domain} · {claim.failure_class}
                    </p>
                    {claim.is_secondary_fault && (
                      <Badge variant="outline" className="mt-2">
                        Secondary fault
                      </Badge>
                    )}
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Ruled-out hypotheses</CardTitle>
              <CardDescription>
                Claims rejected by available evidence
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {detail.ruled_out_hypotheses.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No hypotheses were ruled out.
                </p>
              ) : (
                detail.ruled_out_hypotheses.map((item, index) => (
                  <div key={index} className="rounded-lg border p-3">
                    <p className="font-medium">{item.hypothesis}</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {item.reason}
                    </p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </section>

        {scenario === "missing_logs" && (
          <Card className="mt-5">
            <CardHeader>
              <CardTitle>Missing evidence cards</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {detail.missing_evidence_cards.map((item, index) => (
                <div key={index} className="rounded-lg border p-3">
                  <p className="font-medium">{item.hint}</p>
                  <p className="text-sm text-muted-foreground">
                    {item.needed_evidence}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        <section className="mt-8">
          <Tabs defaultValue="evidence">
            <TabsList>
              <TabsTrigger value="evidence">Evidence</TabsTrigger>
              <TabsTrigger value="audit">Security audit</TabsTrigger>
              <TabsTrigger value="trace">Reasoning trace</TabsTrigger>
              <TabsTrigger value="report">Markdown report</TabsTrigger>
              <TabsTrigger value="signature">Signature test</TabsTrigger>
            </TabsList>

            <TabsContent value="evidence" className="mt-4">
              <Card>
                <CardHeader>
                  <CardTitle>
                    {selectedNodeLabel
                      ? `Evidence for ${selectedNodeLabel}`
                      : "Evidence records"}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {evidenceError && filteredEvidence.length === 0 ? (
                    <div className="space-y-3">
                      <p className="text-sm text-muted-foreground">
                        Evidence is unavailable because the evidence endpoint failed.
                      </p>
                      <Button
                        variant="outline"
                        onClick={() =>
                          setReloadToken((value) => value + 1)
                        }
                      >
                        Retry evidence
                      </Button>
                    </div>
                  ) : filteredEvidence.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      No evidence records were returned for this investigation.
                    </p>
                  ) : (
                    filteredEvidence.map((item) => (
                      <div key={item.evidence_id} className="rounded-lg border p-4">
                        <div className="flex flex-wrap justify-between gap-2">
                          <p className="font-mono text-xs">{item.evidence_id}</p>
                          <div className="flex flex-wrap gap-2">
                            <Badge variant="outline">{item.status}</Badge>
                            {item.injection_flagged && <Badge variant="destructive">Prompt injection flagged</Badge>}
                          </div>
                        </div>
                        <p className="mt-2 text-sm">{item.redacted_content}</p>
                        {item.missing_reason && <p className="mt-2 text-xs text-muted-foreground">Missing: {item.missing_reason}</p>}
                        {Object.keys(item.redaction_counts ?? {}).length > 0 && <p className="mt-2 text-xs text-muted-foreground">Redactions: {Object.entries(item.redaction_counts ?? {}).map(([kind, count]) => `${kind} ${count}`).join(" · ")}</p>}
                        <p className="mt-2 text-xs text-muted-foreground">
                          {item.source_ref} · {item.timestamp_utc}
                        </p>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="audit" className="mt-4">
              <Card>
                <CardHeader>
                  <CardTitle>Security audit</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {detail.security_audit.map((event, index) => (
                    <pre key={index} className="overflow-x-auto rounded-lg border bg-muted/40 p-3 text-xs">
                      {formatValue(event)}
                    </pre>
                  ))}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="trace" className="mt-4">
              <Card>
                <CardHeader>
                  <CardTitle>Reasoning trace</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {detail.reasoning_trace.map((event, index) => (
                    <pre key={index} className="overflow-x-auto rounded-lg border bg-muted/40 p-3 text-xs">
                      {formatValue(event)}
                    </pre>
                  ))}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="report" className="mt-4">
              <Card>
                <CardHeader>
                  <CardTitle>Generated report</CardTitle>
                </CardHeader>
                <CardContent>
                  {reportError ? (
                    <div className="space-y-3">
                      <p className="text-sm text-muted-foreground">
                        Markdown report unavailable: {reportError}
                      </p>
                      <Button
                        variant="outline"
                        onClick={() =>
                          setReloadToken((value) => value + 1)
                        }
                      >
                        Retry report
                      </Button>
                    </div>
                  ) : (
                    <article className="prose prose-sm max-w-none prose-headings:tracking-tight">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {markdown}
                      </ReactMarkdown>
                    </article>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="signature" className="mt-4">
              <Card>
                <CardHeader>
                  <CardTitle>Signature verification & tamper test</CardTitle>
                  <CardDescription>
                    Verify the stored report or submit a modified report object.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex flex-wrap gap-2">
                    <Button
                      onClick={() => void verifyStoredSignature(false)}
                      disabled={verifying || unsigned}
                    >
                      {verifying ? <LoaderCircle className="animate-spin" /> : <FileCheck2 />}
                      Verify stored signature
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => void verifyStoredSignature(true)}
                      disabled={verifying || unsigned}
                    >
                      Test tampered report
                    </Button>
                  </div>
                  <textarea
                    aria-label="Tampered report JSON"
                    className="min-h-40 w-full rounded-lg border bg-background p-3 font-mono text-xs"
                    value={tamperJson}
                    onChange={(event) => setTamperJson(event.target.value)}
                  />
                  {verifyResult && (
                    <div
                      className={`flex items-start gap-2 rounded-lg border p-3 ${
                        verifyResult.valid
                          ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                          : "border-red-300 bg-red-50 text-red-900"
                      }`}
                    >
                      {verifyResult.valid ? <CheckCircle2 /> : <XCircle />}
                      <div>
                        <p className="font-medium">
                          {verifyResult.valid ? "Signature verified" : "Signature invalid"}
                        </p>
                        {verifyResult.reason && (
                          <p className="text-sm">{verifyResult.reason}</p>
                        )}
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </section>
      </div>
    </main>
  );
}

export default function InvestigationPage() {
  return (
    <Suspense fallback={<DetailSkeleton />}>
      <InvestigationContent />
    </Suspense>
  );
}
