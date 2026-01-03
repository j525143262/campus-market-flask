from __future__ import annotations

import logging
import uuid

from flask import g, request


def configure_logging(app):
    level_name = (app.config.get("LOG_LEVEL") or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    app.logger.setLevel(level)


def register_request_id(app):
    @app.before_request
    def _ensure_request_id():
        rid = (request.headers.get("X-Request-ID") or "").strip()
        if not rid:
            rid = uuid.uuid4().hex
        g.request_id = rid

    @app.after_request
    def _set_request_id_header(response):
        rid = getattr(g, "request_id", None)
        if rid:
            response.headers.setdefault("X-Request-ID", rid)
        return response


def get_request_id() -> str | None:
    return getattr(g, "request_id", None)

