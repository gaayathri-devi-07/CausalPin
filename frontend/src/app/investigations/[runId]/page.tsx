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
import { ApprovalPanel } from "@/components/approval-panel";
import {
  api,
  formatInvestigationMode,
  type ApprovalPackage,
  EvidenceRecord,
  InvestigationDetail,
} from "@/lib/api";
import { useSessionUser } from "@/lib/use-session-user";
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
  const user = useSessionUser();
  const runId = params.runId;
  const [detail, setDetail] = useState<InvestigationDetail | null>(null);
  const [approval, setApproval] = useState<ApprovalPackage | null>(null);
  const [evidence, setEvidence] = useState<EvidenceRecord[]>([]);
  const [markdown, setMarkdown] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [partialError, setPartialError] = useState("");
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
    if (checking)
      return () => {
        active = false;
      };
    if (!connected)
      return () => {
        active = false;
      };
    async function load() {
      setLoading(true);
      setError("");
      setPartialError("");
      try {
        const detailResult = await api.investigation(runId);
        const [evidenceResult, markdownResult, approvalResult] =
          await Promise.allSettled([
            api.evidence(runId),
            api.reportMarkdown(runId),
            api.approvalPackage(runId),
          ]);
        if (!active) return;
        setDetail(detailResult);
        setEvidence(
          evidenceResult.status === "fulfilled"
            ? evidenceResult.value.evidence
            : detailResult.evidence,
        );
        setMarkdown(
          markdownResult.status === "fulfilled" ? markdownResult.value : "",
        );
        setApproval(
          approvalResult.status === "fulfilled" ? approvalResult.value : null,
        );
        const unavailable = [
          evidenceResult.status === "rejected" ? "evidence export" : "",
          markdownResult.status === "rejected" ? "Markdown report" : "",
          approvalResult.status === "rejected" ? "approval package" : "",
        ].filter(Boolean);
        if (unavailable.length > 0) {
          setPartialError(
            `${unavailable.join(", ")} could not be loaded. The diagnosis remains available.`,
          );
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof Error
              ? caught.message
              : "Unable to load investigation",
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
          caught instanceof Error
            ? caught.message
            : "Signature verification failed",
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
          <p className="eyebrow">
            <span className="eyebrow-index">INVESTIGATION</span> /{" "}
            {scenario.replaceAll("_", " ").toUpperCase() || "RUN DETAIL"}
          </p>
        </div>
        <div className="detail-toolbar-actions">
          <Button variant="ghost" onClick={() => router.push("/dashboard")}>
            <ArrowLeft /> Dashboard
          </Button>
          <Button
            variant="outline"
            onClick={downloadReport}
            disabled={!markdown}
          >
            <Download /> Download report
          </Button>
        </div>
      </header>

      <div className="detail-content">
        {detail.incident.data_origin === "synthetic" && (
          <div
            className="mb-6 rounded-lg border border-sky-300 bg-sky-50 p-4 text-sm text-sky-950"
            role="note"
          >
            <strong>Synthetic operational data.</strong> This case was generated
            for evaluation. Its source events are stored in PostgreSQL and
            investigated in observed mode; it contains no customer records.
          </div>
        )}
        {partialError && (
          <div
            className="mb-6 flex flex-wrap items-center gap-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
            role="alert"
          >
            <span>{partialError}</span>
            <Button
              variant="outline"
              onClick={() => setReloadToken((value) => value + 1)}
            >
              Retry supporting views
            </Button>
          </div>
        )}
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

        {injectionWarning && (
          <div className="mb-6 flex items-start gap-3 rounded-lg border border-red-300 bg-red-50 p-4 text-red-900">
            <ShieldAlert className="mt-0.5 size-5" />
            <div>
              <p className="font-semibold">
                Diagnosis rejected — blocked prompt-injection warning
              </p>
              <p className="text-sm">
                The untrusted instruction was blocked. Retrieved source evidence
                remains available for independent review.
              </p>
            </div>
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">{detail.status}</Badge>
                <Badge variant="outline">
                  {formatInvestigationMode(detail.usage.exact_mode)}
                </Badge>
                {detail.is_false_alarm && <Badge>False alarm</Badge>}
                {detail.secondary_fault && (
                  <Badge variant="outline">Secondary fault detected</Badge>
                )}
              </div>

              <div className="detail-metadata-row">
                <span>
                  <strong>Run ID</strong>
                  <code>{detail.run_id}</code>
                </span>
                {detail.created_at && (
                  <span>
                    <strong>Created</strong>
                    {new Date(detail.created_at).toLocaleString()}
                  </span>
                )}
                <span>
                  <strong>Report SHA-256</strong>
                  <code>{detail.report_sha256 || "Not generated"}</code>
                </span>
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

        {approval && (
          <ApprovalPanel
            packageData={approval}
            onDecision={setApproval}
            canReview={
              user?.role === "commander" || user?.role === "qa_reviewer"
            }
          />
        )}

        <Card className="mt-5">
          <CardHeader>
            <CardTitle>
              {detail.usage.exact_mode === "replay"
                ? "Replay usage"
                : "Investigation usage"}
            </CardTitle>
            <CardDescription>
              {detail.usage.exact_mode === "replay"
                ? "Replay token estimates are not metered provider usage."
                : "Recorded source and model activity for this run."}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-3">
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                LLM tokens
              </p>
              <p className="mt-1 text-xl font-semibold">
                {detail.usage.tokens_in == null ||
                detail.usage.tokens_out == null
                  ? "Unknown"
                  : detail.usage.tokens_in + detail.usage.tokens_out}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Tool calls
              </p>
              <p className="mt-1 text-xl font-semibold">
                {detail.usage.tool_calls ?? 0}
              </p>
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                Model latency
              </p>
              <p className="mt-1 text-xl font-semibold">
                {detail.usage.latency_ms ?? 0} ms
              </p>
            </div>
          </CardContent>
        </Card>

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
            <button
              className="evidence-filter-note"
              onClick={() => {
                setSelectedEvidenceIds([]);
                setSelectedNodeLabel("");
              }}
            >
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

        {detail.missing_evidence_cards.length > 0 && (
          <Card className="mt-5">
            <CardHeader>
              <CardTitle>Missing evidence</CardTitle>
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
                  {filteredEvidence.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      {selectedNodeLabel
                        ? "No evidence records match this node."
                        : "No evidence records are available for this investigation."}
                    </p>
                  ) : (
                    filteredEvidence.map((item) => (
                      <div
                        id={`evidence-${item.evidence_id}`}
                        key={item.evidence_id}
                        className="scroll-mt-24 rounded-lg border p-4"
                      >
                        <div className="flex flex-wrap justify-between gap-2">
                          <p className="font-mono text-xs">
                            {item.evidence_id}
                          </p>
                          <div className="flex flex-wrap gap-2">
                            <Badge variant="outline">{item.status}</Badge>
                            {item.injection_flagged && (
                              <Badge variant="destructive">
                                Prompt injection flagged
                              </Badge>
                            )}
                          </div>
                        </div>
                        <p className="mt-2 text-sm">{item.redacted_content}</p>
                        {item.missing_reason && (
                          <p className="mt-2 text-xs text-muted-foreground">
                            Missing: {item.missing_reason}
                          </p>
                        )}
                        {Object.keys(item.redaction_counts ?? {}).length >
                          0 && (
                          <p className="mt-2 text-xs text-muted-foreground">
                            Redactions:{" "}
                            {Object.entries(item.redaction_counts ?? {})
                              .map(([kind, count]) => `${kind} ${count}`)
                              .join(" · ")}
                          </p>
                        )}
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
                    <pre
                      key={index}
                      className="overflow-x-auto rounded-lg border bg-muted/40 p-3 text-xs"
                    >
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
                    <pre
                      key={index}
                      className="overflow-x-auto rounded-lg border bg-muted/40 p-3 text-xs"
                    >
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
                  <article className="prose prose-sm max-w-none prose-headings:tracking-tight">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {markdown}
                    </ReactMarkdown>
                  </article>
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
                      {verifying ? (
                        <LoaderCircle className="animate-spin" />
                      ) : (
                        <FileCheck2 />
                      )}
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
                          {verifyResult.valid
                            ? "Signature verified"
                            : "Signature invalid"}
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
