"""
订单和支付模型
"""
from datetime import datetime
import uuid
from ..extensions import db
from ..utils.encrypted_type import EncryptedText


class OrderStatus:
    """订单状态"""
    PENDING = 'pending'          # 待付款
    PAID = 'paid'                # 已付款
    SHIPPED = 'shipped'          # 已发货
    COMPLETED = 'completed'      # 已完成
    CANCELLED = 'cancelled'      # 已取消
    REFUNDED = 'refunded'        # 已退款


class PaymentStatus:
    """支付状态"""
    PENDING = 'pending'
    SUCCESS = 'success'
    FAILED = 'failed'
    REFUNDED = 'refunded'


class PaymentMethod:
    """支付方式"""
    WECHAT = 'wechat'
    ALIPAY = 'alipay'


class Order(db.Model):
    """订单"""
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    order_no = db.Column(db.String(64), unique=True, nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), default=OrderStatus.PENDING, index=True)
    pay_method = db.Column(db.String(20))
    pay_time = db.Column(db.DateTime)

    # 联系信息
    buyer_phone = db.Column(EncryptedText())
    buyer_address = db.Column(EncryptedText())
    remark = db.Column(db.String(200))  # 买家留言

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    product = db.relationship('Product', backref='orders')
    buyer = db.relationship('User', foreign_keys=[buyer_id], backref='buy_orders')
    seller = db.relationship('User', foreign_keys=[seller_id], backref='sell_orders')
    payments = db.relationship('Payment', backref='order', lazy='dynamic')

    @staticmethod
    def generate_order_no():
        """生成订单号"""
        return datetime.now().strftime('%Y%m%d%H%M%S') + uuid.uuid4().hex[:8].upper()

    @property
    def status_text(self):
        """获取状态文本"""
        status_map = {
            OrderStatus.PENDING: '待付款',
            OrderStatus.PAID: '已付款',
            OrderStatus.SHIPPED: '已发货',
            OrderStatus.COMPLETED: '已完成',
            OrderStatus.CANCELLED: '已取消',
            OrderStatus.REFUNDED: '已退款',
        }
        return status_map.get(self.status, '未知')

    @property
    def can_pay(self):
        """是否可以支付"""
        return self.status == OrderStatus.PENDING

    @property
    def can_cancel(self):
        """是否可以取消"""
        return self.status in [OrderStatus.PENDING, OrderStatus.PAID]

    @property
    def can_confirm(self):
        """是否可以确认收货"""
        return self.status == OrderStatus.SHIPPED

    def mark_paid(self, pay_method):
        """标记为已付款"""
        self.status = OrderStatus.PAID
        self.pay_method = pay_method
        self.pay_time = datetime.utcnow()
        db.session.commit()

    def cancel(self):
        """取消订单"""
        self.status = OrderStatus.CANCELLED
        db.session.commit()

    def complete(self):
        """完成订单"""
        self.status = OrderStatus.COMPLETED

        # 更新商品状态
        from .product import ProductStatus
        self.product.status = ProductStatus.SOLD

        db.session.commit()

    def __repr__(self):
        return f'<Order {self.order_no}>'


class Payment(db.Model):
    """支付记录"""
    __tablename__ = 'payments'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    trade_no = db.Column(db.String(64))  # 第三方交易号
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    pay_method = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default=PaymentStatus.PENDING)
    callback_data = db.Column(db.Text)  # 回调原始数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def status_text(self):
        """获取状态文本"""
        status_map = {
            PaymentStatus.PENDING: '待支付',
            PaymentStatus.SUCCESS: '支付成功',
            PaymentStatus.FAILED: '支付失败',
            PaymentStatus.REFUNDED: '已退款',
        }
        return status_map.get(self.status, '未知')

    def __repr__(self):
        return f'<Payment {self.id}>'
