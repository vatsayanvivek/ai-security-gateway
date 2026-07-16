from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import VirtualKey
from app.security.auth import resolve_key


def get_current_key(
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
) -> VirtualKey:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or malformed Authorization header. Expected: Bearer sk-gw-...")

    raw_key = authorization.removeprefix("Bearer ").strip()
    key = resolve_key(db, raw_key)
    if key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or inactive API key")
    return key


def require_admin(key: VirtualKey = Depends(get_current_key)) -> VirtualKey:
    if not key.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This endpoint requires an admin key")
    return key
