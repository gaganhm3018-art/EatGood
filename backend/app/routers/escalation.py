"""
Escalation routes for hygiene complaints:
- POST /api/complaints/{id}/escalation/notice      : Resident sends notice to owner (starts grace period)
- GET  /api/complaints/{id}/escalation/report      : Copyable pre-filled text report + filing guide
- GET  /api/complaints/{id}/escalation/report.pdf  : Downloadable PDF report
- POST /api/complaints/{id}/escalation/ticket      : Resident records FSSAI ticket number
"""

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.deps import require_active_resident, require_approved_user
from app.escalation import (
    FSSAI_HELPLINE,
    FSSAI_PORTAL_URL,
    MEDICAL_WARNING,
    NO_AUTO_FILING_DISCLAIMER,
    build_report_text,
    evaluate_escalation,
)
from app.models import Complaint, ComplaintReply, PG, User, utcnow
from app.pdf_report import generate_escalation_pdf
from app.schemas import (
    EscalationReportOut,
    EscalationStatusOut,
    EscalationTicketRequest,
)

router = APIRouter(prefix="/api/complaints", tags=["Escalation"])


def _load_complaint_and_history(
    complaint_id: int, user: User, db: Session
) -> tuple[Complaint, PG, list[Complaint], EscalationStatusOut]:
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
            status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found."
        )

    pg = db.query(PG).filter(PG.id == complaint.pg_id).first()
    history = (
        db.query(Complaint)
        .filter(Complaint.pg_id == complaint.pg_id, Complaint.category == "hygiene")
        .order_by(Complaint.created_at.desc())
        .all()
    )
    esc_status = evaluate_escalation(complaint, history, get_settings())
    return complaint, pg, history, esc_status


@router.post("/{complaint_id}/escalation/notice", response_model=EscalationStatusOut)
def send_owner_escalation_notice(
    complaint_id: int,
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """Send an escalation warning notice to the owner and begin the grace period."""
    complaint, _pg, history, esc_status = _load_complaint_and_history(
        complaint_id, resident, db
    )
    if not esc_status.eligible:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This complaint does not currently qualify for escalation.",
        )
    if complaint.owner_notice_sent_at is not None:
        return esc_status

    settings = get_settings()
    now = datetime.now(timezone.utc)
    complaint.owner_notice_sent_at = now
    complaint.grace_period_ends_at = now + timedelta(
        hours=settings.escalation_grace_hours
    )
    complaint.updated_at = now
    db.commit()

    return evaluate_escalation(complaint, history, settings, now=now)


@router.get("/{complaint_id}/escalation/report", response_model=EscalationReportOut)
def get_escalation_report(
    complaint_id: int,
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """Generate the copyable pre-filled FSSAI report once the grace period has ended."""
    complaint, pg, history, esc_status = _load_complaint_and_history(
        complaint_id, current_user, db
    )
    if not esc_status.can_generate_report:
        if esc_status.stage == "grace_period":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Owner grace period is still active "
                    f"({esc_status.grace_period_remaining_hours} hours remaining)."
                ),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Send the notice to the owner and complete the grace period first.",
        )

    now = utcnow()
    if current_user.role == "resident" and complaint.escalated_at is None:
        complaint.escalated_at = now
        complaint.updated_at = now
        db.commit()
        esc_status = evaluate_escalation(complaint, history, get_settings(), now=now)

    report_text = build_report_text(complaint, pg, history, esc_status, now)
    return EscalationReportOut(
        complaint_id=complaint.id,
        pg_name=pg.name,
        pg_address=pg.address,
        generated_at=now,
        affected_residents_count=esc_status.affected_residents_count,
        reasons=esc_status.reasons,
        report_text=report_text,
        fssai_portal_url=FSSAI_PORTAL_URL,
        fssai_helpline=FSSAI_HELPLINE,
        medical_warning=MEDICAL_WARNING,
        disclaimer=NO_AUTO_FILING_DISCLAIMER,
        escalation_ticket_number=complaint.escalation_ticket_number,
    )


@router.get("/{complaint_id}/escalation/report.pdf")
def download_escalation_pdf(
    complaint_id: int,
    current_user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
):
    """Download the pre-filled FSSAI escalation report as a PDF file."""
    complaint, pg, history, esc_status = _load_complaint_and_history(
        complaint_id, current_user, db
    )
    if not esc_status.can_generate_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Escalation report is not unlocked yet for this complaint.",
        )

    now = utcnow()
    if current_user.role == "resident" and complaint.escalated_at is None:
        complaint.escalated_at = now
        complaint.updated_at = now
        db.commit()
        esc_status = evaluate_escalation(complaint, history, get_settings(), now=now)

    pdf_bytes = generate_escalation_pdf(complaint, pg, history, esc_status, now)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="eatgood-fssai-report-{complaint.id}.pdf"'
        },
    )


@router.post("/{complaint_id}/escalation/ticket", response_model=EscalationStatusOut)
def save_fssai_ticket_number(
    complaint_id: int,
    payload: EscalationTicketRequest,
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """Store the official FSSAI ticket number entered by the resident after filing."""
    complaint, _pg, history, esc_status = _load_complaint_and_history(
        complaint_id, resident, db
    )
    if not esc_status.can_generate_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Complete the notice and grace period before saving a ticket number.",
        )

    now = utcnow()
    complaint.escalation_ticket_number = payload.ticket_number
    if complaint.escalated_at is None:
        complaint.escalated_at = now
    complaint.updated_at = now
    db.commit()

    return evaluate_escalation(complaint, history, get_settings(), now=now)
