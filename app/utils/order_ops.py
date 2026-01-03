"""
订单运维操作（不依赖企业对接）
"""
from __future__ import annotations

from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy.orm import selectinload

from ..extensions import db
from ..models.order import Order, OrderStatus
from ..models.product import Product, ProductStatus


def expire_pending_orders(*, expire_minutes: int | None = None, now: datetime | None = None) -> int:
    """
    自动取消超时未支付订单，并释放商品 reserved 状态。

    Returns:
        int: 取消的订单数量
    """
    if expire_minutes is None:
        expire_minutes = int(current_app.config.get('ORDER_PENDING_EXPIRE_MINUTES', 60))

    if expire_minutes <= 0:
        return 0

    if now is None:
        now = datetime.utcnow()

    cutoff = now - timedelta(minutes=expire_minutes)
    orders = (
        Order.query.options(selectinload(Order.product).selectinload(Product.images))
        .filter(Order.status == OrderStatus.PENDING, Order.created_at < cutoff)
        .all()
    )

    for order in orders:
        order.status = OrderStatus.CANCELLED
        if order.product and order.product.status == ProductStatus.RESERVED:
            order.product.status = ProductStatus.ON_SALE

    if orders:
        db.session.commit()
    return len(orders)

