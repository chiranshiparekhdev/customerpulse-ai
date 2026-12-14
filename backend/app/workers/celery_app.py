"""Celery application. Add task modules to `include` as features are built."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "customerpulse",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[],  # e.g. "app.workers.tasks.analysis"
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    broker_connection_retry_on_startup=True,
)
