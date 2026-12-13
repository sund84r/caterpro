"""Event bookings: capacity, quotes, cancellation, and kitchen status."""

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_clock, require_customer, require_kitchen
from app.clock import Clock
from app.config import settings
from app.database import get_db
from app.errors import BookingError, normalize_phone
from app.models import Account, Booking, BookingItem, MealSlot, MenuItem
from app.schemas import BookingIn, BookingItemOut, BookingOut, MetaOut, SlotBrief, SlotOut, StatusIn

router = APIRouter(tags=["bookings"])

EVENT_TYPES = ["Wedding", "Corporate", "Birthday", "House Party", "Festival"]
SERVICE_STYLES = ["Buffet", "Plated", "Drop-off Boxes"]
STATUSES = ["pending", "confirmed", "preparing", "dispatched", "completed", "cancelled"]
NEXT_STATUS = {
    "pending": "confirmed",
    "confirmed": "preparing",
    "preparing": "dispatched",
    "dispatched": "completed",
}
CUSTOMER_CANCELLABLE = {"pending", "confirmed"}
KITCHEN_CANCELLABLE = {"pending", "confirmed", "preparing", "dispatched"}
BOOKING_HORIZON_DAYS = 120

_SLOTS = [
    ("Breakfast", time(8, 0), time(10, 0), 4),
    ("Lunch", time(12, 0), time(15, 0), 6),
    ("High Tea", time(16, 0), time(18, 0), 4),
    ("Dinner", time(19, 0), time(22, 0), 6),
]


def seed_meal_slots(db: Session) -> None:
    if db.scalar(select(MealSlot.id)) is not None:
        return
    for order, (name, start, end, capacity) in enumerate(_SLOTS, start=1):
        db.add(
            MealSlot(
                name=name,
                start_time=start,
                end_time=end,
                capacity=capacity,
                display_order=order,
                is_active=True,
            )
        )


def booked_count(db: Session, slot_id: int, day: date) -> int:
    value = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.meal_slot_id == slot_id,
            Booking.event_date == day,
            Booking.status != "cancelled",
        )
    )
    return int(value or 0)


def _hhmm(value: time) -> str:
    return value.strftime("%H:%M")


def slot_views(db: Session, day: date, now: datetime) -> list[SlotOut]:
    slots = db.scalars(select(MealSlot).where(MealSlot.is_active.is_(True)).order_by(MealSlot.display_order, MealSlot.id))
    views: list[SlotOut] = []
    for slot in slots:
        taken = booked_count(db, slot.id, day)
        remaining = max(slot.capacity - taken, 0)
        starts = datetime.combine(day, slot.start_time)
        if day < now.date() or (day == now.date() and now >= starts):
            availability = "closed"
        elif remaining == 0:
            availability = "full"
        else:
            availability = "open"
        views.append(
            SlotOut(
                id=slot.id,
                name=slot.name,
                start_time=_hhmm(slot.start_time),
                end_time=_hhmm(slot.end_time),
                capacity=slot.capacity,
                booked_count=taken,
                remaining=remaining,
                availability=availability,
            )
        )
    return views


def _load_booking(db: Session, booking_id: int) -> Booking | None:
    return db.scalar(
        select(Booking)
        .options(selectinload(Booking.items), selectinload(Booking.meal_slot), selectinload(Booking.account))
        .where(Booking.id == booking_id)
    )


