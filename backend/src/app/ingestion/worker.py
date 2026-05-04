"""
Celery worker entry point.
Run with: celery -A app.ingestion.worker worker --loglevel=info --queues=ingestion
"""
from app.ingestion.tasks import celery_app  # noqa: F401 — registers all tasks

# Re-export so Celery finds the app
app = celery_app
