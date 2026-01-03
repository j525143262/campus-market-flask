from __future__ import annotations

from celery import Celery
from celery.schedules import crontab


def make_celery(app) -> Celery:
    broker_url = app.config.get('CELERY_BROKER_URL')
    result_backend = app.config.get('CELERY_RESULT_BACKEND')

    if not broker_url:
        broker_url = app.config.get('REDIS_URL')
    if not result_backend:
        result_backend = app.config.get('REDIS_URL')

    celery = Celery(
        app.import_name,
        broker=broker_url,
        backend=result_backend,
        include=[
            'app.tasks.email_tasks',
            'app.tasks.search_tasks',
            'app.tasks.order_tasks',
        ],
    )

    celery.conf.update(
        task_serializer='json',
        accept_content=['json'],
        result_serializer='json',
        timezone='UTC',
        enable_utc=True,
        broker_connection_retry_on_startup=True,
    )

    interval = int(app.config.get('ORDER_EXPIRE_INTERVAL_MINUTES', 5))
    if interval > 0:
        celery.conf.beat_schedule = {
            'expire_pending_orders': {
                'task': 'app.tasks.order_tasks.expire_pending_orders',
                'schedule': crontab(minute=f'*/{interval}'),
            }
        }

    TaskBase = celery.Task

    class AppContextTask(TaskBase):
        abstract = True

        def __call__(self, *args, **kwargs):
            with app.app_context():
                return TaskBase.__call__(self, *args, **kwargs)

    celery.Task = AppContextTask
    return celery
