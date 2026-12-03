# ============================================================
# BLOQUE 1 - IMPORTACIONES
# ============================================================
# Se importan utilidades para pruebas, mocks y el cliente HTTP.
# Se sustituyen la sesion y la autorizacion del router para no
# depender de una base de datos ni de un token real.
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_session
from app.main import app
from app.modules.inventory.suppliers.router import require_any_role
from app.modules.inventory.suppliers.service import SupplierNotFoundError


# ============================================================
# BLOQUE 2 - FIXTURE DE CLIENTE HTTP
# ============================================================
# Crea un cliente HTTP sincrono contra la aplicacion FastAPI.
# Sustituye la sesion y la dependencia de autorizacion del
# router de proveedores por mocks.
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
# BLOQUE 3 - DATOS BASE DE PROVEEDOR
# ============================================================
# Datos validos reutilizables para las pruebas de creacion.
def supplier_payload():
    return {
        "name": "Distribuidora Andina",
        "document_number": "900123456-1",
        "phone": "3001234567",
        "address": "Calle 10 # 5-25",
        "notes": None,
    }


# ============================================================
# BLOQUE 4 - PROVEEDOR DE EJEMPLO
# ============================================================
# Construye un objeto que simula un proveedor persistido.
def supplier_response():
    now = datetime.now(UTC)

    return {
        "id": str(uuid4()),
        "name": "Distribuidora Andina",
        "document_number": "900123456-1",
        "phone": "3001234567",
        "address": "Calle 10 # 5-25",
        "notes": None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }


# ============================================================
# BLOQUE 5 - CREAR PROVEEDOR EXITOSO
# ============================================================
# Verifica que un proveedor valido responde 201 y devuelve los
# datos del proveedor creado.
def test_create_supplier_success(client):
    supplier = supplier_response()

    with patch(
        "app.modules.inventory.suppliers.router.service.create_supplier",
        return_value=supplier,
    ):
        response = client.post(
            "/api/v1/suppliers",
            json=supplier_payload(),
        )

    assert response.status_code == 201
    assert response.json()["name"] == "Distribuidora Andina"
    assert response.json()["document_number"] == "900123456-1"


# ============================================================
# BLOQUE 6 - CREAR PROVEEDOR CON CAMPO ADICIONAL
# ============================================================
# Verifica que un campo no definido en el contrato responde 422.
def test_create_supplier_with_extra_field(client):
    payload = supplier_payload()
    payload["status"] = "active"

    response = client.post(
        "/api/v1/suppliers",
        json=payload,
    )

    assert response.status_code == 422


# ============================================================
# BLOQUE 7 - CONSULTAR PROVEEDOR INEXISTENTE
# ============================================================
# Verifica que un proveedor inexistente responde 404.
def test_get_supplier_not_found(client):
    with patch(
        "app.modules.inventory.suppliers.router.service.get_supplier",
        side_effect=SupplierNotFoundError(),
    ):
        response = client.get(
            f"/api/v1/suppliers/{uuid4()}"
        )

    assert response.status_code == 404


# ============================================================
# BLOQUE 8 - LISTAR PROVEEDORES CON FILTRO
# ============================================================
# Verifica que el listado con filtro por nombre responde 200 y
# devuelve una lista de proveedores.
def test_list_suppliers_with_name_filter(client):
    supplier = supplier_response()

    with patch(
        "app.modules.inventory.suppliers.router.service.list_suppliers",
        return_value=[supplier],
    ):
        response = client.get(
            "/api/v1/suppliers",
            params={"name": "Distribuidora Andina"},
        )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Distribuidora Andina"


# ============================================================
# BLOQUE 9 - LISTAR PROVEEDORES SIN FILTRO
# ============================================================
# Verifica que el listado sin filtro responde 422 porque el
# parametro name es obligatorio en el contrato HTTP.
def test_list_suppliers_without_name_filter(client):
    response = client.get("/api/v1/suppliers")

    assert response.status_code == 422