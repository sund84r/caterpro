"""Catering menu: public browsing and kitchen edits."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import KITCHEN_ROLES
from app.errors import AuthError, BookingError
from app.models import Account, Category, MenuItem
from app.schemas import CategoryOut, MenuItemOut

# name, description, dietary, unit, price, min_quantity, min_guests
_MENU: dict[str, list[tuple[str, str, str, str, int, int, int]]] = {
    "Starters": [
        ("Paneer Tikka", "Tandoor-roasted paneer with pepper and curd.", "veg", "plate", 180, 10, 10),
        ("Chicken 65", "Crisp curry-leaf chicken, served hot.", "non_veg", "plate", 220, 10, 10),
        ("Hara Bhara Kebab", "Spinach and green-pea kebabs, no dairy.", "vegan", "plate", 160, 10, 10),
    ],
    "Main Course": [
        ("Dal Makhani", "Slow-cooked black lentils, finished with butter.", "veg", "tray", 950, 1, 20),
        ("Butter Chicken", "Tomato-butter gravy with tandoori chicken.", "non_veg", "tray", 1450, 1, 20),
        ("Chana Masala", "Chickpeas in a ginger-tomato gravy.", "vegan", "tray", 850, 1, 20),
    ],
    "Rice & Biryani": [
        ("Veg Dum Biryani", "Layered rice with seasonal vegetables.", "veg", "plate", 210, 15, 15),
        ("Hyderabadi Chicken Biryani", "Dum chicken biryani with fried onion.", "non_veg", "plate", 280, 15, 15),
        ("Lemon Rice", "Tempered rice with peanut and curry leaf.", "vegan", "plate", 160, 15, 15),
    ],
    "Breads": [
        ("Butter Naan", "Tandoor naan brushed with butter.", "veg", "piece", 30, 20, 10),
        ("Tandoori Roti", "Whole-wheat roti from the tandoor.", "vegan", "piece", 20, 20, 10),
    ],
    "Desserts": [
        ("Gulab Jamun", "Warm milk dumplings in cardamom syrup.", "veg", "plate", 70, 10, 10),
        ("Cut Fruit", "Seasonal fruit, cut to serve.", "vegan", "plate", 80, 10, 10),
    ],
    "Beverages": [
        ("Masala Chai", "Spiced tea, served in batches.", "veg", "plate", 30, 20, 10),
        ("Fresh Lime Soda", "Sweet or salted lime soda.", "vegan", "plate", 40, 20, 10),
    ],
    "Live Counters": [
        ("Live Chaat Counter", "A cook on site for chaat through the meal.", "veg", "tray", 4500, 1, 40),
        ("Live Grill Counter", "A grill cook on site for kebabs.", "non_veg", "tray", 6500, 1, 40),
    ],
}


def seed_catalog(db: Session) -> None:
    if db.scalar(select(Category.id)) is not None:
        return
    for order, (name, rows) in enumerate(_MENU.items(), start=1):
        category = Category(name=name, display_order=order, is_active=True)
        db.add(category)
        db.flush()
        for item_order, row in enumerate(rows, start=1):
            item_name, description, dietary, unit, price, min_quantity, min_guests = row
            db.add(
                MenuItem(
                    category_id=category.id,
                    name=item_name,
                    description=description,
                    dietary=dietary,
                    unit=unit,
                    price=price,
                    min_quantity=min_quantity,
                    min_guests=min_guests,
                    photo_url=None,
                    is_available=True,
                    display_order=item_order,
                )
            )


def category_out(category: Category) -> CategoryOut:
    return CategoryOut(
        id=category.id,
        name=category.name,
        display_order=category.display_order,
        is_active=category.is_active,
    )


def item_out(item: MenuItem) -> MenuItemOut:
    return MenuItemOut(
        id=item.id,
        category_id=item.category_id,
        category_name=item.category.name,
        name=item.name,
        description=item.description,
        dietary=item.dietary,
        unit=item.unit,
        price=item.price,
        min_quantity=item.min_quantity,
        min_guests=item.min_guests,
        photo_url=item.photo_url,
        is_available=item.is_available,
        display_order=item.display_order,
    )


def _require_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise BookingError("Choose a category.")
    return category


def _name_taken(db: Session, model: type[Category] | type[MenuItem], name: str, ignore_id: int | None) -> bool:
    query = select(model).where(model.name == name)
    if ignore_id is not None:
        query = query.where(model.id != ignore_id)
    return db.scalar(query) is not None


def allow_hidden(account: Account | None, include_hidden: bool) -> bool:
    if not include_hidden:
        return False
    if account is None or account.role not in KITCHEN_ROLES:
        raise AuthError("You do not have access to that.", 403)
    return True
