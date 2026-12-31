"""
System Usability Scale (SUS) survey routes (Brooke, 1996).

Scoring formula (0–100):
- For odd-numbered items (1, 3, 5, 7, 9): subtract 1 from the user's response (1–5).
- For even-numbered items (2, 4, 6, 8, 10): subtract the user's response from 5.
- Sum all 10 adjusted values and multiply by 2.5.
"""

import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_active_resident, require_approved_user, require_owner
from app.models import SUSSurvey, User
from app.schemas import SUSResponseOut, SUSSubmitRequest, SUSSummaryOut

router = APIRouter(prefix="/api/sus", tags=["SUS Survey"])

# Standard 10 SUS questions (exact canonical wording)
SUS_QUESTIONS = [
    {"id": 1, "text": "I think that I would like to use this system frequently."},
    {"id": 2, "text": "I found the system unnecessarily complex."},
    {"id": 3, "text": "I thought the system was easy to use."},
    {"id": 4, "text": "I think that I would need the support of a technical person to be able to use this system."},
    {"id": 5, "text": "I found the various functions in this system were well integrated."},
    {"id": 6, "text": "I thought there was too much inconsistency in this system."},
    {"id": 7, "text": "I would imagine that most people would learn to use this system very quickly."},
    {"id": 8, "text": "I found the system very cumbersome to use."},
    {"id": 9, "text": "I felt very confident using the system."},
    {"id": 10, "text": "I needed to learn a lot of things before I could get going with this system."},
]


def calculate_sus_score(answers: list[int]) -> float:
    """Compute the standard SUS score (0.0 to 100.0) from 10 ratings (1–5)."""
    if len(answers) != 10:
        raise ValueError("SUS requires exactly 10 answers.")
    total = 0
    for index, value in enumerate(answers):
        if index % 2 == 0:
            # 0-indexed even == odd question number (1, 3, 5, 7, 9)
            total += value - 1
        else:
            # 0-indexed odd == even question number (2, 4, 6, 8, 10)
            total += 5 - value
    return round(total * 2.5, 1)


def sus_grade(score: float) -> str:
    """Friendly usability label based on standard SUS adjective benchmarks."""
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "OK"
    return "Needs Improvement"


@router.get("/questions")
def get_sus_questions(_user: User = Depends(require_approved_user)):
    """Return the standard 10 SUS questions on a 1–5 Likert scale."""
    return {
        "scale_min": 1,
        "scale_max": 5,
        "scale_labels": {
            "1": "Strongly Disagree",
            "2": "Disagree",
            "3": "Neutral",
            "4": "Agree",
            "5": "Strongly Agree",
        },
        "questions": SUS_QUESTIONS,
    }


@router.post("", response_model=SUSResponseOut, status_code=status.HTTP_201_CREATED)
def submit_sus_survey(
    payload: SUSSubmitRequest,
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """Resident submits their 10-question SUS survey and gets the calculated score."""
    existing = (
        db.query(SUSSurvey.id).filter(SUSSurvey.resident_id == resident.id).first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted the SUS survey. Thank you for your feedback!",
        )

    score = calculate_sus_score(payload.answers)
    survey = SUSSurvey(
        pg_id=resident.pg_id,
        resident_id=resident.id,
        answers_json=json.dumps(payload.answers),
        score=score,
    )
    db.add(survey)
    db.commit()
    db.refresh(survey)

    return SUSResponseOut(
        id=survey.id,
        answers=payload.answers,
        score=survey.score,
        grade=sus_grade(survey.score),
        created_at=survey.created_at,
    )


@router.get("/mine", response_model=SUSResponseOut | None)
def get_my_sus_survey(
    resident: User = Depends(require_active_resident),
    db: Session = Depends(get_db),
):
    """Return the signed-in resident's SUS submission (or null if not submitted yet)."""
    survey = (
        db.query(SUSSurvey)
        .filter(SUSSurvey.resident_id == resident.id)
        .order_by(SUSSurvey.created_at.desc())
        .first()
    )
    if survey is None:
        return None
    return SUSResponseOut(
        id=survey.id,
        answers=json.loads(survey.answers_json),
        score=survey.score,
        grade=sus_grade(survey.score),
        created_at=survey.created_at,
    )


@router.get("/summary", response_model=SUSSummaryOut)
def get_sus_summary(
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    """Owner views the average SUS score for their PG."""
    rows = db.query(SUSSurvey.score).filter(SUSSurvey.pg_id == owner.pg_id).all()
    if not rows:
        return SUSSummaryOut(response_count=0, average_score=None, grade=None)
    scores = [r[0] for r in rows]
    avg = round(sum(scores) / len(scores), 1)
    return SUSSummaryOut(
        response_count=len(scores),
        average_score=avg,
        grade=sus_grade(avg),
    )
