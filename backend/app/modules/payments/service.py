# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan tipos para UUID, montos decimales y utilidades
# de SQLAlchemy necesarias para ejecutar SQL transaccional.
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.payments.schemas import (
    PaymentCreate,
    PaymentResponse,
)


# ============================================================
# BLOQUE 2 - ERRORES DE NEGOCIO
# ============================================================
# Cada error representa una regla de negocio específica.
# El router los traduce a respuestas HTTP genéricas.
class StoreNotFoundError(Exception):
    pass


class CreditPlanNotFoundError(Exception):
    pass


class CreditPlanNotActiveError(Exception):
    pass


class SaleNotFoundError(Exception):
    pass


class SaleCancelledError(Exception):
    pass


class PaymentExceedsBalanceError(Exception):
    pass


class PaymentIdempotencyConflictError(Exception):
    pass


class PaymentNotFoundError(Exception):
    pass

class PaymentAlreadyVoidedError(Exception):
    pass


class PaymentVoidNotAllowedError(Exception):
    pass

# ============================================================
# BLOQUE 3 - CONSULTAS PARAMETRIZADAS
# ============================================================
# Consulta un pago por su identificador y obtiene sus imputaciones.
_SELECT_PAYMENT_RESPONSE_QUERY = text(
    "SELECT "
    "p.id, "
    "p.store_id, "
    "p.sale_id, "
    "p.customer_id, "
    "p.amount, "
    "p.payment_method, "
    "p.reference, "
    "p.idempotency_key, "
    "p.received_at, "
    "p.received_by, "
    "p.status, "
    "p.notes, "
    "p.created_at, "
    "p.updated_at "
    "FROM public.payments p "
    "WHERE p.id = :payment_id"
)

_SELECT_PAYMENT_ALLOCATIONS_QUERY = text(
    "SELECT "
    "pa.id, "
    "pa.payment_id, "
    "pa.installment_id, "
    "pa.amount, "
    "pa.created_at "
    "FROM public.payment_allocations pa "
    "WHERE pa.payment_id = :payment_id "
    "ORDER BY pa.created_at, pa.id"
)

# Consulta un pago existente por su clave de idempotencia.
# Se usa cuando una solicitud repetida intenta crear el mismo pago.
_SELECT_PAYMENT_BY_IDEMPOTENCY_KEY_QUERY = text(
    "SELECT "
    "p.id, "
    "p.store_id, "
    "p.sale_id, "
    "p.customer_id, "
    "p.amount, "
    "p.payment_method, "
    "p.reference, "
    "p.idempotency_key, "
    "p.received_at, "
    "p.received_by, "
    "p.status, "
    "p.notes, "
    "p.created_at, "
    "p.updated_at "
    "FROM public.payments p "
    "WHERE p.idempotency_key = :idempotency_key"
)

# Consulta el plan de crédito y su venta asociada.
# Se bloquea la venta con FOR UPDATE para evitar pagos
# concurrentes sobre el mismo crédito.
_SELECT_CREDIT_PLAN_FOR_PAYMENT_QUERY = text(
    "SELECT "
    "cp.id AS credit_plan_id, "
    "cp.sale_id, "
    "cp.store_id, "
    "sa.customer_id, "
    "sa.payment_status, "
    "sa.sale_status, "
    "cp.status AS credit_status "
    "FROM public.credit_plans cp "
    "JOIN public.sales sa ON sa.id = cp.sale_id "
    "WHERE cp.id = :credit_plan_id "
    "AND cp.store_id = :store_id "
    "FOR UPDATE OF sa"
)

# Consulta las cuotas pendientes del crédito, bloqueándolas en
# orden ascendente. El bloqueo evita que dos pagos simultáneos
# imputen el mismo saldo dos veces.
_SELECT_PENDING_INSTALLMENTS_QUERY = text(
    "SELECT "
    "id, "
    "installment_number, "
    "total_amount, "
    "paid_amount, "
    "status "
    "FROM public.installments "
    "WHERE credit_plan_id = :credit_plan_id "
    "AND status IN ('pending', 'overdue') "
    "ORDER BY installment_number "
    "FOR UPDATE"
)

