"""
Entrypoint. On startup: create tables, and bootstrap a single admin
virtual key if none exists yet (printed once to the console — this is
what you use to create team keys via /admin/keys).
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import VirtualKey
from app.routers import admin, gateway
from app.security.auth import create_virtual_key, hash_key


def _bootstrap_admin_key() -> None:
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    try:
        existing_admin = db.query(VirtualKey).filter(VirtualKey.is_admin == True).first()  # noqa: E712
        if existing_admin is None:
            if settings.admin_master_key:
                record = VirtualKey(
                    key_hash=hash_key(settings.admin_master_key),
                    key_prefix=settings.admin_master_key[:12],
                    team_name="admin",
                    is_admin=True,
                    active=True,
                    rate_limit_rpm=1000,
                    budget_limit_usd=1_000_000,
                )
                db.add(record)
                db.commit()
                print("\n[gateway] Using ADMIN_MASTER_KEY from environment.\n")
            else:
                raw_key, _ = create_virtual_key(
                    db, team_name="admin", rate_limit_rpm=1000,
                    budget_limit_usd=1_000_000, is_admin=True,
                )
                print(
                    "\n"
                    "==================================================================\n"
                    " No admin key configured — generated one for this session:\n"
                    f"   ADMIN KEY: {raw_key}\n"
                    " Save it now. Use it to create team keys via POST /admin/keys.\n"
                    "==================================================================\n"
                )
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _bootstrap_admin_key()
    yield


app = FastAPI(
    title="AI Security Gateway",
    description=(
        "A reference/portfolio implementation of a security control point "
        "for LLM traffic: virtual API keys, PII redaction, prompt-injection "
        "scoring, multi-provider routing, and an immutable audit trail — "
        "sitting in front of Bedrock, local Ollama models, or any other "
        "provider. Not affiliated with any employer; built as an independent "
        "open-source reference architecture."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(gateway.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-security-gateway"}
