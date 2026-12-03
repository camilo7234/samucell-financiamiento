-- TAREA: permiso mínimo para anular pagos.
-- Rol afectado: samucell_backend.
-- Alcance: UPDATE solo en columnas de anulación de payments.
-- payment_allocations permanece inmutable (sin UPDATE/DELETE).

GRANT UPDATE (status, voided_at, voided_by, void_reason)
ON TABLE public.payments TO samucell_backend;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename = 'payments'
      AND policyname = 'payments_backend_update'
  ) THEN
    CREATE POLICY payments_backend_update
    ON public.payments
    FOR UPDATE
    TO samucell_backend
    USING (true)
    WITH CHECK (true);
  END IF;
END
$$;