# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan tipos para UUID, fechas y utilidades de Pydantic
# usadas para validar el contrato HTTP del submódulo de
# proveedores.
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BLOQUE 2 - ESQUEMA DE CREACION DE PROVEEDOR
# ============================================================
# Define los datos que el frontend debe enviar para registrar un
# proveedor. `extra="forbid"` rechaza campos no definidos y evita
# que el cliente envíe datos no contemplados por la API.
class SupplierCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Nombre o razón social del proveedor. Es obligatorio.
    name: str = Field(min_length=1, max_length=200)

    # Número de documento del proveedor, por ejemplo NIT.
    document_number: str | None = Field(default=None, max_length=50)

    # Teléfono de contacto del proveedor.
    phone: str | None = Field(default=None, max_length=50)

    # Dirección del proveedor.
    address: str | None = Field(default=None, max_length=255)

    # Notas operativas sobre el proveedor.
    notes: str | None = Field(default=None, max_length=500)


# ============================================================
# BLOQUE 3 - ESQUEMA DE RESPUESTA DE PROVEEDOR
# ============================================================
# Devuelve un proveedor creado o consultado. No expone datos
# sensibles ni campos internos.
class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    document_number: str | None
    phone: str | None
    address: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime