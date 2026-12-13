import threading
from datetime import date, datetime

import app.main as main_module
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import hash_password, verify_password
from app.config import DEMO_CUSTOMER_PASSWORD, settings
from app.database import make_engine, run_migrations
from app.errors import BookingError
from app.models import Account, MealSlot, MenuItem
from app.schemas import BookingIn, BookingLineIn
from app.security import SECURITY_CSP
from app.service import booked_count, create_booking


FROZEN = datetime(2026, 12, 13, 9, 0)


def test_passwords_are_one_way_scrypt():
    stored = hash_password("event-guest")
    assert stored.startswith("scrypt$")
    assert "event-guest" not in stored
    assert verify_password("event-guest", stored)
    assert not verify_password("other-guest", stored)
    assert not verify_password("event-guest", "event-guest")


def test_sqlite_pragmas_and_foreign_keys(tmp_path):
    url = "sqlite:///" + (tmp_path / "pragma.db").as_posix()
    run_migrations(url)
    engine = make_engine(url)
    with engine.connect() as connection:
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar()
        journal = connection.exec_driver_sql("PRAGMA journal_mode").scalar()
        timeout = connection.exec_driver_sql("PRAGMA busy_timeout").scalar()
        assert foreign_keys == 1
        assert str(journal).lower() == "wal"
        assert timeout == 5000
        with pytest.raises(IntegrityError):
            connection.exec_driver_sql(
                "INSERT INTO booking_items "
                "(booking_id, menu_item_id, item_name, dietary, unit, quantity, unit_price, line_total) "
                "VALUES (99999, NULL, 'Ghost', 'veg', 'plate', 1, 10, 10)"
            )
        connection.rollback()
    engine.dispose()


def test_security_headers_on_api_and_docs(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert health.headers["content-security-policy"] == SECURITY_CSP
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "swagger-ui" in docs.text
    assert "cdn.jsdelivr.net" in docs.headers["content-security-policy"]
    assert docs.headers["x-content-type-options"] == "nosniff"


def test_login_under_the_limit(client):
    response = client.post(
        "/api/auth/login",
        json={"phone": settings.auth_customer_phone, "password": DEMO_CUSTOMER_PASSWORD, "role": "customer"},
    )
    assert response.status_code == 200, response.text
    assert "retry-after" not in response.headers


def test_auth_rate_limit_returns_retry_after(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "auth_rate_limit", 2)
    monkeypatch.setattr(settings, "auth_rate_window_seconds", 60)
    url = "sqlite:///" + (tmp_path / "limit.db").as_posix()
    application = main_module.create_app(database_url=url)
    application.state.clock.freeze(FROZEN)
    body = {"phone": "9800000003", "password": "not-the-password", "role": "customer"}
    with TestClient(application) as client:
        assert client.post("/api/auth/login", json=body).status_code == 401
        assert client.post("/api/auth/login", json=body).status_code == 401
        blocked = client.post("/api/auth/login", json=body)
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Too many attempts. Try again shortly."
        assert int(blocked.headers["retry-after"]) >= 1
        register = client.post(
            "/api/auth/register",
            json={"name": "Asha", "phone": "9876543210", "password": "event-guest"},
        )
        assert register.status_code == 429
        assert int(register.headers["retry-after"]) >= 1


def test_parallel_bookings_cannot_overbook_and_cancel_releases(tmp_path):
    url = "sqlite:///" + (tmp_path / "race.db").as_posix()
    application = main_module.create_app(database_url=url)
    application.state.clock.freeze(FROZEN)
    with TestClient(application) as client:
        db = application.state.session_factory()
        slot = db.scalar(select(MealSlot).where(MealSlot.name == "Lunch"))
        assert slot is not None
        slot.capacity = 1
        item = db.scalar(select(MenuItem).where(MenuItem.name == "Dal Makhani"))
        account = db.scalar(select(Account).where(Account.role == "customer"))
        assert item is not None and account is not None
        db.commit()
        slot_id = slot.id
        item_id = item.id
        account_id = account.id
        db.close()

        barrier = threading.Barrier(6)
        results: list[str] = []
        lock = threading.Lock()

        def worker() -> None:
            session = application.state.session_factory()
            try:
                barrier.wait(timeout=5)
                customer = session.get(Account, account_id)
                assert customer is not None
                payload = BookingIn(
                    event_type="Birthday",
                    event_date=date(2026, 12, 14),
                    meal_slot_id=slot_id,
                    guest_count=30,
                    service_style="Buffet",
                    venue_address="18 Residency Road, Bengaluru",
                    contact_phone="9845012345",
                    notes="",
                    items=[BookingLineIn(menu_item_id=item_id, quantity=1)],
                )
                create_booking(session, customer, payload, FROZEN)
                session.commit()
                with lock:
                    results.append("ok")
            except BookingError:
                session.rollback()
                with lock:
                    results.append("full")
            finally:
                session.close()

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert results.count("ok") == 1, results
        assert results.count("full") == 5
        check = application.state.session_factory()
        try:
            assert booked_count(check, slot_id, date(2026, 12, 14)) == 1
        finally:
            check.close()

        login = client.post(
            "/api/auth/login",
            json={"phone": settings.auth_customer_phone, "password": DEMO_CUSTOMER_PASSWORD, "role": "customer"},
        )
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['token']}"}
        booking_id = client.get("/api/bookings", headers=headers).json()[0]["id"]
        cancelled = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
        assert cancelled.status_code == 200, cancelled.text
        slots = client.get("/api/slots", params={"date": "2026-12-14"}).json()
        lunch = next(slot for slot in slots if slot["name"] == "Lunch")
        assert lunch["booked_count"] == 0
        assert lunch["availability"] == "open"
