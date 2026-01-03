"""
后台审计日志
"""
from datetime import datetime
from ..extensions import db


class AdminActionLog(db.Model):
    """管理员操作审计"""
    __tablename__ = 'admin_action_logs'

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)

    action = db.Column(db.String(80), nullable=False, index=True)
    target_type = db.Column(db.String(80), index=True)
    target_id = db.Column(db.Integer, index=True)

    ip = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    meta = db.Column(db.JSON)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    admin = db.relationship('User', backref=db.backref('admin_action_logs', lazy='dynamic'))

    def __repr__(self):
        return f'<AdminActionLog {self.id} {self.action}>'

