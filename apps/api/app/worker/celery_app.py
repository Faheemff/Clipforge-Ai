"""Celery application shared by web API and worker processes."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()
celery = Celery(
    "clipforge",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.worker.tasks", "app.worker.agent_tasks"],
)
celery.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_transport_options={"visibility_timeout": 60 * 60 * 6},
    task_default_retry_delay=10,
    task_max_retries=5,
    worker_prefetch_multiplier=1,
    timezone="Asia/Karachi",
    enable_utc=True,
    beat_schedule={
        "generate-daily-channel-plans": {
            "task": "app.worker.tasks.generate_daily_plans",
            "schedule": crontab(hour=6, minute=0),
        },
        "cleanup-expired-assets": {
            "task": "app.worker.tasks.cleanup_expired_assets",
            "schedule": crontab(hour=3, minute=0),
        },
    },
)
