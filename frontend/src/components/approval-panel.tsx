"use client";

import { useState } from "react";
import {
  ArrowDownToLine,
  ArrowUpRight,
  Check,
  CircleAlert,
  LockKeyhole,
  RotateCcw,
  ShieldCheck,
  X,
} from "lucide-react";

import { api, type ApprovalPackage, type EvidenceChallenge } from "@/lib/api";

type Choice = "approve" | "reject" | "request_more_investigation";

const choiceCopy: Record<Choice, { label: string; button: string }> = {
  approve: { label: "Approve recommendation", button: "Record approval" },
  reject: { label: "Reject recommendation", button: "Record rejection" },
  request_more_investigation: {
    label: "Request more investigation",
    button: "Send back for investigation",
  },
};

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function ApprovalPanel({
  packageData,
  onDecision,
  canReview,
}: {
  packageData: ApprovalPackage;
  onDecision: (next: ApprovalPackage) => void;
  canReview: boolean;
}) {
  const [choice, setChoice] = useState<Choice | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [challengeResult, setChallengeResult] =
    useState<EvidenceChallenge | null>(null);
  const pending = packageData.approval.status === "AWAITING_REVIEW";
  const blocked =
    packageData.approval.status === "BLOCKED_INSUFFICIENT_EVIDENCE";

  async function submitDecision(event: React.FormEvent) {
    event.preventDefault();
    if (!choice || !pending || !canReview) return;
    if (choice !== "approve" && !comment.trim()) {
      setError("Add a reason for this decision.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      onDecision(
        await api.decideApproval(packageData.run_id, choice, comment.trim()),
      );
      setChoice(null);
      setComment("");
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "The decision could not be recorded.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function downloadMarkdown() {
    try {
      download(
        `causalpin-approval-${packageData.run_id}.md`,
        await api.approvalMarkdown(packageData.run_id),
        "text/markdown",
      );
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "The package could not be downloaded.",
      );
    }
  }

  async function runChallenge() {
    if (!challengeId) return;
    try {
      setError("");
      setChallengeResult(
        await api.challengeApproval(packageData.run_id, challengeId),
      );
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Evidence challenge failed.",
      );
    }
  }

  return (
    <section
      className="mt-6 overflow-hidden rounded-2xl border border-border bg-card shadow-[0_16px_50px_-32px_rgba(20,26,55,0.6)]"
      aria-labelledby="approval-heading"
    >
      <div className="relative overflow-hidden bg-[radial-gradient(circle_at_top_right,#3158a7_0%,#172446_34%,#0c1428_78%)] px-6 py-7 text-white sm:px-8">
        <div
          className="absolute -right-12 -top-20 size-72 rounded-full border border-white/10"
          aria-hidden="true"
        />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">
              <ShieldCheck size={15} /> Round 2 decision package
            </p>
            <h2
              id="approval-heading"
              className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl"
            >
              From diagnosis to a human decision.
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-200">
              {blocked
                ? "Evidence is too weak to recommend an operational change."
                : "A scoped recommendation with evidence, risk, validation, and rollback. Every change remains unapplied."}
            </p>
          </div>
          <span className="rounded-full border border-white/20 bg-[#e9f2ff] px-3 py-1.5 text-xs font-semibold tracking-wide text-[#142348]">
            {packageData.approval.status.replaceAll("_", " ")}
          </span>
        </div>
        <div className="relative mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-white/15 bg-[#20365d] p-4">
            <span className="text-xs uppercase tracking-wider text-slate-200">
              Recommended actions
            </span>
            <strong className="mt-1 block text-2xl text-white">
              {packageData.actions.length}
            </strong>
          </div>
          <div className="rounded-xl border border-white/15 bg-[#20365d] p-4">
            <span className="text-xs uppercase tracking-wider text-slate-200">
              Diagnostic confidence
            </span>
            <strong className="mt-1 block text-2xl text-white">
              {Math.round(packageData.incident.confidence * 100)}%
            </strong>
          </div>
          <div className="rounded-xl border border-white/15 bg-[#20365d] p-4">
            <span className="text-xs uppercase tracking-wider text-slate-200">
              Execution
            </span>
            <strong className="mt-1 flex items-center gap-2 text-lg text-white">
              <LockKeyhole size={18} /> Never automatic
            </strong>
          </div>
        </div>
      </div>

      <div className="space-y-5 p-5 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.17em] text-muted-foreground">
              Decision brief
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              Review each proposed change against the retrieved source records.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-xs font-medium hover:bg-muted"
              onClick={() =>
                download(
                  `causalpin-approval-${packageData.run_id}.json`,
                  JSON.stringify(packageData, null, 2),
                  "application/json",
                )
              }
            >
              <ArrowDownToLine size={14} /> JSON
            </button>
            <button
              className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-xs font-medium hover:bg-muted"
              onClick={() => void downloadMarkdown()}
            >
              <ArrowDownToLine size={14} /> Markdown
            </button>
          </div>
        </div>

        {packageData.actions.map((action, index) => (
          <article
            key={action.action_id}
            className="overflow-hidden rounded-xl border border-border bg-background"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-muted/35 px-5 py-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Proposed action {index + 1} ·{" "}
                  {action.kind.replaceAll("_", " ")}
                </p>
                <h3 className="mt-1 text-lg font-semibold">
                  {action.target_component}
                </h3>
              </div>
              <span className="rounded-full bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-700 dark:text-amber-300">
                NOT APPLIED
              </span>
            </div>
            <div className="grid gap-5 p-5 lg:grid-cols-[1.3fr_1fr]">
              <div className="space-y-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Proposed change
                  </p>
                  <p className="mt-1 text-sm leading-6">
                    {action.proposed_change}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Why this action
                  </p>
                  <p className="mt-1 text-sm leading-6">
                    {action.justification}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Affected components
                  </p>
                  <p className="mt-1 text-sm">
                    {action.affected_components.join(" · ")}
                  </p>
                </div>
                {action.reported_location && (
                  <p className="text-xs text-muted-foreground">
                    Reported location: <code>{action.reported_location}</code> ·
                    not independently verified
                  </p>
                )}
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Supporting evidence
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {action.evidence_ids.map((id) => (
                      <a
                        key={id}
                        href={`#evidence-${id}`}
                        className="inline-flex items-center gap-1 rounded-md border border-border bg-muted/40 px-2.5 py-1 text-xs font-mono hover:bg-muted"
                      >
                        {id.slice(0, 12)} <ArrowUpRight size={12} />
                      </a>
                    ))}
                  </div>
                </div>
              </div>
              <div className="space-y-3">
                <div className="rounded-lg border border-amber-400/30 bg-amber-500/5 p-4">
                  <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-700 dark:text-amber-300">
                    <CircleAlert size={14} /> Risk
                  </p>
                  <ul className="mt-2 space-y-1 text-sm leading-5">
                    {action.risks.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-emerald-400/30 bg-emerald-500/5 p-4">
                  <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                    <Check size={14} /> Validation
                  </p>
                  <ul className="mt-2 space-y-1 text-sm leading-5">
                    {action.validation_plan.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-sky-400/30 bg-sky-500/5 p-4">
                  <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-700 dark:text-sky-300">
                    <RotateCcw size={14} /> Rollback
                  </p>
                  <ul className="mt-2 space-y-1 text-sm leading-5">
                    {action.rollback_plan.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </article>
        ))}

        {blocked && (
          <div className="rounded-xl border border-amber-400/35 bg-amber-500/5 p-5">
            <p className="font-semibold">Investigation must continue</p>
            <p className="mt-1 text-sm text-muted-foreground">
              No action is offered until a causal finding cites retrieved
              evidence.
            </p>
            {packageData.missing_evidence.length > 0 && (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm">
                {packageData.missing_evidence.map((item, index) => (
                  <li key={`${item}-${index}`}>{item}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        {packageData.actions.length > 0 && (
          <details className="rounded-xl border border-border bg-muted/20 p-5">
            <summary className="cursor-pointer text-sm font-semibold">
              Evidence challenge · test recommendation resilience
            </summary>
            <p className="mt-2 text-sm text-muted-foreground">
              Temporarily withhold one cited source record to see which actions
              lose support. This preview never changes the saved package.
            </p>
            <fieldset className="mt-4 grid gap-2">
              <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Evidence to withhold
              </legend>
              {[
                ...new Set(
                  packageData.actions.flatMap((action) => action.evidence_ids),
                ),
              ].map((id) => (
                <label
                  key={id}
                  className="flex cursor-pointer items-center gap-3 rounded-lg border border-border bg-background p-3 text-xs"
                >
                  <input
                    type="radio"
                    name={`challenge-${packageData.run_id}`}
                    value={id}
                    checked={challengeId === id}
                    onChange={() => {
                      setChallengeId(id);
                      setChallengeResult(null);
                    }}
                  />
                  <span className="break-all font-mono">{id}</span>
                </label>
              ))}
            </fieldset>
            <button
              type="button"
              disabled={!challengeId}
              className="mt-4 rounded-lg border border-border bg-background px-4 py-2 text-sm font-semibold hover:bg-muted disabled:opacity-50"
              onClick={() => void runChallenge()}
            >
              Preview evidence challenge
            </button>
            {challengeResult && (
              <div
                className="mt-4 rounded-lg border border-amber-400/35 bg-amber-500/5 p-4"
                role="status"
              >
                <p className="font-semibold">
                  {challengeResult.blocked_actions.length} of{" "}
                  {packageData.actions.length} actions would lose support
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {challengeResult.interpretation}
                </p>
              </div>
            )}
          </details>
        )}

        {packageData.approval.decision && (
          <div className="rounded-xl border border-emerald-400/30 bg-emerald-500/5 p-5">
            <p className="font-semibold">
              Human decision recorded:{" "}
              {packageData.approval.status.replaceAll("_", " ")}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {packageData.approval.decision.actor_name} ·{" "}
              {new Date(
                packageData.approval.decision.decided_at,
              ).toLocaleString()}
            </p>
            {packageData.approval.decision.comment && (
              <p className="mt-3 text-sm">
                {packageData.approval.decision.comment}
              </p>
            )}
            <p className="mt-3 text-xs font-medium">
              The proposed change has not been executed.
            </p>
          </div>
        )}

        {pending && canReview && (
          <div className="rounded-xl border border-border bg-muted/25 p-5">
            <p className="text-xs font-semibold uppercase tracking-[0.17em] text-muted-foreground">
              Human approval gate
            </p>
            <h3 className="mt-1 text-lg font-semibold">
              Choose the next decision
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Your decision is recorded once. It never deploys or applies a
              change.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                className="rounded-lg bg-emerald-700 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-800"
                onClick={() => setChoice("approve")}
              >
                Approve
              </button>
              <button
                className="rounded-lg border border-border px-3.5 py-2 text-sm font-semibold hover:bg-muted"
                onClick={() => setChoice("reject")}
              >
                Reject
              </button>
              <button
                className="rounded-lg border border-border px-3.5 py-2 text-sm font-semibold hover:bg-muted"
                onClick={() => setChoice("request_more_investigation")}
              >
                Request more investigation
              </button>
            </div>
            {choice && (
              <form
                className="mt-5 space-y-3 border-t border-border pt-5"
                onSubmit={(event) => void submitDecision(event)}
              >
                <label
                  className="block text-sm font-semibold"
                  htmlFor="approval-comment"
                >
                  {choiceCopy[choice].label}
                </label>
                <textarea
                  id="approval-comment"
                  className="min-h-24 w-full rounded-lg border border-border bg-background p-3 text-sm"
                  maxLength={2000}
                  placeholder="Document your reasoning for the audit record"
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busy}
                    className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-60"
                  >
                    {busy ? "Recording…" : choiceCopy[choice].button}
                  </button>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-2 text-sm"
                    onClick={() => setChoice(null)}
                  >
                    <X size={14} /> Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        )}
        {pending && !canReview && (
          <p className="rounded-lg border border-border bg-muted/40 p-4 text-sm text-muted-foreground">
            Your account can inspect this package. An incident commander or QA
            reviewer records the decision.
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="rounded-lg border border-red-400/40 bg-red-500/5 p-3 text-sm text-red-700 dark:text-red-300"
          >
            {error}
          </p>
        )}
        <p className="border-t border-border pt-4 text-xs text-muted-foreground">
          Package SHA-256:{" "}
          <code className="break-all">{packageData.package_sha256}</code> ·{" "}
          {packageData.execution_boundary}
        </p>
      </div>
    </section>
  );
}
