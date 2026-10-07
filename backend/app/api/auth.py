"""Login endpoint for issuing short-lived bearer tokens."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_db_session
from app.auth import create_access_token, verify_password
from app.models import UserRecord
from app.schemas.auth import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: Session = Depends(get_db_session)) -> TokenResponse:
    """Verify credentials and issue a bearer token for an active user."""
    user = session.scalar(select(UserRecord).where(UserRecord.username == payload.username))
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(401, "Invalid username or password")
    return TokenResponse(access_token=create_access_token(user), role=user.role)
