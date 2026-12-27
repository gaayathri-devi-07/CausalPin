# Round 2 usage declaration

The eight checked-in practice packages run in deterministic replay mode. They make no external model requests; their source simulator is confined to the practice library. The `generated/results.json` file reports the observed tool calls, evidence counts, and action counts from regeneration. Any replay token or dollar figures are estimates, never billed usage.

The separate containerized order platform executes a PostgreSQL aggregation and emits source records from that execution. `observed` mode retrieves those records using the restricted database reader and applies `evidence-correlator-v1`, a local deterministic source correlation algorithm. It makes zero external model calls. Its declared requirements are a common `correlation_id`, timestamp order, and a `depends_on` relationship; it does not infer causation from time order alone. The run's usage manifest records source tool calls and latency.

Optional `live` and `ollama` modes retain the existing structured model adapter. Their model names, provider attempts, tokens, retries, and external services are recorded per run. A real provider call requires explicit credentials and has not been counted as part of the checked-in practice outputs. Set `LLM_PROVIDER`, `LLM_MODEL`, and the matching key in the ignored `.env` to use one. The project does not substitute a provider or silently fall back to a fixture.

The explanatory video uses AI-generated Indian English narration from the `en-IN-NeerjaExpressiveNeural` voice through Edge TTS. It is presentation audio only and is not used by the investigation or recommendation system. The video shows locally generated order data and a real executed sandbox failure; it does not claim to contain FedEx customer data.

The original components are the investigation orchestration, evidence gateway, independent TrustGuard verification, observed source correlator, non-executing recommendation builder, approval gate, operational sandbox, and Round 2 export workflow. Python and frontend dependencies are declared in `backend/requirements.txt` and `frontend/package.json`; each third-party package retains its own licence.
