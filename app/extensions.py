"""
Flask 扩展初始化
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_mail import Mail
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO

# 数据库
db = SQLAlchemy()

# 登录管理
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录后再访问此页面'
login_manager.login_message_category = 'warning'
login_manager.session_protection = 'strong'

# CSRF 保护
csrf = CSRFProtect()

# 邮件
mail = Mail()

# 数据库迁移
migrate = Migrate()

# 请求限流
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# WebSocket
socketio = SocketIO()
