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
  mode?: string;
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
    tokens_in?: number;
    tokens_out?: number;
    tool_calls?: number;
    latency_ms?: number;
    tokens_saved_by_triage?: number;
    estimated_cost_usd?: number;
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

export function formatInvestigationMode(mode?: string) {
  const normalized = mode?.toLowerCase();
  if (normalized === "replay") return "Replay";
  if (normalized === "live") return "Live";
  if (normalized === "ollama") return "Live · Ollama";
  return "Mode unavailable";
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ??
  "http://127.0.0.1:8000";

async function fetchAPI(path: string, options: RequestInit = {}) {
  try {
    return await fetch(`${API_BASE_URL}${path}`, options);
  } catch (caught) {
    if (caught instanceof DOMException && caught.name === "AbortError") {
      throw new Error("The backend request timed out. Please try again.");
    }
    throw new Error(
      "Backend API offline at 127.0.0.1:8000 — start FastAPI to load live runs and scenarios.",
    );
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  validate?: (value: unknown) => T,
): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 10_000);
  try {
    const response = await fetchAPI(path, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });

    if (!response.ok) {
      let detail = `API request failed (${response.status})`;
      try {
        const body = (await response.json()) as { detail?: string };
        detail =
          typeof body.detail === "string" ? body.detail : detail;
      } catch {
        // Retain the status-based message for non-JSON errors.
      }
      throw new Error(detail);
    }

    try {
      const value = await response.json();
      return validate ? validate(value) : (value as T);
    } catch {
      throw new Error("The backend returned malformed JSON.");
    }
  } finally {
    window.clearTimeout(timeout);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readString(value: unknown): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function readNumber(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value)
    ? value
    : undefined;
}

function readBoolean(value: unknown): boolean | undefined {
  return typeof value === "boolean" ? value : undefined;
}

function readStringArray(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string")
    : [];
}

function normalizeCausalClaims(value: unknown): CausalClaim[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    if (!isRecord(item)) return [];
    return [{
      from_node: readString(item.from_node) ?? "",
      to_node: readString(item.to_node) ?? "",
      domain: readString(item.domain) ?? "",
      failure_class: readString(item.failure_class) ?? "",
      hypothesis: readString(item.hypothesis) ?? "",
      evidence_ids: readStringArray(item.evidence_ids),
      cause_ts: readString(item.cause_ts) ?? "",
      effect_ts: readString(item.effect_ts) ?? "",
      is_secondary_fault: readBoolean(item.is_secondary_fault) ?? false,
    }];
  });
}

function normalizeEvidence(value: unknown): EvidenceRecord[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    if (!isRecord(item)) return [];
    const redactionCounts = isRecord(item.redaction_counts)
      ? Object.fromEntries(
          Object.entries(item.redaction_counts).flatMap(([key, count]) =>
            typeof count === "number" && Number.isFinite(count)
              ? [[key, count]]
              : [],
          ),
        )
      : {};
    return [{
      evidence_id: readString(item.evidence_id) ?? "",
      source_ref: readString(item.source_ref) ?? "",
      timestamp_utc: readString(item.timestamp_utc) ?? "",
      redacted_content: readString(item.redacted_content) ?? "",
      injection_flagged: readBoolean(item.injection_flagged) ?? false,
      redaction_counts: redactionCounts,
      status: readString(item.status) ?? "",
      missing_reason: readString(item.missing_reason),
    }];
  });
}

