from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import optional_account, require_kitchen
from app.catalog import _name_taken, _require_category, allow_hidden, category_out, item_out
from app.database import get_db
from app.errors import BookingError
from app.models import Account, Category, MenuItem
from app.schemas import CategoryIn, CategoryOut, CategoryPatch, MenuItemIn, MenuItemOut, MenuItemPatch

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    account: Account | None = Depends(optional_account),
) -> list[CategoryOut]:
    query = select(Category).order_by(Category.display_order, Category.id)
    if not allow_hidden(account, include_inactive):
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
    if not allow_hidden(account, include_unavailable):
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
