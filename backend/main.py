"""
Vercel Python serverless entrypoint for the EatGood FastAPI backend.

Vercel automatically detects `backend/main.py` and serves the ASGI `app` object.
Local development also continues to work with:
    uvicorn main:app --reload
or:
    uvicorn app.main:app --reload
"""

from app.main import app  # noqa: F401
