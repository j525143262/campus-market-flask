from __future__ import annotations

from app.extensions import db
from app.models.user import User
from app.models.category import Category
from app.models.product import Product, ProductStatus
from app.models.order import Order, OrderStatus, Payment, PaymentStatus


def create_user(*, username: str, email: str, password: str, is_admin: bool = False, is_verified: bool = True):
    user = User(username=username, email=email, is_admin=is_admin, is_verified=is_verified, is_active=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def create_category(*, name: str = "默认分类"):
    cat = Category(name=name, icon="bi-grid", sort_order=1, is_active=True)
    db.session.add(cat)
    db.session.commit()
    return cat


def create_product(*, seller_id: int, category_id: int | None = None, title: str = "商品A", price="10.00"):
    p = Product(
        title=title,
        description="desc",
        price=price,
        category_id=category_id,
        user_id=seller_id,
        status=ProductStatus.ON_SALE,
    )
    db.session.add(p)
    db.session.commit()
    return p


def create_pending_order(*, product_id: int, buyer_id: int, seller_id: int, amount="10.00"):
    o = Order(
        order_no=Order.generate_order_no(),
        product_id=product_id,
        buyer_id=buyer_id,
        seller_id=seller_id,
        amount=amount,
        status=OrderStatus.PENDING,
        buyer_phone="13800138000",
        buyer_address="",
        remark="",
    )
    db.session.add(o)
    db.session.commit()
    return o


def create_payment(*, order_id: int, pay_method: str = "wechat"):
    p = Payment(order_id=order_id, amount="10.00", pay_method=pay_method, status=PaymentStatus.PENDING)
    db.session.add(p)
    db.session.commit()
    return p

