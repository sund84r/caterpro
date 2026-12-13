"""Event bookings: capacity, quotes, cancellation, and kitchen status."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.errors import BookingError, normalize_phone
from app.models import Account, Booking, BookingItem, MealSlot, MenuItem, SlotHold
from app.schemas import BookingIn, BookingItemOut, BookingOut, SlotBrief, SlotOut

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


def line_amount(unit_price: int, quantity: int) -> int:
    """Whole rupees times a whole quantity. No binary float."""
    price = int(unit_price)
    count = int(quantity)
    if price < 0 or count < 1 or isinstance(unit_price, bool) or isinstance(quantity, bool):
        raise BookingError("Prices and quantities must be whole numbers.")
    return price * count


def booked_count(db: Session, slot_id: int, day: date) -> int:
    value = db.scalar(
        select(SlotHold.booked_count).where(
            SlotHold.meal_slot_id == slot_id,
            SlotHold.event_date == day,
        )
    )
    return int(value or 0)


def reserve_slot(db: Session, slot: MealSlot, day: date) -> None:
    """Increment the day's counter only while it is still under capacity.

    The UPDATE is one statement. SQLite takes a write lock for it, so a second
    booking waits and then sees the new count. rowcount == 1 means this request
    got the seat.
    """
    db.execute(
        text(
            "INSERT INTO slot_holds (meal_slot_id, event_date, booked_count) "
            "VALUES (:slot_id, :event_date, 0) "
            "ON CONFLICT(meal_slot_id, event_date) DO NOTHING"
        ),
        {"slot_id": slot.id, "event_date": day},
    )
    result = db.execute(
        text(
            "UPDATE slot_holds SET booked_count = booked_count + 1 "
            "WHERE meal_slot_id = :slot_id AND event_date = :event_date "
            "AND booked_count < :capacity"
        ),
        {"slot_id": slot.id, "event_date": day, "capacity": int(slot.capacity)},
    )
    if result.rowcount != 1:
        raise BookingError("That meal is fully booked.")


def release_slot(db: Session, slot_id: int, day: date) -> None:
    result = db.execute(
        text(
            "UPDATE slot_holds SET booked_count = booked_count - 1 "
            "WHERE meal_slot_id = :slot_id AND event_date = :event_date "
            "AND booked_count > 0"
        ),
        {"slot_id": slot_id, "event_date": day},
    )
    if result.rowcount != 1:
        raise BookingError("That meal could not be released.")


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
        line_total = line_amount(item.price, quantity)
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
    reserve_slot(db, slot, payload.event_date)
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
    release_slot(db, booking.meal_slot_id, booking.event_date)
    booking.status = "cancelled"
    booking.updated_at = now
    return booking


def apply_status(db: Session, booking: Booking, new_status: str, now: datetime) -> None:
    if booking.status in {"completed", "cancelled"}:
        raise BookingError("This booking is already finished.")
    if new_status == "cancelled":
        if booking.status not in KITCHEN_CANCELLABLE:
            raise BookingError("This booking can no longer be cancelled.")
        release_slot(db, booking.meal_slot_id, booking.event_date)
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
