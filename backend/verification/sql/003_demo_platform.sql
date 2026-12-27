-- An independently operated data platform for the reproducible live demo.
-- The investigation account remains read-only against these tables.
CREATE TABLE IF NOT EXISTS public.sandbox_orders (
    order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_cents integer NOT NULL CHECK (amount_cents >= 0),
    customer_region text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.sandbox_rollup (
    id boolean PRIMARY KEY DEFAULT true CHECK (id),
    order_count bigint NOT NULL,
    total_cents bigint NOT NULL,
    updated_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS public.sandbox_config (
    id boolean PRIMARY KEY DEFAULT true CHECK (id),
    amount_column text NOT NULL
);

INSERT INTO public.sandbox_config (id, amount_column)
VALUES (true, 'amount_cents')
ON CONFLICT (id) DO NOTHING;

GRANT SELECT ON public.sandbox_orders, public.sandbox_rollup, public.sandbox_config TO causalpin_reader;
