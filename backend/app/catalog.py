"""Catering menu: public browsing and kitchen edits."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import KITCHEN_ROLES, optional_account, require_kitchen
from app.database import get_db
from app.errors import BookingError
from app.models import Account, Category, MenuItem
from app.schemas import CategoryIn, CategoryOut, CategoryPatch, MenuItemIn, MenuItemOut, MenuItemPatch

router = APIRouter(prefix="/catalog", tags=["catalog"])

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


def _allow_hidden(account: Account | None, include_hidden: bool) -> bool:
    if not include_hidden:
        return False
    if account is None or account.role not in KITCHEN_ROLES:
        raise BookingError("You do not have access to that.", 403)
    return True


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    account: Account | None = Depends(optional_account),
) -> list[CategoryOut]:
    query = select(Category).order_by(Category.display_order, Category.id)
    if not _allow_hidden(account, include_inactive):
        query = query.where(Category.is_active.is_(True))
    return [category_out(row) for row in db.scalars(query)]


@router.post("/categories", response_model=CategoryOut)
def create_category(
    payload: CategoryIn,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
) -> CategoryOut:
    if _name_taken(db, Category, payload.name, None):
        raise BookingError("That category name is already in use.")
    category = Category(name=payload.name, display_order=payload.display_order, is_active=payload.is_active)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category_out(category)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryPatch,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
) -> CategoryOut:
    category = _require_category(db, category_id)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and _name_taken(db, Category, changes["name"], category.id):
        raise BookingError("That category name is already in use.")
    for key, value in changes.items():
        setattr(category, key, value)
    db.commit()
    db.refresh(category)
    return category_out(category)


@router.get("/items", response_model=list[MenuItemOut])
def list_items(
    category_id: int | None = None,
    dietary: str | None = None,
    q: str | None = None,
    include_unavailable: bool = False,
    db: Session = Depends(get_db),
    account: Account | None = Depends(optional_account),
) -> list[MenuItemOut]:
    query = select(MenuItem).options(selectinload(MenuItem.category)).join(Category).order_by(
        Category.display_order, MenuItem.display_order, MenuItem.id
    )
    if not _allow_hidden(account, include_unavailable):
        query = query.where(MenuItem.is_available.is_(True), Category.is_active.is_(True))
    if category_id is not None:
        query = query.where(MenuItem.category_id == category_id)
    if dietary:
        query = query.where(MenuItem.dietary == dietary)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(MenuItem.name.ilike(like) | MenuItem.description.ilike(like))
    return [item_out(row) for row in db.scalars(query)]


@router.post("/items", response_model=MenuItemOut)
def create_item(
    payload: MenuItemIn,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
) -> MenuItemOut:
    category = _require_category(db, payload.category_id)
    if _name_taken(db, MenuItem, payload.name, None):
        raise BookingError("That dish name is already in use.")
    item = MenuItem(
        category_id=category.id,
        name=payload.name,
        description=payload.description,
        dietary=payload.dietary,
        unit=payload.unit,
        price=payload.price,
        min_quantity=payload.min_quantity,
        min_guests=payload.min_guests,
        photo_url=payload.photo_url,
        is_available=payload.is_available,
        display_order=payload.display_order,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    item.category = category
    return item_out(item)


@router.patch("/items/{item_id}", response_model=MenuItemOut)
def update_item(
    item_id: int,
    payload: MenuItemPatch,
    db: Session = Depends(get_db),
    _: Account = Depends(require_kitchen),
) -> MenuItemOut:
    item = db.scalar(select(MenuItem).options(selectinload(MenuItem.category)).where(MenuItem.id == item_id))
    if item is None:
        raise BookingError("That dish was not found.", 404)
    changes = payload.model_dump(exclude_unset=True)
    if "category_id" in changes:
        _require_category(db, changes["category_id"])
    if "name" in changes and _name_taken(db, MenuItem, changes["name"], item.id):
        raise BookingError("That dish name is already in use.")
    for key, value in changes.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    if item.category is None:
        item.category = _require_category(db, item.category_id)
    return item_out(item)
