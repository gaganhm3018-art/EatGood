"""
SQLAlchemy ORM models for EatGood.

All core tables are defined here in Phase 1 so the database schema stays
stable across Phases 1–4.

Relationships summary:
- PG (1) ----< User (many)             : owners & residents belong to one PG
- PG (1) ----< MenuItem (many)         : 7 days × 4 meals per PG
- PG (1) ----< MealRating (many)       : residents rate one meal per day
- PG (1) ----< Complaint (many)        : residents raise mess complaints
- Complaint (1) ----< ComplaintReply   : owner/resident conversation thread
- PG (1) ----< SUSSurvey (many)        : 10-question usability survey responses
"""

from datetime import date, datetime, timezone
from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class PG(Base):
    """A Paying Guest (PG) / hostel mess managed by one owner."""

    __tablename__ = "pgs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)

    # Unique shareable code residents enter during signup (e.g. "EG-7K3M9P")
    join_code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    # Optional expiry timestamp; NULL means the code never expires
    join_code_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="pg", cascade="all, delete-orphan")
    menu_items: Mapped[list["MenuItem"]] = relationship(
        back_populates="pg", cascade="all, delete-orphan"
    )
    ratings: Mapped[list["MealRating"]] = relationship(
        back_populates="pg", cascade="all, delete-orphan"
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="pg", cascade="all, delete-orphan"
    )
    sus_surveys: Mapped[list["SUSSurvey"]] = relationship(
        back_populates="pg", cascade="all, delete-orphan"
    )


class User(Base):
    """
    A user account (either 'owner' or 'resident').

    Account status lifecycle:
    - Owner: created directly as 'active'.
    - Resident: created as 'pending' -> owner sets 'active' (approved),
      'rejected', or later 'removed'.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pg_id: Mapped[int] = mapped_column(ForeignKey("pgs.id", ondelete="CASCADE"), index=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    room_number: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Never store plaintext passwords — always bcrypt hash
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Role: 'owner' or 'resident'
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    # Status: 'active', 'pending', 'rejected', or 'removed'
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    pg: Mapped["PG"] = relationship(back_populates="users")
    ratings: Mapped[list["MealRating"]] = relationship(
        back_populates="resident", cascade="all, delete-orphan"
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="resident", cascade="all, delete-orphan"
    )
    replies: Mapped[list["ComplaintReply"]] = relationship(
        back_populates="author", cascade="all, delete-orphan"
    )
    sus_surveys: Mapped[list["SUSSurvey"]] = relationship(
        back_populates="resident", cascade="all, delete-orphan"
    )


class MenuItem(Base):
    """One meal slot in a PG's weekly menu (used starting Phase 2)."""

    __tablename__ = "menu_items"
    __table_args__ = (
        UniqueConstraint("pg_id", "day_of_week", "meal_type", name="uq_pg_day_meal"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pg_id: Mapped[int] = mapped_column(ForeignKey("pgs.id", ondelete="CASCADE"), index=True)
    # 0 = Monday ... 6 = Sunday (matches Python's date.weekday())
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    # 'breakfast', 'lunch', 'snacks', 'dinner'
    meal_type: Mapped[str] = mapped_column(String(20), nullable=False)
    items_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    pg: Mapped["PG"] = relationship(back_populates="menu_items")


class MealRating(Base):
    """One resident's rating (1–5 stars + optional comment) for one meal on one date."""

    __tablename__ = "meal_ratings"
    __table_args__ = (
        UniqueConstraint("resident_id", "menu_date", "meal_type", name="uq_resident_date_meal"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pg_id: Mapped[int] = mapped_column(ForeignKey("pgs.id", ondelete="CASCADE"), index=True)
    resident_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    menu_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[str] = mapped_column(String(20), nullable=False)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    pg: Mapped["PG"] = relationship(back_populates="ratings")
    resident: Mapped["User"] = relationship(back_populates="ratings")


class Complaint(Base):
    """A mess complaint raised by a resident (used starting Phase 2, escalation in Phase 4)."""

    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pg_id: Mapped[int] = mapped_column(ForeignKey("pgs.id", ondelete="CASCADE"), index=True)
    resident_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # Category: 'food_quality', 'hygiene', 'quantity', 'service', 'other'
    category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # Severity: 'minor' or 'serious'
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="minor")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    # Status: 'open', 'in_progress', 'resolved'
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)

    # Escalation tracking (Phase 4)
    owner_notice_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    grace_period_ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    escalated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Ticket number entered by resident after filing on FSSAI portal
    escalation_ticket_number: Mapped[str | None] = mapped_column(String(100), nullable=True)

    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    pg: Mapped["PG"] = relationship(back_populates="complaints")
    resident: Mapped["User"] = relationship(back_populates="complaints")
    replies: Mapped[list["ComplaintReply"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintReply.created_at",
    )


class ComplaintReply(Base):
    """A reply attached to a complaint thread."""

    __tablename__ = "complaint_replies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    complaint: Mapped["Complaint"] = relationship(back_populates="replies")
    author: Mapped["User"] = relationship(back_populates="replies")


class SUSSurvey(Base):
    """System Usability Scale (SUS) 10-question survey response (used in Phase 3)."""

    __tablename__ = "sus_surveys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pg_id: Mapped[int] = mapped_column(ForeignKey("pgs.id", ondelete="CASCADE"), index=True)
    resident_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # JSON array string of 10 integers (1–5), e.g. "[4,2,5,1,4,2,5,1,4,2]"
    answers_json: Mapped[str] = mapped_column(Text, nullable=False)
    # Calculated SUS score (0–100)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    pg: Mapped["PG"] = relationship(back_populates="sus_surveys")
    resident: Mapped["User"] = relationship(back_populates="sus_surveys")