# Inserta el pago. PostgreSQL genera el UUID, la fecha de creación
# y la fecha de actualización mediante sus valores por defecto.
_INSERT_PAYMENT_QUERY = text(
    "INSERT INTO public.payments "
    "(store_id, sale_id, customer_id, amount, payment_method, "
    "reference, idempotency_key, received_at, received_by, status, "
    "notes) "
    "VALUES ("
    ":store_id, :sale_id, :customer_id, :amount, :payment_method, "
    ":reference, :idempotency_key, COALESCE(:received_at, now()), "
    ":received_by, 'valid', :notes) "
    "RETURNING id"
)

# Inserta una imputación contable por cada cuota afectada.
# No se actualiza ni elimina una imputación después de crearla.
_INSERT_PAYMENT_ALLOCATION_QUERY = text(
    "INSERT INTO public.payment_allocations "
    "(payment_id, installment_id, amount) "
    "VALUES (:payment_id, :installment_id, :amount)"
)

# Actualiza una cuota con el nuevo monto pagado y su estado.
# La condición `paid_amount = :previous_paid_amount` protege
# contra modificaciones concurrentes no bloqueadas.
_UPDATE_INSTALLMENT_QUERY = text(
    "UPDATE public.installments "
    "SET paid_amount = :paid_amount, "
    "status = :status, "
    "paid_at = CASE "
    "WHEN :installment_is_paid THEN now() "
    "ELSE paid_at "
    "END "
    "WHERE id = :installment_id "
    "AND paid_amount = :previous_paid_amount"
)

# Actualiza el estado de pago de la venta asociada al crédito.
_UPDATE_SALE_PAYMENT_STATUS_QUERY = text(
    "UPDATE public.sales "
    "SET payment_status = :payment_status "
    "WHERE id = :sale_id"
)

# Marca el crédito como pagado solo cuando todas sus cuotas
# quedaron completamente pagadas.
_UPDATE_PAID_CREDIT_PLAN_QUERY = text(
    "UPDATE public.credit_plans "
    "SET status = 'paid' "
    "WHERE id = :credit_plan_id"
)

# Consulta un pago bloqueándolo para anulación segura.
# El bloqueo evita que dos solicitudes simultáneas anulen el
# mismo pago o modifiquen sus cuotas al mismo tiempo.
_SELECT_PAYMENT_FOR_VOID_QUERY = text(
    "SELECT "
    "p.id, "
    "p.store_id, "
    "p.sale_id, "
    "p.customer_id, "
    "p.amount, "
    "p.status "
    "FROM public.payments p "
    "WHERE p.id = :payment_id "
    "FOR UPDATE"
)

# Consulta el crédito y la venta asociados al pago, bloqueando
# la venta para evitar cambios concurrentes durante la anulación.
_SELECT_CREDIT_PLAN_FOR_VOID_QUERY = text(
    "SELECT "
    "cp.id AS credit_plan_id, "
    "cp.status AS credit_status, "
    "sa.sale_status "
    "FROM public.credit_plans cp "
    "JOIN public.sales sa ON sa.id = cp.sale_id "
    "WHERE cp.sale_id = :sale_id "
    "AND cp.store_id = :store_id "
    "FOR UPDATE OF sa"
)

# Consulta las imputaciones del pago que se va a anular.
# Cada imputación indica cuánto se abonó a una cuota específica.
_SELECT_PAYMENT_ALLOCATIONS_FOR_VOID_QUERY = text(
    "SELECT "
    "pa.id, "
    "pa.installment_id, "
    "pa.amount "
    "FROM public.payment_allocations pa "
    "WHERE pa.payment_id = :payment_id "
    "ORDER BY pa.created_at, pa.id"
)

# Consulta una cuota bloqueándola antes de revertir su abono.
# El bloqueo evita que otro pago modifique la misma cuota al
# mismo tiempo.
_SELECT_INSTALLMENT_FOR_VOID_QUERY = text(
    "SELECT "
    "id, "
    "total_amount, "
    "paid_amount, "
    "status "
    "FROM public.installments "
    "WHERE id = :installment_id "
    "FOR UPDATE"
)

# Revierte el abono de una cuota y la deja pendiente.
# La condición `paid_amount = :previous_paid_amount` protege
# contra modificaciones concurrentes no bloqueadas.
_REVERT_INSTALLMENT_PAYMENT_QUERY = text(
    "UPDATE public.installments "
    "SET paid_amount = :paid_amount, "
    "status = 'pending', "
    "paid_at = NULL "
    "WHERE id = :installment_id "
    "AND paid_amount = :previous_paid_amount"
)

