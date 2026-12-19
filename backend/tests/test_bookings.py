from datetime import datetime

from app.config import DEMO_CUSTOMER_PASSWORD, DEMO_STAFF_PASSWORD, settings


def _login(client, phone, password, role):
    response = client.post("/api/auth/login", json={"phone": phone, "password": password, "role": role})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _item(client, name):
    for item in client.get("/api/catalog/items").json():
        if item["name"] == name:
            return item
    raise AssertionError(name)


def _slot(client, day, name):
    response = client.get("/api/slots", params={"date": day})
    assert response.status_code == 200, response.text
    for slot in response.json():
        if slot["name"] == name:
            return slot
    raise AssertionError(name)


def _book(client, headers, day, slot_id, item, quantity=None, guest_count=None, phone="9840011122"):
    quantity = item["min_quantity"] if quantity is None else quantity
    guest_count = max(item["min_guests"], 20) if guest_count is None else guest_count
    return client.post(
        "/api/bookings",
        headers=headers,
        json={
            "event_type": "Wedding",
            "event_date": day,
            "meal_slot_id": slot_id,
            "guest_count": guest_count,
            "service_style": "Buffet",
            "venue_address": "12 Lake Road, Chennai",
            "contact_phone": phone,
            "notes": "No onion on one table.",
            "items": [{"menu_item_id": item["id"], "quantity": quantity}],
        },
    )


def test_suggested_date_moves_ahead_after_the_last_meal(client):
    morning = client.get("/api/meta")
    assert morning.status_code == 200, morning.text
    assert morning.json()["today"] == "2026-12-13"
    assert morning.json()["suggested_date"] == "2026-12-13"
    client.app.state.clock.freeze(datetime(2026, 12, 13, 19, 0))
    evening = client.get("/api/meta")
    assert evening.json()["suggested_date"] == "2026-12-14"


def test_create_quote_capacity_and_customer_list(client):
    customer = _login(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer")
    staff = _login(client, settings.auth_staff_phone, DEMO_STAFF_PASSWORD, "admin")
    paneer = _item(client, "Paneer Tikka")
    breakfast = _slot(client, "2026-12-14", "Breakfast")
    assert breakfast["availability"] == "open"
    assert breakfast["capacity"] == 4

    today_breakfast = _slot(client, "2026-12-13", "Breakfast")
    assert today_breakfast["availability"] == "closed"
    closed = _book(client, customer, "2026-12-13", today_breakfast["id"], paneer)
    assert closed.status_code == 400

    created = []
    for _ in range(4):
        response = _book(client, customer, "2026-12-14", breakfast["id"], paneer)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "pending"
        assert body["subtotal"] == paneer["price"] * paneer["min_quantity"]
        assert body["total"] == body["subtotal"]
        assert body["items"][0]["item_name"] == "Paneer Tikka"
        assert body["code"].startswith("CP")
        created.append(body)

    full = _slot(client, "2026-12-14", "Breakfast")
    assert full["booked_count"] == 4
    assert full["availability"] == "full"
    overflow = _book(client, customer, "2026-12-14", breakfast["id"], paneer)
    assert overflow.status_code == 400

    short = _book(client, customer, "2026-12-14", _slot(client, "2026-12-14", "Lunch")["id"], paneer, quantity=2)
    assert short.status_code == 400
    few_guests = _book(
        client,
        customer,
        "2026-12-14",
        _slot(client, "2026-12-14", "Lunch")["id"],
        paneer,
        guest_count=5,
    )
    assert few_guests.status_code == 400

    mine = client.get("/api/bookings", headers=customer)
    assert mine.status_code == 200
    assert len(mine.json()) == 4
    assert client.post("/api/bookings", json={}).status_code == 401
    assert client.get("/api/bookings", headers=staff).status_code == 403


def test_cancel_cutoff_frees_capacity(client):
    customer = _login(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer")
    other = client.post(
        "/api/auth/register",
        json={"name": "Meera", "phone": "9876500001", "password": "event-guest"},
    )
    assert other.status_code == 200, other.text
    other_headers = {"Authorization": f"Bearer {other.json()['token']}"}
    paneer = _item(client, "Paneer Tikka")
    slot = _slot(client, "2026-12-14", "Breakfast")
    first = _book(client, customer, "2026-12-14", slot["id"], paneer).json()
    for _ in range(3):
        assert _book(client, customer, "2026-12-14", slot["id"], paneer).status_code == 200

    stolen = client.post(f"/api/bookings/{first['id']}/cancel", headers=other_headers)
    assert stolen.status_code == 404

    client.app.state.clock.freeze(datetime(2026, 12, 14, 8, 0))
    locked = client.post(f"/api/bookings/{first['id']}/cancel", headers=customer)
    assert locked.status_code == 400
    assert _slot(client, "2026-12-14", "Breakfast")["booked_count"] == 4

    client.app.state.clock.freeze(datetime(2026, 12, 14, 7, 59))
    cancelled = client.post(f"/api/bookings/{first['id']}/cancel", headers=customer)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert _slot(client, "2026-12-14", "Breakfast")["booked_count"] == 3
    assert _slot(client, "2026-12-14", "Breakfast")["availability"] == "open"
    again = _book(client, customer, "2026-12-14", slot["id"], paneer)
    assert again.status_code == 200, again.text


def test_status_workflow(client):
    customer = _login(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer")
    staff = _login(client, settings.auth_staff_phone, DEMO_STAFF_PASSWORD, "admin")
    paneer = _item(client, "Paneer Tikka")
    slot = _slot(client, "2026-12-14", "Dinner")
    booking = _book(client, customer, "2026-12-14", slot["id"], paneer).json()
    booking_id = booking["id"]

    jump = client.post(
        f"/api/staff/bookings/{booking_id}/status",
        json={"status": "dispatched"},
        headers=staff,
    )
    assert jump.status_code == 400
    refused = client.post(
        f"/api/staff/bookings/{booking_id}/status",
        json={"status": "confirmed"},
        headers=customer,
    )
    assert refused.status_code == 403

    for status in ("confirmed", "preparing", "dispatched", "completed"):
        moved = client.post(
            f"/api/staff/bookings/{booking_id}/status",
            json={"status": status},
            headers=staff,
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["status"] == status

    finished = client.post(
        f"/api/staff/bookings/{booking_id}/status",
        json={"status": "cancelled"},
        headers=staff,
    )
    assert finished.status_code == 400

    second = _book(client, customer, "2026-12-15", slot["id"], paneer).json()
    preparing = client.post(
        f"/api/staff/bookings/{second['id']}/status",
        json={"status": "confirmed"},
        headers=staff,
    )
    assert preparing.status_code == 200
    preparing = client.post(
        f"/api/staff/bookings/{second['id']}/status",
        json={"status": "preparing"},
        headers=staff,
    )
    assert preparing.status_code == 200
    customer_cancel = client.post(f"/api/bookings/{second['id']}/cancel", headers=customer)
    assert customer_cancel.status_code == 400
    kitchen_cancel = client.post(
        f"/api/staff/bookings/{second['id']}/status",
        json={"status": "cancelled"},
        headers=staff,
    )
    assert kitchen_cancel.status_code == 200
    assert kitchen_cancel.json()["status"] == "cancelled"

    listed = client.get("/api/staff/bookings", params={"date": "2026-12-14", "status": "completed"}, headers=staff)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [booking_id]