function normalizeInvestigationDetail(value: unknown): InvestigationDetail {
  if (!isRecord(value)) {
    throw new Error("The backend returned an invalid investigation response.");
  }
  const usage = isRecord(value.usage) ? value.usage : {};
  const graph = isRecord(value.domino_graph) ? value.domino_graph : {};
  const reportBundle = isRecord(value.report_bundle)
    ? value.report_bundle
    : null;

  return {
    run_id: readString(value.run_id) ?? "",
    status: readString(value.status) ?? "UNKNOWN",
    service: readString(value.service) ?? "unknown",
    summary: readString(value.summary) ?? "Incident investigation",
    incident: isRecord(value.incident) ? value.incident : {},
    root_causes: normalizeCausalClaims(value.root_causes),
    claims: normalizeCausalClaims(value.claims),
    ruled_out_hypotheses: Array.isArray(value.ruled_out_hypotheses)
      ? value.ruled_out_hypotheses.flatMap((item) =>
          isRecord(item)
            ? [{
                hypothesis: readString(item.hypothesis) ?? "",
                rejected_by_evidence_ids: readStringArray(
                  item.rejected_by_evidence_ids,
                ),
                reason: readString(item.reason) ?? "",
              }]
            : [],
        )
      : [],
    missing_evidence_cards: Array.isArray(value.missing_evidence_cards)
      ? value.missing_evidence_cards.flatMap((item) =>
          isRecord(item)
            ? [{
                hint: readString(item.hint) ?? "",
                needed_evidence: readString(item.needed_evidence) ?? "",
                source_ref: readString(item.source_ref),
              }]
            : [],
        )
      : [],
    regulatory_notices: readStringArray(value.regulatory_notices),
    security_audit: Array.isArray(value.security_audit)
      ? value.security_audit.filter(isRecord)
      : [],
    evidence: normalizeEvidence(value.evidence),
    reasoning_trace: Array.isArray(value.reasoning_trace)
      ? value.reasoning_trace.filter(isRecord)
      : [],
    domino_graph: {
      nodes: Array.isArray(graph.nodes)
        ? graph.nodes.flatMap((item) => {
            if (!isRecord(item) || !isRecord(item.data)) return [];
            const position = isRecord(item.position) ? item.position : {};
            return [{
              id: readString(item.id) ?? "",
              type: readString(item.type) ?? "",
              position: {
                x: readNumber(position.x) ?? 0,
                y: readNumber(position.y) ?? 0,
              },
              data: {
                label: readString(item.data.label) ?? "",
                node_kind: readString(item.data.node_kind) ?? "",
                domain: readString(item.data.domain) ?? "",
                status: readString(item.data.status) ?? "",
                is_secondary_fault:
                  readBoolean(item.data.is_secondary_fault) ?? false,
                evidence_ids: readStringArray(item.data.evidence_ids),
              },
            }];
          })
        : [],
      edges: Array.isArray(graph.edges)
        ? graph.edges.flatMap((item) => {
            if (!isRecord(item) || !isRecord(item.data)) return [];
            return [{
              id: readString(item.id) ?? "",
              source: readString(item.source) ?? "",
              target: readString(item.target) ?? "",
              type: readString(item.type) ?? "",
              data: {
                edge_status: readString(item.data.edge_status) ?? "",
                evidence_ids: readStringArray(item.data.evidence_ids),
                domain: readString(item.data.domain) ?? "",
                is_secondary_fault:
                  readBoolean(item.data.is_secondary_fault) ?? false,
              },
            }];
          })
        : [],
    },
    usage: {
      exact_mode: readString(usage.exact_mode),
      model_version: readString(usage.model_version),
      prompt_sha256: readString(usage.prompt_sha256),
      seed: readNumber(usage.seed),
      temperature: readNumber(usage.temperature),
      tokens_in: readNumber(usage.tokens_in),
      tokens_out: readNumber(usage.tokens_out),
      tool_calls: readNumber(usage.tool_calls),
      latency_ms: readNumber(usage.latency_ms),
      tokens_saved_by_triage: readNumber(usage.tokens_saved_by_triage),
      estimated_cost_usd: readNumber(usage.estimated_cost_usd),
    },
    report: isRecord(value.report) ? value.report : {},
    signature: isRecord(value.signature) ? value.signature : {},
    report_bundle: reportBundle,
    report_sha256: readString(value.report_sha256) ?? "",
    signature_valid: readBoolean(value.signature_valid) ?? false,
    confidence: readNumber(value.confidence) ?? 0,
    secondary_fault: readBoolean(value.secondary_fault) ?? false,
    is_false_alarm: readBoolean(value.is_false_alarm) ?? false,
    verified_edges: normalizeStringPairs(value.verified_edges),
    rejected_edges: normalizeStringPairs(value.rejected_edges),
    unrecorded_changes: readStringArray(value.unrecorded_changes),
    created_at: readString(value.created_at),
  };
}

