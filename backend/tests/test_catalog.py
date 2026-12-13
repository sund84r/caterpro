from app.config import DEMO_ADMIN_PASSWORD, DEMO_CUSTOMER_PASSWORD, settings


def _headers(client, phone, password, role):
    response = client.post("/api/auth/login", json={"phone": phone, "password": password, "role": role})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_public_menu_filters(client):
    items = client.get("/api/catalog/items")
    assert items.status_code == 200, items.text
    names = {item["name"] for item in items.json()}
    assert {"Paneer Tikka", "Butter Chicken", "Hyderabadi Chicken Biryani", "Live Chaat Counter"} <= names
    categories = {item["name"] for item in client.get("/api/catalog/categories").json()}
    assert "Rice & Biryani" in categories
    assert "Live Counters" in categories

    vegan = client.get("/api/catalog/items", params={"dietary": "vegan"})
    assert vegan.status_code == 200
    assert vegan.json()
    assert {item["dietary"] for item in vegan.json()} == {"vegan"}

    search = client.get("/api/catalog/items", params={"q": "biryani"})
    assert {item["name"] for item in search.json()} == {"Veg Dum Biryani", "Hyderabadi Chicken Biryani"}

    hidden = client.get("/api/catalog/items", params={"include_unavailable": True})
    assert hidden.status_code == 403


def test_admin_catalog_crud_and_availability(client):
    admin = _headers(client, settings.auth_admin_phone, DEMO_ADMIN_PASSWORD, "admin")
    customer = _headers(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer")
    category = client.post(
        "/api/catalog/categories",
        json={"name": "Snacks", "display_order": 8},
        headers=admin,
    )
    assert category.status_code == 200, category.text
    category_id = category.json()["id"]

    created = client.post(
        "/api/catalog/items",
        json={
            "category_id": category_id,
            "name": "Samosa",
            "description": "Potato samosa.",
            "dietary": "veg",
            "unit": "piece",
            "price": 25,
            "min_quantity": 20,
            "min_guests": 10,
            "photo_url": "https://example.com/samosa.jpg",
        },
        headers=admin,
    )
    assert created.status_code == 200, created.text
    item = created.json()
    assert item["category_name"] == "Snacks"
    assert item["photo_url"] == "https://example.com/samosa.jpg"
    assert any(row["name"] == "Samosa" for row in client.get("/api/catalog/items").json())

    hidden = client.patch(f"/api/catalog/items/{item['id']}", json={"is_available": False}, headers=admin)
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["is_available"] is False
    assert all(row["name"] != "Samosa" for row in client.get("/api/catalog/items").json())
    staff_view = client.get("/api/catalog/items", params={"include_unavailable": True}, headers=admin)
    assert any(row["name"] == "Samosa" and row["is_available"] is False for row in staff_view.json())

    renamed = client.patch(f"/api/catalog/categories/{category_id}", json={"is_active": False}, headers=admin)
    assert renamed.status_code == 200
    assert all(row["name"] != "Snacks" for row in client.get("/api/catalog/categories").json())
    inactive = client.get("/api/catalog/categories", params={"include_inactive": True}, headers=admin)
    assert any(row["name"] == "Snacks" and row["is_active"] is False for row in inactive.json())

    refused = client.post("/api/catalog/items", json={"category_id": category_id, "name": "Kachori"}, headers=customer)
    assert refused.status_code == 403
    duplicate = client.post("/api/catalog/categories", json={"name": "Starters"}, headers=admin)
    assert duplicate.status_code == 400
