"""
FastAPI authentication & Role-Based Access Control (RBAC) dependencies.

Attach these dependencies to every protected route:
- get_current_user: any logged-in user (even pending/rejected/removed — used for /auth/me).
- require_approved_user: any logged-in user whose status == 'active'.
- require_owner: active owner only (also guarantees pg_id scoping).
- require_active_resident: active resident only.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import User
from app.security import InvalidTokenError, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate the Bearer JWT and return the corresponding User row."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", ""))
    except (InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired or is invalid. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = (
        db.query(User)
        .options(joinedload(User.pg))
        .filter(User.id == user_id)
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_approved_user(current_user: User = Depends(get_current_user)) -> User:
    """Block pending, rejected, or removed accounts from accessing app features."""
    if current_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your account status is '{current_user.status}'. Only approved accounts can access this resource.",
        )
    return current_user


def require_owner(current_user: User = Depends(require_approved_user)) -> User:
    """Allow only active PG owners."""
    if current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only PG owners can access this resource.",
        )
    return current_user


def require_active_resident(current_user: User = Depends(require_approved_user)) -> User:
    """Allow only active (owner-approved) residents."""
    if current_user.role != "resident":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only approved residents can access this resource.",
        )
    return current_user
