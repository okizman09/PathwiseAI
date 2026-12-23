"""Health endpoint tests (Slice 0)."""


def test_health_root(client):
    """GET /health returns 200 and status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ok"


def test_health_v1(client):
    """GET /api/v1/health also returns 200 (dual-prefix mount)."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json().get("status") == "ok"


# ── Keep-alive endpoint (K1) ────────────────────────────────────────────────


def test_keepalive_success(client):
    """GET /health/keepalive returns ok/connected with no auth header."""
    response = client.get("/health/keepalive")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_keepalive_v1_success(client):
    """GET /api/v1/health/keepalive also works (dual-prefix mount)."""
    response = client.get("/api/v1/health/keepalive")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_keepalive_no_row_data(client):
    """Response never contains data from the row that was read."""
    from app.db import SessionLocal
    from app.models.tool import Tool

    db = SessionLocal()
    try:
        marker = Tool(name="KEEPALIVE_MARKER_TOOL", url="https://example.com")
        db.add(marker)
        db.commit()
        marker_id = marker.id
    finally:
        db.close()

    response = client.get("/health/keepalive")
    assert response.status_code == 200
    assert set(response.json().keys()) == {"status", "database"}
    assert "KEEPALIVE_MARKER_TOOL" not in response.text
    assert str(marker_id) not in response.text.replace("200", "")


def test_keepalive_empty_tools_table():
    """Endpoint tolerates a tools table with no rows (direct call)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db import Base
    from app.models.tool import Tool  # noqa: F401  (registers the table)
    from app.routers.health import get_keepalive

    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine, tables=[Tool.__table__])
    session = sessionmaker(bind=engine)()
    try:
        result = get_keepalive(db=session)
        assert result.status == "ok"
        assert result.database == "connected"
    finally:
        session.close()
        engine.dispose()


def test_keepalive_db_failure_returns_503_without_details(client):
    """Database failure returns 503 with no error details or row data."""
    from app.db import get_db
    from app.main import app

    class FailingSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError("boom postgres://secret-host:5432/db password=hunter2")

    def failing_get_db():
        yield FailingSession()

    app.dependency_overrides[get_db] = failing_get_db
    try:
        response = client.get("/health/keepalive")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "disconnected"}
    assert "hunter2" not in response.text
    assert "secret-host" not in response.text
    assert "boom" not in response.text


def test_keepalive_limiter_failure_fails_open(client, monkeypatch):
    """If the rate-limit store fails, the endpoint still answers (no 500)."""
    import app.routers.health as health_module

    def broken_check(db, key):
        raise RuntimeError("limiter store unavailable")

    monkeypatch.setattr(health_module.keepalive_limiter, "check", broken_check)
    response = client.get("/health/keepalive")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_keepalive_rate_limit(client):
    """More than 30 requests/minute from one IP returns 429."""
    statuses = [client.get("/health/keepalive").status_code for _ in range(35)]
    assert 429 in statuses
