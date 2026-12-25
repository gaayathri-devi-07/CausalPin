# CausalPin: Round 1 technical design

## Objective and boundary

CausalPin investigates an abnormal data platform signal through Observe → Detect → Investigate → Diagnose. The investigator only reads evidence. It produces a diagnosis and stops; its Level 2 recommendation and approval features are separate. Replay mode is an offline, deterministic demonstration; live mode queries a restricted PostgreSQL evidence table. A signed report is an integrity check, not proof that the diagnosis is true.

## Architecture

An API or CLI receives a structured JSON signal or a file bundle. `backend.investigation.ingest` normalizes service, metric, symptom and time window. `backend.investigation.triage` uses numerical baselines, SQL/schema differences and broad domain signals to choose a short investigation plan. A LangGraph coordinator fans out selected specialists (infrastructure, IAM, GCP, API, SQL, schema, semantic drift, data quality, application code). Each specialist requests two time ordered source records from an approved read-only tool, opens a candidate hypothesis, records alternatives and missing evidence, and returns cited evidence IDs. The coordinator joins findings, checks temporal relationships and cycles, then submits claims to TrustGuard. TrustGuard masks sensitive text, screens for instruction-like payloads, records evidence and provenance, verifies claims against the run ledger, and signs its report. `backend.api.app` stores run details and exposes JSON and Markdown diagnosis views.

## Evidence and causality

The gateway holds the only evidence retrieval interface. Offline practice fixtures are source simulations. For a new offline incident, the input bundle supplies actual source records; missing records yield an inconclusive result and are never replaced with practice fixture text. Live mode uses a read-only SQL validator and a restricted database role. Each evidence record has an ID, source reference, source timestamp and collection timestamp. Claims must cite records retrieved in the same run. The proof checker rejects missing, suspicious, cross-incident or timestamp inconsistent evidence. Ordered events are a necessary consistency check, not sufficient proof of mechanism. The diagnosis therefore caps confidence below 1.0 and lists missing data.

## Inputs, outputs and extension

The minimum signal is `service`, `metric` and `symptom`. Optional fields include ISO 8601 `timestamp`, `window_start`, `window_end`, baseline/current metric arrays, SQL or schema before/after values, reported impact and dependencies. A bundled evidence record has `tool`, `event_time`, `content`, and optional `evidence_id` and `source_ref`; two independent records with distinct times are needed for a source ordered causal claim. Round 1 output (`round1.v1`) contains the initial signal, classification, severity basis, first affected component, impact, activities, retrieved evidence, timeline, evaluated hypotheses, verified causes, confidence, missing evidence and limitations. The Markdown view leads with status, confidence, symptom and cause, followed by cited detail. Add a failure class by adding an enum value and specialist playbook with activation terms, approved evidence tool, strategy and evidence requirements; then map that tool to a read-only live source. Unmatched signals use an inconclusive generic path with missing evidence.

## Safeguards, use and limits

Logs and commit text are untrusted data. The security pipeline redacts secrets and personal data before model reasoning and stored output, flags prompt injection, and blocks suspicious evidence from supporting a verified claim. Live provider calls require explicit model configuration and credentials; replay uses no external AI calls. Usage manifests record model attempts, token basis, tool calls and latency. Known limits: the practice source simulator is small, dependency discovery is only reported when the input provides it, severity cannot be graded without impact/SLA data, false alarm closure from input recovery is provisional, and live PostgreSQL evidence must be provisioned by the evaluator. No automatic remediation is performed.
