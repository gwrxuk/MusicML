"""Celery application configuration."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "videolens",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3300,  # 55 minutes soft limit
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_routes={
        "app.workers.tasks.process_video_task": {"queue": "video_processing"},
        "app.workers.tasks.cleanup_video_task": {"queue": "cleanup"},
    },
    task_default_queue="default",
    beat_schedule={
        "cleanup-orphaned-files": {
            "task": "app.workers.tasks.cleanup_orphaned_files",
            "schedule": 3600.0,  # Every hour
        },
        "update-search-indices": {
            "task": "app.workers.tasks.update_search_indices",
            "schedule": 300.0,  # Every 5 minutes
        },
    },
)

