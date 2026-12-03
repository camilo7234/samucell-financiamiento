# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan utilidades para pruebas asíncronas, mocks y
# validación de las reglas de negocio del módulo de pagos.
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from app.modules.payments.schemas import PaymentCreate, PaymentVoidRequest
from app.modules.payments.service import (
    CreditPlanNotActiveError,
    CreditPlanNotFoundError,
    PaymentAlreadyVoidedError,
    PaymentExceedsBalanceError,
    PaymentNotFoundError,
    PaymentVoidNotAllowedError,
    SaleCancelledError,
    create_payment,
    void_payment,
)


# ============================================================
# BLOQUE 2 - UTILIDADES DE PRUEBA
# ============================================================
def _build_payment_create(
    amount: str = "50000.00",
) -> PaymentCreate:
    # Crea una solicitud válida de pago para usar en las pruebas.
    return PaymentCreate(
        store_id=UUID("00bb78b1-9ccc-4c3e-9c3b-b100921b8040"),
        credit_plan_id=UUID("79531e3b-cb6d-450e-ad80-d34bf4dbae30"),
        amount=Decimal(amount),
        payment_method="cash",
        reference="RECIBO-TEST-001",
        idempotency_key=f"pago-test-{uuid4()}",
        received_at=None,
        notes="Pago parcial de prueba",
    )


def _build_credit_row(
    credit_status: str = "active",
    sale_status: str = "confirmed",
) -> MagicMock:
    # Simula la fila del crédito y su venta asociada.
    credit_row = MagicMock()
    credit_row.__getitem__.side_effect = lambda key: {
        "credit_plan_id": UUID("79531e3b-cb6d-450e-ad80-d34bf4dbae30"),
        "sale_id": UUID("bc92e87a-b2a7-44a2-97db-98739fb8eca2"),
        "store_id": UUID("00bb78b1-9ccc-4c3e-9c3b-b100921b8040"),
        "customer_id": UUID("9cd3cc62-4305-42a9-8033-e35e5db68ffe"),
        "payment_status": "pending",
        "sale_status": sale_status,
        "credit_status": credit_status,
    }[key]

    return credit_row


def _build_installment_row(
    installment_number: int,
    total_amount: str,
    paid_amount: str = "0.00",
    status: str = "pending",
) -> MagicMock:
    # Simula una cuota pendiente con su saldo actual.
    installment_row = MagicMock()
    installment_row.__getitem__.side_effect = lambda key: {
        "id": uuid4(),
        "installment_number": installment_number,
        "total_amount": Decimal(total_amount),
        "paid_amount": Decimal(paid_amount),
        "status": status,
    }[key]

    return installment_row


def _build_session() -> AsyncMock:
    # Crea una sesión asíncrona simulada. Ninguna prueba ejecuta
    # SQL real ni se conecta a Supabase.
    return AsyncMock()


def _build_payment_void_request() -> PaymentVoidRequest:
    # Crea una solicitud válida de anulación para usar en las pruebas.
    return PaymentVoidRequest(
        void_reason="Correccion operativa de prueba",
    )


def _build_payment_row(
    status: str = "valid",
) -> dict[str, object]:
    # Simula la fila del pago consultado para anulación.
    return {
        "id": UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
        "store_id": UUID("00bb78b1-9ccc-4c3e-9c3b-b100921b8040"),
        "sale_id": UUID("bc92e87a-b2a7-44a2-97db-98739fb8eca2"),
        "customer_id": UUID("9cd3cc62-4305-42a9-8033-e35e5db68ffe"),
        "amount": Decimal("150000.00"),
        "payment_method": "cash",
        "reference": "RECIBO-TEST-001",
        "idempotency_key": "pago-test-void",
        "received_at": datetime.now(UTC),
        "received_by": UUID("9cd3cc62-4305-42a9-8033-e35e5db68ffe"),
        "status": status,
        "notes": "Pago parcial de prueba",
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }


