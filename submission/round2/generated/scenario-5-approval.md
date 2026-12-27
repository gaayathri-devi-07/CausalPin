# Approval package: 43cc695f-01eb-491d-b4d7-ba7b33cae84a

**Status:** DIAGNOSED · **Confidence:** 0.85 · **Review:** AWAITING_REVIEW

**What broke:** Expired IAM token and HTTP 429 rate limit

**Recommended change:** Repair the verified identity, permission, credential, or connectivity fault using least privilege and the normal rotation process.

## Proposed actions

### identity_or_network · Expired IAM credentials

- Proposed change (not applied): Repair the verified identity, permission, credential, or connectivity fault using least privilege and the normal rotation process.
- Why: Expired IAM credentials caused authorized service access to fail
- Evidence: 4f85c145-a1c2-49b4-8eec-26e82e1e0ff5, c2e39545-a7b5-4f91-9a2b-883d8608e659
- Reported location (unverified): not supplied
- Affected components: authorized service access to fail, payments-api
- Risk: Permission changes can broaden access or interrupt dependent services.
- Validation: Verify the intended principal can perform only the required read or service action, then check dependent service health.
- Rollback: Restore the previous approved policy or credential version and revoke the superseded access path.

### api_or_dependency · HTTP throttling or server errors

- Proposed change (not applied): Correct the verified API or dependency failure with a bounded retry, rate-limit, or contract change appropriate to the cited evidence.
- Why: HTTP throttling or server errors caused API availability degradation
- Evidence: df69acfc-fe5e-4ff2-9c0f-ecf98424d9b7, 3e31a045-0de1-4621-8aaa-8c393a922cfd
- Reported location (unverified): not supplied
- Affected components: API availability degradation, payments-api
- Risk: Retry or limit changes can amplify traffic and shift load to another dependency.
- Validation: Replay representative requests in staging and compare error rate, latency, and dependency saturation.
- Rollback: Restore the previous API release or configuration and confirm error rates return to baseline.

## Missing evidence

- None recorded.

## Human decision

- Status: AWAITING_REVIEW

**Execution boundary:** Advisory only. Approval records a human decision and never executes a change.
