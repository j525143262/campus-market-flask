from __future__ import annotations

from celery import shared_task

from ..utils.order_ops import expire_pending_orders


@shared_task(name='app.tasks.order_tasks.expire_pending_orders')
def expire_pending_orders_task() -> int:
    return expire_pending_orders()

