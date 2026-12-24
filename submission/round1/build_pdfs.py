"""Build concise, reproducible Round 1 submission PDFs with PyMuPDF."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parent
NAVY = (0.07, 0.12, 0.22)
TEAL = (0.03, 0.56, 0.57)
INK = (0.12, 0.17, 0.25)
MUTED = (0.43, 0.48, 0.55)
WHITE = (1, 1, 1)
PALE = (0.93, 0.97, 0.97)


def text(page, value: str, x: float, y: float, width: float, height: float,
         size: float = 14, color=INK, font="helv") -> None:
    remaining = page.insert_textbox(
        pymupdf.Rect(x, y, x + width, y + height), value,
        fontsize=size, fontname=font, color=color, lineheight=1.12,
    )
    if remaining < 0:
        raise ValueError(f"Text overflow: {value[:50]}")


def header(page, title: str, subtitle: str, number: int, total: int, *, slide=False) -> None:
    w, h = page.rect.width, page.rect.height
    page.draw_rect(pymupdf.Rect(0, 0, w, 14), color=TEAL, fill=TEAL)
    text(page, "CAUSALPIN / SHAASTRA 2027", 42, 32, w - 84, 20, 10, TEAL, "hebo")
    text(page, title, 42, 68, w - 84, 62 if slide else 45,
         30 if slide else 23, NAVY, "hebo")
    text(page, subtitle, 42, 138 if slide else 108, w - 84, 34, 14 if slide else 10.5, MUTED)
    page.draw_line((42, h - 34), (w - 42, h - 34), color=(0.83, 0.87, 0.89), width=1)
    text(page, "Round 1 | Observe / Detect / Investigate / Diagnose", 42, h - 28, w - 110, 18, 9, MUTED)
    text(page, f"{number}/{total}", w - 76, h - 28, 34, 18, 9, MUTED)


def block(page, y: float, label: str, body: str, *, x=42, width=510, height=104,
          label_size=13, body_size=11.5) -> None:
    page.draw_rect(pymupdf.Rect(x, y, x + width, y + height), color=(0.84, 0.91, 0.91), fill=PALE)
    text(page, label, x + 15, y + 10, width - 30, 34, label_size, TEAL, "hebo")
    text(page, body, x + 15, y + 43, width - 30, height - 49, body_size, INK)


def design_pdf() -> None:
    doc = pymupdf.open()
    pages = [
        ("Purpose and architecture", "A working, read-only incident intelligence framework", [
            ("Goal", "One abnormal signal initiates an autonomous investigation. The output separates symptom and cause, cites retrieved evidence, states uncertainty, and stops at diagnosis for Round 1."),
            ("Execution flow", "API or CLI > signal normalization > deterministic triage > specialist planner > parallel source retrieval > hypothesis and time-order checks > TrustGuard verification > JSON and Markdown diagnosis."),
            ("Components", "Member 1 owns LangGraph coordination and nine specialist playbooks. Member 2 owns masking, injection screening, evidence provenance, proof checks, signing and the read-only SQL gateway. Integration exposes stored runs to the dashboard."),
        ]),
        ("Investigation and extensibility", "Source retrieval precedes every confirmed causal claim", [
            ("Evidence contract", "Each source record has a tool, source reference, timestamp and content. New offline bundles provide their own records. A missing record produces an inconclusive result; practice fixture text is not used for unseen inputs."),
            ("Hypothesis evaluation", "Specialists open candidate causes, track alternatives and missing evidence, then cite retrieved IDs. The coordinator rejects invalid temporal ordering and graph cycles. TrustGuard rejects missing, suspicious and cross-run evidence."),
            ("New failure class", "Add a failure enum, a specialist activation rule, an approved evidence tool, a retrieval strategy and a live read-only source mapping. The generic path retains an honest inconclusive result for unmatched signals."),
        ]),
        ("Safety, output and limits", "Round 1 output schema: round1.v1", [
            ("Output", "Incident and initial signal; classification and severity basis; affected service and reported dependencies; activities, evidence, timeline, hypotheses, verified causes, confidence, missing evidence and usage."),
            ("Guardrails", "The investigated platform is accessed through read-only tools. Sensitive text is masked; instruction-like log content is flagged. Claims must cite records from the same run. Confidence is capped because temporal consistency alone cannot prove a mechanism."),
            ("Known limits", "The offline platform is synthetic. Severity and dependency impact require supplied operational context. False alarm closure based only on recovery in the alert is provisional. Live mode requires an evaluator-provisioned evidence table and model credentials."),
        ]),
    ]
    for index, (title, subtitle, blocks) in enumerate(pages, 1):
        page = doc.new_page(width=595, height=842)
        header(page, title, subtitle, index, len(pages))
        for n, (label, body) in enumerate(blocks):
            block(page, 158 + n * 197, label, body, width=511, height=170)
    doc.save(ROOT / "technical-design.pdf", garbage=4, deflate=True)


def slide(page, title: str, subtitle: str, items: list[tuple[str, str]], number: int, total: int) -> None:
    header(page, title, subtitle, number, total, slide=True)
    if len(items) == 1:
        block(page, 213, items[0][0], items[0][1], width=876, height=200,
              label_size=21, body_size=21)
    elif len(items) == 2:
        for index, (label, body) in enumerate(items):
            block(page, 208, label, body, x=42 + index * 448, width=428, height=235,
                  label_size=19, body_size=18)
    else:
        for index, (label, body) in enumerate(items):
            block(page, 188 + index * 100, label, body, width=876, height=88,
                  label_size=17, body_size=15)


def presentation_pdf() -> None:
    results = json.loads((ROOT / "generated" / "results.json").read_text(encoding="utf-8"))
    statuses = {row["scenario"]: row["status"] for row in results}
    calls = sum(row["tool_calls"] for row in results)
    doc = pymupdf.open()
    content = [
        ("CausalPin", "Evidence-backed incident diagnosis for data platforms", [
            ("Round 1 demonstration", "An abnormal signal becomes a verified, auditable diagnosis. The investigator reads operational evidence, evaluates causes, and reports uncertainty.")]),
        ("The incident problem", "The alert is often downstream of the first failure", [
            ("On-call burden", "Engineers correlate logs, metrics, changes and dependencies by hand before they can explain an incident."),
            ("Our response", "Autonomous investigation with bounded tools, source-cited hypotheses and a readable diagnosis.")]),
        ("System architecture", "A modular path from signal to diagnosis", [
            ("Observe and detect", "Normalize JSON or file input; evaluate metrics and route to relevant domains."),
            ("Investigate", "Selected specialists fetch source records, compare alternatives and build a timeline."),
            ("Diagnose", "TrustGuard checks evidence and provenance, then exports JSON and Markdown.")]),
        ("Agentic workflow", "Nine playbooks share one evidence-first contract", [
            ("Specialists", "Infrastructure, IAM, GCP, API, SQL, schema, semantic drift, data quality and application code."),
            ("Adaptive decision", "Only relevant specialists run. Missing or suspicious evidence prevents a verified root cause.")]),
        ("Root-cause method", "Every verified claim points to retrieved records", [
            ("Source trail", "Evidence ID > source reference > timestamp > redacted content > claim."),
            ("Causal caution", "The verifier checks time order, ownership and provenance. Confidence is capped; time order alone is not proof.")]),
        ("Practice results", "Eight generated runs, with observed status", [
            ("Diagnosis", f"Scenarios 1-5: {', '.join(statuses[str(n)] for n in range(1, 6))}."),
            ("Uncertainty", f"Scenario 6: {statuses['6']}; 7: {statuses['7']}; 8: {statuses['8']}."),
            ("Efficiency", f"{calls} evidence tool calls across eight offline runs; zero external model calls.")]),
        ("Unseen incident", "A source bundle can be supplied without a known scenario ID", [
            ("Input", "A signal plus timestamped records for a named read-only evidence tool."),
            ("Behavior", "The tool retrieves only matching records. One missing source event leaves the claim unverified.")]),
        ("Security and limits", "Read-only investigation with explicit uncertainty", [
            ("Guardrails", "Prompt injection is flagged; sensitive data is masked; evidence must belong to the current run."),
            ("Limits", "Synthetic practice platform; live evidence table and credentials are separately provisioned; dependency and severity data may be unavailable.")]),
        ("Live demonstration", "Run, inspect, challenge", [
            ("Sequence", "Run scenario 1; inspect evidence and timeline. Run 5 for compound faults, 7 for missing logs, 8 for injection. Submit the custom bundle and remove one source record."),
            ("Submission", "Repository, reproducible generated diagnoses and traces, technical design, usage declaration, and participant-recorded video.")]),
    ]
    for index, (title, subtitle, items) in enumerate(content, 1):
        page = doc.new_page(width=960, height=540)
        slide(page, title, subtitle, items, index, len(content))
    doc.save(ROOT / "presentation.pdf", garbage=4, deflate=True)


if __name__ == "__main__":
    design_pdf()
    presentation_pdf()
    print(ROOT / "technical-design.pdf")
    print(ROOT / "presentation.pdf")
