"""
安全工具
"""
import re
import bleach
from flask import request, current_app, g
from flask_login import current_user


# 允许的 HTML 标签和属性
ALLOWED_TAGS = [
    'p', 'br', 'strong', 'em', 'u', 's',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'ul', 'ol', 'li', 'blockquote', 'pre', 'code'
]
ALLOWED_ATTRIBUTES = {}


def clean_html(text):
    """清理 HTML，防止 XSS"""
    if not text:
        return ''
    return bleach.clean(text, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, strip=True)


def sanitize_input(text):
    """清理用户输入"""
    if not text:
        return ''
    # 移除所有 HTML 标签
    return bleach.clean(text, tags=[], strip=True)


def is_safe_url(target):
    """检查 URL 是否安全（防止重定向攻击）"""
    from urllib.parse import urlparse, urljoin
    from flask import request

    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


def validate_email(email):
    """验证邮箱格式"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_phone(phone):
    """验证手机号格式"""
    pattern = r'^1[3-9]\d{9}$'
    return bool(re.match(pattern, phone))


def validate_password_strength(password):
    """
    验证密码强度

    Returns:
        (bool, str): (是否通过, 错误信息)
    """
    if not password:
        return False, '密码不能为空'
    if len(password) < 8:
        return False, '密码长度至少8位'
    if len(password) > 64:
        return False, '密码长度不超过64位'
    if any(ch.isspace() for ch in password):
        return False, '密码不能包含空格'

    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        return False, '密码需同时包含字母和数字'
    return True, ''


def rate_limit_key():
    """获取限流 key"""
    if current_user.is_authenticated:
        return f"user_{current_user.id}"
    return request.remote_addr


def log_action(action, details=None):
    """记录操作日志"""
    from datetime import datetime

    log_data = {
        'request_id': getattr(g, 'request_id', None),
        'timestamp': datetime.utcnow().isoformat(),
        'action': action,
        'user_id': current_user.id if current_user.is_authenticated else None,
        'ip': request.remote_addr,
        'user_agent': request.user_agent.string,
        'details': details
    }

    current_app.logger.info(f"ACTION: {log_data}")
