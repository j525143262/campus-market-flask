"""
用户模型
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from itsdangerous import URLSafeTimedSerializer
from flask import current_app
from ..extensions import db
from ..utils.encrypted_type import EncryptedText


class User(UserMixin, db.Model):
    """用户模型"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(EncryptedText())
    avatar = db.Column(db.String(200), default='default_avatar.png')
    student_id = db.Column(EncryptedText())
    campus = db.Column(db.String(50))
    bio = db.Column(db.String(200))  # 个人简介

    # 实名认证信息
    real_name = db.Column(EncryptedText())  # 真实姓名（加密存储）
    id_card = db.Column(EncryptedText())  # 身份证号（加密存储）
    id_card_front = db.Column(db.String(200))  # 身份证正面照
    id_card_back = db.Column(db.String(200))  # 身份证背面照
    is_real_verified = db.Column(db.Boolean, default=False)  # 实名认证状态
    real_verify_status = db.Column(db.String(20), default='none')  # 审核状态: none/pending/approved/rejected
    real_verify_reject_reason = db.Column(db.String(200))  # 拒绝原因
    real_verified_at = db.Column(db.DateTime)  # 认证时间
    real_verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # 审核人ID

    is_verified = db.Column(db.Boolean, default=False)  # 邮箱是否验证
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    login_count = db.Column(db.Integer, default=0)

    # 关系
    products = db.relationship('Product', backref='seller', lazy='dynamic',
                               foreign_keys='Product.user_id')
    favorites = db.relationship('Favorite', backref='user', lazy='dynamic')
    sent_messages = db.relationship('Message', backref='sender', lazy='dynamic',
                                    foreign_keys='Message.sender_id')
    received_messages = db.relationship('Message', backref='receiver', lazy='dynamic',
                                        foreign_keys='Message.receiver_id')

    def set_password(self, password):
        """设置密码"""
        self.password_hash = generate_password_hash(password, method='scrypt')

    def check_password(self, password):
        """验证密码"""
        return check_password_hash(self.password_hash, password)

    def generate_token(self, expiration=3600):
        """生成验证令牌"""
        s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
        return s.dumps({'user_id': self.id}, salt='email-confirm')

    @staticmethod
    def verify_token(token, expiration=3600):
        """验证令牌"""
        s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
        try:
            data = s.loads(token, salt='email-confirm', max_age=expiration)
        except:
            return None
        return User.query.get(data.get('user_id'))

    def generate_reset_token(self, expiration=3600):
        """生成密码重置令牌"""
        s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
        return s.dumps({'reset_id': self.id}, salt='password-reset')

    @staticmethod
    def verify_reset_token(token, expiration=3600):
        """验证密码重置令牌"""
        s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
        try:
            data = s.loads(token, salt='password-reset', max_age=expiration)
        except:
            return None
        return User.query.get(data.get('reset_id'))

    def get_unread_message_count(self):
        """获取未读消息数量"""
        from .message import Message
        return Message.query.filter_by(
            receiver_id=self.id,
            is_read=False
        ).count()

    def update_login_info(self):
        """更新登录信息"""
        self.last_login = datetime.utcnow()
        self.login_count += 1

    @property
    def avatar_url(self):
        """获取头像 URL"""
        if self.avatar and self.avatar.startswith('http'):
            return self.avatar
        if self.avatar and self.avatar != 'default_avatar.png':
            return f'/static/uploads/avatars/{self.avatar}'
        return '/static/images/default_avatar.svg'

    @property
    def masked_id_card(self):
        """获取脱敏后的身份证号"""
        if self.id_card and len(self.id_card) == 18:
            return self.id_card[:6] + '********' + self.id_card[-4:]
        return None

    @property
    def masked_real_name(self):
        """获取脱敏后的真实姓名"""
        if self.real_name:
            if len(self.real_name) == 2:
                return self.real_name[0] + '*'
            elif len(self.real_name) >= 3:
                return self.real_name[0] + '*' * (len(self.real_name) - 2) + self.real_name[-1]
        return None

    @staticmethod
    def validate_id_card(id_card):
        """验证身份证号格式"""
        if not id_card or len(id_card) != 18:
            return False
        # 加权因子
        weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        # 校验码
        check_codes = '10X98765432'
        try:
            # 计算校验位
            total = sum(int(id_card[i]) * weights[i] for i in range(17))
            return check_codes[total % 11] == id_card[-1].upper()
        except (ValueError, IndexError):
            return False

    def __repr__(self):
        return f'<User {self.username}>'
