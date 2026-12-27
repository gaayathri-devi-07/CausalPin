# Approval package: c3f67f37-6d30-48dc-9b00-8457d5b796fc

**Status:** DIAGNOSED · **Confidence:** 0.85 · **Review:** AWAITING_REVIEW

**What broke:** 200 DB inventory records versus zero physical scans; inventory mismatch

**Recommended change:** Review the cited transformation and propose the smallest SQL correction that restores the intended business rule.

## Proposed actions

### sql_change · SQL join-key change preceded result mismatch

- Proposed change (not applied): Review the cited transformation and propose the smallest SQL correction that restores the intended business rule.
- Why: SQL join-key change preceded result mismatch
- Evidence: e1fd11b7-9bb8-4cd8-bde1-e7bdd6f3f37d, 7f0d53b3-b914-46fc-9127-b0b26b83ca08
- Reported location (unverified): not supplied
- Affected components: service degradation, warehouse
- Risk: A query correction can change historical totals and downstream reports.
- Validation: Run the proposed query against a read-only snapshot and compare row counts, keys, null rates, and business totals with the accepted baseline.
- Rollback: Revert the SQL artifact to the last reviewed version and restore affected derived outputs from a verified source.

### data_contract · Inventory join-key or schema contract changed and broke record matching

- Proposed change (not applied): Align the producer and consumer schema contract for the verified mismatch, with a compatibility migration where needed.
- Why: Inventory join-key or schema contract changed and broke record matching
- Evidence: 49c00ea8-42a9-4967-bbb8-56037692e9ba, 1b2606a4-3727-466d-8e88-57e4d16b58a7
- Reported location (unverified): not supplied
- Affected components: service degradation, warehouse
- Risk: A schema change can break other consumers or silently coerce data.
- Validation: Run contract tests for every known consumer and compare representative records before and after the proposed migration.
- Rollback: Restore the previous compatible schema or route consumers to the last known good version.

### pipeline_configuration · Pipeline or physical-scan evidence identifies an upstream data integrity fault

- Proposed change (not applied): Correct the failing pipeline stage or its upstream input contract after comparing the cited execution records with the last known healthy run.
- Why: Pipeline or physical-scan evidence identifies an upstream data integrity fault
- Evidence: 9ddc41c2-5296-406c-877c-a78a9c14a309, 2c88cd89-25dc-4d2b-9d00-c521c537ecc2
- Reported location (unverified): not supplied
- Affected components: service degradation, warehouse
- Risk: A changed pipeline may reprocess, omit, or duplicate records.
- Validation: Run the affected pipeline in an isolated environment and reconcile row counts, freshness, and downstream outputs against a known good window.
- Rollback: Restore the last verified pipeline configuration and replay only the bounded affected window after operator review.

## Missing evidence

- None recorded.

## Human decision

- Status: AWAITING_REVIEW

**Execution boundary:** Advisory only. Approval records a human decision and never executes a change.
