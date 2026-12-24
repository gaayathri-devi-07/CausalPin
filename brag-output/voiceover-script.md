# CausalPin — 4:30 voiceover script

Voice direction: natural Indian English female narrator, clear and warm, approximately 110 words per minute. Keep the pauses between scenes. Each row aligns to one actual application screen in the video.

| Time | Narration |
| --- | --- |
| 0:00–0:18 | An incident alert tells us what failed, but rarely why. Engineers still have to connect logs, metrics, and changes before they act. CausalPin turns those signals into an evidence-linked diagnosis that a reviewer can inspect. |
| 0:18–0:32 | Here is the control room. It shows recent investigations, outcomes, confidence, and signed reports. This is a running frontend connected to a live backend. |
| 0:32–0:46 | The scenario library contains eight deterministic Round One incidents. Replay mode exercises the investigation pipeline without an external model or production incident feed. |
| 0:46–1:00 | The flow begins with triage. Specialists retrieve relevant evidence through bounded tools. Detection and diagnosis then build a causal graph, with source identifiers attached to claims. |
| 1:00–1:14 | Let’s run the classic database crash. The backend stores a fresh replay and opens the investigation. The result is diagnosed with eighty-five percent confidence. |
| 1:14–1:28 | Its summary names the connection crash and failover. You can see the service, confidence, report hash, signature state, and clearly labeled replay estimates. |
| 1:28–1:42 | The causal domino graph links connection-pool exhaustion to downstream service degradation. Its edges make the proposed chain visible, so an engineer can challenge it. |
| 1:42–1:56 | Below the graph are the evidence records. Each excerpt retains an identifier, source reference, timestamp, and status. Sensitive values are redacted before display. |
| 1:56–2:10 | The reasoning trace records decisions and tool events. An engineer can retrace what was retrieved and why the investigation selected this root cause. |
| 2:10–2:24 | The generated Markdown report turns the analysis into a handoff. It presents the cause, supporting evidence, and any remaining gaps in a readable form. |
| 2:24–2:38 | CausalPin also stores a report digest and signature. The stored report verifies here. A changed report fails the tamper test. |
| 2:38–2:52 | Next, a compound fault. Two failures can happen together, so CausalPin keeps the secondary fault separate from the primary cause. |
| 2:52–3:06 | The graph exposes both branches and their evidence. This matters when fixing one symptom would leave another active failure behind. |
| 3:06–3:20 | Missing logs show the other side of responsible automation. With required telemetry unavailable, the outcome is inconclusive and confidence falls to ten percent. |
| 3:20–3:34 | A missing-evidence card tells the operator what to retrieve. The system leaves the root cause unverified instead of filling the gap with a guess. |
| 3:34–3:48 | In the security case, an instruction is planted inside untrusted evidence. TrustGuard blocks that prompt injection while preserving the genuine API error for review. |
| 3:48–4:02 | The security audit explains the rejection. That boundary keeps source content from becoming an instruction to the diagnosis engine. |
| 4:02–4:16 | Usage estimates summarize local runs and tool calls. Replay makes no external model call, and the interface labels its figures as estimates rather than production telemetry. |
| 4:16–4:30 | CausalPin connects triage, evidence, causal diagnosis, uncertainty, and signed review. Engineers get a place to start, with every conclusion open to inspection. |
