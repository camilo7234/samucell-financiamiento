# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan utilidades para pruebas, mocks y el cliente HTTP.
# Se sustituyen la sesion y la autorizacion del router para no
# depender de una base de datos ni de un token real.
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_session
from app.main import app
from app.modules.inventory.items.router import require_any_role
from app.modules.inventory.items.service import (
    InventoryItemNotFoundError,
)


# ============================================================
# BLOQUE 2 - FIXTURE DE CLIENTE HTTP
# ============================================================
# Crea un cliente HTTP sincrono contra la aplicacion FastAPI.
# Sustituye la sesion y la dependencia de autorizacion del
# router de equipos fisicos por mocks.
@pytest.fixture
def client():
    fake_profile = SimpleNamespace(user_id=uuid4())
    fake_session = AsyncMock()

    app.dependency_overrides[get_session] = lambda: fake_session
    app.dependency_overrides[require_any_role] = lambda: fake_profile

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# ============================================================
# BLOQUE 3 - DATOS BASE DE EQUIPO FISICO
# ============================================================
# Datos validos reutilizables para las pruebas de creacion.
def inventory_item_payload():
    return {
        "store_id": str(uuid4()),
        "product_id": str(uuid4()),
        "supplier_id": str(uuid4()),
        "imei1": "123456789012345",
        "imei2": None,
        "serial_number": "SN123456789",
        "condition": "new",
        "cost_amount": "1200000.00",
        "sale_price_amount": "1599000.00",
        "status": "available",
        "purchased_date": "2026-12-03",
        "notes": None,
    }


# ============================================================
# BLOQUE 4 - EQUIPO FISICO DE EJEMPLO
# ============================================================
# Construye un objeto que simula un equipo físico persistido.
def inventory_item_response():
    now = datetime.now(UTC)

    return {
        "id": str(uuid4()),
        "store_id": str(uuid4()),
        "product_id": str(uuid4()),
        "supplier_id": str(uuid4()),
        "imei1": "123456789012345",
        "imei2": None,
        "serial_number": "SN123456789",
        "condition": "new",
        "cost_amount": "1200000.00",
        "sale_price_amount": "1599000.00",
        "status": "available",
        "purchased_date": date(2026, 12, 3).isoformat(),
        "notes": None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }


# ============================================================
# BLOQUE 5 - CREAR EQUIPO FISICO EXITOSO
# ============================================================
# Verifica que un equipo físico válido responde 201 y devuelve
# los datos del equipo creado.
def test_create_inventory_item_success(client):
    inventory_item = inventory_item_response()

    with patch(
        "app.modules.inventory.items.router.service."
        "create_inventory_item",
        return_value=inventory_item,
    ):
        response = client.post(
            "/api/v1/inventory-items",
            json=inventory_item_payload(),
        )

    assert response.status_code == 201
    assert response.json()["imei1"] == "123456789012345"
    assert response.json()["condition"] == "new"
    assert response.json()["status"] == "available"


# ============================================================
# BLOQUE 6 - CREAR EQUIPO FISICO CON IMEI INVALIDO
# ============================================================
# Verifica que un IMEI que no cumple el formato responde 422.
def test_create_inventory_item_with_invalid_imei(client):
    payload = inventory_item_payload()
    payload["imei1"] = "ABC123"

    response = client.post(
        "/api/v1/inventory-items",
        json=payload,
    )

    assert response.status_code == 422


# ============================================================
# BLOQUE 7 - CREAR EQUIPO FISICO CON CAMPO ADICIONAL
# ============================================================
# Verifica que un campo no definido en el contrato responde 422.
def test_create_inventory_item_with_extra_field(client):
    payload = inventory_item_payload()
    payload["location"] = "Bodega principal"

    response = client.post(
        "/api/v1/inventory-items",
        json=payload,
    )

    assert response.status_code == 422


# ============================================================
# BLOQUE 8 - CONSULTAR EQUIPO FISICO INEXISTENTE
# ============================================================
# Verifica que un equipo físico inexistente responde 404.
def test_get_inventory_item_not_found(client):
    with patch(
        "app.modules.inventory.items.router.service."
        "get_inventory_item",
        side_effect=InventoryItemNotFoundError(),
    ):
        response = client.get(
            f"/api/v1/inventory-items/{uuid4()}"
        )

    assert response.status_code == 404


# ============================================================
# BLOQUE 9 - LISTAR EQUIPOS FISICOS CON FILTROS
# ============================================================
# Verifica que el listado con store_id y status responde 200 y
# devuelve una lista de equipos físicos.
def test_list_inventory_items_with_filters(client):
    inventory_item = inventory_item_response()

    with patch(
        "app.modules.inventory.items.router.service."
        "list_inventory_items",
        return_value=[inventory_item],
    ):
        response = client.get(
            "/api/v1/inventory-items",
            params={
                "store_id": inventory_item["store_id"],
                "item_status": "available",
            },
        )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "available"


# ============================================================
# BLOQUE 10 - LISTAR EQUIPOS FISICOS SIN FILTROS
# ============================================================
# Verifica que el listado sin filtros obligatorios responde 422.
def test_list_inventory_items_without_filters(client):
    response = client.get("/api/v1/inventory-items")

    assert response.status_code == 422