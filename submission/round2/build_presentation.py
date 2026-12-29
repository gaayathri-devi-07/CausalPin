"""Build the Round 2 evaluator deck from source text and real UI captures."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "submission" / "round2" / "CausalPin-Round2-Presentation.pdf"
ASSETS = ROOT / "assets" / "demo"
W, H = 960, 540
TOTAL = 9
NAVY = colors.HexColor("#111B34")
BLUE = colors.HexColor("#253E74")
TEAL = colors.HexColor("#087F8C")
CREAM = colors.HexColor("#F6F2EB")
INK = colors.HexColor("#202A3B")
MUTED = colors.HexColor("#5B687A")
LINE = colors.HexColor("#D7DFE8")
WHITE = colors.white

canvas = Canvas(str(OUT), pagesize=(W, H), pageCompression=1)
canvas.setTitle("CausalPin | Shaastra 2027 FedEx Hackathon | Round 2")
canvas.setAuthor("CausalPin")


def para(text, x, top, width, size=16, leading=None, color=INK, bold=False):
    style = ParagraphStyle(
        "body", fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size, leading=leading or size * 1.38, textColor=color,
    )
    item = Paragraph(text, style)
    _, height = item.wrap(width, H)
    item.drawOn(canvas, x, top - height)
    return top - height


def base(number, title, kicker="SHAASTRA 2027  /  ROUND 2"):
    canvas.setFillColor(CREAM)
    canvas.rect(0, 0, W, H, fill=1, stroke=0)
    canvas.setFillColor(NAVY)
    canvas.rect(0, H - 14, W, 14, fill=1, stroke=0)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.setFillColor(TEAL)
    canvas.drawString(42, H - 46, kicker)
    para(title, 42, H - 64, 820, 31, 37, NAVY, True)
    canvas.setStrokeColor(LINE)
    canvas.line(42, 40, W - 42, 40)
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(MUTED)
    canvas.drawString(42, 23, "CAUSALPIN  |  Evidence to decision")
    canvas.drawRightString(W - 42, 23, f"{number:02d} / {TOTAL:02d}")


def shot(name, x, y, width, height):
    path = ASSETS / name
    canvas.setFillColor(WHITE)
    canvas.roundRect(x - 4, y - 4, width + 8, height + 8, 10, fill=1, stroke=0)
    canvas.drawImage(str(path), x, y, width=width, height=height, preserveAspectRatio=False, mask="auto")
    canvas.setStrokeColor(LINE)
    canvas.roundRect(x - 4, y - 4, width + 8, height + 8, 10, fill=0, stroke=1)


def card(x, y, width, height, label, body):
    canvas.setFillColor(WHITE)
    canvas.roundRect(x, y, width, height, 12, fill=1, stroke=0)
    canvas.setFillColor(TEAL)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(x + 18, y + height - 30, label)
    para(body, x + 18, y + height - 43, width - 36, 13, 18, INK)


# 1. Product reveal
canvas.setFillColor(NAVY)
canvas.rect(0, 0, W, H, fill=1, stroke=0)
canvas.setFillColor(colors.HexColor("#263F76"))
canvas.circle(865, 475, 210, fill=1, stroke=0)
canvas.setFillColor(colors.HexColor("#77E1E2"))
canvas.setFont("Helvetica-Bold", 11)
canvas.drawString(42, 478, "SHAASTRA 2027  /  FEDEX  /  ROUND 2")
para("Evidence to<br/>decision.", 42, 445, 400, 49, 54, WHITE, True)
para("An observed investigation of synthetic source records that proposes a cited change and leaves the decision with a human.", 42, 303, 375, 19, 27, colors.HexColor("#DCE8F7"))
canvas.setFillColor(colors.HexColor("#8BD9E1"))
canvas.roundRect(42, 88, 340, 48, 8, fill=1, stroke=0)
canvas.setFillColor(NAVY)
canvas.setFont("Helvetica-Bold", 14)
canvas.drawCentredString(212, 106, "OBSERVE  →  RECOMMEND  →  REVIEW")
shot("round2-live-case-4.png", 437, 105, 480, 300)
canvas.showPage()

# 2. Problem
base(2, "The root challenge: prove the cause")
para("An abnormal signal is a starting point. Teams need the causal path and a safe next decision.", 42, 425, 835, 20, 28, MUTED)
card(42, 215, 275, 145, "01  SCATTERED SIGNALS", "Logs, metrics, and pipeline records describe different parts of the same incident.")
card(343, 215, 275, 145, "02  WRONG FIRST FIX", "A downstream symptom can look like the root cause without source chronology and dependency checks.")
card(644, 215, 275, 145, "03  UNSAFE HANDOFF", "A proposed change needs evidence, risk, validation, rollback, and an accountable reviewer.")
para("CausalPin follows Observe → Detect → Investigate → Diagnose → Recommend → Human Approval.", 42, 172, 835, 17, 24, NAVY, True)
canvas.showPage()

# 3. Operational path
base(3, "A hosted dataset with traceable origins")
para("Judge entry opens PostgreSQL-backed observed cases. Each hosted case and source event is marked synthetic.", 42, 422, 835, 18, 26, MUTED)
cards = [
    (42, "2,400 orders", "Five regions, 14 days"),
    (265, "15 source events", "Time-stamped records"),
    (488, "Four signals", "Three diagnosed cases"),
    (711, "One unknown", "Missing evidence stays inconclusive"),
]
for x, title, detail in cards:
    card(x, 224, 206, 130, title, detail)
canvas.setStrokeColor(TEAL)
canvas.setLineWidth(2)
for x in (252, 475, 698):
    canvas.line(x, 288, x + 12, 288)
para("Schema drift reproduces a PostgreSQL undefined-column error against generated orders. Carrier and cold-chain events are simulated; no FedEx or customer data is used.", 42, 185, 835, 17, 24, NAVY)
canvas.showPage()

# 4. Diagnosis
base(4, "A cause linked to source records")
para("The same trace contains a failed source query, then a stale downstream API summary.", 42, 424, 300, 18, 26, INK, True)
para("The correlator requires two distinct events, increasing timestamps, a shared trace ID, and a declared dependency. Unsupported claims stay inconclusive.", 42, 343, 300, 15, 22, MUTED)
para("72% diagnostic confidence<br/><b>0 external model calls</b>", 42, 196, 300, 17, 26, TEAL)
shot("round2-live-case-4.png", 380, 86, 530, 330)
canvas.showPage()

# 5. Decision package
base(5, "A specific, non-executing proposal")
para("In the separate local Docker demo, the source event names <b>public.sandbox_config.amount_column</b> and the missing selected column.", 42, 418, 300, 16, 23, INK)
para("CausalPin cites the evidence, labels the reported location unverified, and provides risk, validation, and rollback beside the action.", 42, 310, 300, 15, 22, MUTED)
para("Execution status: <b>NOT APPLIED</b>", 42, 164, 300, 17, 25, TEAL)
shot("round2-approval.png", 380, 86, 530, 330)
canvas.showPage()

# 6. Distinctive reviewer feature
base(6, "Challenge a recommendation before approval")
para("A reviewer can withhold one cited record in a read-only preview and see which actions lose support.", 42, 420, 300, 18, 26, INK, True)
para("The stored run never changes. This makes a recommendation's evidence dependency visible instead of hiding it behind a single score.", 42, 290, 300, 15, 22, MUTED)
shot("round2-challenge.png", 380, 86, 530, 330)
canvas.showPage()

# 7. Architecture and method
base(7, "A modular path from signal to approval")
para("The investigator reads source records; an independent verifier checks what it claims.", 42, 422, 835, 18, 26, MUTED)
card(42, 205, 275, 175, "SIGNAL + TRIAGE", "An alert, webhook or JSON bundle starts a run. Reusable playbooks select specialists and evidence tools.")
card(343, 205, 275, 175, "EVIDENCE + CAUSE", "A bounded gateway retrieves records. Correlation checks trace, time and declared dependency.")
card(644, 205, 275, 175, "VERIFY + REVIEW", "TrustGuard verifies provenance, signs the report and prepares a non-executing human decision.")
canvas.setStrokeColor(TEAL)
canvas.setLineWidth(2)
for x in (325, 626):
    canvas.line(x, 292, x + 10, 292)
para("Read-only source role  |  PostgreSQL run store  |  Account-scoped explorer access", 42, 165, 835, 16, 23, NAVY, True)
canvas.showPage()

# 8. Evaluation criteria
base(8, "Built for all six judging criteria")
criteria = [
    ("CODE QUALITY", "Separated packages, typed contracts, versioned approval schema."),
    ("SECURITY", "Read-only DB role, SQL validation, role gate, masking, signed reports."),
    ("TESTING", "200+ backend checks; frontend format, lint, and production build."),
    ("EFFICIENCY", "Bounded retrieval and budgets; no model call in observed mode."),
    ("ACCESSIBILITY", "Labels, keyboard focus, dialog handling, reduced motion."),
    ("PROBLEM ALIGNMENT", "Causal evidence, risks, rollback, and terminal human approval."),
]
for index, (label, body) in enumerate(criteria):
    col, row = index % 2, index // 2
    card(42 + col * 452, 287 - row * 116, 426, 104, label, body)
canvas.showPage()

# 9. Close
canvas.setFillColor(NAVY)
canvas.rect(0, 0, W, H, fill=1, stroke=0)
canvas.setFillColor(colors.HexColor("#8BD9E1"))
canvas.setFont("Helvetica-Bold", 11)
canvas.drawString(42, 484, "WORKING ROUND 2 SUBMISSION")
para("Cause, with proof.<br/>Change, with a gate.", 42, 451, 785, 42, 50, WHITE, True)
para("Visit causalpin.vercel.app and choose 'Explore as a judge'. Inspect the four hosted synthetic observed cases, including the intentionally inconclusive inventory case.", 42, 315, 790, 18, 26, colors.HexColor("#DCE8F7"))
para("The separate Docker demo exercises a local 50-order platform. Wider release needs tenant isolation, retention and load controls, and a formal accessibility audit.", 42, 200, 790, 15, 22, colors.HexColor("#C0CDE1"))
canvas.setFillColor(colors.HexColor("#8BD9E1"))
canvas.setFont("Helvetica-Bold", 12)
canvas.drawString(42, 70, "github.com/gaayathri-devi-07/CausalPin")
canvas.showPage()
canvas.save()
print(OUT)
