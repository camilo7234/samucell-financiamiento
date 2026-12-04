# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan tipos para UUID, fechas, decimales y utilidades
# de Pydantic usadas para validar el contrato HTTP del
# submódulo de equipos físicos.
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BLOQUE 2 - ESQUEMA DE CREACION DE EQUIPO FISICO
# ============================================================
# Define los datos que el frontend debe enviar para registrar un
# equipo físico. `extra="forbid"` rechaza campos no definidos y
# evita que el cliente envíe datos no contemplados por la API.
class InventoryItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Sucursal a la que pertenece el equipo físico. Es obligatoria.
    store_id: UUID

    # Producto del catálogo al que corresponde el equipo. Es obligatorio.
    product_id: UUID

    # Proveedor opcional desde el cual se adquirió el equipo.
    supplier_id: UUID | None = None

    # IMEI principal del equipo. Es obligatorio.
    imei1: str = Field(pattern="^[0-9]{14,16}$")

    # IMEI secundario del equipo, cuando aplica.
    imei2: str | None = Field(
        default=None,
        pattern="^[0-9]{14,16}$",
    )

    # Número de serie del equipo, cuando aplica.
    serial_number: str | None = Field(
        default=None,
        max_length=100,
    )

    # Condición del equipo permitida por la restricción de base de datos.
    condition: str = Field(pattern="^(new|used)$")

    # Costo de adquisición del equipo. Es obligatorio.
    cost_amount: Decimal = Field(ge=Decimal(0))

    # Precio de venta referencial del equipo. Es obligatorio.
    sale_price_amount: Decimal = Field(ge=Decimal(0))

    # Estado inicial del equipo permitido por la restricción de base de datos.
    status: str = Field(
        default="available",
        pattern="^(available|reserved|sold|warranty|retired)$",
    )

    # Fecha de compra del equipo, cuando se conoce.
    purchased_date: date | None = None

    # Notas operativas sobre el equipo.
    notes: str | None = Field(
        default=None,
        max_length=500,
    )


# ============================================================
# BLOQUE 3 - ESQUEMA DE RESPUESTA DE EQUIPO FISICO
# ============================================================
# Devuelve un equipo físico creado o consultado. No expone datos
# sensibles ni campos internos.
class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    store_id: UUID
    product_id: UUID
    supplier_id: UUID | None
    imei1: str
    imei2: str | None
    serial_number: str | None
    condition: str
    cost_amount: Decimal
    sale_price_amount: Decimal
    status: str
    purchased_date: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime