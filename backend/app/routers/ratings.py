"""
Meal rating routes:
- POST /api/ratings       : Active resident submits 1–5 star rating (once per meal per day)
- GET  /api/ratings/mine  : Resident fetches their own ratings (default: today)
- GET  /api/ratings       : Owner fetches recent ratings for their own PG
"""

from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_active_resident, require_owner
from app.models import MealRating, User
from app.schemas import MealType, RatingCreateRequest, RatingOut

router = APIRouter(prefix="/api/ratings", tags=["Ratings"])


def _serialize_rating(rating: MealRating, include_resident: bool = False) -> RatingOut:
    return RatingOut(
        id=rating.id,
        menu_date=rating.menu_date.isoformat(),
        meal_type=rating.meal_type,
        stars=rating.stars,
        comment=rating.comment,
        created_at=rating.created_at,
        resident_id=rating.resident_id,
        resident_name=(
            rating.resident.name if include_resident and rating.resident else None
        ),
        room_number=(
            rating.resident.room_number if include_resident and rating.resident else None
        ),
    )


def _parse_iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Date must be in YYYY-MM-DD format.",
        )


@router.post("", response_model=RatingOut, status_code=status.HTTP_201_CREATED)
def submit_rating(
    payload: RatingCreateRequest,
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """
    Submit one meal rating (1–5 stars + optional comment).
    Enforces: one rating per resident per meal per day.
    """
    rating_date = _parse_iso_date(payload.menu_date)
    if rating_date > date.today():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot rate a future meal.",
        )

    existing = (
        db.query(MealRating.id)
        .filter(
            MealRating.resident_id == resident.id,
            MealRating.menu_date == rating_date,
            MealRating.meal_type == payload.meal_type,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already rated {payload.meal_type} on {payload.menu_date}.",
        )

    rating = MealRating(
        pg_id=resident.pg_id,
        resident_id=resident.id,
        menu_date=rating_date,
        meal_type=payload.meal_type,
        stars=payload.stars,
        comment=payload.comment,
    )
    db.add(rating)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already rated {payload.meal_type} on {payload.menu_date}.",
        )

    db.refresh(rating)
    rating.resident = resident
    return _serialize_rating(rating, include_resident=False)


@router.get("/mine", response_model=list[RatingOut])
def get_my_ratings(
    menu_date: str | None = Query(default=None, description="Optional YYYY-MM-DD filter"),
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """List the signed-in resident's own meal ratings (newest first)."""
    query = db.query(MealRating).filter(MealRating.resident_id == resident.id)
    if menu_date is not None:
        query = query.filter(MealRating.menu_date == _parse_iso_date(menu_date))

    ratings = query.order_by(MealRating.menu_date.desc(), MealRating.created_at.desc()).all()
    return [_serialize_rating(r, include_resident=False) for r in ratings]


@router.get("", response_model=list[RatingOut])
def list_pg_ratings(
    days: int = Query(default=14, ge=1, le=90),
    meal_type: MealType | None = Query(default=None),
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Owner lists recent meal ratings for their own PG only."""
    since_date = date.today() - timedelta(days=days - 1)
    query = (
        db.query(MealRating)
        .options(joinedload(MealRating.resident))
        .filter(MealRating.pg_id == owner.pg_id, MealRating.menu_date >= since_date)
    )
    if meal_type is not None:
        query = query.filter(MealRating.meal_type == meal_type)

    ratings = query.order_by(MealRating.menu_date.desc(), MealRating.created_at.desc()).all()
    return [_serialize_rating(r, include_resident=True) for r in ratings]
