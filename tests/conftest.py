import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.security.auth import create_virtual_key


@pytest.fixture()
def db_sessionmaker():
    # In-memory SQLite with StaticPool so every connection in this test
    # shares the same DB (default in-memory SQLite is per-connection,
    # which would make each request see an empty database). Avoids
    # filesystem-dependent temp-file behavior entirely.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal


@pytest.fixture()
def client(db_sessionmaker):
    def override_get_db():
        db = db_sessionmaker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_key(db_sessionmaker, client):
    """
    App startup bootstraps its own admin key against the *real* DB.
    Tests use an isolated in-memory/tmp DB instead, so we mint an
    admin key directly against the same session the overridden
    get_db dependency uses.
    """
    db = db_sessionmaker()
    try:
        raw_key, _ = create_virtual_key(
            db, team_name="admin", rate_limit_rpm=1000, budget_limit_usd=1000, is_admin=True
        )
        return raw_key
    finally:
        db.close()
