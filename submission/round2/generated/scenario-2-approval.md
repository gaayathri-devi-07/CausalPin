# Approval package: dc853619-3f6f-43fc-bf28-07c89250efe5

**Status:** DIAGNOSED · **Confidence:** 0.85 · **Review:** AWAITING_REVIEW

**What broke:** Currency semantic drift with healthy row counts

**Recommended change:** Review the cited transformation and propose the smallest SQL correction that restores the intended business rule.

## Proposed actions

### sql_change · SQL query transformation changed the incident-facing result

- Proposed change (not applied): Review the cited transformation and propose the smallest SQL correction that restores the intended business rule.
- Why: SQL query transformation changed the incident-facing result
- Evidence: 6b73b1a2-2fdf-49c2-9aaa-c7f5996317da, f8853644-0e1f-43c7-bed2-12879f4a4761
- Reported location (unverified): not supplied
- Affected components: payments, service degradation
- Risk: A query correction can change historical totals and downstream reports.
- Validation: Run the proposed query against a read-only snapshot and compare row counts, keys, null rates, and business totals with the accepted baseline.
- Rollback: Revert the SQL artifact to the last reviewed version and restore affected derived outputs from a verified source.

### semantic_contract · Currency transformation from USD to INR changed payment semantics

- Proposed change (not applied): Restore the documented unit, currency, or business meaning of the affected field and add an explicit semantic assertion.
- Why: Currency transformation from USD to INR changed payment semantics
- Evidence: 9a22f43c-6de1-413b-bddc-730adc8543b1, ee7ad12b-6fb6-4d9e-8e53-322bbf99ddf6
- Reported location (unverified): not supplied
- Affected components: payments, service degradation
- Risk: Correcting semantics may alter dashboards and previously published figures.
- Validation: Compare units and business totals across source, transformation, and consumer views for representative time windows.
- Rollback: Return consumers to the previous contract while preserving both versions for reconciliation.

### pipeline_configuration · Pipeline or physical-scan evidence identifies an upstream data integrity fault

- Proposed change (not applied): Correct the failing pipeline stage or its upstream input contract after comparing the cited execution records with the last known healthy run.
- Why: Pipeline or physical-scan evidence identifies an upstream data integrity fault
- Evidence: 1f499488-5be8-4870-9374-3d69fa90999e, 4ee6951d-799b-4d73-9920-59703ce9443d
- Reported location (unverified): not supplied
- Affected components: payments, service degradation
- Risk: A changed pipeline may reprocess, omit, or duplicate records.
- Validation: Run the affected pipeline in an isolated environment and reconcile row counts, freshness, and downstream outputs against a known good window.
- Rollback: Restore the last verified pipeline configuration and replay only the bounded affected window after operator review.

## Missing evidence

- None recorded.

## Human decision

- Status: AWAITING_REVIEW

**Execution boundary:** Advisory only. Approval records a human decision and never executes a change.
