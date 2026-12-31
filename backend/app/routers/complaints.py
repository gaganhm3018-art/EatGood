"""
Complaint & reply routes with strict role and tenant isolation:
- Residents can ONLY see and reply to their OWN complaints.
- Owners can ONLY see, reply to, and update status of complaints in THEIR PG.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.deps import require_active_resident, require_approved_user, require_owner
from app.escalation import evaluate_escalation
from app.models import Complaint, ComplaintReply, User, utcnow
from app.schemas import (
    ComplaintCategory,
    ComplaintCreateRequest,
    ComplaintOut,
    ComplaintReplyCreateRequest,
    ComplaintReplyOut,
    ComplaintSeverity,
    ComplaintStatus,
    ComplaintStatusUpdateRequest,
)

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])


def _get_hygiene_complaints(pg_id: int, db: Session) -> list[Complaint]:
    return (
        db.query(Complaint)
        .filter(Complaint.pg_id == pg_id, Complaint.category == "hygiene")
        .all()
    )


def _serialize_complaint(
    complaint: Complaint, hygiene_complaints: list[Complaint]
) -> ComplaintOut:
    esc_status = evaluate_escalation(complaint, hygiene_complaints, get_settings())
    return ComplaintOut(
        id=complaint.id,
        pg_id=complaint.pg_id,
        resident_id=complaint.resident_id,
        resident_name=complaint.resident.name if complaint.resident else "Resident",
        room_number=complaint.resident.room_number if complaint.resident else None,
        category=complaint.category,
        severity=complaint.severity,
        description=complaint.description,
        status=complaint.status,
        resolved_at=complaint.resolved_at,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        replies=[
            ComplaintReplyOut(
                id=reply.id,
                author_id=reply.author_id,
                author_name=reply.author.name if reply.author else "User",
                author_role=reply.author.role if reply.author else "resident",
                message=reply.message,
                created_at=reply.created_at,
            )
            for reply in complaint.replies
        ],
        escalation=esc_status,
    )


def _get_accessible_complaint_or_404(
    complaint_id: int, user: User, db: Session
) -> Complaint:
    """
    Fetch a complaint only if the caller is authorized to view it:
    - Owner: must match user.pg_id
    - Resident: must match user.id AND user.pg_id
    Returns 404 (not 403) so callers cannot probe IDs belonging to other users/PGs.
    """
    query = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.resident),
            joinedload(Complaint.replies).joinedload(ComplaintReply.author),
        )
        .filter(Complaint.id == complaint_id, Complaint.pg_id == user.pg_id)
    )
    if user.role == "resident":
        query = query.filter(Complaint.resident_id == user.id)

    complaint = query.first()
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return complaint


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """Approved resident raises a new mess complaint."""
    complaint = Complaint(
        pg_id=resident.pg_id,
        resident_id=resident.id,
        category=payload.category,
        severity=payload.severity,
        description=payload.description,
        status="open",
    )
    db.add(complaint)
    db.commit()

    # Reload with relationships for consistent serialized output
    created = _get_accessible_complaint_or_404(complaint.id, resident, db)
    return _serialize_complaint(created, _get_hygiene_complaints(resident.pg_id, db))


@router.get("", response_model=list[ComplaintOut])
def list_complaints(
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    category: ComplaintCategory | None = Query(default=None),
    severity: ComplaintSeverity | None = Query(default=None),
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """
    List complaints visible to the signed-in user:
    - Resident: ONLY their own complaints.
    - Owner: ALL complaints for their own PG.
    """
    query = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.resident),
            joinedload(Complaint.replies).joinedload(ComplaintReply.author),
        )
        .filter(Complaint.pg_id == current_user.pg_id)
    )
    if current_user.role == "resident":
        query = query.filter(Complaint.resident_id == current_user.id)

    if status_filter is not None:
        query = query.filter(Complaint.status == status_filter)
    if category is not None:
        query = query.filter(Complaint.category == category)
    if severity is not None:
        query = query.filter(Complaint.severity == severity)

    complaints = query.order_by(Complaint.created_at.desc()).all()
    hygiene_all = _get_hygiene_complaints(current_user.pg_id, db)
    return [_serialize_complaint(c, hygiene_all) for c in complaints]


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(
    complaint_id: int,
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """Fetch a single complaint thread if the user is allowed to see it."""
    complaint = _get_accessible_complaint_or_404(complaint_id, current_user, db)
    return _serialize_complaint(complaint, _get_hygiene_complaints(current_user.pg_id, db))


@router.patch("/{complaint_id}/status", response_model=ComplaintOut)
def update_complaint_status(
    complaint_id: int,
    payload: ComplaintStatusUpdateRequest,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Owner changes complaint status ('open', 'in_progress', or 'resolved')."""
    complaint = _get_accessible_complaint_or_404(complaint_id, owner, db)
    complaint.status = payload.status
    if payload.status == "resolved":
        complaint.resolved_at = complaint.resolved_at or utcnow()
    else:
        complaint.resolved_at = None
    complaint.updated_at = utcnow()
    db.commit()

    refreshed = _get_accessible_complaint_or_404(complaint.id, owner, db)
    return _serialize_complaint(refreshed, _get_hygiene_complaints(owner.pg_id, db))


@router.post(
    "/{complaint_id}/replies",
    response_model=ComplaintOut,
    status_code=status.HTTP_201_CREATED,
)
def add_complaint_reply(
    complaint_id: int,
    payload: ComplaintReplyCreateRequest,
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """Owner of the PG or the complaint's author appends a reply."""
    complaint = _get_accessible_complaint_or_404(complaint_id, current_user, db)
    reply = ComplaintReply(
        complaint_id=complaint.id,
        author_id=current_user.id,
        message=payload.message,
    )
    complaint.updated_at = utcnow()
    db.add(reply)
    db.commit()

    refreshed = _get_accessible_complaint_or_404(complaint.id, current_user, db)
    return _serialize_complaint(refreshed, _get_hygiene_complaints(current_user.pg_id, db))
