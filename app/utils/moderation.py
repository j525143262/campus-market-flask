"""
本地内容安全（关键词拦截占位）

说明：不对接企业审核能力时，提供一个可配置的基础拦截手段；
正式商用建议接入专业文本/图片审核与风控。
"""
from __future__ import annotations

from flask import current_app


def find_prohibited_keywords(text: str) -> list[str]:
    if not text:
        return []

    keywords = current_app.config.get('PROHIBITED_KEYWORDS') or []
    if keywords == '*':
        return ['*']

    lowered = str(text).lower()
    hits = []
    for kw in keywords:
        if not kw:
            continue
        if str(kw).lower() in lowered:
            hits.append(str(kw))
    return hits


def is_text_allowed(text: str) -> bool:
    return len(find_prohibited_keywords(text)) == 0

