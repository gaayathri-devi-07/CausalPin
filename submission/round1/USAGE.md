# Round 1 usage declaration

The eight generated practice investigations run in deterministic replay mode. No external model, API or cloud service is contacted. The replay specialist is a source-based rule implementation, identified in run records as `deterministic-fixture`; it is not an LLM. The repository also supports explicit live Gemini, Anthropic and local Ollama modes, but these are not claimed as tested in this submission. Provider model identifiers, credentials, prices and retries are set through `.env` and recorded in each run's usage manifest.

Regenerate exact per-run counts with `python -m backend.api.export_round1` and inspect `generated/results.json` and each diagnosis `usage` object. The current eight practice runs make 30 evidence tool calls and 0 external model calls. Replay token and dollar figures, if shown by legacy manifests, are estimates of a hypothetical model workflow and must not be presented as actual API consumption. The generated results are the authoritative observation for this submission.

The Python dependencies are declared in `backend/requirements.txt`; the dashboard dependencies are in `frontend/package.json`. Third-party code remains under its own package licences. CausalPin's original work is the coordination, specialist and evidence-verification integration and the Round 1 export workflow.
