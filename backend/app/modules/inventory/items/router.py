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
from app.modules.inventory.items import service
from app.modules.inventory.items.schemas import (
    InventoryItemCreate,
    InventoryItemResponse,
)
from app.modules.inventory.items.service import (
    InventoryItemNotFoundError,
)

logger = logging.getLogger(__name__)


# ============================================================
# BLOQUE 2 - ROUTER VERSIONADO
# ============================================================
router = APIRouter(
    prefix="/api/v1/inventory-items",
    tags=["inventory-items"],
)


# ============================================================
# BLOQUE 3 - DEPENDENCIA DE ROLES
# ============================================================
require_any_role = require_role(Role.ADMIN, Role.OPERATOR)


# ============================================================
# BLOQUE 4 - CREAR EQUIPO FISICO
# ============================================================
@router.post(
    "",
    response_model=InventoryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_inventory_item(
    data: InventoryItemCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> InventoryItemResponse:
    try:
        return await service.create_inventory_item(session, data)
    except SQLAlchemyError as exc:
        logger.error(
            "Fallo al crear equipo físico: %s",
            type(exc).__name__,
        )
        logger.debug(
            "Detalle tecnico del fallo al crear equipo físico: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 5 - CONSULTAR EQUIPO FISICO POR ID
# ============================================================
@router.get(
    "/{item_id}",
    response_model=InventoryItemResponse,
)
async def get_inventory_item(
    item_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> InventoryItemResponse:
    try:
        return await service.get_inventory_item(session, item_id)
    except InventoryItemNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Equipo físico no encontrado",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 6 - LISTAR EQUIPOS FISICOS CON FILTROS
# ============================================================
@router.get(
    "",
    response_model=list[InventoryItemResponse],
)
async def list_inventory_items(
    store_id: Annotated[
        UUID,
        Query(description="Filtro por sucursal"),
    ],
    item_status: Annotated[
        str,
        Query(
            pattern="^(available|reserved|sold|warranty|retired)$",
            description="Filtro por estado del equipo",
        ),
    ],
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Límite de resultados"),
    ] = 50,
    session: Annotated[AsyncSession, Depends(get_session)] = None,
    _profile: Annotated[CurrentProfile, Depends(require_any_role)] = None,
) -> list[InventoryItemResponse]:
    try:
        return await service.list_inventory_items(
            session,
            store_id,
            item_status,
            limit,
        )
    except HTTPException:
        raise
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None