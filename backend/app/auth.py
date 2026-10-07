"""Password hashing, JWT issuance, and role authorization helpers."""

import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from app.models import UserRecord

ROLES = {"Admin", "Engineer", "Viewer"}
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Store a salted scrypt hash so credentials are never persisted as plaintext."""
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Compare a candidate password with its encoded scrypt salt and digest."""
    try:
        algorithm, salt_hex, digest_hex = stored.split("$", maxsplit=2)
        if algorithm != "scrypt":
            return False
        candidate = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1
        )
        return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def jwt_secret() -> str:
    """Require a deployment-provided secret rather than signing with a code default."""
    secret = os.getenv("JWT_SECRET_KEY")
    if not secret or len(secret) < 32:
        raise RuntimeError("JWT_SECRET_KEY must be configured with at least 32 characters")
    return secret


def create_access_token(user: UserRecord) -> str:
    """Issue a short-lived HS256 token containing only the user identity and role."""
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": str(user.id), "role": user.role, "iat": now, "exp": now + timedelta(minutes=30)},
        jwt_secret(),
        algorithm="HS256",
    )


def require_roles(*allowed_roles: str):
    """Build a dependency that authenticates a JWT and enforces the allowed roles."""
    if not set(allowed_roles) <= ROLES:
        raise ValueError("Unknown role in authorization policy")

    def resolve_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    ) -> dict[str, str]:
        if credentials is None:
            raise HTTPException(
                401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
            )
        try:
            claims = jwt.decode(credentials.credentials, jwt_secret(), algorithms=["HS256"])
            UUID(claims["sub"])
        except (InvalidTokenError, KeyError, ValueError, RuntimeError) as exc:
            raise HTTPException(
                401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
            ) from exc
        role = claims.get("role")
        if role not in ROLES:
            raise HTTPException(401, "Token role is invalid")
        if role not in allowed_roles:
            raise HTTPException(403, "Insufficient role")
        return claims

    return resolve_user
