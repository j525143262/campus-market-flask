"""
字段级加密工具（用于敏感数据落库加密）

使用 Fernet（对称加密 + 认证），密钥来自环境变量/配置：
- DATA_ENCRYPTION_KEY：单个密钥
- DATA_ENCRYPTION_KEYS：逗号分隔的密钥列表（第一个用于加密，其余用于解密兼容/轮换）
"""

import os
from cryptography.fernet import Fernet, InvalidToken

_PREFIX = 'enc:v1:'


def generate_encryption_key():
    """生成 Fernet 密钥（可直接写入 DATA_ENCRYPTION_KEY）"""
    return Fernet.generate_key().decode('utf-8')


def _split_keys(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            parts.extend(_split_keys(item))
        return parts
    value = str(value).strip()
    if not value:
        return []
    return [p.strip() for p in value.split(',') if p.strip()]


def _get_key_strings():
    try:
        from flask import current_app
        cfg_val = current_app.config.get('DATA_ENCRYPTION_KEYS')
        if cfg_val:
            return _split_keys(cfg_val)
    except Exception:
        pass

    env_val = os.environ.get('DATA_ENCRYPTION_KEYS') or os.environ.get('DATA_ENCRYPTION_KEY')
    return _split_keys(env_val)


def _get_fernets():
    key_strings = _get_key_strings()
    return [Fernet(k.encode('utf-8')) for k in key_strings]


def is_encrypted(value):
    return isinstance(value, str) and value.startswith(_PREFIX)


def encrypt_str(value):
    if value is None:
        return None
    value = str(value)
    if value == '':
        return ''
    if is_encrypted(value):
        return value

    fernets = _get_fernets()
    if not fernets:
        raise RuntimeError('未配置 DATA_ENCRYPTION_KEY(S)，无法加密')

    token = fernets[0].encrypt(value.encode('utf-8')).decode('utf-8')
    return _PREFIX + token


def decrypt_str(value, default=None):
    if value is None:
        return None
    if value == '':
        return ''
    if not is_encrypted(value):
        return value

    token = value[len(_PREFIX):].encode('utf-8')
    fernets = _get_fernets()
    if not fernets:
        return default

    for f in fernets:
        try:
            return f.decrypt(token).decode('utf-8')
        except InvalidToken:
            continue

    return default


def encrypt_bytes(data: bytes) -> bytes:
    fernets = _get_fernets()
    if not fernets:
        raise RuntimeError('未配置 DATA_ENCRYPTION_KEY(S)，无法加密')
    return fernets[0].encrypt(data)


def decrypt_bytes(token: bytes) -> bytes | None:
    fernets = _get_fernets()
    if not fernets:
        return None

    for f in fernets:
        try:
            return f.decrypt(token)
        except InvalidToken:
            continue
    return None
