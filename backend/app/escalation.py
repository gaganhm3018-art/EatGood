"""
Hygiene complaint escalation rules & pre-filled text report builder.

Kept as pure helper functions so every escalation rule is crystal clear
and directly unit-testable.

Unlock rules (configured in .env):
1. Unresolved for ESCALATION_DAYS (default 3 days)
2. Severity is 'serious'
3. ESCALATION_CLUSTER_COUNT+ (default 3) hygiene complaints from DIFFERENT
   residents in the same PG within ESCALATION_CLUSTER_DAYS (default 7 days)

Before generating the Food Safety Authority report, the resident sends a
notice to the owner and waits out the grace period (ESCALATION_GRACE_HOURS,
default 24 hours). EatGood NEVER files automatically — the resident submits
the report on FSSAI Food Safety Connect and enters the ticket number back.
"""

from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.models import Complaint, PG
from app.schemas import EscalationStatusOut
from app.security import ensure_utc

FSSAI_PORTAL_URL = "https://foscos.fssai.gov.in/consumergrievance"
FSSAI_HELPLINE = "1800112100"
MEDICAL_WARNING = (
    "Medical safety first: If you or any resident has food-poisoning symptoms "
    "(vomiting, severe stomach pain, fever, diarrhoea, or dehydration), please "
    "seek immediate medical help before filing a complaint."
)
NO_AUTO_FILING_DISCLAIMER = (
    "EatGood does NOT submit complaints automatically to FSSAI. Download or copy "
    "this report, submit it yourself on FSSAI Food Safety Connect or by calling "
    "1800112100, and then enter your official ticket number back in EatGood."
)


def evaluate_escalation(
    complaint: Complaint,
    pg_hygiene_complaints: list[Complaint],
    settings: Settings,
    now: datetime | None = None,
) -> EscalationStatusOut:
    """Evaluate whether a complaint qualifies for escalation and its current stage."""
    current = ensure_utc(now) or datetime.now(timezone.utc)

    # Only unresolved hygiene complaints can be escalated
    if complaint.category != "hygiene" or complaint.status == "resolved":
        return EscalationStatusOut(
            eligible=False,
            stage="not_eligible",
            reasons=[],
            affected_residents_count=0,
            escalated_at=complaint.escalated_at,
            escalation_ticket_number=complaint.escalation_ticket_number,
            medical_warning=MEDICAL_WARNING,
            fssai_portal_url=FSSAI_PORTAL_URL,
            fssai_helpline=FSSAI_HELPLINE,
        )

    reasons: list[str] = []
    created_at = ensure_utc(complaint.created_at) or current

    # Rule 1: Unresolved for >= ESCALATION_DAYS
    age = current - created_at
    if age >= timedelta(days=settings.escalation_days):
        reasons.append(
            f"Unresolved for {age.days} day(s) (threshold: {settings.escalation_days} days)."
        )

    # Rule 2: Serious severity
    if complaint.severity == "serious":
        reasons.append("Marked as a serious hygiene complaint.")

    # Rule 3: Cluster of hygiene complaints from distinct residents within window
    cluster_cutoff = current - timedelta(days=settings.escalation_cluster_days)
    recent_hygiene = [
        c
        for c in pg_hygiene_complaints
        if c.category == "hygiene" and (ensure_utc(c.created_at) or current) >= cluster_cutoff
    ]
    affected_resident_ids = {c.resident_id for c in recent_hygiene}
    affected_count = max(1, len(affected_resident_ids))
    if len(affected_resident_ids) >= settings.escalation_cluster_count:
        reasons.append(
            f"{len(affected_resident_ids)} different residents reported hygiene issues "
            f"within {settings.escalation_cluster_days} days "
            f"(threshold: {settings.escalation_cluster_count})."
        )

    eligible = len(reasons) > 0
    notice_sent_at = ensure_utc(complaint.owner_notice_sent_at)
    grace_ends_at = ensure_utc(complaint.grace_period_ends_at)
    escalated_at = ensure_utc(complaint.escalated_at)

    if not eligible and notice_sent_at is None and escalated_at is None:
        return EscalationStatusOut(
            eligible=False,
            stage="not_eligible",
            reasons=[],
            affected_residents_count=affected_count,
            medical_warning=MEDICAL_WARNING,
            fssai_portal_url=FSSAI_PORTAL_URL,
            fssai_helpline=FSSAI_HELPLINE,
        )

    if escalated_at is not None:
        return EscalationStatusOut(
            eligible=True,
            stage="escalated",
            reasons=reasons,
            affected_residents_count=affected_count,
            notice_sent_at=notice_sent_at,
            grace_period_ends_at=grace_ends_at,
            grace_period_remaining_hours=0.0,
            can_send_notice=False,
            can_generate_report=True,
            escalated_at=escalated_at,
            escalation_ticket_number=complaint.escalation_ticket_number,
            medical_warning=MEDICAL_WARNING,
            fssai_portal_url=FSSAI_PORTAL_URL,
            fssai_helpline=FSSAI_HELPLINE,
        )

    if notice_sent_at is None:
        return EscalationStatusOut(
            eligible=True,
            stage="ready_for_notice",
            reasons=reasons,
            affected_residents_count=affected_count,
            can_send_notice=True,
            can_generate_report=False,
            medical_warning=MEDICAL_WARNING,
            fssai_portal_url=FSSAI_PORTAL_URL,
            fssai_helpline=FSSAI_HELPLINE,
        )

    if grace_ends_at is not None and current < grace_ends_at:
        remaining_hours = round((grace_ends_at - current).total_seconds() / 3600.0, 1)
        return EscalationStatusOut(
            eligible=True,
            stage="grace_period",
            reasons=reasons,
            affected_residents_count=affected_count,
            notice_sent_at=notice_sent_at,
            grace_period_ends_at=grace_ends_at,
            grace_period_remaining_hours=remaining_hours,
            can_send_notice=False,
            can_generate_report=False,
            medical_warning=MEDICAL_WARNING,
            fssai_portal_url=FSSAI_PORTAL_URL,
            fssai_helpline=FSSAI_HELPLINE,
        )

    return EscalationStatusOut(
        eligible=True,
        stage="ready_to_escalate",
        reasons=reasons,
        affected_residents_count=affected_count,
        notice_sent_at=notice_sent_at,
        grace_period_ends_at=grace_ends_at,
        grace_period_remaining_hours=0.0,
        can_send_notice=False,
        can_generate_report=True,
        medical_warning=MEDICAL_WARNING,
        fssai_portal_url=FSSAI_PORTAL_URL,
        fssai_helpline=FSSAI_HELPLINE,
    )


