# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan utilidades de FastAPI, SQLAlchemy y el módulo de
# pagos para exponer los endpoints HTTP y manejar errores.
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.db.session import get_session
from app.modules.auth.authorization import CurrentProfile, require_role
from app.modules.payments import service
from app.modules.payments.schemas import (
    PaymentCreate,
    PaymentResponse,
    PaymentVoidRequest,
)
from app.modules.payments.service import (
    CreditPlanNotActiveError,
    CreditPlanNotFoundError,
    PaymentAlreadyVoidedError,
    PaymentExceedsBalanceError,
    PaymentNotFoundError,
    PaymentVoidNotAllowedError,
    SaleCancelledError,
    StoreNotFoundError,
)

logger = logging.getLogger(__name__)


# ============================================================
# BLOQUE 2 - ROUTER VERSIONADO
# ============================================================
# Define el prefijo y la etiqueta del módulo de pagos.
router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


# ============================================================
# BLOQUE 3 - DEPENDENCIAS DE ROL
# ============================================================
# Solo administradores y operadores pueden crear o consultar pagos.
require_any_role = require_role(Role.ADMIN, Role.OPERATOR)

# Solo administradores pueden anular pagos.
require_admin_role = require_role(Role.ADMIN)
# ============================================================
# BLOQUE 4 - CREAR PAGO
# ============================================================
# Registra un pago, lo imputa automáticamente a las cuotas
# pendientes y actualiza los estados financieros relacionados.
@router.post(
    "",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_payment(
    data: PaymentCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> PaymentResponse:
    try:
        return await service.create_payment(
            session,
            data,
            profile.user_id,
        )
    except StoreNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sucursal no encontrada",
        ) from None
    except CreditPlanNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credito no encontrado",
        ) from None
    except CreditPlanNotActiveError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El credito no esta activo",
        ) from None
    except SaleCancelledError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La venta asociada al credito esta cancelada",
        ) from None
    except PaymentExceedsBalanceError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El monto del pago excede el saldo pendiente",
        ) from None
    except SQLAlchemyError as exc:
        logger.error(
            "Fallo al crear pago: %s",
            type(exc).__name__,
        )
        logger.debug(
            "Detalle tecnico del fallo al crear pago: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 5 - CONSULTAR PAGO POR ID
# ============================================================
# Consulta un pago y todas sus imputaciones contables.
@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
)
async def get_payment(
    payment_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> PaymentResponse:
    try:
        return await service.get_payment(session, payment_id)
    except PaymentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pago no encontrado",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None

# ============================================================
# BLOQUE 6 - ANULAR PAGO
# ============================================================
# Anula un pago y revierte transaccionalmente sus imputaciones,
# cuotas, crédito y venta. Solo administradores pueden anular.
@router.post(
    "/{payment_id}/void",
    response_model=PaymentResponse,
)
async def void_payment(
    payment_id: UUID,
    data: PaymentVoidRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    profile: Annotated[CurrentProfile, Depends(require_admin_role)],
) -> PaymentResponse:
    try:
        return await service.void_payment(
            session,
            payment_id,
            data.void_reason,
            profile.user_id,
        )
    except PaymentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pago no encontrado",
        ) from None
    except PaymentAlreadyVoidedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El pago ya esta anulado",
        ) from None
    except PaymentVoidNotAllowedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede anular el pago en el estado actual del credito o venta",
        ) from None
    except SQLAlchemyError as exc:
        logger.error(
            "Fallo al anular pago: %s",
            type(exc).__name__,
        )
        logger.debug(
            "Detalle tecnico del fallo al anular pago: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None