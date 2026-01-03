from __future__ import annotations

from celery import shared_task


@shared_task(name='email.send')
def send_email_task(subject: str, recipients: list[str], template: str, kwargs: dict):
    from app.utils.email import send_email_sync

    send_email_sync(subject=subject, recipients=recipients, template=template, **kwargs)
