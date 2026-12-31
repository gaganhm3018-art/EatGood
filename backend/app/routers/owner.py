"""
Owner-only routes for Phase 1: PG settings, join code management, and resident approvals.

Every query is strictly filtered by current_owner.pg_id so one PG owner
can NEVER see or modify another PG's data.
"""

from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_owner
from app.models import PG, User
from app.schemas import (
    PGUpdateRequest,
    PGWithCounts,
    RegenerateCodeRequest,
    ResidentActionResponse,
    UserOut,
)
from app.security import generate_pg_code

router = APIRouter(prefix="/api/owner", tags=["Owner"])


def _build_pg_with_counts(pg: PG, db: Session) -> PGWithCounts:
    rows = (
        db.query(User.status, func.count(User.id))
        .filter(User.pg_id == pg.id, User.role == "resident")
        .group_by(User.status)
        .all()
    )
    counts = {row_status: count for row_status, count in rows}
    return PGWithCounts(
        id=pg.id,
        name=pg.name,
        address=pg.address,
        join_code=pg.join_code,
        join_code_expires_at=pg.join_code_expires_at,
        created_at=pg.created_at,
        pending_count=counts.get("pending", 0),
        active_count=counts.get("active", 0),
        rejected_count=counts.get("rejected", 0),
        removed_count=counts.get("removed", 0),
    )


def _get_own_resident_or_404(resident_id: int, owner: User, db: Session) -> User:
    resident = (
        db.query(User)
        .filter(
            User.id == resident_id,
            User.pg_id == owner.pg_id,
            User.role == "resident",
        )
        .first()
    )
    if resident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resident not found in your PG.",
        )
    return resident


@router.get("/pg", response_model=PGWithCounts)
def get_owner_pg(
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Get the signed-in owner's PG details, join code, and resident counts."""
    pg = db.query(PG).filter(PG.id == owner.pg_id).first()
    if pg is None:
        raise HTTPException(status_code=404, detail="PG not found.")
    return _build_pg_with_counts(pg, db)


@router.patch("/pg", response_model=PGWithCounts)
def update_owner_pg(
    payload: PGUpdateRequest,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Update the owner's PG name and/or address."""
    pg = db.query(PG).filter(PG.id == owner.pg_id).first()
    if pg is None:
        raise HTTPException(status_code=404, detail="PG not found.")

    if payload.name is not None:
        pg.name = payload.name
    if payload.address is not None:
        pg.address = payload.address

    db.commit()
    db.refresh(pg)
    return _build_pg_with_counts(pg, db)


@router.post("/pg/regenerate-code", response_model=PGWithCounts)
def regenerate_pg_code(
    payload: RegenerateCodeRequest,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """
    Generate a new join code for this PG (old code immediately stops working).
    Optionally set an expiry in days, or pass null for no expiry.
    """
    pg = db.query(PG).filter(PG.id == owner.pg_id).first()
    if pg is None:
        raise HTTPException(status_code=404, detail="PG not found.")

    new_code = None
    for _ in range(20):
        candidate = generate_pg_code()
        if not db.query(PG.id).filter(PG.join_code == candidate).first():
            new_code = candidate
            break
    if new_code is None:
        raise HTTPException(
            status_code=500, detail="Could not generate a unique code. Try again."
        )

    pg.join_code = new_code
    if payload.expires_in_days is not None:
        pg.join_code_expires_at = datetime.now(timezone.utc) + timedelta(
            days=payload.expires_in_days
        )
    else:
        pg.join_code_expires_at = None

    db.commit()
    db.refresh(pg)
    return _build_pg_with_counts(pg, db)


@router.get("/residents", response_model=list[UserOut])
def list_residents(
    status_filter: Literal["pending", "active", "rejected", "removed"] | None = Query(
        default=None, alias="status"
    ),
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """List residents in the owner's PG, optionally filtered by account status."""
    query = db.query(User).filter(User.pg_id == owner.pg_id, User.role == "resident")
    if status_filter is not None:
        query = query.filter(User.status == status_filter)
    residents = query.order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(r) for r in residents]


@router.post("/residents/{resident_id}/approve", response_model=ResidentActionResponse)
def approve_resident(
    resident_id: int,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Approve a resident so they can access menus, ratings, and complaints."""
    resident = _get_own_resident_or_404(resident_id, owner, db)
    resident.status = "active"
    db.commit()
    db.refresh(resident)
    return ResidentActionResponse(
        message=f"{resident.name} has been approved.",
        resident=UserOut.model_validate(resident),
    )


@router.post("/residents/{resident_id}/reject", response_model=ResidentActionResponse)
def reject_resident(
    resident_id: int,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Reject a pending resident sign-up request."""
    resident = _get_own_resident_or_404(resident_id, owner, db)
    resident.status = "rejected"
    db.commit()
    db.refresh(resident)
    return ResidentActionResponse(
        message=f"{resident.name}'s request has been rejected.",
        resident=UserOut.model_validate(resident),
    )


@router.post("/residents/{resident_id}/remove", response_model=ResidentActionResponse)
def remove_resident(
    resident_id: int,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Remove an active resident's access to this PG."""
    resident = _get_own_resident_or_404(resident_id, owner, db)
    resident.status = "removed"
    db.commit()
    db.refresh(resident)
    return ResidentActionResponse(
        message=f"{resident.name} has been removed from the PG.",
        resident=UserOut.model_validate(resident),
    )