function normalizeStringPairs(value: unknown): string[][] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) =>
    Array.isArray(item) ? [readStringArray(item)] : [],
  );
}

function normalizeInvestigationEvidence(value: unknown): InvestigationEvidence {
  if (!isRecord(value)) {
    throw new Error("The backend returned an invalid evidence response.");
  }
  return {
    run_id: readString(value.run_id) ?? "",
    evidence: normalizeEvidence(value.evidence),
    reasoning_trace: Array.isArray(value.reasoning_trace)
      ? value.reasoning_trace.filter(isRecord)
      : [],
  };
}

function normalizeInvestigationList(value: unknown): {
  items: InvestigationListItem[];
} {
  if (!isRecord(value) || !Array.isArray(value.items)) {
    throw new Error("The backend returned an invalid investigation list.");
  }
  return {
    items: value.items.flatMap((item) => {
      if (!isRecord(item)) return [];
      return [{
        run_id: readString(item.run_id) ?? "",
        status: readString(item.status) ?? "UNKNOWN",
        service: readString(item.service) ?? "unknown",
        title: readString(item.title) ?? "Incident investigation",
        created_at: readString(item.created_at) ?? "",
        confidence: readNumber(item.confidence) ?? 0,
        signature_valid: readBoolean(item.signature_valid) ?? false,
        mode: readString(item.mode),
      }];
    }),
  };
}

export const api = {
  scenarios: () =>
    request<{ items: Scenario[] }>("/api/v1/scenarios"),
  runScenario: (scenarioId: string, mode: "replay" | "live" | "ollama" = "replay") =>
    request<RunResponse>(`/api/v1/scenarios/${scenarioId}/run`, {
      method: "POST",
      body: JSON.stringify({ mode }),
    }),
  createInvestigation: (signal: Record<string, unknown>, mode: "replay" | "live" | "ollama" = "replay") =>
    request<RunResponse>("/api/v1/investigations", {
      method: "POST",
      body: JSON.stringify({ mode, signal }),
    }),
  investigations: () =>
    request<{ items: InvestigationListItem[] }>(
      "/api/v1/investigations",
      {},
      normalizeInvestigationList,
    ),
  investigationsWithModes: async () => {
    const response = await request<{ items: InvestigationListItem[] }>(
      "/api/v1/investigations",
      {},
      normalizeInvestigationList,
    );
    const items = await Promise.all(
      response.items.map(async (item) => {
        try {
          const detail = await request<InvestigationDetail>(
            `/api/v1/investigations/${item.run_id}`,
            {},
            normalizeInvestigationDetail,
          );
          return {
            ...item,
            mode: detail.usage.exact_mode,
          };
        } catch {
          return item;
        }
      }),
    );
    return { items };
  },
  investigation: (runId: string) =>
    request<InvestigationDetail>(
      `/api/v1/investigations/${runId}`,
      {},
      normalizeInvestigationDetail,
    ),
  evidence: (runId: string) =>
    request<InvestigationEvidence>(
      `/api/v1/investigations/${runId}/evidence`,
      {},
      normalizeInvestigationEvidence,
    ),
  reportMarkdown: async (runId: string) => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 10_000);
    try {
      const response = await fetchAPI(
        `/api/v1/investigations/${runId}/report.md`,
        { signal: controller.signal },
      );
      if (!response.ok) {
        throw new Error(`Report request failed (${response.status})`);
      }
      return response.text();
    } finally {
      window.clearTimeout(timeout);
    }
  },
  usageReport: () =>
    request<UsageReport>("/api/v1/usage-report"),
  verifySignature: (runId: string, report?: Record<string, unknown>) =>
    request<SignatureVerification>(
      `/api/v1/investigations/${runId}/verify-signature`,
      {
        method: "POST",
        body: report ? JSON.stringify(report) : "",
      },
    ),
};
