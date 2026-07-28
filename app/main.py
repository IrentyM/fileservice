import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import downloads, files, health, statistics
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_settings().storage_path.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="File Catalogue Service",
    version="1.0.0",
    description="Downloads a remote catalogue and calculates digit statistics.",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))[:128]
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception:
        response = JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal server error",
                    "request_id": request_id,
                }
            },
        )
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(health.router)
app.include_router(downloads.router, prefix="/api/v1")
app.include_router(files.router, prefix="/api/v1")
app.include_router(statistics.router, prefix="/api/v1")
app.mount("/", StaticFiles(directory="app/static", html=True), name="static")
