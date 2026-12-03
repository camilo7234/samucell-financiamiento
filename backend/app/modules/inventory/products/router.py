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
from app.modules.inventory.products import service
from app.modules.inventory.products.schemas import (
    ProductCreate,
    ProductResponse,
)
from app.modules.inventory.products.service import ProductNotFoundError

logger = logging.getLogger(__name__)


# ============================================================
# BLOQUE 2 - ROUTER VERSIONADO
# ============================================================
router = APIRouter(prefix="/api/v1/products", tags=["products"])


# ============================================================
# BLOQUE 3 - DEPENDENCIA DE ROLES
# ============================================================
require_any_role = require_role(Role.ADMIN, Role.OPERATOR)


# ============================================================
# BLOQUE 4 - CREAR PRODUCTO
# ============================================================
@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    data: ProductCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> ProductResponse:
    try:
        return await service.create_product(session, data)
    except SQLAlchemyError as exc:
        logger.error(
            "Fallo al crear producto: %s",
            type(exc).__name__,
        )
        logger.debug(
            "Detalle tecnico del fallo al crear producto: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 5 - CONSULTAR PRODUCTO POR ID
# ============================================================
@router.get(
    "/{product_id}",
    response_model=ProductResponse,
)
async def get_product(
    product_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    _profile: Annotated[CurrentProfile, Depends(require_any_role)],
) -> ProductResponse:
    try:
        return await service.get_product(session, product_id)
    except ProductNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None


# ============================================================
# BLOQUE 6 - LISTAR PRODUCTOS CON FILTROS
# ============================================================
@router.get(
    "",
    response_model=list[ProductResponse],
)
async def list_products(
    brand: Annotated[
        str | None,
        Query(description="Filtro por marca"),
    ] = None,
    model: Annotated[
        str | None,
        Query(description="Filtro por modelo"),
    ] = None,
    operating_system: Annotated[
        str | None,
        Query(description="Filtro por sistema operativo"),
    ] = None,
    compatibility_status: Annotated[
        str | None,
        Query(description="Filtro por estado de compatibilidad"),
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Límite de resultados"),
    ] = 50,
    session: Annotated[AsyncSession, Depends(get_session)] = None,
    _profile: Annotated[CurrentProfile, Depends(require_any_role)] = None,
) -> list[ProductResponse]:
    try:
        return await service.list_products(
            session,
            brand,
            model,
            operating_system,
            compatibility_status,
            limit,
        )
    except HTTPException:
        raise
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio no disponible",
        ) from None