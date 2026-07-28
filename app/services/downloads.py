import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.source_api import SourceAPIClient
from app.core.config import Settings
from app.models.entities import DownloadedFile, DownloadJob, JobStatus
from app.services.file_processing import safely_store_zip

logger = logging.getLogger(__name__)


class DownloadService:
    def __init__(self, db: Session, settings: Settings, client: SourceAPIClient) -> None:
        self.db = db
        self.settings = settings
        self.client = client

    def _job(self, job_id: uuid.UUID) -> DownloadJob:
        job = self.db.get(DownloadJob, job_id)
        if job is None:
            raise RuntimeError(f"Download job {job_id} does not exist")
        return job

    def start(self, job_id: uuid.UUID) -> DownloadJob:
        job = self._job(job_id)
        job.status = JobStatus.RUNNING
        job.started_at = job.started_at or datetime.now(UTC)
        job.retry_after_seconds = None
        job.error_message = None
        self.db.commit()
        return job

    def acknowledge_pending(self) -> None:
        pending = self.db.scalars(
            select(DownloadedFile).where(DownloadedFile.acknowledged.is_(False))
        ).all()
        for offset in range(0, len(pending), 3):
            batch = pending[offset : offset + 3]
            self.client.acknowledge([item.name for item in batch])
            for item in batch:
                item.acknowledged = True
            self.db.commit()

    def process_catalog(self, job_id: uuid.UUID) -> None:
        job = self.start(job_id)
        self.acknowledge_pending()
        while True:
            names = list(dict.fromkeys(self.client.get_names()))
            if not names:
                job.status = JobStatus.COMPLETED
                job.finished_at = datetime.now(UTC)
                job.retry_after_seconds = None
                self.db.commit()
                return

            job.discovered_count += len(names)
            self.db.commit()
            for offset in range(0, len(names), 3):
                batch_names = names[offset : offset + 3]
                existing = {
                    item.name: item
                    for item in self.db.scalars(
                        select(DownloadedFile).where(DownloadedFile.name.in_(batch_names))
                    ).all()
                }
                missing = [name for name in batch_names if name not in existing]
                if missing:
                    archive = self.client.download(missing)
                    stored = safely_store_zip(archive, missing, self.settings.storage_path)
                    for metadata in stored:
                        self.db.add(DownloadedFile(**metadata))
                    self.db.commit()

                self.client.acknowledge(batch_names)
                updated = self.db.scalars(
                    select(DownloadedFile).where(DownloadedFile.name.in_(batch_names))
                ).all()
                newly_acknowledged = 0
                for item in updated:
                    if not item.acknowledged:
                        item.acknowledged = True
                        newly_acknowledged += 1
                job.downloaded_count += newly_acknowledged
                self.db.commit()
                logger.info(
                    "download_batch_completed",
                    extra={"job_id": str(job.id), "file_count": len(batch_names)},
                )
