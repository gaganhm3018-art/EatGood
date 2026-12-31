"""
PDF generator for FSSAI Food Safety escalation reports using ReportLab.
Returns raw PDF bytes so FastAPI can stream it as a downloadable attachment.
"""

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.escalation import (
    FSSAI_HELPLINE,
    FSSAI_PORTAL_URL,
    MEDICAL_WARNING,
    NO_AUTO_FILING_DISCLAIMER,
)
from app.models import Complaint, PG
from app.schemas import EscalationStatusOut
from app.security import ensure_utc


def _fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return "N/A"
    return ensure_utc(dt).strftime("%d %b %Y, %H:%M UTC")


def generate_escalation_pdf(
    complaint: Complaint,
    pg: PG,
    hygiene_history: list[Complaint],
    status: EscalationStatusOut,
    generated_at: datetime,
) -> bytes:
    """Build a clean, printable A4 PDF report ready for manual FSSAI submission."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"EatGood FSSAI Report - Complaint #{complaint.id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EGTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#14532d"),
        spaceAfter=4,
    )
    heading_style = ParagraphStyle(
        "EGHeading",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#166534"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "EGBody", parent=styles["Normal"], fontSize=9.5, leading=13.5
    )
    warn_style = ParagraphStyle(
        "EGWarn",
        parent=styles["Normal"],
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#991b1b"),
    )

    story = [
        Paragraph("EatGood — Food Safety Grievance Report", title_style),
        Paragraph(
            f"Prepared for manual filing on FSSAI Food Safety Connect · Generated {_fmt_dt(generated_at)}",
            body_style,
        ),
        Spacer(1, 8),
    ]

    # Medical warning callout box
    warn_table = Table([[Paragraph(f"<b>IMPORTANT:</b> {escape(MEDICAL_WARNING)}", warn_style)]], colWidths=[17.4 * cm])
    warn_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#fca5a5")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(warn_table)
    story.append(Spacer(1, 10))

    # Premises & Complaint summary table
    story.append(Paragraph("Premises & Primary Complaint Details", heading_style))
    meta_rows = [
        ["PG / Hostel Name", escape(pg.name)],
        ["Address", escape(pg.address)],
        ["Complaint ID", f"#{complaint.id}"],
        [
            "Reported By",
            escape(
                f"{complaint.resident.name if complaint.resident else 'Resident'} "
                f"(Room {complaint.resident.room_number or 'N/A'})"
            ),
        ],
        ["Date Raised", _fmt_dt(complaint.created_at)],
        ["Severity / Status", f"{complaint.severity.title()} / {complaint.status.replace('_', ' ').title()}"],
        ["Owner Notice Sent", _fmt_dt(status.notice_sent_at)],
        ["Grace Period Ended", _fmt_dt(status.grace_period_ends_at)],
        ["Residents Affected (cluster)", str(status.affected_residents_count)],
        [
            "FSSAI Ticket Number",
            escape(complaint.escalation_ticket_number or "Not filed / pending entry"),
        ],
    ]
    meta_table = Table(
        [[Paragraph(f"<b>{k}</b>", body_style), Paragraph(v, body_style)] for k, v in meta_rows],
        colWidths=[5.6 * cm, 11.8 * cm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d6d3d1")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)

    # Description
    story.append(Paragraph("Complaint Description", heading_style))
    story.append(Paragraph(escape(complaint.description), body_style))

    # Escalation reasons
    story.append(Paragraph("Escalation Qualification Reasons", heading_style))
    for reason in status.reasons:
        story.append(Paragraph(f"• {escape(reason)}", body_style))

    # Replies
    story.append(Paragraph("Owner & Resident Replies", heading_style))
    if complaint.replies:
        for reply in complaint.replies:
            role = reply.author.role.title() if reply.author else "User"
            name = reply.author.name if reply.author else "User"
            story.append(
                Paragraph(
                    f"• <b>{escape(name)} ({role})</b> [{_fmt_dt(reply.created_at)}]: "
                    f"{escape(reply.message)}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("No replies recorded.", body_style))

    # Hygiene history table
    story.append(Paragraph("Recent Hygiene Complaint History", heading_style))
    hist_rows = [["ID", "Date", "Severity", "Status", "Summary"]]
    for item in sorted(hygiene_history, key=lambda c: ensure_utc(c.created_at)):
        hist_rows.append(
            [
                f"#{item.id}",
                _fmt_dt(item.created_at),
                item.severity.title(),
                item.status.replace("_", " ").title(),
                escape(item.description[:110]),
            ]
        )
    hist_table = Table(
        [[Paragraph(f"<b>{cell}</b>" if r_idx == 0 else cell, body_style) for cell in row] for r_idx, row in enumerate(hist_rows)],
        colWidths=[1.3 * cm, 3.6 * cm, 2.0 * cm, 2.5 * cm, 8.0 * cm],
        repeatRows=1,
    )
    hist_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d6d3d1")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcfce7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(hist_table)

    # Filing instructions
    story.append(Paragraph("How to File on FSSAI Food Safety Connect", heading_style))
    story.append(Paragraph(f"1. Visit: <b>{escape(FSSAI_PORTAL_URL)}</b>", body_style))
    story.append(Paragraph(f"2. Or call the FSSAI Helpline: <b>{escape(FSSAI_HELPLINE)}</b>", body_style))
    story.append(
        Paragraph(
            "3. Submit the details above and enter your official ticket number back in EatGood.",
            body_style,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<i>{escape(NO_AUTO_FILING_DISCLAIMER)}</i>", body_style))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
