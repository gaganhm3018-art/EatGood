"""
Demo-mode routes:
- GET  /api/demo/status : Returns whether demo mode is enabled (+ demo login info)
- POST /api/demo/reset  : Resets & re-seeds the demo PG (ONLY when DEMO_MODE=true)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.seed import (
    DEMO_OWNER_EMAIL,
    DEMO_OWNER_PASSWORD,
    DEMO_PG_CODE,
    DEMO_RESIDENT_EMAIL,
    DEMO_RESIDENT_PASSWORD,
    seed_demo_data,
)

router = APIRouter(prefix="/api/demo", tags=["Demo"])


@router.get("/status")
def get_demo_status():
    """Let the login page know whether to show demo credentials and reset button."""
    settings = get_settings()
    if not settings.demo_mode:
        return {"demo_mode": False}
    return {
        "demo_mode": True,
        "pg_code": DEMO_PG_CODE,
        "owner": {"email": DEMO_OWNER_EMAIL, "password": DEMO_OWNER_PASSWORD},
        "resident": {"email": DEMO_RESIDENT_EMAIL, "password": DEMO_RESIDENT_PASSWORD},
    }


@router.post("/reset")
def reset_demo_data(db: Session = Depends(get_db)):
    """Reset the demo PG back to clean sample data. Disabled when DEMO_MODE=false."""
    settings = get_settings()
    if not settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo reset is disabled when DEMO_MODE is false.",
        )
    summary = seed_demo_data(db, reset=True)
    return {"message": "Demo data has been reset to defaults.", "summary": summary}
