# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan tipos para UUID, fechas y utilidades de Pydantic
# usadas para validar el contrato HTTP del submódulo de productos.
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BLOQUE 2 - ESQUEMA DE CREACION DE PRODUCTO
# ============================================================
# Define los datos que el frontend debe enviar para registrar un
# producto. `extra="forbid"` rechaza campos no definidos y evita
# que el cliente envíe datos no contemplados por la API.
class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Marca del producto. Es obligatoria.
    brand: str = Field(min_length=1, max_length=100)

    # Modelo del producto. Es obligatorio.
    model: str = Field(min_length=1, max_length=100)

    # Variante del producto, por ejemplo "Pro" o "Ultra".
    variant: str | None = Field(default=None, max_length=100)

    # Capacidad de almacenamiento, por ejemplo "128GB".
    storage_capacity: str | None = Field(default=None, max_length=50)

    # Capacidad de memoria RAM, por ejemplo "8GB".
    ram_capacity: str | None = Field(default=None, max_length=50)

    # Color del producto.
    color: str | None = Field(default=None, max_length=50)

    # Sistema operativo permitido por la restricción de base de datos.
    operating_system: str = Field(pattern="^(android|ios|other)$")

    # Estado de compatibilidad permitido por la restricción de base de datos.
    compatibility_status: str = Field(
        default="untested",
        pattern="^(compatible|incompatible|untested)$",
    )


# ============================================================
# BLOQUE 3 - ESQUEMA DE RESPUESTA DE PRODUCTO
# ============================================================
# Devuelve un producto creado o consultado. No expone datos
# sensibles ni campos internos.
class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    brand: str
    model: str
    variant: str | None
    storage_capacity: str | None
    ram_capacity: str | None
    color: str | None
    operating_system: str
    compatibility_status: str
    created_at: datetime
    updated_at: datetime