from datetime import datetime

import pytest
from app.config import (
    DEMO_ADMIN_PASSWORD,
    DEMO_CUSTOMER_PASSWORD,
    DEMO_STAFF_PASSWORD,
    DEMO_SUPERADMIN_PASSWORD,
    settings,
)
from app.hosting import ProductionConfigError
from fastapi.testclient import TestClient

FROZEN = datetime(2026, 12, 13, 9, 0)


def _login(client: TestClient, phone: str, password: str, role: str):
    return client.post("/api/auth/login", json={"phone": phone, "password": password, "role": role})


def test_register_login_me_and_logout(client):
    created = client.post(
        "/api/auth/register",
        json={"name": " Asha ", "phone": "9876543210", "password": "event-guest"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["account"]["role"] == "customer"
    assert body["account"]["name"] == "Asha"
    assert body["account"]["phone"] == "9876543210"
    headers = {"Authorization": f"Bearer {body['token']}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["name"] == "Asha"

    logged_out = client.post("/api/auth/logout", headers=headers)
    assert logged_out.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    again = _login(client, "9876543210", "event-guest", "customer")
    assert again.status_code == 200, again.text


def test_duplicate_register_and_bad_password(client):
    payload = {"name": "Asha", "phone": "9876543210", "password": "event-guest"}
    assert client.post("/api/auth/register", json=payload).status_code == 200
    duplicate = client.post("/api/auth/register", json=payload)
    assert duplicate.status_code == 400
    short = client.post("/api/auth/register", json={**payload, "phone": "9876543211", "password": "short"})
    assert short.status_code == 422
    bad = _login(client, "9876543210", "wrong-password", "customer")
    assert bad.status_code == 401
    missing = client.get("/api/auth/me")
    assert missing.status_code == 401


def test_demo_doors_and_role_guards(client):
    customer = _login(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer")
    assert customer.status_code == 200, customer.text
    staff = _login(client, settings.auth_staff_phone, DEMO_STAFF_PASSWORD, "admin")
    assert staff.status_code == 200, staff.text
    assert staff.json()["account"]["role"] == "staff"
    admin = _login(client, settings.auth_admin_phone, DEMO_ADMIN_PASSWORD, "admin")
    assert admin.status_code == 200, admin.text
    superadmin = _login(client, settings.auth_superadmin_login, DEMO_SUPERADMIN_PASSWORD, "superadmin")
    assert superadmin.status_code == 200, superadmin.text

    refused = _login(client, settings.auth_superadmin_login, DEMO_SUPERADMIN_PASSWORD, "admin")
    assert refused.status_code == 401
    customer_door = _login(client, settings.auth_admin_phone, DEMO_ADMIN_PASSWORD, "customer")
    assert customer_door.status_code == 401

    customer_headers = {"Authorization": f"Bearer {customer.json()['token']}"}
    staff_headers = {"Authorization": f"Bearer {staff.json()['token']}"}
    blocked = client.get("/api/staff/bookings", headers=customer_headers)
    assert blocked.status_code == 403
    allowed = client.get("/api/staff/bookings", headers=staff_headers)
    assert allowed.status_code == 200
    anonymous = client.get("/api/staff/bookings")
    assert anonymous.status_code == 401

    category = client.post("/api/catalog/categories", json={"name": "Snacks"}, headers=customer_headers)
    assert category.status_code == 403
    created = client.post("/api/catalog/categories", json={"name": "Snacks"}, headers=staff_headers)
    assert created.status_code == 200, created.text


def test_production_refuses_demo_admin_passwords(tmp_path, monkeypatch):
    import app.main as main_module

    monkeypatch.setenv("CATERPRO_ENV", "production")
    monkeypatch.delenv("ALLOW_DEFAULT_PASSWORDS", raising=False)
    url = "sqlite:///" + (tmp_path / "prod.db").as_posix()
    application = main_module.create_app(database_url=url)
    application.state.clock.freeze(FROZEN)
    with pytest.raises(ProductionConfigError):
        with TestClient(application):
            pass


def test_production_skips_staff_and_customer_and_can_warn(tmp_path, monkeypatch):
    import app.main as main_module

    monkeypatch.setenv("CATERPRO_ENV", "production")
    monkeypatch.setenv("ALLOW_DEFAULT_PASSWORDS", "true")
    url = "sqlite:///" + (tmp_path / "prod.db").as_posix()
    application = main_module.create_app(database_url=url)
    application.state.clock.freeze(FROZEN)
    with TestClient(application) as client:
        assert _login(client, settings.auth_admin_phone, DEMO_ADMIN_PASSWORD, "admin").status_code == 200
        assert _login(client, settings.auth_staff_phone, DEMO_STAFF_PASSWORD, "admin").status_code == 401
        assert _login(client, settings.auth_customer_phone, DEMO_CUSTOMER_PASSWORD, "customer").status_code == 401
        assert client.get("/api/catalog/items").status_code == 200

    monkeypatch.setenv("ALLOW_DEFAULT_PASSWORDS", "false")
    again = main_module.create_app(database_url=url)
    again.state.clock.freeze(FROZEN)
    with pytest.raises(ProductionConfigError):
        with TestClient(again):
            pass
