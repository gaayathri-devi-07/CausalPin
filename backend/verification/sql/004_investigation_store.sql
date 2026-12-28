-- Durable result and terminal human decision storage. Run content remains a
-- single JSON document so replay and evidence fields retain their exact shape.
CREATE TABLE IF NOT EXISTS public.investigation_runs (
    run_id uuid PRIMARY KEY,
    detail jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.investigation_decisions (
    run_id uuid PRIMARY KEY REFERENCES public.investigation_runs(run_id) ON DELETE CASCADE,
    decision jsonb NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS investigation_runs_created_idx
    ON public.investigation_runs (created_at DESC);

-- Authentication and evidence-reading roles must not receive full case data.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'causalpin_reader') THEN
        REVOKE ALL ON public.investigation_runs, public.investigation_decisions FROM causalpin_reader;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'causalpin_auth') THEN
        REVOKE ALL ON public.investigation_runs, public.investigation_decisions FROM causalpin_auth;
    END IF;
END $$;
