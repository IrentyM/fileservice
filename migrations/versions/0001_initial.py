"""Initial schema.

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

job_status = postgresql.ENUM(
    "PENDING", "RUNNING", "RETRYING", "COMPLETED", "FAILED", name="job_status"
)
statistics_status = postgresql.ENUM(
    "PENDING",
    "RUNNING",
    "RETRYING",
    "COMPLETED",
    "FAILED",
    name="statistics_job_status",
)


def upgrade() -> None:
    job_status.create(op.get_bind(), checkfirst=True)
    statistics_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "download_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(64)),
        sa.Column("status", postgresql.ENUM(name="job_status", create_type=False), nullable=False),
        sa.Column("discovered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("downloaded_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_after_seconds", sa.Integer()),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_download_jobs_status", "download_jobs", ["status"])
    op.execute(
        "CREATE UNIQUE INDEX uq_single_active_download_job ON download_jobs ((true)) "
        "WHERE status IN ('PENDING', 'RUNNING', 'RETRYING')"
    )
    op.create_table(
        "downloaded_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("storage_path", sa.String(1024), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("digit_statistics", postgresql.JSONB()),
        sa.Column("content_valid", sa.Boolean(), nullable=False),
        sa.Column("acknowledged", sa.Boolean(), nullable=False),
        sa.Column("downloaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_downloaded_files_name", "downloaded_files", ["name"])
    op.create_index("ix_downloaded_files_acknowledged", "downloaded_files", ["acknowledged"])
    op.create_index("ix_files_downloaded_at_id", "downloaded_files", ["downloaded_at", "id"])
    op.create_table(
        "statistics_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(64)),
        sa.Column(
            "status",
            postgresql.ENUM(name="statistics_job_status", create_type=False),
            nullable=False,
        ),
        sa.Column("selection", postgresql.JSONB(), nullable=False),
        sa.Column("result", postgresql.JSONB()),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_statistics_jobs_status", "statistics_jobs", ["status"])


def downgrade() -> None:
    op.drop_table("statistics_jobs")
    op.drop_table("downloaded_files")
    op.drop_table("download_jobs")
    statistics_status.drop(op.get_bind(), checkfirst=True)
    job_status.drop(op.get_bind(), checkfirst=True)
