# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan utilidades para pruebas asíncronas, mocks y
# validación de las reglas de negocio del módulo de pagos.
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from app.modules.payments.schemas import PaymentCreate
from app.modules.payments.service import (
    CreditPlanNotActiveError,
    CreditPlanNotFoundError,
    PaymentExceedsBalanceError,
    SaleCancelledError,
    create_payment,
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