def build_report_text(
    complaint: Complaint,
    pg: PG,
    hygiene_history: list[Complaint],
    status: EscalationStatusOut,
    generated_at: datetime,
) -> str:
    """Generate a clean, copy-pasteable grievance report for FSSAI Food Safety Connect."""
    def _fmt(dt: datetime | None) -> str:
        if not dt:
            return "N/A"
        return ensure_utc(dt).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "EATGOOD — FOOD SAFETY GRIEVANCE REPORT (DRAFT FOR MANUAL FILING)",
        "=" * 64,
        "",
        f"IMPORTANT: {MEDICAL_WARNING}",
        "",
        "PREMISES DETAILS",
        f"- PG / Hostel Name : {pg.name}",
        f"- Address          : {pg.address}",
        f"- Report Generated : {_fmt(generated_at)}",
        "",
        "PRIMARY COMPLAINT SUMMARY",
        f"- Complaint ID     : #{complaint.id}",
        f"- Reported By      : {complaint.resident.name if complaint.resident else 'Resident'} (Room {complaint.resident.room_number or 'N/A'})",
        f"- Date Raised      : {_fmt(complaint.created_at)}",
        f"- Category/Severity: {complaint.category} / {complaint.severity}",
        f"- Current Status   : {complaint.status}",
        f"- Owner Notice Sent: {_fmt(status.notice_sent_at)}",
        f"- Grace Ended      : {_fmt(status.grace_period_ends_at)}",
        f"- Residents Affected (recent hygiene cluster): {status.affected_residents_count}",
        "",
        "DESCRIPTION",
        complaint.description,
        "",
        "ESCALATION TRIGGERS",
    ]
    for reason in status.reasons:
        lines.append(f"- {reason}")

    lines.append("")
    lines.append("OWNER & RESIDENT REPLIES")
    if complaint.replies:
        for reply in complaint.replies:
            role = reply.author.role.title() if reply.author else "User"
            name = reply.author.name if reply.author else "User"
            lines.append(f"- [{_fmt(reply.created_at)}] {name} ({role}): {reply.message}")
    else:
        lines.append("- No replies recorded.")

    lines.append("")
    lines.append("RECENT HYGIENE COMPLAINT HISTORY AT THIS PREMISES")
    for item in sorted(hygiene_history, key=lambda c: ensure_utc(c.created_at)):
        lines.append(
            f"- #{item.id} | {_fmt(item.created_at)} | {item.severity.upper()} | "
            f"{item.status} | {item.description[:140]}"
        )

    lines.extend(
        [
            "",
            "HOW TO FILE THIS REPORT",
            f"1. Portal  : {FSSAI_PORTAL_URL}",
            f"2. Helpline: {FSSAI_HELPLINE}",
            "3. After filing, record your official ticket number inside EatGood.",
            "",
            f"Note: {NO_AUTO_FILING_DISCLAIMER}",
        ]
    )
    return "\n".join(lines)
