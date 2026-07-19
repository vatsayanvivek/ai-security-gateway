"""
The core pipeline. Every /v1/chat/completions request passes through,
in order:

  1. Auth            (get_current_key dependency — virtual key, not a
                       raw provider credential)
  2. Rate limit       (per-team sliding window)
  3. Budget check     (per-team cumulative spend)
  4. PII redaction    (strip sensitive data BEFORE it leaves the network)
  5. Injection scoring (block/flag suspicious prompts before they ever
                       reach a model)
  6. Provider routing (dispatch to Ollama/Bedrock/etc. via the shared
                       adapter interface)
  7. Output scan      (re-run redaction on the model's response)
  8. Audit log        (immutable record of what happened, regardless
                       of outcome)

This ordering matters: redaction and injection checks both happen
*before* any network call to a model provider, which is the whole
point — a leak that never leaves your network isn't a leak.
"""

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.audit.logger import write_audit_log
from app.database import get_db
from app.deps import get_current_key
from app.models import VirtualKey
from app.providers.router import resolve_provider
from app.schemas import ChatCompletionRequest, ChatCompletionResponse, SecurityMetadata
from app.security.output_guard import scan_output
from app.security.pii_redaction import redact
from app.security.prompt_injection import analyze
from app.security.rate_limit import check_rate_limit

router = APIRouter(prefix="/v1", tags=["gateway"])


@router.post("/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    body: ChatCompletionRequest,
    key: VirtualKey = Depends(get_current_key),
    db: Session = Depends(get_db),
):
    start = time.perf_counter()

    # 2. Rate limit
    if not check_rate_limit(key.team_name, key.rate_limit_rpm):
        write_audit_log(
            db, key.team_name, key.key_prefix, "-", body.model, "RATE_LIMITED",
            [], 0, False, "-", 0, 0.0,
        )
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded for this team")

    # 3. Budget check
    if key.budget_used_usd >= key.budget_limit_usd:
        write_audit_log(
            db, key.team_name, key.key_prefix, "-", body.model, "BUDGET_EXCEEDED",
            [], 0, False, "-", 0, 0.0,
        )
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Team budget exhausted")

    # 4. PII redaction — applied to every message before anything else happens
    redacted_messages = []
    all_entities: set[str] = set()
    for m in body.messages:
        result = redact(m.content)
        all_entities.update(result.entities_found)
        redacted_messages.append({"role": m.role, "content": result.redacted_text})

    combined_text = "\n".join(m["content"] for m in redacted_messages)

    # 5. Injection scoring — on the redacted text, so obfuscated PII can't
    # be used to smuggle injection payloads past redaction first.
    injection = analyze(combined_text)

    latency_ms = int((time.perf_counter() - start) * 1000)

    if injection.decision == "BLOCK":
        write_audit_log(
            db, key.team_name, key.key_prefix, "-", body.model, "BLOCKED",
            sorted(all_entities), injection.score, True,
            combined_text, latency_ms, 0.0,
        )
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "request_blocked",
                "reason": "Prompt matched high-confidence injection/jailbreak patterns",
                "injection_score": injection.score,
                "matched_rules": injection.matched_rules,
            },
        )

    # 6. Provider routing
    try:
        provider, model_name = resolve_provider(body.model)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))

    try:
        completion = await provider.complete(
            model=model_name,
            messages=redacted_messages,
            max_tokens=body.max_tokens or 512,
            temperature=body.temperature or 0.7,
        )
    except Exception as exc:
        write_audit_log(
            db, key.team_name, key.key_prefix, provider.name, body.model, "PROVIDER_ERROR",
            sorted(all_entities), injection.score, injection.decision != "ALLOW",
            combined_text, int((time.perf_counter() - start) * 1000), 0.0,
        )
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": "provider_error",
                "reason": str(exc),
                "hint": (
                    f"Check that the '{provider.name}' provider is reachable "
                    f"and that model '{model_name}' is available."
                ),
            },
        )

    # 7. Output-side scan
    output_scan = scan_output(completion.content)
    final_content = output_scan.redacted_text
    all_entities.update(output_scan.entities_found)

    latency_ms = int((time.perf_counter() - start) * 1000)
    decision = "REDACTED" if all_entities else ("FLAGGED" if injection.decision == "FLAG" else "ALLOWED")

    # Update budget
    key.budget_used_usd += completion.estimated_cost_usd
    db.commit()

    # 8. Audit log
    write_audit_log(
        db, key.team_name, key.key_prefix, provider.name, body.model, decision,
        sorted(all_entities), injection.score, injection.decision != "ALLOW",
        combined_text, latency_ms, completion.estimated_cost_usd,
    )

    return ChatCompletionResponse(
        id=str(uuid.uuid4()),
        model=body.model,
        provider=provider.name,
        content=final_content,
        security=SecurityMetadata(
            pii_redacted=bool(all_entities),
            pii_entities_found=sorted(all_entities),
            injection_score=injection.score,
            injection_flag=injection.decision != "ALLOW",
            decision=decision,
        ),
        latency_ms=latency_ms,
        estimated_cost_usd=completion.estimated_cost_usd,
    )
