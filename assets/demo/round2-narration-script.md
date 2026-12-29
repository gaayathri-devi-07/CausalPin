# CausalPin Round 2 walkthrough

Voice: en-IN-NeerjaExpressiveNeural. Hosted data is synthetic.

## 01. THE SIGNAL IS ONLY THE START (HOSTED PRODUCT)

A familiar incident begins with an alert. It tells an operations team that a dashboard is stale, or that tracking has slowed, but it does not identify the first failure. CausalPin investigates the chain of evidence, prepares a specific recommendation, and leaves the final decision with a human reviewer.

## 02. STEP INSIDE THE LIVE APP (HOSTED PRODUCT)

The public application has a real sign-in flow and a one-click judge entry. An explorer can create an account and see only their own practice runs. The judge entry opens prepared evaluation cases, without requiring a password or access to another user's workspace. This is the actual deployed interface, connected to its backend and PostgreSQL database.

## 03. A DATASET WITH A CLEAR ORIGIN (HOSTED SYNTHETIC DATA)

For Round Two, we added a reproducible synthetic operational dataset. It contains two thousand four hundred generated orders across five regions and fourteen days, fifteen time-stamped source events, and four incident signals. These records live in PostgreSQL, and the app labels them as synthetic. They are not FedEx data or customer records.

## 04. CASE ONE: SCHEMA DRIFT (HOSTED SYNTHETIC DATA)

Consider the stale order summary. A configured source column no longer matches the order table. To prove the failure, the seed workflow executes an aggregation against those generated PostgreSQL rows and records the resulting undefined-column error. CausalPin retrieves that source evidence in observed mode; the expected diagnosis is not inserted as an answer.

## 05. FOLLOW THE CAUSAL PATH (HOSTED SYNTHETIC DATA)

The investigator links the failed aggregation to later skipped publishing and a stale dashboard summary. A causal link requires two distinct records, increasing event times, the same trace identifier, and a declared dependency. The result is a diagnosed case with cited evidence and a seventy-two percent confidence score. A score alone is never treated as proof.

## 06. CASE TWO: CARRIER THROTTLING (HOSTED SIMULATED EVENTS)

A second case models a carrier API returning HTTP four twenty-nine during a tracking burst. Retry budget exhaustion is followed by a growing queue and stale shipment status. These events and metrics are simulated, and they are marked as such in their source records. The point is to test whether CausalPin can trace a different failure pattern through the same evidence rules.

## 07. CASE THREE: MISSING COLD-CHAIN READINGS (HOSTED SIMULATED EVENTS)

In the cold-chain case, a telemetry gateway stops uploading readings. The evaluator does not claim that temperature went out of range. Instead, the missing readings delay evaluation and send the shipment for manual review. This distinction matters: a gap in monitoring is a reason to investigate, not evidence that an excursion happened.

## 08. CASE FOUR: KNOW WHEN TO STOP (HOSTED SYNTHETIC DATA)

The fourth signal is deliberately incomplete. Inventory sync stopped reporting, but there is no downstream record to connect to its missing heartbeat. CausalPin returns an inconclusive outcome rather than inventing a root cause. For reviewers, that is a useful result: it names the evidence gap and keeps an unsupported change out of the approval queue.

## 09. A SEPARATE EXECUTED-WORK DEMO (LOCAL DOCKER DEMO)

There is also a separate local Docker demonstration. Its order platform starts with fifty source orders, runs a healthy aggregation, then an operator changes one configuration field. The next PostgreSQL query fails, and the platform emits the resulting events. This local demo is distinct from the larger hosted synthetic dataset, and neither contains real customer data.

## 10. FROM DIAGNOSIS TO A DECISION PACKAGE (LOCAL DOCKER DEMO)

Round Two adds a reviewer-facing action package. It includes the proposed change, evidence identifiers, affected component, risks, validation steps, and a rollback path. In the local schema-drift example, the configuration location is identified by the source event and still marked unverified until an engineer checks it. The application does not execute the proposed change.

## 11. CHALLENGE THE EVIDENCE (LOCAL DOCKER DEMO)

A reviewer can challenge a recommendation by withholding one cited record in a read-only preview. The preview shows which action loses support, while the stored investigation stays intact. This makes evidence dependency visible in a way that a confidence number cannot. A reviewer can then approve, reject, or request more investigation with a recorded reason.

## 12. SAFE BY DESIGN (HOSTED PRODUCT)

The architecture separates the investigator from its verifier. Source access uses a restricted read-only database role. The gateway validates queries and masks sensitive values. Reports are signed, and authorization gates who can make a decision. Even an approved recommendation remains unapplied; there is no remediation endpoint hidden behind the button. The observed cases need no external model call.

## 13. TRY IT AND INSPECT THE PROOF (CAUSALPIN.VERCEL.APP)

Open causalpin dot vercel dot app, choose Explore as a judge, and inspect the four hosted cases. Start with schema drift, then compare carrier throttling, cold-chain telemetry, and the inconclusive inventory case. The public dataset is synthetic and reproducible. CausalPin is a working single-tenant pilot; broader release still needs tenant isolation, retention controls, load testing, and a formal accessibility audit.