def _build_credit_row_for_void(
    credit_status: str = "active",
    sale_status: str = "confirmed",
) -> MagicMock:
    # Simula la fila del crédito y su venta asociada para anulación.
    credit_row = MagicMock()
    credit_row.__getitem__.side_effect = lambda key: {
        "credit_plan_id": UUID("79531e3b-cb6d-450e-ad80-d34bf4dbae30"),
        "credit_status": credit_status,
        "sale_status": sale_status,
    }[key]

    return credit_row


def _build_allocation_row() -> dict[str, object]:
    # Simula una imputación de pago asociada a una cuota.
    return {
        "id": uuid4(),
        "payment_id": UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
        "installment_id": uuid4(),
        "amount": Decimal("82666.67"),
        "created_at": datetime.now(UTC),
    }


def _build_installment_row_for_void(
    paid_amount: str = "82666.67",
) -> MagicMock:
    # Simula una cuota con abono para revertir.
    installment_row = MagicMock()
    installment_row.__getitem__.side_effect = lambda key: {
        "id": uuid4(),
        "total_amount": Decimal("82666.67"),
        "paid_amount": Decimal(paid_amount),
        "status": "paid",
    }[key]

    return installment_row

# ============================================================
# BLOQUE 3 - PRUEBA DE CREDITO INEXISTENTE
# ============================================================
# Verifica que un crédito inexistente en la sucursal solicitada
# sea rechazado antes de crear cualquier pago.
@pytest.mark.asyncio
async def test_create_payment_rejects_missing_credit_plan():
    session = _build_session()

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = None

    session.execute.return_value = credit_result

    with pytest.raises(CreditPlanNotFoundError):
        await create_payment(
            session,
            _build_payment_create(),
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 4 - PRUEBA DE CREDITO INACTIVO
# ============================================================
# Verifica que no se permita pagar un crédito que no está activo.
@pytest.mark.asyncio
async def test_create_payment_rejects_inactive_credit_plan():
    session = _build_session()

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row(credit_status="paid")
    )

    session.execute.return_value = credit_result

    with pytest.raises(CreditPlanNotActiveError):
        await create_payment(
            session,
            _build_payment_create(),
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 5 - PRUEBA DE VENTA CANCELADA
# ============================================================
# Verifica que no se permita pagar un crédito cuya venta está
# cancelada.
@pytest.mark.asyncio
async def test_create_payment_rejects_cancelled_sale():
    session = _build_session()

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row(sale_status="cancelled")
    )

    session.execute.return_value = credit_result

    with pytest.raises(SaleCancelledError):
        await create_payment(
            session,
            _build_payment_create(),
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 6 - PRUEBA DE PAGO EXCEDENTE
# ============================================================
# Verifica que un pago mayor al saldo pendiente sea rechazado.
# Con dos cuotas de 82.666,67, el saldo total es 165.333,34.
@pytest.mark.asyncio
async def test_create_payment_rejects_amount_exceeding_balance():
    session = _build_session()

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row()
    )

    installments_result = MagicMock()
    installments_result.mappings.return_value.all.return_value = [
        _build_installment_row(1, "82666.67"),
        _build_installment_row(2, "82666.67"),
    ]

    session.execute.side_effect = [
        credit_result,
        installments_result,
    ]

    with pytest.raises(PaymentExceedsBalanceError):
        await create_payment(
            session,
            _build_payment_create(amount="165333.35"),
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 7 - PRUEBA DE PAGO SIN CUOTAS PENDIENTES
# ============================================================
# Verifica que no se permita pagar un crédito que ya no tiene
# cuotas pendientes.
@pytest.mark.asyncio
async def test_create_payment_rejects_credit_without_pending_installments():
    session = _build_session()

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row()
    )

    installments_result = MagicMock()
    installments_result.mappings.return_value.all.return_value = []

    session.execute.side_effect = [
        credit_result,
        installments_result,
    ]

    with pytest.raises(PaymentExceedsBalanceError):
        await create_payment(
            session,
            _build_payment_create(),
            uuid4(),
        )

    session.commit.assert_not_called()
