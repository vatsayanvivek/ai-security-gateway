"""
SQLAlchemy models.

VirtualKey  — a scoped credential issued to a team/app. Clients never see
              or use raw provider (Bedrock/Ollama/etc.) credentials.
AuditLog    — one immutable row per request: what was checked, what was
              blocked or redacted, which provider handled it, and cost.
"""

import datetime as dt
from datetime import timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text

from app.database import Base


class VirtualKey(Base):
    __tablename__ = "virtual_keys"

    id = Column(Integer, primary_key=True, index=True)
    key_hash = Column(String, unique=True, index=True, nullable=False)
    key_prefix = Column(String, index=True, nullable=False)  # first 12 chars, safe to log
    team_name = Column(String, index=True, nullable=False)
    is_admin = Column(Boolean, default=False)
    active = Column(Boolean, default=True)

    rate_limit_rpm = Column(Integer, default=30)
    budget_limit_usd = Column(Float, default=5.00)
    budget_used_usd = Column(Float, default=0.0)

    created_at = Column(DateTime, default=lambda: dt.datetime.now(timezone.utc))


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=lambda: dt.datetime.now(timezone.utc), index=True)

    team_name = Column(String, index=True)
    key_prefix = Column(String)

    provider = Column(String)
    model = Column(String)

    decision = Column(String)  # ALLOWED | REDACTED | BLOCKED | RATE_LIMITED | BUDGET_EXCEEDED
    pii_entities = Column(Text)      # JSON-encoded list, e.g. ["EMAIL","SSN"]
    injection_score = Column(Integer, default=0)
    injection_flag = Column(Boolean, default=False)

    prompt_preview = Column(Text)    # truncated, post-redaction preview only
    latency_ms = Column(Integer, default=0)
    estimated_cost_usd = Column(Float, default=0.0)
