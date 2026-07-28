import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import DbSession
from app.models.entities import DownloadJob, JobStatus
from app.schemas.api import DownloadJobResponse
from app.tasks.downloads import download_catalog

router = APIRouter(prefix="/download-jobs", tags=["download jobs"])


@router.post("", response_model=DownloadJobResponse, status_code=status.HTTP_202_ACCEPTED)
def create_download_job(db: DbSession) -> DownloadJob:
    active = db.scalar(
        select(DownloadJob)
        .where(DownloadJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING, JobStatus.RETRYING]))
        .order_by(DownloadJob.created_at.desc())
    )
    if active:
        raise HTTPException(status_code=409, detail="A download job is already active")
    job = DownloadJob()
    db.add(job)
    db.commit()
    db.refresh(job)
    result = download_catalog.delay(str(job.id))
    job.celery_task_id = result.id
    db.commit()
    return job


@router.get("/current", response_model=DownloadJobResponse | None)
def current_download_job(db: DbSession) -> DownloadJob | None:
    return db.scalar(select(DownloadJob).order_by(DownloadJob.created_at.desc()).limit(1))


@router.get("/{job_id}", response_model=DownloadJobResponse)
def get_download_job(job_id: uuid.UUID, db: DbSession) -> DownloadJob:
    job = db.get(DownloadJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Download job not found")
    return job
