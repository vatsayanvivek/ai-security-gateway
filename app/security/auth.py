"""
Virtual API key management.

Clients authenticate to the gateway with a scoped virtual key
(sk-gw-...). The gateway is the only thing holding real provider
credentials (AWS creds, Ollama endpoint, etc.) — those never reach
client code. This is the same pattern as Kong/virtual-key gateways,
reimplemented from scratch here.
"""

import hashlib
import secrets

from sqlalchemy.orm import Session

from app.models import VirtualKey

KEY_PREFIX = "sk-gw-"


def generate_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def create_virtual_key(
    db: Session,
    team_name: str,
    rate_limit_rpm: int,
    budget_limit_usd: float,
    is_admin: bool = False,
) -> tuple[str, VirtualKey]:
    raw_key = generate_key()
    record = VirtualKey(
        key_hash=hash_key(raw_key),
        key_prefix=raw_key[:12],
        team_name=team_name,
        rate_limit_rpm=rate_limit_rpm,
        budget_limit_usd=budget_limit_usd,
        is_admin=is_admin,
        active=True,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return raw_key, record


def resolve_key(db: Session, raw_key: str) -> VirtualKey | None:
    if not raw_key or not raw_key.startswith(KEY_PREFIX):
        return None
    record = db.query(VirtualKey).filter(VirtualKey.key_hash == hash_key(raw_key)).first()
    if record and record.active:
        return record
    return None
