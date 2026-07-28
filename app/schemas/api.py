import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.entities import JobStatus


class DownloadJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: JobStatus
    discovered_count: int
    downloaded_count: int
    retry_after_seconds: int | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class FileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    size: int
    content_valid: bool
    downloaded_at: datetime


class FilePageResponse(BaseModel):
    items: list[FileResponse]
    page: int
    page_size: int
    total: int
    pages: int


class SelectionMode(str, Enum):
    SELECTED = "selected"
    ALL = "all"


class StatisticsRequest(BaseModel):
    selection_mode: SelectionMode
    file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10_000)
    excluded_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10_000)

    @model_validator(mode="after")
    def validate_selection(self) -> "StatisticsRequest":
        if self.selection_mode == SelectionMode.SELECTED and not self.file_ids:
            raise ValueError("file_ids must not be empty for selected mode")
        return self


class StatisticsJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: JobStatus
    result: dict[str, object] | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
