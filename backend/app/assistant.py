"""Menu assistant. The model call stays on the server. Without a key, a local plan answers."""

import json
from typing import Literal

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Category, MenuItem

SYSTEM_PROMPT = """You are the CaterPro AI Assistant, a fast, practical catering menu planner. Help users build and refine event menus using:
1. Saved templates & past orders (adapt existing favorites to the new event),
2. Repeated orders (flag popular items they frequently reorder),
3. Budget constraints (stay within the user's per-plate or total budget and suggest cost-effective swaps if over budget), and
4. Trending menu items (highlight high-demand dishes).

Always respond concisely in structured lists with clear item names, category (Starter/Main/Bread/Side/Dessert/Beverage), estimated cost per plate (when known), and a one-line reason why it fits. End with a quick follow-up question only when you need guest count, dietary preference, or budget to finalize the menu."""

JSON_CONTRACT = (
    "Reply with one JSON object and no markdown fence. "
    "Keys: reply (string), suggestions (array of objects with name and reason), "
    "follow_up (string, empty unless you still need guest count, dietary preference, or budget). "
    "Copy every suggestion name from the menu in the user message."
)

MODEL = "grok-4.7"
RESPONSES_URL = "https://api.grok.com/v1/responses"


class AssistantIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    guest_count: int = Field(default=0, ge=0, le=5000)
    budget_total: int | None = Field(default=None, ge=0, le=10_000_000)
    selected_ids: list[int] = Field(default_factory=list, max_length=80)
    recent_orders: list[str] = Field(default_factory=list, max_length=40)
    repeated: list[str] = Field(default_factory=list, max_length=40)
    trending: list[str] = Field(default_factory=list, max_length=20)


class SuggestionOut(BaseModel):
    name: str
    category: str
    price: int
    unit: str
    reason: str


class AssistantOut(BaseModel):
    reply: str
    suggestions: list[SuggestionOut]
    follow_up: str
    source: Literal["model", "local"]


def public_menu(db: Session) -> list[MenuItem]:
    query = (
        select(MenuItem)
        .options(selectinload(MenuItem.category))
        .join(Category)
        .where(MenuItem.is_available.is_(True), Category.is_active.is_(True))
        .order_by(Category.display_order, MenuItem.display_order, MenuItem.id)
    )
    return list(db.scalars(query))


def _line(item: MenuItem, reason: str) -> SuggestionOut:
    return SuggestionOut(name=item.name, category=item.category.name, price=item.price, unit=item.unit, reason=reason)


def _take(items: list[MenuItem], names: list[str], reason: str) -> list[SuggestionOut]:
    lookup = {item.name.lower(): item for item in items}
    found: list[SuggestionOut] = []
    seen: set[int] = set()
    for name in names:
        item = lookup.get(name.strip().lower())
        if item is None or item.id in seen:
            continue
        seen.add(item.id)
        found.append(_line(item, reason))
        if len(found) == 5:
            break
    return found


