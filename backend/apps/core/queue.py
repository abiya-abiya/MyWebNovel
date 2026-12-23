import logging

logger = logging.getLogger(__name__)


def start(task, *args, **kwargs):
    """Give a job to Celery. The visitor's request must work even when Redis is down."""
    try:
        task.delay(*args, **kwargs)
    except task.OperationalError:
        logger.exception("Redis does not answer, so this job is lost: %s", task.name)
