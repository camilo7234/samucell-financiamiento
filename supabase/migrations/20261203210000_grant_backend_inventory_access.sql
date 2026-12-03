-- ============================================================
-- BLOQUE 1: encabezado
-- Permisos mínimos del backend sobre inventario.
-- Alcance: productos, proveedores y equipos físicos.
-- inventory_movements ya tiene INSERT y SELECT.
-- Sin DELETE en ninguna tabla.
-- ============================================================

-- ============================================================
-- BLOQUE 2: privilegios de productos
-- ============================================================
GRANT SELECT, INSERT ON public.products TO samucell_backend;

-- ============================================================
-- BLOQUE 3: privilegios de proveedores
-- ============================================================
GRANT SELECT, INSERT ON public.suppliers TO samucell_backend;

-- ============================================================
-- BLOQUE 4: privilegios de equipos físicos
-- INSERT para registrar equipos.
-- UPDATE limitado a status, notes y updated_at para reserva
-- y liberación. updated_at es necesario porque el trigger
-- inventory_items_set_updated_at lo modifica en cada UPDATE.
-- ============================================================
GRANT SELECT, INSERT ON public.inventory_items TO samucell_backend;

GRANT UPDATE (status, notes, updated_at)
  ON public.inventory_items TO samucell_backend;

-- ============================================================
-- BLOQUE 5: políticas RLS idempotentes
-- ============================================================
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'products'
      AND policyname = 'products_backend_select'
  ) THEN
    CREATE POLICY products_backend_select ON public.products
      FOR SELECT TO samucell_backend USING (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'products'
      AND policyname = 'products_backend_insert'
  ) THEN
    CREATE POLICY products_backend_insert ON public.products
      FOR INSERT TO samucell_backend WITH CHECK (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'suppliers'
      AND policyname = 'suppliers_backend_select'
  ) THEN
    CREATE POLICY suppliers_backend_select ON public.suppliers
      FOR SELECT TO samucell_backend USING (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'suppliers'
      AND policyname = 'suppliers_backend_insert'
  ) THEN
    CREATE POLICY suppliers_backend_insert ON public.suppliers
      FOR INSERT TO samucell_backend WITH CHECK (true);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'inventory_items'
      AND policyname = 'inventory_items_backend_insert'
  ) THEN
    CREATE POLICY inventory_items_backend_insert ON public.inventory_items
      FOR INSERT TO samucell_backend WITH CHECK (true);
  END IF;
END
$$;