# Marca el pago como anulado con trazabilidad completa.
_VOID_PAYMENT_QUERY = text(
    "UPDATE public.payments "
    "SET status = 'voided', "
    "voided_at = now(), "
    "voided_by = :voided_by, "
    "void_reason = :void_reason "
    "WHERE id = :payment_id"
)

# Reactiva un crédito que quedó pagado tras anular un pago.
_REACTIVATE_PAID_CREDIT_PLAN_QUERY = text(
    "UPDATE public.credit_plans "
    "SET status = 'active' "
    "WHERE id = :credit_plan_id"
)

# Actualiza el estado de pago de la venta tras la anulación.
_UPDATE_SALE_PAYMENT_STATUS_FOR_VOID_QUERY = text(
    "UPDATE public.sales "
    "SET payment_status = :payment_status "
    "WHERE id = :sale_id"
)



# ============================================================
# BLOQUE 4 - UTILIDADES PRIVADAS
# ============================================================
def _calculate_pending_amount(
    total_amount: Decimal,
    paid_amount: Decimal,
) -> Decimal:
    # Calcula el saldo pendiente de una cuota sin permitir
    # valores negativos por errores de datos existentes.
    pending_amount = total_amount - paid_amount

    if pending_amount < 0:
        return Decimal("0.00")

    return pending_amount


def _build_payment_response(
    payment_row: object,
    allocation_rows: list[object],
) -> PaymentResponse:
    # Convierte las filas SQL en el esquema de respuesta HTTP.
    return PaymentResponse.model_validate(
        {
            **payment_row,
            "allocations": allocation_rows,
        }
    )



# ============================================================
# BLOQUE 5 - CREACION TRANSACCIONAL DE PAGO
# ============================================================
async def _get_payment_by_idempotency_key(
    session: AsyncSession,
    idempotency_key: str,
) -> PaymentResponse | None:
    # Busca un pago previamente registrado mediante su clave de
    # idempotencia. Si existe, devuelve el pago y sus imputaciones.
    payment_result = await session.execute(
        _SELECT_PAYMENT_BY_IDEMPOTENCY_KEY_QUERY,
        {"idempotency_key": idempotency_key},
    )
    payment_row = payment_result.mappings().first()

    if payment_row is None:
        return None

    allocations_result = await session.execute(
        _SELECT_PAYMENT_ALLOCATIONS_QUERY,
        {"payment_id": payment_row["id"]},
    )
    allocation_rows = allocations_result.mappings().all()

    return _build_payment_response(
        payment_row,
        allocation_rows,
    )

