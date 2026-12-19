from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Dietary = Literal["veg", "non_veg", "vegan"]
Unit = Literal["plate", "tray", "piece"]
Role = Literal["customer", "staff", "admin", "superadmin"]
EventType = Literal["Wedding", "Corporate", "Birthday", "House Party", "Festival"]
ServiceStyle = Literal["Buffet", "Plated", "Drop-off Boxes"]
BookingStatus = Literal["pending", "confirmed", "preparing", "dispatched", "completed", "cancelled"]


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    phone: str
    password: str = Field(min_length=8, max_length=80)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Enter your name.")
        return text


class LoginIn(BaseModel):
    """One sign-in. The account row decides the role."""

    phone: str = ""
    username: str = ""
    password: str = Field(min_length=1, max_length=80)

    @property
    def identifier(self) -> str:
        return (self.username or self.phone).strip()


class AccountOut(BaseModel):
    id: int
    name: str
    phone: str
    role: str


class SessionOut(BaseModel):
    token: str
    account: AccountOut


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    display_order: int = 0
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Enter a category name.")
        return text


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    display_order: int | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("Enter a category name.")
        return text


class CategoryOut(BaseModel):
    id: int
    name: str
    display_order: int
    is_active: bool


class MenuItemIn(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=400)
    dietary: Dietary
    unit: Unit
    price: int = Field(ge=0, le=1_000_000)
    min_quantity: int = Field(default=1, ge=1, le=10_000)
    min_guests: int = Field(default=1, ge=1, le=10_000)
    photo_url: str | None = Field(default=None, max_length=500)
    is_available: bool = True
    display_order: int = 0

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Enter a dish name.")
        return text

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return value.strip()

    @field_validator("photo_url")
    @classmethod
    def clean_photo(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class MenuItemPatch(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    dietary: Dietary | None = None
    unit: Unit | None = None
    price: int | None = Field(default=None, ge=0, le=1_000_000)
    min_quantity: int | None = Field(default=None, ge=1, le=10_000)
    min_guests: int | None = Field(default=None, ge=1, le=10_000)
    photo_url: str | None = Field(default=None, max_length=500)
    is_available: bool | None = None
    display_order: int | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("Enter a dish name.")
        return text

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("photo_url")
    @classmethod
    def clean_photo(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class MenuItemOut(BaseModel):
    id: int
    category_id: int
    category_name: str
    name: str
    description: str
    dietary: str
    unit: str
    price: int
    min_quantity: int
    min_guests: int
    photo_url: str | None
    is_available: bool
    display_order: int


class SlotOut(BaseModel):
    id: int
    name: str
    start_time: str
    end_time: str
    capacity: int
    booked_count: int
    remaining: int
    availability: Literal["open", "full", "closed"]


class BookingLineIn(BaseModel):
    menu_item_id: int
    quantity: int = Field(ge=1, le=10_000)


class BookingIn(BaseModel):
    event_type: EventType
    event_date: date
    meal_slot_id: int
    guest_count: int = Field(ge=1, le=5_000)
    service_style: ServiceStyle
    venue_address: str = Field(min_length=1, max_length=240)
    contact_phone: str
    notes: str = Field(default="", max_length=500)
    items: list[BookingLineIn] = Field(min_length=1, max_length=40)

    @field_validator("venue_address")
    @classmethod
    def clean_venue(cls, value: str) -> str:
        text = " ".join(value.split())
        if len(text) < 8:
            raise ValueError("Enter the venue address.")
        return text

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        return value.strip()


class StatusIn(BaseModel):
    status: BookingStatus


class BookingItemOut(BaseModel):
    id: int
    menu_item_id: int | None
    item_name: str
    dietary: str
    unit: str
    quantity: int
    unit_price: int
    line_total: int


class SlotBrief(BaseModel):
    id: int
    name: str
    start_time: str
    end_time: str


class BookingOut(BaseModel):
    id: int
    code: str
    event_type: str
    event_date: date
    meal_slot: SlotBrief
    guest_count: int
    service_style: str
    venue_address: str
    contact_phone: str
    notes: str
    subtotal: int
    total: int
    status: str
    items: list[BookingItemOut]
    customer_name: str
    customer_phone: str
    created_at: datetime
    updated_at: datetime


class MetaOut(BaseModel):
    timezone: str
    today: date
    suggested_date: date
    now: datetime
    event_types: list[str]
    service_styles: list[str]
    statuses: list[str]
