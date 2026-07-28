import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import DownloadedFile, JobStatus, StatisticsJob


class StatisticsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def calculate(self, job_id: uuid.UUID) -> None:
        job = self.db.get(StatisticsJob, job_id)
        if job is None:
            raise RuntimeError(f"Statistics job {job_id} does not exist")
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(UTC)
        self.db.commit()

        query = select(DownloadedFile).where(DownloadedFile.content_valid.is_(True))
        mode = job.selection["selection_mode"]
        if mode == "selected":
            ids = [uuid.UUID(value) for value in job.selection.get("file_ids", [])]
            query = query.where(DownloadedFile.id.in_(ids))
        else:
            excluded = [uuid.UUID(value) for value in job.selection.get("excluded_ids", [])]
            if excluded:
                query = query.where(DownloadedFile.id.not_in(excluded))

        files = self.db.scalars(query.order_by(DownloadedFile.name)).all()
        overall = {str(digit): 0 for digit in range(10)}
        per_file: list[dict[str, object]] = []
        for file in files:
            counts = file.digit_statistics or {}
            for digit in overall:
                overall[digit] += int(counts.get(digit, 0))
            per_file.append({"id": str(file.id), "name": file.name, "counts": counts})

        job.result = {"total": overall, "files": per_file, "selected_count": len(files)}
        job.status = JobStatus.COMPLETED
        job.finished_at = datetime.now(UTC)
        self.db.commit()
