"""
Pydantic v2 request and response schemas for Phase 1.

Schemas validate incoming user input strictly before any route logic runs,
and control exactly which fields are sent back to the frontend (for example,
password_hash is NEVER included in any response).
"""

from datetime import datetime
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _clean_text(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} cannot be empty.")
    return cleaned


def _validate_phone(value: str) -> str:
    cleaned = value.strip()
    digits = re.sub(r"\D", "", cleaned)
    if not (10 <= len(digits) <= 15):
        raise ValueError("Phone number must contain 10 to 15 digits.")
    return cleaned


# --- Shared output schemas ---

class PGPublic(BaseModel):
    """Minimal PG info visible to residents and status pages."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str


class PGDetail(PGPublic):
    """Full PG info visible only to that PG's owner."""
    join_code: str
    join_code_expires_at: datetime | None = None
    created_at: datetime


class PGWithCounts(PGDetail):
    """PG details plus resident counts by status for the owner screen."""
    pending_count: int = 0
    active_count: int = 0
    rejected_count: int = 0
    removed_count: int = 0


class UserOut(BaseModel):
    """Safe representation of a user (excludes password_hash)."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    pg_id: int
    name: str
    email: EmailStr
    phone: str
    room_number: str | None = None
    role: Literal["owner", "resident"]
    status: Literal["active", "pending", "rejected", "removed"]
    created_at: datetime
    pg: PGPublic | None = None


class TokenResponse(BaseModel):
    """Returned after signup or login."""
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


# --- Auth request schemas ---

class OwnerSignupRequest(BaseModel):
    """Owner creates their account AND their PG in one clean step."""
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=10, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    pg_name: str = Field(..., min_length=2, max_length=120)
    pg_address: str = Field(..., min_length=5, max_length=300)
    join_code_expires_in_days: int | None = Field(default=None, ge=1, le=365)

    @field_validator("name", "pg_name", "pg_address")
    @classmethod
    def check_not_blank(cls, v: str, info) -> str:
        return _clean_text(v, info.field_name.replace("_", " ").title())

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)


class ResidentSignupRequest(BaseModel):
    """Resident signs up using the owner's PG join code."""
    name: str = Field(..., min_length=2, max_length=100)
    room_number: str = Field(..., min_length=1, max_length=30)
    phone: str = Field(..., min_length=10, max_length=20)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    pg_code: str = Field(..., min_length=4, max_length=20)

    @field_validator("name", "room_number", "pg_code")
    @classmethod
    def check_not_blank(cls, v: str, info) -> str:
        return _clean_text(v, info.field_name.replace("_", " ").title())

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)

    @field_validator("pg_code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        return v.strip().upper()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


# --- Owner PG & resident management schemas ---

class PGUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    address: str | None = Field(default=None, min_length=5, max_length=300)

    @field_validator("name", "address")
    @classmethod
    def check_optional_not_blank(cls, v: str | None, info) -> str | None:
        if v is None:
            return None
        return _clean_text(v, info.field_name.title())


class RegenerateCodeRequest(BaseModel):
    """Optional expiry in days; null means the new code never expires."""
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class ResidentActionResponse(BaseModel):
    message: str
    resident: UserOut


# --- Phase 2: Menu, Ratings & Complaints schemas ---

MealType = Literal["breakfast", "lunch", "snacks", "dinner"]
ComplaintCategory = Literal["food_quality", "hygiene", "quantity", "service", "other"]
ComplaintSeverity = Literal["minor", "serious"]
ComplaintStatus = Literal["open", "in_progress", "resolved"]


class MenuSlotIn(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    meal_type: MealType
    items_text: str = Field(default="", max_length=500)

    @field_validator("items_text")
    @classmethod
    def trim_items(cls, v: str) -> str:
        return v.strip()


class MenuSlotOut(BaseModel):
    day_of_week: int
    meal_type: MealType
    items_text: str
    updated_at: datetime | None = None


class WeeklyMenuOut(BaseModel):
    today_date: str
    today_day_of_week: int
    slots: list[MenuSlotOut]


class MenuBulkUpdateRequest(BaseModel):
    slots: list[MenuSlotIn] = Field(..., min_length=1, max_length=28)


class RatingCreateRequest(BaseModel):
    menu_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    meal_type: MealType
    stars: int = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    menu_date: str
    meal_type: MealType
    stars: int
    comment: str | None = None
    created_at: datetime
    resident_id: int
    resident_name: str | None = None
    room_number: str | None = None


class ComplaintCreateRequest(BaseModel):
    category: ComplaintCategory
    severity: ComplaintSeverity = "minor"
    description: str = Field(..., min_length=10, max_length=2000)

    @field_validator("description")
    @classmethod
    def check_description(cls, v: str) -> str:
        return _clean_text(v, "Description")


class ComplaintStatusUpdateRequest(BaseModel):
    status: ComplaintStatus


class ComplaintReplyCreateRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)

    @field_validator("message")
    @classmethod
    def check_message(cls, v: str) -> str:
        return _clean_text(v, "Reply message")


class ComplaintReplyOut(BaseModel):
    id: int
    author_id: int
    author_name: str
    author_role: Literal["owner", "resident"]
    message: str
    created_at: datetime


class ComplaintOut(BaseModel):
    id: int
    pg_id: int
    resident_id: int
    resident_name: str
    room_number: str | None = None
    category: ComplaintCategory
    severity: ComplaintSeverity
    description: str
    status: ComplaintStatus
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    replies: list[ComplaintReplyOut] = []
    escalation: "EscalationStatusOut | None" = None


# --- Phase 3: SUS Survey, Owner Dashboard & Impact schemas ---

class SUSSubmitRequest(BaseModel):
    answers: list[int] = Field(..., min_length=10, max_length=10)

    @field_validator("answers")
    @classmethod
    def check_range(cls, v: list[int]) -> list[int]:
        for val in v:
            if not (1 <= val <= 5):
                raise ValueError("Every SUS answer must be between 1 and 5.")
        return v


class SUSResponseOut(BaseModel):
    id: int
    answers: list[int]
    score: float
    grade: str
    created_at: datetime


class SUSSummaryOut(BaseModel):
    response_count: int
    average_score: float | None = None
    grade: str | None = None


class MealAverageOut(BaseModel):
    meal_type: MealType
    avg_rating: float | None = None
    count: int


class TrendPointOut(BaseModel):
    date: str
    label: str
    avg_rating: float | None = None
    count: int


class RatingDistPointOut(BaseModel):
    stars: int
    count: int


class OwnerDashboardOut(BaseModel):
    overall_avg_rating: float | None = None
    total_ratings: int
    avg_rating_per_meal: list[MealAverageOut]
    trend_14_days: list[TrendPointOut]
    rating_distribution: list[RatingDistPointOut]
    open_complaints: int
    in_progress_complaints: int
    resolved_complaints: int
    avg_resolution_hours: float | None = None
    pending_approvals: int
    avg_sus_score: float | None = None
    sus_response_count: int


class ImpactMetricsOut(BaseModel):
    weekly_active_residents: int
    total_approved_residents: int
    weekly_active_percent: float
    avg_resolution_hours: float | None = None
    resolved_complaints_count: int
    total_complaints_count: int
    avg_sus_score: float | None = None
    sus_response_count: int
    ratings_last_7_days: int


# --- Phase 4: Escalation schemas ---

class EscalationStatusOut(BaseModel):
    eligible: bool
    stage: Literal[
        "not_eligible",
        "ready_for_notice",
        "grace_period",
        "ready_to_escalate",
        "escalated",
    ]
    reasons: list[str] = []
    affected_residents_count: int = 0
    notice_sent_at: datetime | None = None
    grace_period_ends_at: datetime | None = None
    grace_period_remaining_hours: float | None = None
    can_send_notice: bool = False
    can_generate_report: bool = False
    escalated_at: datetime | None = None
    escalation_ticket_number: str | None = None
    medical_warning: str
    fssai_portal_url: str
    fssai_helpline: str


class EscalationReportOut(BaseModel):
    complaint_id: int
    pg_name: str
    pg_address: str
    generated_at: datetime
    affected_residents_count: int
    reasons: list[str]
    report_text: str
    fssai_portal_url: str
    fssai_helpline: str
    medical_warning: str
    disclaimer: str
    escalation_ticket_number: str | None = None


class EscalationTicketRequest(BaseModel):
    ticket_number: str = Field(..., min_length=3, max_length=100)

    @field_validator("ticket_number")
    @classmethod
    def clean_ticket(cls, v: str) -> str:
        return _clean_text(v, "Ticket number")


ComplaintOut.model_rebuild()


