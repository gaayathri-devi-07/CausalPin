export type Scenario = {
  id: string;
  title: string;
  failure_classes: string[];
};

export type InvestigationListItem = {
  run_id: string;
  status: string;
  service: string;
  title: string;
  created_at: string;
  confidence: number;
  signature_valid: boolean;
  approval_status?: string;
  mode?: string | null;
  data_origin?: string | null;
};

export function formatInvestigationSource(run: InvestigationListItem): string {
  return run.data_origin === "synthetic" && run.mode === "observed"
    ? "Synthetic observed"
    : formatInvestigationMode(run.mode);
}

export function formatInvestigationMode(mode?: string | null): string {
  switch (mode?.toLowerCase()) {
    case "replay":
      return "Replay";
    case "observed":
      return "Observed";
    case "live":
      return "Live model";
    case "ollama":
      return "Ollama";
    default:
      return "Mode unavailable";
  }
}

export type ApprovalAction = {
  action_id: string;
  kind: string;
  target_component: string;
  reported_location: string | null;
  location_verified: boolean;
  proposed_change: string;
  justification: string;
  risks: string[];
  affected_components: string[];
  validation_plan: string[];
  rollback_plan: string[];
  claim_id: string;
  evidence_ids: string[];
  execution_status: "NOT_APPLIED";
};

export type ApprovalPackage = {
  schema_version: "round2.v1";
  run_id: string;
  created_at: string;
  incident: {
    service: string;
    summary: string;
    status: string;
    confidence: number;
    report_sha256: string;
  };
  recommendation_status: "READY_FOR_REVIEW" | "NEEDS_MORE_EVIDENCE";
  actions: ApprovalAction[];
  missing_evidence: string[];
  approval: {
    status:
      | "AWAITING_REVIEW"
      | "BLOCKED_INSUFFICIENT_EVIDENCE"
      | "APPROVED_NOT_APPLIED"
      | "REJECTED"
      | "MORE_INVESTIGATION_REQUESTED";
    decision: null | {
      choice: "approve" | "reject" | "request_more_investigation";
      status: string;
      actor_name: string;
      actor_role: string;
      comment: string;
      decided_at: string;
      package_sha256: string;
    };
  };
  execution_boundary: string;
  package_sha256: string;
};

export type EvidenceChallenge = {
  schema_version: "round2.challenge.v1";
  run_id: string;
  excluded_evidence_ids: string[];
  blocked_actions: Array<{ action_id: string; missing_evidence_ids: string[] }>;
  remaining_action_ids: string[];
  stored_package_changed: false;
  interpretation: string;
};

export type UsageReport = {
  total_runs: number;
  models_used: string[];
  total_tool_calls: number;
  total_tokens_saved_by_triage: number;
  external_services: string[];
};

export type CausalClaim = {
  from_node: string;
  to_node: string;
  domain: string;
  failure_class: string;
  hypothesis: string;
  evidence_ids: string[];
  cause_ts: string;
  effect_ts: string;
  is_secondary_fault: boolean;
};

export type RuledOutHypothesis = {
  hypothesis: string;
  rejected_by_evidence_ids: string[];
  reason: string;
};

export type MissingEvidence = {
  hint: string;
  needed_evidence: string;
  source_ref?: string | null;
};

export type EvidenceRecord = {
  evidence_id: string;
  source_ref: string;
  timestamp_utc: string;
  redacted_content: string;
  injection_flagged: boolean;
  redaction_counts: Record<string, number>;
  status: string;
  missing_reason?: string | null;
};

export type GraphNode = {
  id: string;
  type: string;
  position: { x: number; y: number };
  data: {
    label: string;
    node_kind: string;
    domain: string;
    status: string;
    is_secondary_fault: boolean;
    evidence_ids: string[];
  };
};

export type GraphEdge = {
  id: string;
  source: string;
  target: string;
  type: string;
  data: {
    edge_status: string;
    evidence_ids: string[];
    domain: string;
    is_secondary_fault: boolean;
  };
};

