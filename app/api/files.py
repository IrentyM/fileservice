import math
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import asc, desc, func, select

from app.api.dependencies import DbSession
from app.models.entities import DownloadedFile
from app.schemas.api import FilePageResponse

router = APIRouter(prefix="/files", tags=["files"])


@router.get("", response_model=FilePageResponse)
def list_files(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    order: Literal["asc", "desc"] = "desc",
) -> FilePageResponse:
    total = db.scalar(select(func.count()).select_from(DownloadedFile)) or 0
    ordering = desc if order == "desc" else asc
    items = db.scalars(
        select(DownloadedFile)
        .order_by(ordering(DownloadedFile.downloaded_at), ordering(DownloadedFile.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return FilePageResponse(
        items=list(items),
        page=page,
        page_size=page_size,
        total=total,
        pages=math.ceil(total / page_size) if total else 0,
    )
