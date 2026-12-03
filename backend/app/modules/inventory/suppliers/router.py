# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.db.session import get_session
from app.modules.auth.authorization import CurrentProfile, require_role
from app.modules.inventory.suppliers import service
from app.modules.inventory.suppliers.schemas import (
    SupplierCreate,
    SupplierResponse,
)
from app.modules.inventory.suppliers.service import SupplierNotFoundError

logger = logging.getLogger(__name__)


# ============================================================
# BLOQUE 2 - ROUTER VERSIONADO
# ============================================================
router = APIRouter(prefix="/api/v1/suppliers", tags=["suppliers"])


# ============================================================
# BLOQUE 3 - DEPENDENCIA DE ROLES
# ============================================================
require_any_role = require_role(Role.ADMIN, Role.OPERATOR)


# ============================================================
# BLOQUE 4 - CREAR PROVEEDOR
# ============================================================
@router.post(
    "",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_supplier(
    data: SupplierCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> SupplierResponse:
    try:
        return await service.create_supplier(session, data)
    except SQLAlchemyError as exc:
        logger.error(
            "Fallo al crear proveedor: %s",
            type(exc).__name__,
        )
        logger.debug(
            "Detalle tecnico del fallo al crear proveedor: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 5 - CONSULTAR PROVEEDOR POR ID
# ============================================================
@router.get(
    "/{supplier_id}",
    response_model=SupplierResponse,
)
async def get_supplier(
    supplier_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> SupplierResponse:
    try:
        return await service.get_supplier(session, supplier_id)
    except SupplierNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proveedor no encontrado",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 6 - LISTAR PROVEEDORES CON FILTRO
# ============================================================
@router.get(
    "",
    response_model=list[SupplierResponse],
)
async def list_suppliers(
    name: Annotated[
        str,
        Query(min_length=1, max_length=200, description="Filtro por nombre"),
    ],
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Límite de resultados"),
    ] = 50,
    session: Annotated[AsyncSession, Depends(get_session)] = None,
    _profile: Annotated[CurrentProfile, Depends(require_any_role)] = None,
) -> list[SupplierResponse]:
    try:
        return await service.list_suppliers(
            session,
            name,
            limit,
        )
    except HTTPException:
        raise
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None