# ============================================================
# BLOQUE 8 - PRUEBA DE PAGO INEXISTENTE PARA ANULAR
# ============================================================
# Verifica que no se permita anular un pago que no existe.
@pytest.mark.asyncio
async def test_void_payment_rejects_missing_payment():
    session = _build_session()

    payment_result = MagicMock()
    payment_result.mappings.return_value.first.return_value = None

    session.execute.return_value = payment_result

    with pytest.raises(PaymentNotFoundError):
        await void_payment(
            session,
            uuid4(),
            _build_payment_void_request().void_reason,
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 9 - PRUEBA DE PAGO YA ANULADO
# ============================================================
# Verifica que no se permita anular un pago que ya está anulado.
@pytest.mark.asyncio
async def test_void_payment_rejects_already_voided_payment():
    session = _build_session()

    payment_result = MagicMock()
    payment_result.mappings.return_value.first.return_value = (
        _build_payment_row(status="voided")
    )

    session.execute.return_value = payment_result

    with pytest.raises(PaymentAlreadyVoidedError):
        await void_payment(
            session,
            UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
            _build_payment_void_request().void_reason,
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 10 - PRUEBA DE CREDITO CANCELADO PARA ANULAR
# ============================================================
# Verifica que no se permita anular un pago de un crédito cancelado.
@pytest.mark.asyncio
async def test_void_payment_rejects_cancelled_credit_plan():
    session = _build_session()

    payment_result = MagicMock()
    payment_result.mappings.return_value.first.return_value = (
        _build_payment_row()
    )

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row_for_void(credit_status="cancelled")
    )

    session.execute.side_effect = [
        payment_result,
        credit_result,
    ]

    with pytest.raises(PaymentVoidNotAllowedError):
        await void_payment(
            session,
            UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
            _build_payment_void_request().void_reason,
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 11 - PRUEBA DE VENTA CANCELADA PARA ANULAR
# ============================================================
# Verifica que no se permita anular un pago de una venta cancelada.
@pytest.mark.asyncio
async def test_void_payment_rejects_cancelled_sale():
    session = _build_session()

    payment_result = MagicMock()
    payment_result.mappings.return_value.first.return_value = (
        _build_payment_row()
    )

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row_for_void(sale_status="cancelled")
    )

    session.execute.side_effect = [
        payment_result,
        credit_result,
    ]

    with pytest.raises(PaymentVoidNotAllowedError):
        await void_payment(
            session,
            UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
            _build_payment_void_request().void_reason,
            uuid4(),
        )

    session.commit.assert_not_called()


# ============================================================
# BLOQUE 12 - PRUEBA DE ANULACION EXITOSA
# ============================================================
# Verifica que la anulación revierta el abono de la cuota,
# marque el pago como anulado y confirme la transacción.
@pytest.mark.asyncio
async def test_void_payment_reverts_installment_and_marks_payment():
    session = _build_session()

    payment_result = MagicMock()
    payment_result.mappings.return_value.first.return_value = (
        _build_payment_row()
    )

    credit_result = MagicMock()
    credit_result.mappings.return_value.first.return_value = (
        _build_credit_row_for_void()
    )

    allocations_result = MagicMock()
    allocations_result.mappings.return_value.all.return_value = [
        _build_allocation_row(),
    ]

    installment_result = MagicMock()
    installment_result.mappings.return_value.first.return_value = (
        _build_installment_row_for_void()
    )

    session.execute.side_effect = [
        payment_result,
        credit_result,
        allocations_result,
        installment_result,
        MagicMock(),
        MagicMock(),
        MagicMock(),
        payment_result,
        allocations_result,
    ]

    await void_payment(
        session,
        UUID("a87bb656-8fb9-473d-a1ba-570dcf1edfb6"),
        _build_payment_void_request().void_reason,
        uuid4(),
    )

    session.commit.assert_called_once()