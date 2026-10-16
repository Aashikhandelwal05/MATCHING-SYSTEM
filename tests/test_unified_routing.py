from __future__ import annotations

import io

from app.product_models import Product
from app.services.category_service import CategoryIndex
from app.services.vector_store import VectorStore
from tests.conftest import API_HEADERS


def test_service_match_can_relax_missing_city(client):
    response = client.post("/api/v1/match", json={
        "service_needed": "plumber for a leak", "item_type": "service", "budget": 3000,
    }, headers=API_HEADERS)
    assert response.status_code == 200


def test_any_routes_to_product_category_without_city(client):
    session_gen = client.app.dependency_overrides[__import__("app.database", fromlist=["get_session"]).get_session]()
    session = next(session_gen)
    product = Product(code="ROUTE-LAP", name="ProBook 32GB", brand="HP", category="laptop",
                      price=70000, description="Laptop", specs={"ram_gb": 32})
    session.add(product); session.commit(); session.refresh(product)
    backend = client.app.state.embedding_backend
    client.app.state.vector_store.add(product.id, backend.embed(["ProBook laptop 32GB RAM"])[0], "product")
    query = "laptop with 32GB RAM"
    vector = backend.embed([query])[0]
    client.app.state.category_index = CategoryIndex({("product", "laptop"): vector})
    next(session_gen, None)
    response = client.post("/api/v1/match", json={"service_needed": query, "budget": 90000}, headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["results"][0]["item_type"] == "product"


def test_close_cross_type_categories_merge_results(client):
    from app.database import get_session
    from tests.test_api_match import SERVICE_BODY

    service = {**SERVICE_BODY, "code": "MIX-PHOTO", "name": "Wedding photography", "category": "Photography",
               "city": "Delhi", "price": 1000, "min_duration_hours": 1, "max_duration_hours": 12}
    assert client.post("/api/v1/records", json=service, headers=API_HEADERS).status_code == 201
    session_gen = client.app.dependency_overrides[get_session]()
    session = next(session_gen)
    product = Product(code="MIX-CAMERA", name="Mirrorless camera", brand="Sony", category="Cameras",
                      price=55000, description="Mirrorless camera for wedding photos", specs={"video": "4K"})
    session.add(product); session.commit(); session.refresh(product)
    backend = client.app.state.embedding_backend
    client.app.state.vector_store.add(product.id, backend.embed(["Mirrorless camera wedding"])[0], "product")
    query = "camera for a wedding shoot"
    vector = backend.embed([query])[0]
    client.app.state.category_index = CategoryIndex({
        ("service", "Photography"): vector, ("product", "Cameras"): vector,
    })
    next(session_gen, None)
    response = client.post("/api/v1/match", json={"service_needed": query, "city": "Delhi", "budget": 60000}, headers=API_HEADERS)
    assert response.status_code == 200
    assert {row["item_type"] for row in response.json()["results"]} == {"service", "product"}


def test_product_create_and_bulk_routes_create_embeddings(client):
    body = {"code": "POST-PROD", "name": "RAM Laptop", "brand": "HP", "category": "laptop",
            "price": 65000, "specs": {"ram_gb": 16}, "description": "Laptop for coding"}
    created = client.post("/api/v1/records", json=body, headers=API_HEADERS)
    assert created.status_code == 201
    assert created.json()["name"] == "RAM Laptop"
    assert created.json()["id"] in client.app.state.vector_store.product_ids
    csv_data = "code,name,brand,category,price,specs,description,item_type\nPOST-BULK,Phone,Test,mobile,25000,\"{}\",Smartphone,product\n"
    uploaded = client.post("/api/v1/records/bulk", files={"file": ("products.csv", io.BytesIO(csv_data.encode()), "text/csv")}, headers=API_HEADERS)
    assert uploaded.status_code == 200
    assert uploaded.json()["inserted"] == 1
    assert len(client.app.state.vector_store.product_ids) == 2


def test_records_endpoint_accepts_product_shaped_body(client):
    body = {
        "code": "RECORDS-PRODUCT-001",
        "name": "Example Laptop",
        "category": "Laptops",
        "brand": "Example",
        "description": "Laptop for programming and everyday work.",
        "price": 55000,
        "specs": {"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
    }
    response = client.post("/api/v1/records", json=body, headers=API_HEADERS)
    assert response.status_code == 201, response.text
    assert response.json()["item_type"] == "product"
    assert response.json()["brand"] == "Example"
    assert response.json()["id"] in client.app.state.vector_store.product_ids


def test_separate_product_matching_endpoint_is_gone(client):
    response = client.post("/api/v1/products/match", json={"requirement": "laptop"}, headers=API_HEADERS)
    assert response.status_code == 404
