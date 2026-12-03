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
from app.modules.inventory.products.router import require_any_role
from app.modules.inventory.products.service import ProductNotFoundError


# ============================================================
# BLOQUE 2 - FIXTURE DE CLIENTE HTTP
# ============================================================
# Crea un cliente HTTP sincrono contra la aplicacion FastAPI.
# Sustituye la sesion y la dependencia de autorizacion del
# router de productos por mocks.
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
# BLOQUE 3 - DATOS BASE DE PRODUCTO
# ============================================================
# Datos validos reutilizables para las pruebas de creacion.
def product_payload():
    return {
        "brand": "Samsung",
        "model": "Galaxy A54",
        "variant": None,
        "storage_capacity": "128GB",
        "ram_capacity": "8GB",
        "color": "Negro",
        "operating_system": "android",
        "compatibility_status": "untested",
    }


# ============================================================
# BLOQUE 4 - PRODUCTO DE EJEMPLO
# ============================================================
# Construye un objeto que simula un producto persistido.
def product_response():
    now = datetime.now(UTC)

    return {
        "id": str(uuid4()),
        "brand": "Samsung",
        "model": "Galaxy A54",
        "variant": None,
        "storage_capacity": "128GB",
        "ram_capacity": "8GB",
        "color": "Negro",
        "operating_system": "android",
        "compatibility_status": "untested",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }


# ============================================================
# BLOQUE 5 - CREAR PRODUCTO EXITOSO
# ============================================================
# Verifica que un producto valido responde 201 y devuelve los
# datos del producto creado.
def test_create_product_success(client):
    product = product_response()

    with patch(
        "app.modules.inventory.products.router.service.create_product",
        return_value=product,
    ):
        response = client.post(
            "/api/v1/products",
            json=product_payload(),
        )

    assert response.status_code == 201
    assert response.json()["brand"] == "Samsung"
    assert response.json()["model"] == "Galaxy A54"


# ============================================================
# BLOQUE 6 - CREAR PRODUCTO CON DATOS INVALIDOS
# ============================================================
# Verifica que un sistema operativo no permitido responde 422.
def test_create_product_invalid_operating_system(client):
    payload = product_payload()
    payload["operating_system"] = "windows"

    response = client.post(
        "/api/v1/products",
        json=payload,
    )

    assert response.status_code == 422


# ============================================================
# BLOQUE 7 - CONSULTAR PRODUCTO INEXISTENTE
# ============================================================
# Verifica que un producto inexistente responde 404.
def test_get_product_not_found(client):
    with patch(
        "app.modules.inventory.products.router.service.get_product",
        side_effect=ProductNotFoundError(),
    ):
        response = client.get(
            f"/api/v1/products/{uuid4()}"
        )

    assert response.status_code == 404

# ============================================================
# BLOQUE 8 - LISTAR PRODUCTOS CON FILTROS
# ============================================================
# Verifica que el listado con filtros responde 200 y devuelve
# una lista de productos.
def test_list_products_with_filters(client):
    product = product_response()

    with patch(
        "app.modules.inventory.products.router.service.list_products",
        return_value=[product],
    ):
        response = client.get(
            "/api/v1/products",
            params={"brand": "Samsung"},
        )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["brand"] == "Samsung"


# ============================================================
# BLOQUE 9 - LISTAR PRODUCTOS SIN FILTROS
# ============================================================
# Verifica que el listado sin filtros responde 400.
def test_list_products_without_filters(client):
    response = client.get("/api/v1/products")

    assert response.status_code == 400