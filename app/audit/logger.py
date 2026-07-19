"""
Audit logging — the piece most gateways bolt on later and most
compliance audits ask for first.

Every request gets one immutable row (SQLite/AuditLog table) plus a
structured JSON line to stdout, so `docker compose logs -f gateway`
gives a live, readable feed during a demo.
"""

import json
import sys
import datetime as dt
from datetime import timezone

from sqlalchemy.orm import Session

from app.models import AuditLog


def write_audit_log(
    db: Session,
    team_name: str,
    key_prefix: str,
    provider: str,
    model: str,
    decision: str,
    pii_entities: list[str],
    injection_score: int,
    injection_flag: bool,
    prompt_preview: str,
    latency_ms: int,
    estimated_cost_usd: float,
) -> None:
    row = AuditLog(
        team_name=team_name,
        key_prefix=key_prefix,
        provider=provider,
        model=model,
        decision=decision,
        pii_entities=json.dumps(pii_entities),
        injection_score=injection_score,
        injection_flag=injection_flag,
        prompt_preview=prompt_preview[:280],
        latency_ms=latency_ms,
        estimated_cost_usd=estimated_cost_usd,
    )
    db.add(row)
    db.commit()

    print(
        json.dumps(
            {
                "ts": dt.datetime.now(timezone.utc).isoformat(),
                "team": team_name,
                "key": key_prefix,
                "provider": provider,
                "model": model,
                "decision": decision,
                "pii_entities": pii_entities,
                "injection_score": injection_score,
                "latency_ms": latency_ms,
                "cost_usd": estimated_cost_usd,
            }
        ),
        file=sys.stdout,
        flush=True,
    )