async def create_payment(
    session: AsyncSession,
    data: PaymentCreate,
    current_user_id: UUID,
) -> PaymentResponse:
    # 5.1) Validar que el crédito exista en la sucursal solicitada,
    # que su venta exista y que ambos estén en estado válido.
    credit_result = await session.execute(
        _SELECT_CREDIT_PLAN_FOR_PAYMENT_QUERY,
        {
            "credit_plan_id": data.credit_plan_id,
            "store_id": data.store_id,
        },
    )
    credit_row = credit_result.mappings().first()

    if credit_row is None:
        raise CreditPlanNotFoundError()

    if credit_row["credit_status"] != "active":
        raise CreditPlanNotActiveError()

    if credit_row["sale_status"] == "cancelled":
        raise SaleCancelledError()

    sale_id = credit_row["sale_id"]
    customer_id = credit_row["customer_id"]

    # 5.2) Bloquear las cuotas pendientes en orden ascendente.
    installments_result = await session.execute(
        _SELECT_PENDING_INSTALLMENTS_QUERY,
        {"credit_plan_id": data.credit_plan_id},
    )
    installments = installments_result.mappings().all()

    if not installments:
        raise PaymentExceedsBalanceError()

    # 5.3) Calcular el saldo total pendiente del crédito.
    pending_balance = Decimal("0.00")

    for installment in installments:
        pending_balance += _calculate_pending_amount(
            installment["total_amount"],
            installment["paid_amount"],
        )

    # 5.4) Rechazar un pago mayor al saldo pendiente.
    # No se implementa saldo a favor en esta fase.
    if data.amount > pending_balance:
        raise PaymentExceedsBalanceError()

    # 5.5) Insertar el pago con estado válido.
    # La clave de idempotencia evita duplicar un pago si la misma
    # solicitud se reenvía por error, reintento o falla de red.
    try:
        payment_result = await session.execute(
            _INSERT_PAYMENT_QUERY,
            {
                "store_id": data.store_id,
                "sale_id": sale_id,
                "customer_id": customer_id,
                "amount": data.amount,
                "payment_method": data.payment_method,
                "reference": data.reference,
                "idempotency_key": data.idempotency_key,
                "received_at": data.received_at,
                "received_by": current_user_id,
                "notes": data.notes,
            },
        )
        payment_row = payment_result.mappings().first()

        if payment_row is None:
            raise SQLAlchemyError("No se pudo crear el pago")

        payment_id = payment_row["id"]

    except SQLAlchemyError as exc:
        # Si la clave de idempotencia ya existe, la base rechaza el
        # INSERT por la restricción única. En ese caso se devuelve el
        # pago original, sin crear imputaciones adicionales.
        if "payments_idempotency_key_key" in str(exc):
            await session.rollback()

            existing_payment = await _get_payment_by_idempotency_key(
                session,
                data.idempotency_key,
            )

            if existing_payment is None:
                raise SQLAlchemyError(
                    "No se pudo resolver el pago duplicado"
                ) from exc

            return existing_payment

        raise
    # 5.6) Distribuir automáticamente el pago entre cuotas,
    # empezando por la cuota 1 y avanzando en orden ascendente.
    remaining_amount = data.amount
    fully_paid_installments = 0

    for installment in installments:
        if remaining_amount <= 0:
            break

        installment_id = installment["id"]
        previous_paid_amount = installment["paid_amount"]
        installment_pending_amount = _calculate_pending_amount(
            installment["total_amount"],
            previous_paid_amount,
        )

        # La imputación nunca puede superar el saldo de la cuota.
        allocated_amount = min(
            remaining_amount,
            installment_pending_amount,
        )

        await session.execute(
            _INSERT_PAYMENT_ALLOCATION_QUERY,
            {
                "payment_id": payment_id,
                "installment_id": installment_id,
                "amount": allocated_amount,
            },
        )

        new_paid_amount = previous_paid_amount + allocated_amount
        installment_is_paid = new_paid_amount >= installment["total_amount"]

        await session.execute(
            _UPDATE_INSTALLMENT_QUERY,
            {
                "installment_id": installment_id,
                "paid_amount": new_paid_amount,
                "status": "paid" if installment_is_paid else installment["status"],
                "installment_is_paid": installment_is_paid,
                "previous_paid_amount": previous_paid_amount,
            },
        )

        if installment_is_paid:
            fully_paid_installments += 1

        remaining_amount -= allocated_amount

    # 5.7) Actualizar el estado de pago de la venta.
    # Si quedan cuotas pendientes, la venta queda parcial.
    # Si no quedan cuotas pendientes, la venta queda pagada.
    if fully_paid_installments == len(installments):
        sale_payment_status = "paid"
    else:
        sale_payment_status = "partial"

    await session.execute(
        _UPDATE_SALE_PAYMENT_STATUS_QUERY,
        {
            "sale_id": sale_id,
            "payment_status": sale_payment_status,
        },
    )

    # 5.8) Marcar el crédito como pagado solo si todas las cuotas
    # quedaron pagadas. No se toca el estado si sigue activo.
    if fully_paid_installments == len(installments):
        await session.execute(
            _UPDATE_PAID_CREDIT_PLAN_QUERY,
            {"credit_plan_id": data.credit_plan_id},
        )

    # 5.9) Confirmar la transacción completa.
    # Si cualquier paso anterior falla, PostgreSQL revierte todo.
    await session.commit()

    # 5.10) Consultar el pago creado con sus imputaciones.
    return await get_payment(session, payment_id)


# ============================================================
# BLOQUE 6 - CONSULTAR PAGO POR ID
# ============================================================
async def get_payment(
    session: AsyncSession,
    payment_id: UUID,
) -> PaymentResponse:
    # Consulta el pago por identificador.
    payment_result = await session.execute(
        _SELECT_PAYMENT_RESPONSE_QUERY,
        {"payment_id": payment_id},
    )
    payment_row = payment_result.mappings().first()

    if payment_row is None:
        raise PaymentNotFoundError()

    # Consulta las imputaciones asociadas al pago.
    allocations_result = await session.execute(
        _SELECT_PAYMENT_ALLOCATIONS_QUERY,
        {"payment_id": payment_id},
    )
    allocation_rows = allocations_result.mappings().all()

    # Construye la respuesta HTTP con el pago y sus imputaciones.
    return _build_payment_response(
        payment_row,
        allocation_rows,
    )


