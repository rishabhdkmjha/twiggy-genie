"""Opaque bearer tokens. Only the SHA-256 digest is stored, so a DB leak exposes no usable token."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AuthError
from app.models import AuthToken, User, utcnow


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Session, user: User, ttl_days: int) -> str:
    raw = "tg_" + secrets.token_urlsafe(32)
    db.add(AuthToken(user_id=user.id, token_hash=_digest(raw),
                     expires_at=utcnow() + timedelta(days=ttl_days)))
    db.flush()
    return raw


def user_from_token(db: Session, raw: str | None) -> User:
    if not raw:
        raise AuthError("UNAUTHENTICATED", "Missing bearer token")
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == _digest(raw)))
    if row is None or row.revoked:
        raise AuthError("INVALID_TOKEN", "Invalid token")
    exp = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        raise AuthError("TOKEN_EXPIRED", "Token expired")
    user = db.get(User, row.user_id)
    if user is None:
        raise AuthError("INVALID_TOKEN", "Invalid token")
    return user


def parse_bearer(header: str | None) -> str | None:
    if not header:
        return None
    parts = header.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def revoke_token(db: Session, raw: str) -> None:
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == _digest(raw)))
    if row:
        row.revoked = True
