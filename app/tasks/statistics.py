import logging
import uuid
from datetime import UTC, datetime

from app.core.celery import celery_app
from app.core.database import SessionLocal
from app.models.entities import JobStatus, StatisticsJob
from app.services.statistics import StatisticsService

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.statistics.calculate_statistics")  # type: ignore[misc]
def calculate_statistics(job_id: str) -> None:
    identifier = uuid.UUID(job_id)
    try:
        with SessionLocal() as db:
            StatisticsService(db).calculate(identifier)
    except Exception as exc:
        logger.exception("statistics_job_failed", extra={"job_id": job_id})
        with SessionLocal() as db:
            job = db.get(StatisticsJob, identifier)
            if job:
                job.status = JobStatus.FAILED
                job.error_message = str(exc)[:2000]
                job.finished_at = datetime.now(UTC)
                db.commit()
        raise