# ============================================================
# BLOQUE 7 - ANULACION TRANSACCIONAL DE PAGO
# ============================================================
async def void_payment(
    session: AsyncSession,
    payment_id: UUID,
    void_reason: str,
    current_user_id: UUID,
) -> PaymentResponse:
    # 7.1) Bloquear y validar el pago.
    payment_result = await session.execute(
        _SELECT_PAYMENT_FOR_VOID_QUERY,
        {"payment_id": payment_id},
    )
    payment_row = payment_result.mappings().first()


    if payment_row is None:
        raise PaymentNotFoundError()


    if payment_row["status"] == "voided":
        raise PaymentAlreadyVoidedError()


    # 7.2) Bloquear y validar el crédito y la venta asociados.
    credit_result = await session.execute(
        _SELECT_CREDIT_PLAN_FOR_VOID_QUERY,
        {
            "sale_id": payment_row["sale_id"],
            "store_id": payment_row["store_id"],
        },
    )
    credit_row = credit_result.mappings().first()


    if credit_row is None:
        raise PaymentVoidNotAllowedError()


    if credit_row["credit_status"] == "cancelled":
        raise PaymentVoidNotAllowedError()


    if credit_row["sale_status"] == "cancelled":
        raise PaymentVoidNotAllowedError()


    # 7.3) Consultar las imputaciones del pago.
    allocations_result = await session.execute(
        _SELECT_PAYMENT_ALLOCATIONS_FOR_VOID_QUERY,
        {"payment_id": payment_id},
    )
    allocations = allocations_result.mappings().all()


    # 7.4) Revertir el abono de cada cuota afectada.
    has_partial_payment = False


    for allocation in allocations:
        installment_result = await session.execute(
            _SELECT_INSTALLMENT_FOR_VOID_QUERY,
            {"installment_id": allocation["installment_id"]},
        )
        installment_row = installment_result.mappings().first()


        if installment_row is None:
            raise SQLAlchemyError(
                "No se pudo encontrar la cuota asociada a la imputacion"
            )


        previous_paid_amount = installment_row["paid_amount"]
        new_paid_amount = previous_paid_amount - allocation["amount"]


        if new_paid_amount < 0:
            raise SQLAlchemyError(
                "El abono de la cuota no puede quedar negativo"
            )


        await session.execute(
            _REVERT_INSTALLMENT_PAYMENT_QUERY,
            {
                "installment_id": allocation["installment_id"],
                "paid_amount": new_paid_amount,
                "previous_paid_amount": previous_paid_amount,
            },
        )


        if new_paid_amount > 0:
            has_partial_payment = True


    # 7.5) Marcar el pago como anulado con trazabilidad.
    await session.execute(
        _VOID_PAYMENT_QUERY,
        {
            "payment_id": payment_id,
            "voided_by": current_user_id,
            "void_reason": void_reason,
        },
    )


    # 7.6) Reactivar el crédito si quedó pagado.
    if credit_row["credit_status"] == "paid":
        await session.execute(
            _REACTIVATE_PAID_CREDIT_PLAN_QUERY,
            {"credit_plan_id": credit_row["credit_plan_id"]},
        )


    # 7.7) Actualizar el estado de pago de la venta.
    # Si queda alguna cuota con abono, la venta queda parcial.
    # Si no queda ninguno, la venta vuelve a pendiente.
    sale_payment_status = "partial" if has_partial_payment else "pending"


    await session.execute(
        _UPDATE_SALE_PAYMENT_STATUS_FOR_VOID_QUERY,
        {
            "sale_id": payment_row["sale_id"],
            "payment_status": sale_payment_status,
        },
    )


    # 7.8) Confirmar la transacción completa.
    # Si cualquier paso anterior falla, PostgreSQL revierte todo.
    await session.commit()


    # 7.9) Consultar el pago anulado con sus imputaciones.
    return await get_payment(session, payment_id)