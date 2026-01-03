"""
审计日志辅助
"""
from __future__ import annotations

from flask import request, g

from ..extensions import db
from ..models.audit_log import AdminActionLog


def log_admin_action(action: str, *, target_type: str | None = None, target_id: int | None = None, meta: dict | None = None):
    admin = getattr(g, 'admin_user', None)
    if not admin or not getattr(admin, 'is_admin', False):
        return

    entry = AdminActionLog(
        admin_id=admin.id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        ip=(request.headers.get('X-Forwarded-For') or request.remote_addr),
        user_agent=(request.headers.get('User-Agent') or '')[:255],
        meta=meta or None,
    )
    db.session.add(entry)

