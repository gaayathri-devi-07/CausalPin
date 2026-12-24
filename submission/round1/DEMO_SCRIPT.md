# Round 1 live demo and recording script

1. Show the source bundle, the read-only tool contract, and the nine specialist playbooks. Explain that the replay source simulator is separate from diagnosis logic.
2. Start the API (`python -m uvicorn integration.app:app --port 8000`) and submit practice scenario 1 at `/docs`. Open its `diagnosis.json` and `diagnosis.md`. Point to the evidence IDs, timeline, hypotheses and confidence.
3. Run scenario 5 to show two independent faults. Run scenario 7 to show an inconclusive result when logs are missing. Run scenario 8 to show the prompt injection warning and rejected cause.
4. POST `custom-bundle.json` to `/api/v1/investigations` to show an unseen ID and source records. Remove one evidence record and rerun; explain why the result becomes inconclusive.
5. Show `generated/results.json` and a matching trace. State that these eight runs use zero external model calls and that live mode requires explicit provider and read-only database setup.

Record the whole interaction with the actual application. Add the video file or a judge-accessible link to the submission folder. Do not present this script as a completed video.
