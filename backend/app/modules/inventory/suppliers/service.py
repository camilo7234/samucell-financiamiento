# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.suppliers.schemas import (
    SupplierCreate,
    SupplierResponse,
)


# ============================================================
# BLOQUE 2 - ERRORES DE NEGOCIO
# ============================================================
class SupplierNotFoundError(Exception):
    pass


# ============================================================
# BLOQUE 3 - CONSULTAS PARAMETRIZADAS
# ============================================================
_INSERT_SUPPLIER_QUERY = text(
    "INSERT INTO public.suppliers "
    "(name, document_number, phone, address, notes) "
    "VALUES ("
    ":name, :document_number, :phone, :address, :notes) "
    "RETURNING id, name, document_number, phone, address, notes, "
    "created_at, updated_at"
)

_SELECT_SUPPLIER_BY_ID_QUERY = text(
    "SELECT "
    "id, name, document_number, phone, address, notes, "
    "created_at, updated_at "
    "FROM public.suppliers "
    "WHERE id = :supplier_id"
)

_SELECT_SUPPLIERS_QUERY = text(
    "SELECT "
    "id, name, document_number, phone, address, notes, "
    "created_at, updated_at "
    "FROM public.suppliers "
    "WHERE (:name IS NULL OR name = :name) "
    "ORDER BY created_at ASC "
    "LIMIT :limit"
)


# ============================================================
# BLOQUE 4 - CREAR PROVEEDOR
# ============================================================
async def create_supplier(
    session: AsyncSession,
    data: SupplierCreate,
) -> SupplierResponse:
    try:
        result = await session.execute(
            _INSERT_SUPPLIER_QUERY,
            data.model_dump(),
        )
        supplier = result.mappings().first()
    except SQLAlchemyError:
        await session.rollback()
        raise

    if supplier is None:
        raise SQLAlchemyError("No se pudo crear el proveedor")

    await session.commit()

    return SupplierResponse.model_validate(supplier)


# ============================================================
# BLOQUE 5 - CONSULTAR PROVEEDOR POR ID
# ============================================================
async def get_supplier(
    session: AsyncSession,
    supplier_id: UUID,
) -> SupplierResponse:
    result = await session.execute(
        _SELECT_SUPPLIER_BY_ID_QUERY,
        {"supplier_id": supplier_id},
    )
    supplier = result.mappings().first()

    if supplier is None:
        raise SupplierNotFoundError()

    return SupplierResponse.model_validate(supplier)


# ============================================================
# BLOQUE 6 - LISTAR PROVEEDORES CON FILTRO
# ============================================================
async def list_suppliers(
    session: AsyncSession,
    name: str | None,
    limit: int,
) -> list[SupplierResponse]:
    if name is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe enviar el filtro por nombre",
        )

    result = await session.execute(
        _SELECT_SUPPLIERS_QUERY,
        {
            "name": name,
            "limit": limit,
        },
    )
    suppliers = result.mappings().all()

    return [
        SupplierResponse.model_validate(supplier)
        for supplier in suppliers
    ]