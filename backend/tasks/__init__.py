import os
import sys

# Ensure the backend root (/app) is in the Python path for worker processes
if "/app" not in sys.path:
    sys.path.insert(0, "/app")

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "kiranaai",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "tasks.forecast_task",
        "tasks.po_task",
        "tasks.alert_task",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=86400,
)
