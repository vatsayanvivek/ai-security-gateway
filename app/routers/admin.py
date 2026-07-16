"""
Admin surface — key issuance and the audit trail. Everything here
requires an admin virtual key (see require_admin dependency), which
is itself just a VirtualKey row with is_admin=True.
"""

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import require_admin
from app.models import AuditLog, VirtualKey
from app.schemas import CreateKeyRequest, CreateKeyResponse
from app.security.auth import create_virtual_key

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/keys", response_model=CreateKeyResponse)
def issue_key(
    body: CreateKeyRequest,
    db: Session = Depends(get_db),
    _admin: VirtualKey = Depends(require_admin),
):
    raw_key, record = create_virtual_key(
        db,
        team_name=body.team_name,
        rate_limit_rpm=body.rate_limit_rpm or settings.default_rate_limit_rpm,
        budget_limit_usd=body.budget_limit_usd or settings.default_budget_usd,
        is_admin=body.is_admin,
    )
    return CreateKeyResponse(
        api_key=raw_key,
        key_prefix=record.key_prefix,
        team_name=record.team_name,
        rate_limit_rpm=record.rate_limit_rpm,
        budget_limit_usd=record.budget_limit_usd,
    )


@router.get("/keys")
def list_keys(
    db: Session = Depends(get_db),
    _admin: VirtualKey = Depends(require_admin),
):
    keys = db.query(VirtualKey).all()
    return [
        {
            "key_prefix": k.key_prefix,
            "team_name": k.team_name,
            "is_admin": k.is_admin,
            "active": k.active,
            "rate_limit_rpm": k.rate_limit_rpm,
            "budget_limit_usd": k.budget_limit_usd,
            "budget_used_usd": round(k.budget_used_usd, 4),
        }
        for k in keys
    ]


@router.get("/audit-log")
def get_audit_log(
    limit: int = 50,
    team_name: str | None = None,
    decision: str | None = None,
    db: Session = Depends(get_db),
    _admin: VirtualKey = Depends(require_admin),
):
    q = db.query(AuditLog)
    if team_name:
        q = q.filter(AuditLog.team_name == team_name)
    if decision:
        q = q.filter(AuditLog.decision == decision)
    rows = q.order_by(AuditLog.id.desc()).limit(limit).all()

    return [
        {
            "timestamp": r.timestamp.isoformat(),
            "team_name": r.team_name,
            "key_prefix": r.key_prefix,
            "provider": r.provider,
            "model": r.model,
            "decision": r.decision,
            "pii_entities": json.loads(r.pii_entities or "[]"),
            "injection_score": r.injection_score,
            "prompt_preview": r.prompt_preview,
            "latency_ms": r.latency_ms,
            "estimated_cost_usd": r.estimated_cost_usd,
        }
        for r in rows
    ]


@router.get("/usage/{team_name}")
def get_usage(
    team_name: str,
    db: Session = Depends(get_db),
    _admin: VirtualKey = Depends(require_admin),
):
    keys = db.query(VirtualKey).filter(VirtualKey.team_name == team_name).all()
    if not keys:
        return {"team_name": team_name, "found": False}

    total_used = sum(k.budget_used_usd for k in keys)
    total_limit = sum(k.budget_limit_usd for k in keys)
    request_count = db.query(AuditLog).filter(AuditLog.team_name == team_name).count()
    blocked_count = db.query(AuditLog).filter(
        AuditLog.team_name == team_name, AuditLog.decision == "BLOCKED"
    ).count()

    return {
        "team_name": team_name,
        "budget_used_usd": round(total_used, 4),
        "budget_limit_usd": round(total_limit, 4),
        "total_requests": request_count,
        "blocked_requests": blocked_count,
    }
