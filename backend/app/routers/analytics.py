"""
Owner analytics routes:
- GET /api/owner/dashboard : Ratings by meal, 14-day trend, distribution, complaint KPIs, SUS avg
- GET /api/owner/impact    : Project evaluation metrics (weekly active residents, avg resolution time, SUS)
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_owner
from app.models import Complaint, ComplaintReply, MealRating, SUSSurvey, User
from app.schemas import (
    ImpactMetricsOut,
    MealAverageOut,
    OwnerDashboardOut,
    RatingDistPointOut,
    TrendPointOut,
)
from app.security import ensure_utc

router = APIRouter(prefix="/api/owner", tags=["Analytics"])

MEAL_ORDER = ["breakfast", "lunch", "snacks", "dinner"]


def _avg_resolution_hours(complaints: list[Complaint]) -> float | None:
    durations = []
    for c in complaints:
        if c.status == "resolved" and c.resolved_at and c.created_at:
            delta = ensure_utc(c.resolved_at) - ensure_utc(c.created_at)
            durations.append(max(0.0, delta.total_seconds() / 3600.0))
    if not durations:
        return None
    return round(sum(durations) / len(durations), 1)


@router.get("/dashboard", response_model=OwnerDashboardOut)
def get_owner_dashboard(
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Aggregate ratings, 14-day trend, distribution, complaints, and SUS for owner's PG."""
    pg_id = owner.pg_id
    ratings = db.query(MealRating).filter(MealRating.pg_id == pg_id).all()
    complaints = db.query(Complaint).filter(Complaint.pg_id == pg_id).all()
    pending_count = (
        db.query(User)
        .filter(User.pg_id == pg_id, User.role == "resident", User.status == "pending")
        .count()
    )
    sus_scores = [r[0] for r in db.query(SUSSurvey.score).filter(SUSSurvey.pg_id == pg_id).all()]

    # Overall & per-meal averages
    overall_avg = (
        round(sum(r.stars for r in ratings) / len(ratings), 2) if ratings else None
    )
    meal_buckets: dict[str, list[int]] = defaultdict(list)
    dist_counter: Counter[int] = Counter()
    date_buckets: dict[date, list[int]] = defaultdict(list)

    for r in ratings:
        meal_buckets[r.meal_type].append(r.stars)
        dist_counter[r.stars] += 1
        date_buckets[r.menu_date].append(r.stars)

    avg_per_meal = [
        MealAverageOut(
            meal_type=meal,
            avg_rating=(
                round(sum(meal_buckets[meal]) / len(meal_buckets[meal]), 2)
                if meal_buckets[meal]
                else None
            ),
            count=len(meal_buckets[meal]),
        )
        for meal in MEAL_ORDER
    ]

    # 14-day daily trend (oldest -> newest)
    today = date.today()
    trend_14 = []
    for offset in range(13, -1, -1):
        day = today - timedelta(days=offset)
        vals = date_buckets.get(day, [])
        trend_14.append(
            TrendPointOut(
                date=day.isoformat(),
                label=day.strftime("%d %b"),
                avg_rating=round(sum(vals) / len(vals), 2) if vals else None,
                count=len(vals),
            )
        )

    rating_dist = [
        RatingDistPointOut(stars=s, count=dist_counter.get(s, 0)) for s in range(1, 6)
    ]

    open_count = sum(1 for c in complaints if c.status == "open")
    in_progress_count = sum(1 for c in complaints if c.status == "in_progress")
    resolved_count = sum(1 for c in complaints if c.status == "resolved")

    return OwnerDashboardOut(
        overall_avg_rating=overall_avg,
        total_ratings=len(ratings),
        avg_rating_per_meal=avg_per_meal,
        trend_14_days=trend_14,
        rating_distribution=rating_dist,
        open_complaints=open_count,
        in_progress_complaints=in_progress_count,
        resolved_complaints=resolved_count,
        avg_resolution_hours=_avg_resolution_hours(complaints),
        pending_approvals=pending_count,
        avg_sus_score=(
            round(sum(sus_scores) / len(sus_scores), 1) if sus_scores else None
        ),
        sus_response_count=len(sus_scores),
    )


@router.get("/impact", response_model=ImpactMetricsOut)
def get_impact_metrics(
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """
    Project evaluation metrics page:
    - Weekly active residents out of total approved residents
    - Average complaint resolution time
    - Average SUS usability score
    """
    pg_id = owner.pg_id
    now = datetime.now(timezone.utc)
    week_ago_dt = now - timedelta(days=7)
    week_ago_date = date.today() - timedelta(days=6)

    approved_ids = {
        row[0]
        for row in db.query(User.id)
        .filter(User.pg_id == pg_id, User.role == "resident", User.status == "active")
        .all()
    }

    # Residents who rated, raised a complaint, replied, or submitted SUS in last 7 days
    active_ids: set[int] = set()
    recent_ratings = (
        db.query(MealRating)
        .filter(MealRating.pg_id == pg_id, MealRating.menu_date >= week_ago_date)
        .all()
    )
    for r in recent_ratings:
        active_ids.add(r.resident_id)

    complaints = db.query(Complaint).filter(Complaint.pg_id == pg_id).all()
    for c in complaints:
        if ensure_utc(c.created_at) >= week_ago_dt:
            active_ids.add(c.resident_id)

    recent_replies = (
        db.query(ComplaintReply.author_id)
        .join(Complaint, ComplaintReply.complaint_id == Complaint.id)
        .filter(Complaint.pg_id == pg_id, ComplaintReply.created_at >= week_ago_dt)
        .all()
    )
    for (author_id,) in recent_replies:
        active_ids.add(author_id)

    sus_rows = db.query(SUSSurvey).filter(SUSSurvey.pg_id == pg_id).all()
    for s in sus_rows:
        if ensure_utc(s.created_at) >= week_ago_dt:
            active_ids.add(s.resident_id)

    weekly_active_residents = len(active_ids & approved_ids)
    total_approved = len(approved_ids)
    pct = (
        round((weekly_active_residents / total_approved) * 100, 1)
        if total_approved > 0
        else 0.0
    )

    resolved_count = sum(1 for c in complaints if c.status == "resolved")
    sus_scores = [s.score for s in sus_rows]

    return ImpactMetricsOut(
        weekly_active_residents=weekly_active_residents,
        total_approved_residents=total_approved,
        weekly_active_percent=pct,
        avg_resolution_hours=_avg_resolution_hours(complaints),
        resolved_complaints_count=resolved_count,
        total_complaints_count=len(complaints),
        avg_sus_score=(
            round(sum(sus_scores) / len(sus_scores), 1) if sus_scores else None
        ),
        sus_response_count=len(sus_scores),
        ratings_last_7_days=len(recent_ratings),
    )
