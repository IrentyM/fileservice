from celery import Celery
from kombu import Exchange, Queue

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "fileservice",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks.downloads", "app.tasks.statistics"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    task_time_limit=3600,
    task_soft_time_limit=3540,
    task_queues=(
        Queue("downloads", Exchange("downloads"), routing_key="downloads"),
        Queue("statistics", Exchange("statistics"), routing_key="statistics"),
    ),
    task_routes={
        "app.tasks.downloads.*": {"queue": "downloads"},
        "app.tasks.statistics.*": {"queue": "statistics"},
    },
)
