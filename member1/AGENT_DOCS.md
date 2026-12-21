# CausalPin Member 1 Agent

## Flow

```text
raw signal -> normalize -> rule-first triage -> false alarm gate
                                           |
                                           v
                                  flagged specialists
                                           |
                                  memory falsifier
                                           |
                                   dual-fault check
                                           |
                                  claim/DAG sanity
                                           |
                              MockGateway or TrustGuard
                                           |
                                  authoritative verdict
```

## Domain and Failure Mapping

| Domain | Failure classes |
|---|---|
| frontend | Framework/application defects, UI/API contract breaks |
| backend | API failures/rate limits, server framework/application defects |
| database | SQL/transformation, schema/data contracts, data quality, semantic drift |
| infrastructure | Pipeline, GCP degradation/configuration, infrastructure/config changes, unrecorded edits |
| security | Authentication, permissions, connectivity/IAM, injection warnings |

## Replay Integration

```python
from member1.coordinator import run_investigation
from member1.gateway_client import MockGatewayClient

result = run_investigation({"service": "api", "metric": "latency", "symptom": "slow"}, gateway=MockGatewayClient(), mode="replay")
```

For Member 2 integration, implement `TrustGuardGatewayAdapter` against the published gateway methods. Do not import or configure databases in Member 1.

Member 3 should read `reasoning_trace` and `usage_manifest` from the returned JSON.
