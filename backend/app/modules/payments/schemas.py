# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan tipos para UUID, fechas, montos decimales y
# utilidades de Pydantic usadas para validar el contrato HTTP.
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BLOQUE 2 - ESQUEMA DE CREACION DE PAGO
# ============================================================
# Define los datos que el frontend debe enviar para registrar
# un pago. `extra="forbid"` rechaza campos no definidos y evita
# que el cliente envíe datos no contemplados por la API.
class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Sucursal donde se recibe el pago.
    store_id: UUID

    # Plan de crédito al que se imputará el pago.
    credit_plan_id: UUID

    # Monto total recibido. Debe ser positivo; el servicio valida
    # que no supere el saldo pendiente del crédito.
    amount: Decimal = Field(gt=0)

    # Método de pago permitido por la restricción de base de datos.
    payment_method: str = Field(pattern="^(cash|transfer)$")

    # Referencia opcional del comprobante, transferencia o recibo.
    reference: str | None = Field(default=None, max_length=255)

    # Clave de idempotencia obligatoria. Evita registrar dos veces
    # el mismo pago si una solicitud se repite por error o reintentos.
    idempotency_key: str = Field(min_length=1, max_length=255)

    # Fecha y hora en que se recibió el pago. Si no se envía,
    # el servicio usará la hora actual de la base de datos.
    received_at: datetime | None = None

    # Observaciones opcionales del pago.
    notes: str | None = Field(default=None, max_length=1000)


# ============================================================
# BLOQUE 3 - ESQUEMA DE RESPUESTA DE IMPUTACION
# ============================================================
# Representa la parte del pago aplicada a una cuota específica.
# Las imputaciones son registros contables inmutables.
class PaymentAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    payment_id: UUID
    installment_id: UUID
    amount: Decimal
    created_at: datetime


# ============================================================
# BLOQUE 4 - ESQUEMA DE RESPUESTA DE PAGO
# ============================================================
# Devuelve el pago creado o consultado junto con todas sus
# imputaciones. No expone datos sensibles ni campos internos.
class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    store_id: UUID
    sale_id: UUID
    customer_id: UUID
    amount: Decimal
    payment_method: str
    reference: str | None
    idempotency_key: str
    received_at: datetime
    received_by: UUID | None
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime

    # Imputaciones generadas automáticamente por el servicio.
    allocations: list[PaymentAllocationResponse]



# ============================================================
# BLOQUE 5 - ESQUEMA DE ANULACION DE PAGO
# ============================================================
# Define los datos que el frontend debe enviar para anular un
# pago. La razón es obligatoria para dejar trazabilidad de la
# corrección operativa. `extra="forbid"` rechaza campos no
# definidos y evita que el cliente envíe datos no contemplados.
class PaymentVoidRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


    # Motivo de la anulación. Es obligatorio para auditar la
    # corrección y cumplir la restricción de base de datos.
    void_reason: str = Field(min_length=3, max_length=500)