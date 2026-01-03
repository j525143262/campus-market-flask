"""
举报模型
"""
from datetime import datetime
from ..extensions import db


class ReportStatus:
    """举报状态"""
    PENDING = 'pending'      # 待处理
    PROCESSED = 'processed'  # 已处理
    REJECTED = 'rejected'    # 已驳回


class ReportReason:
    """举报原因"""
    FAKE = 'fake'              # 虚假信息
    FRAUD = 'fraud'            # 涉嫌欺诈
    PROHIBITED = 'prohibited'  # 违禁物品
    OFFENSIVE = 'offensive'    # 不当内容
    OTHER = 'other'            # 其他

    CHOICES = [
        (FAKE, '虚假信息'),
        (FRAUD, '涉嫌欺诈'),
        (PROHIBITED, '违禁物品'),
        (OFFENSIVE, '不当内容'),
        (OTHER, '其他'),
    ]


class Report(db.Model):
    """举报"""
    __tablename__ = 'reports'

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    reason = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(500))
    status = db.Column(db.String(20), default=ReportStatus.PENDING, index=True)

    # 处理信息
    handler_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    handle_result = db.Column(db.String(200))
    handled_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 关系
    reporter = db.relationship('User', foreign_keys=[reporter_id], backref='reports_submitted')
    handler = db.relationship('User', foreign_keys=[handler_id], backref='reports_handled')
    product = db.relationship('Product', backref='reports')

    @property
    def reason_text(self):
        """获取举报原因文本"""
        for value, text in ReportReason.CHOICES:
            if value == self.reason:
                return text
        return '未知'

    @property
    def status_text(self):
        """获取状态文本"""
        status_map = {
            ReportStatus.PENDING: '待处理',
            ReportStatus.PROCESSED: '已处理',
            ReportStatus.REJECTED: '已驳回',
        }
        return status_map.get(self.status, '未知')

    def process(self, handler_id, result):
        """处理举报"""
        self.status = ReportStatus.PROCESSED
        self.handler_id = handler_id
        self.handle_result = result
        self.handled_at = datetime.utcnow()

    def reject(self, handler_id, result='举报不成立'):
        """驳回举报"""
        self.status = ReportStatus.REJECTED
        self.handler_id = handler_id
        self.handle_result = result
        self.handled_at = datetime.utcnow()

    def __repr__(self):
        return f'<Report {self.id}>'
