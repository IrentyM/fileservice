import logging
import uuid
from datetime import UTC, datetime

import httpx
from celery import Task
from redis import Redis

from app.clients.source_api import SourceAPIClient, SourceAPIRetryableError
from app.core.celery import celery_app
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.entities import DownloadJob, JobStatus
from app.services.downloads import DownloadService
from app.services.locks import RedisLock

logger = logging.getLogger(__name__)


@celery_app.task(  # type: ignore[misc]
    bind=True,
    name="app.tasks.downloads.download_catalog",
)
def download_catalog(self: Task, job_id: str) -> None:
    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url)
    lock = RedisLock(redis_client, "fileservice:download-lock", settings.download_lock_ttl_seconds)
    if not lock.acquire():
        raise self.retry(countdown=5, max_retries=20)

    identifier = uuid.UUID(job_id)
    try:
        with (
            SessionLocal() as db,
            SourceAPIClient(
                settings.source_api_url,
                settings.source_candidate_id,
                settings.source_request_interval_seconds,
            ) as client,
        ):
            service = DownloadService(db, settings, client)
            service.process_catalog(identifier)
    except SourceAPIRetryableError as exc:
        with SessionLocal() as db:
            job = db.get(DownloadJob, identifier)
            if job:
                job.status = JobStatus.RETRYING
                job.retry_after_seconds = exc.retry_after
                db.commit()
        raise self.retry(exc=exc, countdown=exc.retry_after, max_retries=100) from exc
    except httpx.TransportError as exc:
        countdown = min(2 ** (self.request.retries + 1), 60)
        with SessionLocal() as db:
            job = db.get(DownloadJob, identifier)
            if job:
                job.status = JobStatus.RETRYING
                job.retry_after_seconds = countdown
                db.commit()
        raise self.retry(exc=exc, countdown=countdown, max_retries=8) from exc
    except Exception as exc:
        logger.exception("download_job_failed", extra={"job_id": job_id})
        with SessionLocal() as db:
            job = db.get(DownloadJob, identifier)
            if job:
                job.status = JobStatus.FAILED
                job.error_message = str(exc)[:2000]
                job.finished_at = datetime.now(UTC)
                db.commit()
        raise
    finally:
        lock.release()
        redis_client.close()  # type: ignore[no-untyped-call]
