from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_clock, require_customer, require_kitchen
from app.clock import Clock
from app.config import settings
from app.database import get_db
from app.errors import BookingError
from app.models import Account, Booking
from app.schemas import BookingIn, BookingOut, MetaOut, SlotOut, StatusIn
from app.service import (
    EVENT_TYPES,
    SERVICE_STYLES,
    STATUSES,
    _load_booking,
    apply_status,
    booking_out,
    cancel_booking,
    create_booking,
    slot_views,
    suggested_booking_date,
)

router = APIRouter(tags=["bookings"])


@router.get("/meta", response_model=MetaOut)
def meta(db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> MetaOut:
    now = clock.now()
    return MetaOut(
        timezone=settings.shop_timezone,
        today=now.date(),
        suggested_date=suggested_booking_date(db, now),
        now=now,
        event_types=list(EVENT_TYPES),
        service_styles=list(SERVICE_STYLES),
        statuses=list(STATUSES),
    )


@router.get("/slots", response_model=list[SlotOut])
def list_slots(date: date, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> list[SlotOut]:
    return slot_views(db, date, clock.now())


@router.post("/bookings", response_model=BookingOut)
def post_booking(
    payload: BookingIn,
    db: Session = Depends(get_db),
    account: Account = Depends(require_customer),
    clock: Clock = Depends(get_clock),
) -> BookingOut:
    booking = create_booking(db, account, payload, clock.now())
    db.commit()
    loaded = _load_booking(db, booking.id)
    assert loaded is not None
    return booking_out(loaded)


@router.get("/bookings", response_model=list[BookingOut])
def my_bookings(
    db: Session = Depends(get_db),
    account: Account = Depends(require_customer),
) -> list[BookingOut]:
    rows = db.scalars(
        select(Booking)
        .options(selectinload(Booking.items), selectinload(Booking.meal_slot), selectinload(Booking.account))
        .where(Booking.account_id == account.id)
        .order_by(Booking.event_date.desc(), Booking.id.desc())
    )
    return [booking_out(row) for row in rows]


@router.get("/bookings/{booking_id}", response_model=BookingOut)
def get_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    account: Account = Depends(require_customer),
) -> BookingOut:
    booking = _load_booking(db, booking_id)
    if booking is None or booking.account_id != account.id:
        raise BookingError("Booking not found.", 404)
    return booking_out(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def post_cancel(
    booking_id: int,
    db: Session = Depends(get_db),
    account: Account = Depends(require_customer),
    clock: Clock = Depends(get_clock),
) -> BookingOut:
    booking = cancel_booking(db, account, booking_id, clock.now())
    db.commit()
    db.refresh(booking)
    return booking_out(booking)


@router.get("/staff/bookings", response_model=list[BookingOut])
def staff_bookings(
    date: date | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
) -> list[BookingOut]:
    query = (
        select(Booking)
        .options(selectinload(Booking.items), selectinload(Booking.meal_slot), selectinload(Booking.account))
        .order_by(Booking.event_date, Booking.meal_slot_id, Booking.id)
    )
    if date is not None:
        query = query.where(Booking.event_date == date)
    if status:
        if status not in STATUSES:
            raise BookingError("That status is not used.")
        query = query.where(Booking.status == status)
    return [booking_out(row) for row in db.scalars(query)]


@router.post("/staff/bookings/{booking_id}/status", response_model=BookingOut)
def staff_status(
    booking_id: int,
    payload: StatusIn,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
    clock: Clock = Depends(get_clock),
) -> BookingOut:
    booking = _load_booking(db, booking_id)
    if booking is None:
        raise BookingError("Booking not found.", 404)
    apply_status(db, booking, payload.status, clock.now())
    db.commit()
    db.refresh(booking)
    return booking_out(booking)