export type InvestigationDetail = {
  run_id: string;
  status: string;
  service: string;
  summary: string;
  incident: Record<string, unknown>;
  root_causes: CausalClaim[];
  claims: CausalClaim[];
  ruled_out_hypotheses: RuledOutHypothesis[];
  missing_evidence_cards: MissingEvidence[];
  regulatory_notices: string[];
  security_audit: Array<Record<string, unknown>>;
  evidence: EvidenceRecord[];
  reasoning_trace: Array<Record<string, unknown>>;
  domino_graph: { nodes: GraphNode[]; edges: GraphEdge[] };
  usage: {
    exact_mode?: string;
    model_version?: string;
    prompt_sha256?: string;
    seed?: number;
    temperature?: number;
    tokens_in?: number | null;
    tokens_out?: number | null;
    tool_calls?: number;
    external_model_calls?: number;
    attempted_model_requests?: number;
    successful_model_requests?: number;
    failed_model_requests?: number;
    rejected_model_outputs?: number;
    attempted_provider_requests?: number;
    successful_provider_responses?: number;
    failed_provider_requests?: number;
    retry_count?: number;
    latency_ms?: number;
    tokens_saved_by_triage?: number;
    estimated_cost_usd?: number | null;
    usage_basis?: "actual" | "estimated" | "replay" | "unavailable";
    cost_basis?: "actual" | "estimated" | "unavailable" | "none";
    pricing_source?: string | null;
  };
  report: Record<string, unknown>;
  signature: Record<string, unknown>;
  report_bundle: Record<string, unknown> | null;
  report_sha256: string;
  signature_valid: boolean;
  confidence: number;
  secondary_fault: boolean;
  is_false_alarm: boolean;
  verified_edges: string[][];
  rejected_edges: string[][];
  unrecorded_changes: string[];
  created_at?: string;
};

export type InvestigationEvidence = {
  run_id: string;
  evidence: EvidenceRecord[];
  reasoning_trace: Array<Record<string, unknown>>;
};

export type RunResponse = { run_id: string; status: string };
export type SignatureVerification = {
  signature_valid: boolean;
  tamper_reason?: string;
};

const API_BASE_URL = "/api/backend";

async function fetchAPI(path: string, options: RequestInit = {}) {
  try {
    return await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    throw new Error("The investigation service is temporarily unavailable.");
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetchAPI(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    let detail = `API request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      detail = body.detail ?? detail;
    } catch {
      // The response may not contain JSON; retain the status-based message.
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const api = {
  scenarios: () => request<{ items: Scenario[] }>("/api/v1/scenarios"),
  runScenario: (
    scenarioId: string,
    mode: "replay" | "observed" | "live" | "ollama" = "replay",
  ) =>
    request<RunResponse>(`/api/v1/scenarios/${scenarioId}/run`, {
      method: "POST",
      body: JSON.stringify({ mode }),
    }),
  createInvestigation: (
    signal: Record<string, unknown>,
    mode: "replay" | "observed" | "live" | "ollama" = "replay",
  ) =>
    request<RunResponse>("/api/v1/investigations", {
      method: "POST",
      body: JSON.stringify({ mode, signal }),
    }),
  investigations: () =>
    request<{ items: InvestigationListItem[] }>("/api/v1/investigations"),
  investigation: (runId: string) =>
    request<InvestigationDetail>(`/api/v1/investigations/${runId}`),
  approvalPackage: (runId: string) =>
    request<ApprovalPackage>(`/api/v1/investigations/${runId}/approval.json`),
  decideApproval: (
    runId: string,
    choice: "approve" | "reject" | "request_more_investigation",
    comment: string,
  ) =>
    request<ApprovalPackage>(
      `/api/v1/investigations/${runId}/approval/decision`,
      {
        method: "POST",
        body: JSON.stringify({ choice, comment }),
      },
    ),
  challengeApproval: (runId: string, evidenceId: string) =>
    request<EvidenceChallenge>(
      `/api/v1/investigations/${runId}/approval/challenge`,
      {
        method: "POST",
        body: JSON.stringify({ excluded_evidence_ids: [evidenceId] }),
      },
    ),
  approvalMarkdown: async (runId: string) => {
    const response = await fetchAPI(
      `/api/v1/investigations/${runId}/approval.md`,
    );
    if (!response.ok)
      throw new Error(`Approval package request failed (${response.status})`);
    return response.text();
  },
  evidence: (runId: string) =>
    request<InvestigationEvidence>(`/api/v1/investigations/${runId}/evidence`),
  reportMarkdown: async (runId: string) => {
    const response = await fetchAPI(
      `/api/v1/investigations/${runId}/report.md`,
    );
    if (!response.ok) {
      throw new Error(`Report request failed (${response.status})`);
    }
    return response.text();
  },
  usageReport: () => request<UsageReport>("/api/v1/usage-report"),
  verifySignature: (runId: string, report?: Record<string, unknown>) =>
    request<SignatureVerification>(
      `/api/v1/investigations/${runId}/verify-signature`,
      {
        method: "POST",
        body: report ? JSON.stringify(report) : "",
      },
    ),
};