def booking_out(booking: Booking) -> BookingOut:
    return BookingOut(
        id=booking.id,
        code=f"CP{booking.id:04d}",
        event_type=booking.event_type,
        event_date=booking.event_date,
        meal_slot=SlotBrief(
            id=booking.meal_slot.id,
            name=booking.meal_slot.name,
            start_time=_hhmm(booking.meal_slot.start_time),
            end_time=_hhmm(booking.meal_slot.end_time),
        ),
        guest_count=booking.guest_count,
        service_style=booking.service_style,
        venue_address=booking.venue_address,
        contact_phone=booking.contact_phone,
        notes=booking.notes,
        subtotal=booking.subtotal,
        total=booking.total,
        status=booking.status,
        items=[
            BookingItemOut(
                id=item.id,
                menu_item_id=item.menu_item_id,
                item_name=item.item_name,
                dietary=item.dietary,
                unit=item.unit,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            for item in booking.items
        ],
        customer_name=booking.account.name,
        customer_phone=booking.account.phone,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
    )


def _merged_lines(payload: BookingIn) -> list[tuple[int, int]]:
    totals: dict[int, int] = {}
    for line in payload.items:
        totals[line.menu_item_id] = totals.get(line.menu_item_id, 0) + line.quantity
    return list(totals.items())


def create_booking(db: Session, account: Account, payload: BookingIn, now: datetime) -> Booking:
    if payload.event_date < now.date():
        raise BookingError("Choose today or a later date.")
    if payload.event_date > now.date() + timedelta(days=BOOKING_HORIZON_DAYS):
        raise BookingError(f"Bookings are open for the next {BOOKING_HORIZON_DAYS} days.")
    slot = db.get(MealSlot, payload.meal_slot_id)
    if slot is None or not slot.is_active:
        raise BookingError("Choose a meal slot.")
    starts = datetime.combine(payload.event_date, slot.start_time)
    if now >= starts:
        raise BookingError("That meal has already started.")
    taken = booked_count(db, slot.id, payload.event_date)
    if taken >= slot.capacity:
        raise BookingError("That meal is fully booked.")

    built: list[BookingItem] = []
    subtotal = 0
    for menu_item_id, quantity in _merged_lines(payload):
        item = db.get(MenuItem, menu_item_id)
        if item is None or not item.is_available:
            raise BookingError("One of those dishes is not available.")
        if quantity < item.min_quantity:
            raise BookingError(f"{item.name} needs at least {item.min_quantity} {item.unit}.")
        if payload.guest_count < item.min_guests:
            raise BookingError(f"{item.name} needs at least {item.min_guests} guests.")
        line_total = item.price * quantity
        subtotal += line_total
        built.append(
            BookingItem(
                menu_item_id=item.id,
                item_name=item.name,
                dietary=item.dietary,
                unit=item.unit,
                quantity=quantity,
                unit_price=item.price,
                line_total=line_total,
            )
        )
    booking = Booking(
        account_id=account.id,
        event_type=payload.event_type,
        event_date=payload.event_date,
        meal_slot_id=slot.id,
        guest_count=payload.guest_count,
        service_style=payload.service_style,
        venue_address=payload.venue_address,
        contact_phone=normalize_phone(payload.contact_phone),
        notes=payload.notes,
        subtotal=subtotal,
        total=subtotal,
        status="pending",
        created_at=now,
        updated_at=now,
        items=built,
    )
    db.add(booking)
    db.flush()
    return booking


def cancel_booking(db: Session, account: Account, booking_id: int, now: datetime) -> Booking:
    booking = _load_booking(db, booking_id)
    if booking is None or booking.account_id != account.id:
        raise BookingError("Booking not found.", 404)
    if booking.status not in CUSTOMER_CANCELLABLE:
        raise BookingError("This booking can no longer be cancelled.")
    starts = datetime.combine(booking.event_date, booking.meal_slot.start_time)
    if now >= starts:
        raise BookingError("The cancellation cutoff for this meal has passed.")
    booking.status = "cancelled"
    booking.updated_at = now
    return booking


def apply_status(booking: Booking, new_status: str, now: datetime) -> None:
    if booking.status in {"completed", "cancelled"}:
        raise BookingError("This booking is already finished.")
    if new_status == "cancelled":
        if booking.status not in KITCHEN_CANCELLABLE:
            raise BookingError("This booking can no longer be cancelled.")
        booking.status = "cancelled"
        booking.updated_at = now
        return
    expected = NEXT_STATUS.get(booking.status)
    if new_status != expected:
        raise BookingError(f"Move this booking to {expected} next.")
    booking.status = new_status
    booking.updated_at = now


def suggested_booking_date(db: Session, now: datetime) -> date:
    """Today when a meal is still open, otherwise the next day."""
    if any(slot.availability == "open" for slot in slot_views(db, now.date(), now)):
        return now.date()
    return now.date() + timedelta(days=1)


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
    apply_status(booking, payload.status, clock.now())
    db.commit()
    db.refresh(booking)
    return booking_out(booking)