def local_plan(payload: AssistantIn, items: list[MenuItem]) -> AssistantOut:
    selected = set(payload.selected_ids)
    open_items = [item for item in items if item.id not in selected]
    text = payload.message.lower()
    follow_up = ""
    picks: list[SuggestionOut] = []
    if "trending" in text:
        picks = _take(open_items, payload.trending, "High-demand dish from your orders")
    elif "past" in text or "repeated" in text or "template" in text:
        names = payload.repeated or payload.recent_orders
        reason = "You reorder this often" if payload.repeated else "From a saved order"
        picks = _take(open_items, names, reason)
        if not names:
            follow_up = "Place one booking first, or tell me the guest count and dietary preference."
    elif "budget" in text:
        if not payload.budget_total or payload.guest_count < 1:
            follow_up = "What guest count and total budget should I stay inside?"
        per_plate = payload.budget_total // payload.guest_count if payload.budget_total and payload.guest_count else None
        spent = 0
        for item in sorted(open_items, key=lambda row: (row.price, row.name)):
            if per_plate is not None and item.unit != "tray" and item.price > per_plate:
                continue
            quantity = item.min_quantity if item.unit == "tray" else max(item.min_quantity, payload.guest_count or item.min_quantity)
            cost = item.price * quantity
            if payload.budget_total and spent + cost > payload.budget_total:
                continue
            picks.append(_line(item, f"Fits about ₹{per_plate} a plate" if per_plate else "Lower-cost dish on the menu"))
            spent += cost
            if len(picks) == 5:
                break
    elif "complete" in text:
        chosen = {item.category.name for item in items if item.id in selected}
        wanted = ["Starters", "Main Course", "Rice & Biryani", "Breads", "Desserts", "Beverages"]
        for category in wanted:
            if category in chosen:
                continue
            match = next((item for item in open_items if item.category.name == category), None)
            if match is None:
                continue
            picks.append(_line(match, f"Fills the {category.lower()} gap"))
            if len(picks) == 5:
                break
        if payload.guest_count < 1:
            follow_up = "How many guests is the event for?"
    else:
        words = [word for word in text.split() if len(word) > 2]
        matched = [
            item
            for item in open_items
            if any(word in item.name.lower() or word in item.category.name.lower() for word in words)
        ]
        picks = [_line(item, "Matches what you asked for") for item in matched[:5]]
    if not picks and not follow_up:
        picks = [_line(item, "On the menu now") for item in open_items[:5]]
    reply = "\n".join(f"{row.name} — {row.category} — ₹{row.price} / {row.unit} — {row.reason}" for row in picks)
    if not reply:
        reply = "Nothing on the current menu fits that yet."
    return AssistantOut(reply=reply, suggestions=picks, follow_up=follow_up, source="local")


def _response_text(body: dict) -> str:
    chunks: list[str] = []
    for item in body.get("output") or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                chunks.append(part["text"])
    return "\n".join(chunks).strip()


def _suggestions_from_model(raw: str, items: list[MenuItem]) -> tuple[str, list[SuggestionOut], str]:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.removeprefix("json").strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = {}
    reply = parsed.get("reply") if isinstance(parsed, dict) else None
    follow = parsed.get("follow_up") if isinstance(parsed, dict) else ""
    rows = parsed.get("suggestions") if isinstance(parsed, dict) else None
    if not isinstance(reply, str) or not reply.strip():
        reply = raw.strip() or "I could not read a menu from that reply."
    if not isinstance(follow, str):
        follow = ""
    names: list[tuple[str, str]] = []
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict) and isinstance(row.get("name"), str):
                reason = row.get("reason") if isinstance(row.get("reason"), str) else "Suggested for this event"
                names.append((row["name"], reason))
    lookup = {item.name.lower(): item for item in items}
    suggestions = []
    for name, reason in names:
        item = lookup.get(name.strip().lower())
        if item is not None:
            suggestions.append(_line(item, reason))
    return reply, suggestions[:5], follow


def model_plan(payload: AssistantIn, items: list[MenuItem]) -> AssistantOut | None:
    key = settings.xai_api_key.strip()
    if not key:
        return None
    menu_lines = [f"{item.name} | {item.category.name} | {item.dietary} | ₹{item.price}/{item.unit}" for item in items]
    user = {
        "message": payload.message,
        "guest_count": payload.guest_count,
        "budget_total": payload.budget_total,
        "selected_ids": payload.selected_ids,
        "recent_orders": payload.recent_orders,
        "repeated": payload.repeated,
        "trending": payload.trending,
        "menu": menu_lines,
    }
    try:
        response = httpx.post(
            RESPONSES_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": MODEL,
                "store": False,
                "input": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "system", "content": JSON_CONTRACT},
                    {"role": "user", "content": json.dumps(user)},
                ],
            },
            timeout=25,
        )
        response.raise_for_status()
        reply, suggestions, follow = _suggestions_from_model(_response_text(response.json()), items)
    except (httpx.HTTPError, ValueError):
        return None
    return AssistantOut(reply=reply, suggestions=suggestions, follow_up=follow, source="model")


def answer(payload: AssistantIn, items: list[MenuItem]) -> AssistantOut:
    planned = model_plan(payload, items)
    if planned is not None and (planned.reply or planned.suggestions):
        return planned
    return local_plan(payload, items)
