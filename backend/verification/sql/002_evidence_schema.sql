-- Read-only live investigation sources. Replay mode uses its own fixtures.
CREATE TABLE IF NOT EXISTS public.incident_evidence (
    evidence_id uuid PRIMARY KEY,
    service text NOT NULL,
    source_type text NOT NULL,
    source_reference text NOT NULL UNIQUE,
    event_time timestamptz NOT NULL,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS incident_evidence_lookup
    ON public.incident_evidence (service, source_type, event_time);

CREATE TABLE IF NOT EXISTS public.application_logs (
    log_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    incident_id text NOT NULL,
    source_type text NOT NULL,
    source_reference text NOT NULL,
    event_time timestamptz NOT NULL,
    content text NOT NULL,
    severity text NOT NULL
);

CREATE INDEX IF NOT EXISTS application_logs_incident_time
    ON public.application_logs (incident_id, event_time);

GRANT SELECT ON public.incident_evidence, public.application_logs TO causalpin_reader;
