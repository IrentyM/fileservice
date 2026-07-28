from fastapi import APIRouter, HTTPException
from redis import Redis
from sqlalchemy import text

from app.api.dependencies import DbSession
from app.core.celery import celery_app
from app.core.config import get_settings

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", include_in_schema=False)
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", include_in_schema=False)
def ready(db: DbSession) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
        client = Redis.from_url(get_settings().redis_url)
        client.ping()
        client.close()  # type: ignore[no-untyped-call]
        with celery_app.connection_for_read() as connection:
            connection.ensure_connection(max_retries=1, timeout=2)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Dependencies are not ready") from exc
    return {"status": "ready"}
