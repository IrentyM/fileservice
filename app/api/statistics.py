import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import DbSession
from app.models.entities import StatisticsJob
from app.schemas.api import StatisticsJobResponse, StatisticsRequest
from app.tasks.statistics import calculate_statistics

router = APIRouter(prefix="/statistics-jobs", tags=["statistics jobs"])


@router.post("", response_model=StatisticsJobResponse, status_code=status.HTTP_202_ACCEPTED)
def create_statistics_job(payload: StatisticsRequest, db: DbSession) -> StatisticsJob:
    job = StatisticsJob(
        selection={
            "selection_mode": payload.selection_mode.value,
            "file_ids": [str(value) for value in payload.file_ids],
            "excluded_ids": [str(value) for value in payload.excluded_ids],
        }
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    result = calculate_statistics.delay(str(job.id))
    job.celery_task_id = result.id
    db.commit()
    return job


@router.get("/{job_id}", response_model=StatisticsJobResponse)
def get_statistics_job(job_id: uuid.UUID, db: DbSession) -> StatisticsJob:
    job = db.get(StatisticsJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Statistics job not found")
    return job
