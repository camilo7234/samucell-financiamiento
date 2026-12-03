# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.products.schemas import (
    ProductCreate,
    ProductResponse,
)


# ============================================================
# BLOQUE 2 - ERRORES DE NEGOCIO
# ============================================================
class ProductNotFoundError(Exception):
    pass


# ============================================================
# BLOQUE 3 - CONSULTAS PARAMETRIZADAS
# ============================================================
_INSERT_PRODUCT_QUERY = text(
    "INSERT INTO public.products "
    "(brand, model, variant, storage_capacity, ram_capacity, color, "
    "operating_system, compatibility_status) "
    "VALUES ("
    ":brand, :model, :variant, :storage_capacity, :ram_capacity, :color, "
    ":operating_system, :compatibility_status) "
    "RETURNING id, brand, model, variant, storage_capacity, ram_capacity, "
    "color, operating_system, compatibility_status, created_at, updated_at"
)

_SELECT_PRODUCT_BY_ID_QUERY = text(
    "SELECT "
    "id, brand, model, variant, storage_capacity, ram_capacity, color, "
    "operating_system, compatibility_status, created_at, updated_at "
    "FROM public.products "
    "WHERE id = :product_id"
)

_SELECT_PRODUCTS_QUERY = text(
    "SELECT "
    "id, brand, model, variant, storage_capacity, ram_capacity, color, "
    "operating_system, compatibility_status, created_at, updated_at "
    "FROM public.products "
    "WHERE (:brand IS NULL OR brand = :brand) "
    "AND (:model IS NULL OR model = :model) "
    "AND (:operating_system IS NULL OR operating_system = :operating_system) "
    "AND (:compatibility_status IS NULL "
    "OR compatibility_status = :compatibility_status) "
    "ORDER BY created_at ASC "
    "LIMIT :limit"
)


# ============================================================
# BLOQUE 4 - CREAR PRODUCTO
# ============================================================
async def create_product(
    session: AsyncSession,
    data: ProductCreate,
) -> ProductResponse:
    try:
        result = await session.execute(
            _INSERT_PRODUCT_QUERY,
            data.model_dump(),
        )
        product = result.mappings().first()
    except SQLAlchemyError:
        await session.rollback()
        raise

    if product is None:
        raise SQLAlchemyError("No se pudo crear el producto")

    await session.commit()

    return ProductResponse.model_validate(product)


# ============================================================
# BLOQUE 5 - CONSULTAR PRODUCTO POR ID
# ============================================================
async def get_product(
    session: AsyncSession,
    product_id: UUID,
) -> ProductResponse:
    result = await session.execute(
        _SELECT_PRODUCT_BY_ID_QUERY,
        {"product_id": product_id},
    )
    product = result.mappings().first()

    if product is None:
        raise ProductNotFoundError()

    return ProductResponse.model_validate(product)

# ============================================================
# BLOQUE 6 - LISTAR PRODUCTOS CON FILTROS
# ============================================================
async def list_products(
    session: AsyncSession,
    brand: str | None,
    model: str | None,
    operating_system: str | None,
    compatibility_status: str | None,
    limit: int,
) -> list[ProductResponse]:
    if all(
        value is None
        for value in [
            brand,
            model,
            operating_system,
            compatibility_status,
        ]
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe enviar al menos un filtro",
        )

    result = await session.execute(
        _SELECT_PRODUCTS_QUERY,
        {
            "brand": brand,
            "model": model,
            "operating_system": operating_system,
            "compatibility_status": compatibility_status,
            "limit": limit,
        },
    )
    products = result.mappings().all()

    return [
        ProductResponse.model_validate(product)
        for product in products
    ]