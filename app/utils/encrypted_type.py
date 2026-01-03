"""
SQLAlchemy 字段加密类型

注意：启用 ENCRYPTION_ENABLED 后，新写入的数据会加密落库。
旧数据若为明文，读取时仍返回明文（需手动迁移/加密）。
"""

from sqlalchemy.types import TypeDecorator, Text


class EncryptedText(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value == '':
            return ''

        if not _encryption_enabled():
            return value

        from .crypto import encrypt_str
        return encrypt_str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value == '':
            return ''

        if not _encryption_enabled():
            return value

        from .crypto import decrypt_str
        return decrypt_str(value, default=None)


def _encryption_enabled():
    try:
        from flask import current_app
        return bool(current_app.config.get('ENCRYPTION_ENABLED', False))
    except Exception:
        return False

