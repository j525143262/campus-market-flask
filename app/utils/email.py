"""
邮件发送工具
"""
from threading import Thread
from flask import current_app, render_template
from flask_mail import Message
from ..extensions import mail


def send_email_sync(subject, recipients, template, **kwargs):
    """同步发送邮件（实际发信逻辑）"""
    msg = Message(
        subject=subject,
        recipients=recipients if isinstance(recipients, list) else [recipients]
    )
    msg.html = render_template(f'email/{template}.html', **kwargs)
    mail.send(msg)


def send_async_email(app, subject, recipients, template, **kwargs):
    """线程异步发送邮件"""
    with app.app_context():
        try:
            send_email_sync(subject=subject, recipients=recipients, template=template, **kwargs)
        except Exception as e:
            app.logger.error(f"发送邮件失败: {e}")


def send_email(subject, recipients, template, **kwargs):
    """
    发送邮件

    Args:
        subject: 邮件主题
        recipients: 收件人列表
        template: 模板名称（不含后缀）
        **kwargs: 模板变量
    """
    app = current_app._get_current_object()
    recipient_list = recipients if isinstance(recipients, list) else [recipients]

    celery = current_app.extensions.get('celery')
    if celery:
        celery.send_task(
            'email.send',
            kwargs={
                'subject': subject,
                'recipients': recipient_list,
                'template': template,
                'kwargs': kwargs,
            },
        )
        return

    thread = Thread(
        target=send_async_email,
        args=(app, subject, recipient_list, template),
        kwargs=kwargs,
        daemon=True,
    )
    thread.start()


def send_verification_email(user):
    """发送邮箱验证邮件"""
    token = user.generate_token()
    send_email(
        subject='校园二手交易平台 - 邮箱验证',
        recipients=user.email,
        template='verify_email',
        user=user,
        token=token
    )


def send_reset_password_email(user):
    """发送密码重置邮件"""
    token = user.generate_reset_token()
    send_email(
        subject='校园二手交易平台 - 密码重置',
        recipients=user.email,
        template='reset_password',
        user=user,
        token=token
    )


def send_order_notification(order, template, subject):
    """发送订单通知邮件"""
    send_email(
        subject=subject,
        recipients=order.buyer.email,
        template=template,
        order=order
    )
