"""
Flask configuration.

This project supports enterprise integrations (payments/logistics/etc.) via
pluggable resolvers to keep vendor-specific SDK code out of the core app.
"""

from __future__ import annotations

import os
from datetime import timedelta


def _parse_csv_env(name: str):
    value = os.environ.get(name)
    if value is None:
        return None

    value = value.strip()
    if not value:
        return None
    if value == "*":
        return "*"
    return [part.strip() for part in value.split(",") if part.strip()]


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-secret-key-please-change"

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or "mysql+pymysql://root:password@localhost:3306/campus_market"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False

    SOCKETIO_ASYNC_MODE = os.environ.get("SOCKETIO_ASYNC_MODE", "eventlet")
    SOCKETIO_CORS_ALLOWED_ORIGINS = _parse_csv_env("SOCKETIO_CORS_ALLOWED_ORIGINS")

    FORCE_HTTPS = os.environ.get("FORCE_HTTPS", "False").lower() == "true"
    USE_PROXYFIX = os.environ.get("USE_PROXYFIX", "False").lower() == "true"

    SECURITY_HEADERS_ENABLED = os.environ.get("SECURITY_HEADERS_ENABLED", "True").lower() == "true"
    CONTENT_SECURITY_POLICY_ENABLED = os.environ.get("CSP_ENABLED", "True").lower() == "true"

    ENCRYPTION_ENABLED = os.environ.get("ENCRYPTION_ENABLED", "False").lower() == "true"
    DATA_ENCRYPTION_KEYS = _parse_csv_env("DATA_ENCRYPTION_KEYS") or os.environ.get("DATA_ENCRYPTION_KEY")

    REDIS_URL = os.environ.get("REDIS_URL")
    SOCKETIO_MESSAGE_QUEUE = os.environ.get("SOCKETIO_MESSAGE_QUEUE") or REDIS_URL

    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND")

    ELASTICSEARCH_URL = os.environ.get("ELASTICSEARCH_URL")
    ELASTICSEARCH_INDEX = os.environ.get("ELASTICSEARCH_INDEX", "products")

    # Payments
    PAYMENT_MOCK_ENABLED = os.environ.get("PAYMENT_MOCK_ENABLED", "True").lower() == "true"
    PAYMENT_INSECURE_CALLBACKS = os.environ.get("PAYMENT_INSECURE_CALLBACKS", "False").lower() == "true"
    # Import string, e.g. "yourpkg.payments:resolve_provider"
    PAYMENT_PROVIDER_RESOLVER = os.environ.get("PAYMENT_PROVIDER_RESOLVER")

    # Logistics / shipping
    LOGISTICS_INSECURE_CALLBACKS = os.environ.get("LOGISTICS_INSECURE_CALLBACKS", "False").lower() == "true"
    # Import string, e.g. "yourpkg.logistics:resolve_provider"
    LOGISTICS_PROVIDER_RESOLVER = os.environ.get("LOGISTICS_PROVIDER_RESOLVER")
    # Placeholder switch for enterprise-managed config (real auth should be in resolver/provider)
    SF_EXPRESS_CONFIGURED = os.environ.get("SF_EXPRESS_CONFIGURED", "False").lower() == "true"

    # Observability
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

    # Session / cookies
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # Mail
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.qq.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 465))
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "True").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_USERNAME")

    # Uploads
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "app/static/uploads")
    PRIVATE_UPLOAD_FOLDER = os.environ.get("PRIVATE_UPLOAD_FOLDER", "instance/private_uploads")
    PRIVATE_UPLOAD_SUBFOLDERS = {"idcards"}
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # Pagination
    PRODUCTS_PER_PAGE = 12
    MESSAGES_PER_PAGE = 20
    USERS_PER_PAGE = 20

    # Rate limit
    RATELIMIT_ENABLED = True
    RATELIMIT_DEFAULT = "200 per day"
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_STORAGE_URL = RATELIMIT_STORAGE_URI

    # Caching
    CATEGORY_CACHE_TTL = int(os.environ.get("CATEGORY_CACHE_TTL", "60"))

    # Content moderation (placeholder)
    PROHIBITED_KEYWORDS = _parse_csv_env("PROHIBITED_KEYWORDS") or []

    # Orders
    ORDER_PENDING_EXPIRE_MINUTES = int(os.environ.get("ORDER_PENDING_EXPIRE_MINUTES", "60"))
    ORDER_EXPIRE_INTERVAL_MINUTES = int(os.environ.get("ORDER_EXPIRE_INTERVAL_MINUTES", "5"))

    # WeChat Pay (enterprise integration placeholder)
    WECHAT_APP_ID = os.environ.get("WECHAT_APP_ID")
    WECHAT_MCH_ID = os.environ.get("WECHAT_MCH_ID")
    WECHAT_API_KEY = os.environ.get("WECHAT_API_KEY")
    WECHAT_NOTIFY_URL = os.environ.get("WECHAT_NOTIFY_URL")

    # Alipay (enterprise integration placeholder)
    ALIPAY_APP_ID = os.environ.get("ALIPAY_APP_ID")
    ALIPAY_PRIVATE_KEY = os.environ.get("ALIPAY_PRIVATE_KEY")
    ALIPAY_PUBLIC_KEY = os.environ.get("ALIPAY_PUBLIC_KEY")
    ALIPAY_NOTIFY_URL = os.environ.get("ALIPAY_NOTIFY_URL")


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = True
    SOCKETIO_CORS_ALLOWED_ORIGINS = "*"
    # Avoid rate-limiting static assets and normal navigation during local dev/demo.
    RATELIMIT_ENABLED = False


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    FORCE_HTTPS = True
    ENCRYPTION_ENABLED = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    CATEGORY_CACHE_TTL = 0
    RATELIMIT_ENABLED = False
    PAYMENT_INSECURE_CALLBACKS = True
    LOGISTICS_INSECURE_CALLBACKS = True


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
