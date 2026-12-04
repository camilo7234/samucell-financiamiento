# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.items.schemas import (
    InventoryItemCreate,
    InventoryItemResponse,
)


# ============================================================
# BLOQUE 2 - ERRORES DE NEGOCIO
# ============================================================
class InventoryItemNotFoundError(Exception):
    pass


# ============================================================
# BLOQUE 3 - CONSULTAS PARAMETRIZADAS
# ============================================================
_INSERT_INVENTORY_ITEM_QUERY = text(
    "INSERT INTO public.inventoryitems "
    "(store_id, product_id, supplier_id, imei1, imei2, "
    "serial_number, condition, cost_amount, sale_price_amount, "
    "status, purchased_date, notes) "
    "VALUES ("
    ":store_id, :product_id, :supplier_id, :imei1, :imei2, "
    ":serial_number, :condition, :cost_amount, "
    ":sale_price_amount, :status, :purchased_date, :notes) "
    "RETURNING id, store_id, product_id, supplier_id, imei1, "
    "imei2, serial_number, condition, cost_amount, "
    "sale_price_amount, status, purchased_date, notes, "
    "created_at, updated_at"
)

_SELECT_INVENTORY_ITEM_BY_ID_QUERY = text(
    "SELECT "
    "id, store_id, product_id, supplier_id, imei1, imei2, "
    "serial_number, condition, cost_amount, sale_price_amount, "
    "status, purchased_date, notes, created_at, updated_at "
    "FROM public.inventoryitems "
    "WHERE id = :item_id"
)

_SELECT_INVENTORY_ITEMS_QUERY = text(
    "SELECT "
    "id, store_id, product_id, supplier_id, imei1, imei2, "
    "serial_number, condition, cost_amount, sale_price_amount, "
    "status, purchased_date, notes, created_at, updated_at "
    "FROM public.inventoryitems "
    "WHERE store_id = :store_id "
    "AND status = :status "
    "ORDER BY created_at ASC "
    "LIMIT :limit"
)


# ============================================================
# BLOQUE 4 - CREAR EQUIPO FISICO
# ============================================================
async def create_inventory_item(
    session: AsyncSession,
    data: InventoryItemCreate,
) -> InventoryItemResponse:
    try:
        result = await session.execute(
            _INSERT_INVENTORY_ITEM_QUERY,
            data.model_dump(),
        )
        inventory_item = result.mappings().first()
    except SQLAlchemyError:
        await session.rollback()
        raise

    if inventory_item is None:
        raise SQLAlchemyError("No se pudo crear el equipo físico")

    await session.commit()

    return InventoryItemResponse.model_validate(inventory_item)


# ============================================================
# BLOQUE 5 - CONSULTAR EQUIPO FISICO POR ID
# ============================================================
async def get_inventory_item(
    session: AsyncSession,
    item_id: UUID,
) -> InventoryItemResponse:
    result = await session.execute(
        _SELECT_INVENTORY_ITEM_BY_ID_QUERY,
        {"item_id": item_id},
    )
    inventory_item = result.mappings().first()

    if inventory_item is None:
        raise InventoryItemNotFoundError()

    return InventoryItemResponse.model_validate(inventory_item)


# ============================================================
# BLOQUE 6 - LISTAR EQUIPOS FISICOS CON FILTROS
# ============================================================
async def list_inventory_items(
    session: AsyncSession,
    store_id: UUID,
    item_status: str,
    limit: int,
) -> list[InventoryItemResponse]:
    result = await session.execute(
        _SELECT_INVENTORY_ITEMS_QUERY,
        {
            "store_id": store_id,
            "status": item_status,
            "limit": limit,
        },
    )
    inventory_items = result.mappings().all()

    return [
        InventoryItemResponse.model_validate(inventory_item)
        for inventory_item in inventory_items
    ]