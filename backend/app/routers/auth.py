"""
Authentication routes:
- POST /api/auth/owner/signup     : Owner registers + creates their PG + gets PG code
- POST /api/auth/resident/signup  : Resident registers with PG code (starts 'pending')
- POST /api/auth/login            : Login with rate limiting, returns short-lived JWT
- GET  /api/auth/me               : Returns current user + PG summary + status
"""

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.models import PG, User
from app.rate_limit import login_rate_limiter
from app.schemas import (
    LoginRequest,
    OwnerSignupRequest,
    ResidentSignupRequest,
    TokenResponse,
    UserOut,
)
from app.security import (
    create_access_token,
    ensure_utc,
    generate_pg_code,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def _unique_pg_code(db: Session) -> str:
    """Generate a PG join code guaranteed not to collide with an existing PG."""
    for _ in range(20):
        code = generate_pg_code()
        exists = db.query(PG.id).filter(PG.join_code == code).first()
        if not exists:
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique PG code. Please try again.",
    )


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        first_ip = forwarded_for.split(",", 1)[0].strip()
        if first_ip:
            return first_ip
    return request.client.host if request.client else "unknown"


@router.post(
    "/owner/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def owner_signup(payload: OwnerSignupRequest, db: Session = Depends(get_db)):
    """Register a new PG owner and create their PG with a unique join code."""
    normalized_email = payload.email.lower()
    if db.query(User.id).filter(User.email == normalized_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Try signing in instead.",
        )

    expires_at = None
    if payload.join_code_expires_in_days is not None:
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=payload.join_code_expires_in_days
        )

    # Create PG and owner inside one transaction so we never leave half-created rows
    pg = PG(
        name=payload.pg_name,
        address=payload.pg_address,
        join_code=_unique_pg_code(db),
        join_code_expires_at=expires_at,
    )
    db.add(pg)
    db.flush()  # assigns pg.id without committing yet

    owner = User(
        pg_id=pg.id,
        name=payload.name,
        email=normalized_email,
        phone=payload.phone,
        room_number=None,
        password_hash=hash_password(payload.password),
        role="owner",
        status="active",
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    owner.pg = pg

    settings = get_settings()
    token = create_access_token(owner.id, owner.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(owner),
    )


@router.post(
    "/resident/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def resident_signup(payload: ResidentSignupRequest, db: Session = Depends(get_db)):
    """
    Register a new resident using a valid, non-expired PG join code.
    The account starts in 'pending' status until the owner approves it.
    """
    normalized_email = payload.email.lower()
    if db.query(User.id).filter(User.email == normalized_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Try signing in instead.",
        )

    pg = db.query(PG).filter(PG.join_code == payload.pg_code).first()
    if pg is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PG code. Please double-check the code with your mess owner.",
        )

    expires_at = ensure_utc(pg.join_code_expires_at)
    if expires_at is not None and expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This PG code has expired. Please ask your mess owner for a new code.",
        )

    resident = User(
        pg_id=pg.id,
        name=payload.name,
        email=normalized_email,
        phone=payload.phone,
        room_number=payload.room_number,
        password_hash=hash_password(payload.password),
        role="resident",
        status="pending",
    )
    db.add(resident)
    db.commit()
    db.refresh(resident)
    resident.pg = pg

    settings = get_settings()
    token = create_access_token(resident.id, resident.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(resident),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Authenticate an owner or resident with login rate limiting."""
    client_ip = _client_ip(request)
    normalized_email = payload.email.lower()

    blocked, retry_after = login_rate_limiter.is_blocked(client_ip, normalized_email)
    if blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = (
        db.query(User)
        .options(joinedload(User.pg))
        .filter(User.email == normalized_email)
        .first()
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        login_rate_limiter.record_failure(client_ip, normalized_email)
        # Generic error avoids leaking whether an email exists in the system
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    login_rate_limiter.reset(client_ip, normalized_email)
    settings = get_settings()
    token = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """
    Return the currently signed-in user's profile and status.
    Intentionally accessible to pending/rejected/removed users so the app
    can display the right status screen.
    """
    return UserOut.model_validate(current_user)
