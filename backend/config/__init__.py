# Django loads Celery here, so @shared_task uses our settings.
from .celery import app as celery_app

__all__ = ["celery_app"]
