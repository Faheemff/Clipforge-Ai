"""Background task registration."""

from app.worker.celery_app import celery


@celery.task(name="clipforge.healthcheck")
def healthcheck() -> str:
    """A simple queue smoke task used by system diagnostics."""

    return "ok"
