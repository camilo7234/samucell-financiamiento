-- TAREA 2: permisos y políticas RLS mínimas para el módulo de pagos.
-- Rol afectado: samucell_backend.
-- Alcance: creación y consulta de pagos e imputaciones.
-- No se conceden permisos UPDATE ni DELETE en payments o payment_allocations.
-- La anulación de pagos requerirá una migración y lógica transaccional posterior.

GRANT SELECT, INSERT ON TABLE public.payments TO samucell_backend;
GRANT SELECT, INSERT ON TABLE public.payment_allocations TO samucell_backend;

-- Políticas RLS para payments.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename = 'payments'
      AND policyname = 'payments_backend_select'
  ) THEN
    CREATE POLICY payments_backend_select
    ON public.payments
    FOR SELECT
    TO samucell_backend
    USING (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename = 'payments'
      AND policyname = 'payments_backend_insert'
  ) THEN
    CREATE POLICY payments_backend_insert
    ON public.payments
    FOR INSERT
    TO samucell_backend
    WITH CHECK (true);
  END IF;
END
$$;

-- Políticas RLS para payment_allocations.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename = 'payment_allocations'
      AND policyname = 'payment_allocations_backend_select'
  ) THEN
    CREATE POLICY payment_allocations_backend_select
    ON public.payment_allocations
    FOR SELECT
    TO samucell_backend
    USING (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename = 'payment_allocations'
      AND policyname = 'payment_allocations_backend_insert'
  ) THEN
    CREATE POLICY payment_allocations_backend_insert
    ON public.payment_allocations
    FOR INSERT
    TO samucell_backend
    WITH CHECK (true);
  END IF;
END
$$;