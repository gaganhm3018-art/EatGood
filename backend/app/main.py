"""
EatGood FastAPI application entry point.

Run locally from the backend/ directory with:
    uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routers import (
    analytics,
    auth,
    complaints,
    demo,
    escalation,
    menu,
    owner,
    ratings,
    sus,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create database tables automatically on startup (idempotent)."""
    init_db()
    yield


settings = get_settings()

app = FastAPI(
    title="EatGood API",
    description="PG / hostel mess feedback, analytics, and food safety escalation API.",
    version="0.1.0",
    lifespan=lifespan,
)

# Keep the deployed frontend and local Vite origin available alongside any
# explicitly configured custom frontend origin.
trusted_origins = list(
    dict.fromkeys(
        (
            settings.frontend_url,
            "https://frontend-eight-khaki-27.vercel.app",
            "http://localhost:5173",
        )
    )
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=trusted_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Register feature routers
app.include_router(auth.router)
app.include_router(owner.router)
app.include_router(menu.router)
app.include_router(ratings.router)
app.include_router(complaints.router)
app.include_router(escalation.router)
app.include_router(sus.router)
app.include_router(analytics.router)
app.include_router(demo.router)


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    """Health endpoint for Vercel, uptime checks, and quick deployment verification."""
    return {
        "status": "ok",
        "app": "EatGood",
        "demo_mode": settings.demo_mode,
        "photo_upload_enabled": False,
    }
