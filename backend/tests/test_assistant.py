from app.assistant import AssistantIn, _suggestions_from_model, local_plan
from app.config import DEMO_CUSTOMER_PASSWORD, settings
from app.models import Category, MenuItem


def _customer(client):
    signed_in = client.post("/api/auth/login", json={"phone": "9800000003", "password": DEMO_CUSTOMER_PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return {"Authorization": f"Bearer {signed_in.json()['token']}"}


def test_assistant_requires_a_customer(client):
    refused = client.post("/api/assistant/chat", json={"message": "Show trending menu"})
    assert refused.status_code == 401


def test_assistant_uses_the_local_plan_without_a_key(client, monkeypatch):
    monkeypatch.setattr(settings, "xai_api_key", "")
    headers = _customer(client)
    response = client.post(
        "/api/assistant/chat",
        headers=headers,
        json={
            "message": "Show trending menu",
            "guest_count": 30,
            "budget_total": 20000,
            "selected_ids": [],
            "recent_orders": ["Paneer Tikka"],
            "repeated": ["Butter Naan"],
            "trending": ["Veg Dum Biryani"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "local"
    assert body["suggestions"][0]["name"] == "Veg Dum Biryani"
    assert "₹" in body["reply"]


def test_local_budget_plan_skips_dishes_over_the_total():
    cheap = MenuItem(id=1, name="Butter Naan", dietary="veg", unit="piece", price=30, min_quantity=20, min_guests=10, display_order=1)
    rich = MenuItem(id=2, name="Live Grill Counter", dietary="non_veg", unit="tray", price=6500, min_quantity=1, min_guests=40, display_order=2)

    cheap.category = Category(name="Breads", display_order=1)
    rich.category = Category(name="Live Counters", display_order=2)
    payload = AssistantIn(message="Suggest from budget", guest_count=20, budget_total=1000)
    plan = local_plan(payload, [rich, cheap])
    assert [row.name for row in plan.suggestions] == ["Butter Naan"]


def test_model_json_keeps_only_real_dishes():
    item = MenuItem(id=3, name="Masala Chai", dietary="veg", unit="plate", price=30, min_quantity=20, min_guests=10, display_order=1)

    item.category = Category(name="Beverages", display_order=1)
    raw = '{"reply":"Masala Chai","suggestions":[{"name":"Masala Chai","reason":"A light drink"},{"name":"Not On Menu","reason":"no"}],"follow_up":""}'
    reply, suggestions, follow = _suggestions_from_model(raw, [item])
    assert reply == "Masala Chai"
    assert [row.name for row in suggestions] == ["Masala Chai"]
    assert follow == ""
