"""
交易记录模型
"""
from datetime import datetime
from ..extensions import db


class TransactionStatus:
    """交易状态"""
    PENDING = 'pending'      # 待确认
    COMPLETED = 'completed'  # 已完成
    CANCELLED = 'cancelled'  # 已取消


class Transaction(db.Model):
    """交易记录"""
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), default=TransactionStatus.PENDING)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    # 评价
    seller_rating = db.Column(db.Integer)  # 买家对卖家评分 1-5
    buyer_rating = db.Column(db.Integer)   # 卖家对买家评分 1-5
    seller_comment = db.Column(db.String(200))
    buyer_comment = db.Column(db.String(200))

    # 关系
    product = db.relationship('Product', backref='transactions')
    seller = db.relationship('User', foreign_keys=[seller_id], backref='sales')
    buyer = db.relationship('User', foreign_keys=[buyer_id], backref='purchases')

    @property
    def status_text(self):
        """获取状态文本"""
        status_map = {
            TransactionStatus.PENDING: '待确认',
            TransactionStatus.COMPLETED: '已完成',
            TransactionStatus.CANCELLED: '已取消',
        }
        return status_map.get(self.status, '未知')

    def complete(self):
        """完成交易"""
        self.status = TransactionStatus.COMPLETED
        self.completed_at = datetime.utcnow()

        # 更新商品状态
        from .product import ProductStatus
        self.product.status = ProductStatus.SOLD

        db.session.commit()

    def cancel(self):
        """取消交易"""
        self.status = TransactionStatus.CANCELLED
        db.session.commit()

    def __repr__(self):
        return f'<Transaction {self.id}>'
