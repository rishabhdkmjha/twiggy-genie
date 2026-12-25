from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.security.tokens import parse_bearer, user_from_token


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    return user_from_token(db, parse_bearer(authorization))
