from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.rate_limit import PersistentRateLimiter, get_client_ip
from app.db import SessionLocal, get_db
from app.models.tool import Tool


class HealthResponse(BaseModel):
    status: str
    database: str = "connected"


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)):
    """Health check endpoint verifying API and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        return HealthResponse(status="ok", database="connected")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "error", "database": "disconnected"},
        )


# Generous IP limit for keep-alive pings; the daily cap is effectively
# unlimited so scheduled pingers (GitHub Actions, UptimeRobot) are never
# throttled, while a burst from one IP still stops at 30/minute.
keepalive_limiter = PersistentRateLimiter(requests_per_minute=30, daily_cap=100_000)


def _keepalive_rate_limit(request: Request) -> None:
    """IP-based rate limit for /health/keepalive (no authentication).

    Fails open: if the limiter store is unavailable, the request proceeds
    and the endpoint itself reports database state (200 or clean 503)
    instead of leaking a 500 from this dependency.
    """
    db = SessionLocal()
    try:
        try:
            keepalive_limiter.check(db, f"keepalive:ip:{get_client_ip(request)}")
        except HTTPException:
            raise
        except Exception:
            pass
    finally:
        db.close()


@router.get(
    "/health/keepalive",
    response_model=HealthResponse,
    dependencies=[Depends(_keepalive_rate_limit)],
)
def get_keepalive(db: Session = Depends(get_db)):
    """Keep-alive probe: wakes the service and runs one cheap real read.

    Selects a single tool id (indexed, LIMIT 1) so Supabase sees regular
    table activity; the row itself is never returned. Tolerates an empty
    tools table. Failure details are never exposed.
    """
    try:
        db.execute(select(Tool.id).limit(1)).first()
        return HealthResponse(status="ok", database="connected")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "error", "database": "disconnected"},
        )
