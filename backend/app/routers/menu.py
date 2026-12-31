"""
Weekly menu routes:
- GET /api/menu                          : Any approved user views their PG's 7x4 menu
- PUT /api/menu                          : Owner bulk-updates multiple menu slots
- PUT /api/menu/{day_of_week}/{meal_type}: Owner updates a single meal slot
"""

from datetime import date
from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_approved_user, require_owner
from app.models import MenuItem, User, utcnow
from app.schemas import (
    MealType,
    MenuBulkUpdateRequest,
    MenuSlotIn,
    MenuSlotOut,
    WeeklyMenuOut,
)

router = APIRouter(prefix="/api/menu", tags=["Menu"])

DAYS = list(range(7))  # 0 = Monday ... 6 = Sunday
MEAL_TYPES: list[MealType] = ["breakfast", "lunch", "snacks", "dinner"]


def _serialize_weekly_menu(pg_id: int, db: Session) -> WeeklyMenuOut:
    rows = db.query(MenuItem).filter(MenuItem.pg_id == pg_id).all()
    by_key = {(row.day_of_week, row.meal_type): row for row in rows}

    # Always return all 28 slots (7 days x 4 meals) so the UI renders cleanly
    slots: list[MenuSlotOut] = []
    for day in DAYS:
        for meal in MEAL_TYPES:
            item = by_key.get((day, meal))
            slots.append(
                MenuSlotOut(
                    day_of_week=day,
                    meal_type=meal,
                    items_text=item.items_text if item else "",
                    updated_at=item.updated_at if item else None,
                )
            )

    today = date.today()
    return WeeklyMenuOut(
        today_date=today.isoformat(),
        today_day_of_week=today.weekday(),
        slots=slots,
    )


def _upsert_slot(pg_id: int, slot: MenuSlotIn, db: Session) -> None:
    existing = (
        db.query(MenuItem)
        .filter(
            MenuItem.pg_id == pg_id,
            MenuItem.day_of_week == slot.day_of_week,
            MenuItem.meal_type == slot.meal_type,
        )
        .first()
    )
    if existing:
        existing.items_text = slot.items_text
        existing.updated_at = utcnow()
    else:
        db.add(
            MenuItem(
                pg_id=pg_id,
                day_of_week=slot.day_of_week,
                meal_type=slot.meal_type,
                items_text=slot.items_text,
                updated_at=utcnow(),
            )
        )


@router.get("", response_model=WeeklyMenuOut)
def get_weekly_menu(
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """Return the weekly menu for the signed-in user's PG (with today highlighted)."""
    return _serialize_weekly_menu(current_user.pg_id, db)


@router.put("", response_model=WeeklyMenuOut)
def bulk_update_menu(
    payload: MenuBulkUpdateRequest,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Owner creates or updates multiple weekly menu slots in one request."""
    for slot in payload.slots:
        _upsert_slot(owner.pg_id, slot, db)
    db.commit()
    return _serialize_weekly_menu(owner.pg_id, db)


@router.put("/{day_of_week}/{meal_type}", response_model=WeeklyMenuOut)
def update_single_menu_slot(
    day_of_week: int = Path(..., ge=0, le=6),
    meal_type: MealType = Path(...),
    payload: dict = {},
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Owner updates a single meal slot (e.g., Monday lunch)."""
    items_text = str(payload.get("items_text", "")).strip()[:500]
    _upsert_slot(
        owner.pg_id,
        MenuSlotIn(day_of_week=day_of_week, meal_type=meal_type, items_text=items_text),
        db,
    )
    db.commit()
    return _serialize_weekly_menu(owner.pg_id, db)
