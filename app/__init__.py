"""
Flask 应用工厂
"""
import os
from werkzeug.middleware.proxy_fix import ProxyFix
from flask import Flask
from .config import config
from .extensions import db, login_manager, csrf, mail, migrate, limiter, socketio


def create_app(config_name=None):
    """创建 Flask 应用"""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    from .utils.observability import configure_logging, register_request_id
    configure_logging(app)
    register_request_id(app)

    if app.config.get('USE_PROXYFIX'):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    _validate_security_config(app)

    # 初始化扩展
    register_extensions(app)

    # 初始化 Celery（可选）
    register_celery(app)

    # 注册蓝图
    register_blueprints(app)

    # 注册错误处理
    register_error_handlers(app)

    # 注册上下文处理器
    register_context_processors(app)

    # 注册 WebSocket 事件
    register_socketio_events(app)

    # 注册安全中间件/钩子
    register_security_hooks(app)

    # 确保上传目录存在
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder:
        os.makedirs(upload_folder, exist_ok=True)

    private_upload_folder = app.config.get('PRIVATE_UPLOAD_FOLDER')
    if private_upload_folder:
        os.makedirs(private_upload_folder, exist_ok=True)
        for sub in app.config.get('PRIVATE_UPLOAD_SUBFOLDERS', set()):
            os.makedirs(os.path.join(private_upload_folder, sub), exist_ok=True)

    from .models import shipment as _shipment
    _ = _shipment

    return app


def register_extensions(app):
    """注册扩展"""
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    cors_allowed_origins = app.config.get('SOCKETIO_CORS_ALLOWED_ORIGINS')
    async_mode = app.config.get('SOCKETIO_ASYNC_MODE', 'eventlet')
    message_queue = app.config.get('SOCKETIO_MESSAGE_QUEUE')
    socketio.init_app(
        app,
        cors_allowed_origins=cors_allowed_origins,
        async_mode=async_mode,
        message_queue=message_queue,
    )

    # 用户加载回调
    from .models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))


def register_blueprints(app):
    """注册蓝图"""
    from .views.main import main_bp
    from .views.auth import auth_bp
    from .views.product import product_bp
    from .views.user import user_bp
    from .views.message import message_bp
    from .views.order import order_bp
    from .views.payment import payment_bp
    from .views.logistics import logistics_bp
    from .views.admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(product_bp, url_prefix='/product')
    app.register_blueprint(user_bp, url_prefix='/user')
    app.register_blueprint(message_bp, url_prefix='/message')
    app.register_blueprint(order_bp, url_prefix='/order')
    app.register_blueprint(payment_bp, url_prefix='/payments')
    app.register_blueprint(logistics_bp, url_prefix='/logistics')
    app.register_blueprint(admin_bp, url_prefix='/admin')


def register_error_handlers(app):
    """注册错误处理"""
    from flask import render_template

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html'), 500

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403


def register_context_processors(app):
    """注册上下文处理器"""
    from flask import current_app
    from .utils.helpers import get_root_categories

    @app.context_processor
    def inject_categories():
        """注入商品分类到所有模板"""
        try:
            categories = get_root_categories()
        except Exception:
            current_app.logger.exception('加载导航分类失败')
            categories = []
        return dict(nav_categories=categories)


def register_socketio_events(app):
    """注册 WebSocket 事件"""
    from .sockets import chat as _chat
    _ = _chat


def register_celery(app):
    if not app.config.get('CELERY_BROKER_URL'):
        return

    from .celery_app import make_celery
    app.extensions['celery'] = make_celery(app)


def _validate_security_config(app):
    if app.config.get('TESTING'):
        return

    if app.config.get('FORCE_HTTPS') and app.config.get('DEBUG'):
        app.logger.warning('FORCE_HTTPS=True 且 DEBUG=True，可能影响本地开发')

    if app.config.get('ENCRYPTION_ENABLED') and not app.config.get('DATA_ENCRYPTION_KEYS'):
        raise RuntimeError('ENCRYPTION_ENABLED=True 但未配置 DATA_ENCRYPTION_KEY(S)')

    if not app.config.get('DEBUG'):
        if app.config.get('PAYMENT_INSECURE_CALLBACKS'):
            raise RuntimeError('生产环境禁止 PAYMENT_INSECURE_CALLBACKS=True')

        if app.config.get('LOGISTICS_INSECURE_CALLBACKS'):
            raise RuntimeError('生产环境禁止 LOGISTICS_INSECURE_CALLBACKS=True')

        if app.config.get('SECRET_KEY') == 'dev-secret-key-please-change':
            raise RuntimeError('生产环境禁止使用默认 SECRET_KEY')


def register_security_hooks(app):
    from flask import request, redirect
    from sqlalchemy import text

    @app.before_request
    def _force_https():
        if not app.config.get('FORCE_HTTPS'):
            return None
        if request.is_secure:
            return None
        if request.headers.get('X-Forwarded-Proto', '').lower() == 'https':
            return None
        return redirect(request.url.replace('http://', 'https://', 1), code=301)

    @app.after_request
    def _set_security_headers(response):
        if not app.config.get('SECURITY_HEADERS_ENABLED'):
            return response

        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.headers.setdefault('X-Permitted-Cross-Domain-Policies', 'none')
        response.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        response.headers.setdefault('Cross-Origin-Resource-Policy', 'same-origin')

        if request.is_secure:
            response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')

        if app.config.get('CONTENT_SECURITY_POLICY_ENABLED'):
            csp = [
                "default-src 'self'",
                "base-uri 'self'",
                "form-action 'self'",
                "frame-ancestors 'none'",
                "object-src 'none'",
                "img-src 'self' data: https:",
                "script-src 'self' 'unsafe-inline'",
                "style-src 'self' 'unsafe-inline'",
                "font-src 'self' data:",
                "connect-src 'self' ws: wss:",
            ]
            response.headers.setdefault('Content-Security-Policy', '; '.join(csp))

        return response

    @app.get('/healthz')
    def _healthz():
        status = {'status': 'ok'}

        try:
            db.session.execute(text('SELECT 1'))
            status['db'] = 'ok'
        except Exception as e:
            status['db'] = f'error: {e.__class__.__name__}'
            return status, 503

        redis_url = app.config.get('REDIS_URL')
        if redis_url:
            try:
                import redis
                client = redis.Redis.from_url(redis_url)
                client.ping()
                status['redis'] = 'ok'
            except Exception as e:
                status['redis'] = f'error: {e.__class__.__name__}'
                return status, 503

        return status
