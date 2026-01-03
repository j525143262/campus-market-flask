from datetime import datetime, timedelta

from app.extensions import db
from app.models.order import OrderStatus
from app.models.product import ProductStatus
from app.utils.order_ops import expire_pending_orders

from .helpers import create_user, create_category, create_product


def login(client, account: str, password: str):
    return client.post("/auth/login", data={"account": account, "password": password}, follow_redirects=True)


def logout(client):
    return client.get("/auth/logout", follow_redirects=True)


def test_order_pay_ship_confirm_flow(client, app):
    with app.app_context():
        seller = create_user(username="seller", email="seller@test.com", password="Pass1234")
        buyer = create_user(username="buyer", email="buyer@test.com", password="Pass1234")
        cat = create_category()
        product = create_product(seller_id=seller.id, category_id=cat.id)
        product_id = product.id

    login(client, "buyer@test.com", "Pass1234")
    resp = client.post(
        f"/order/create/{product_id}",
        data={"buyer_phone": "13800138000", "buyer_address": "A区", "remark": "hi"},
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)

    with app.app_context():
        from app.models.product import Product
        product_db = db.session.get(Product, product_id)
        assert product_db.status == ProductStatus.RESERVED

    with app.app_context():
        # 直接查最新订单
        from app.models.order import Order
        order = Order.query.order_by(Order.id.desc()).first()
        assert order is not None
        assert order.status == OrderStatus.PENDING
        order_id = order.id

    # mock 支付
    resp = client.post(f"/order/{order_id}/pay", data={"pay_method": "mock"}, follow_redirects=False)
    assert resp.status_code in (302, 303)

    with app.app_context():
        from app.models.order import Order
        order_db = db.session.get(Order, order_id)
        assert order_db.status == OrderStatus.PAID

    logout(client)
    login(client, "seller@test.com", "Pass1234")
    resp = client.post(f"/order/{order_id}/ship")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True

    with app.app_context():
        from app.models.order import Order
        order_db = db.session.get(Order, order_id)
        assert order_db.status == OrderStatus.SHIPPED

    logout(client)
    login(client, "buyer@test.com", "Pass1234")
    resp = client.post(f"/order/{order_id}/confirm")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True

    with app.app_context():
        from app.models.order import Order
        from app.models.product import Product
        order_db = db.session.get(Order, order_id)
        product2 = db.session.get(Product, product_id)
        assert order_db.status == OrderStatus.COMPLETED
        assert product2.status == ProductStatus.SOLD


def test_expire_pending_orders_releases_product(client, app):
    with app.app_context():
        seller = create_user(username="s2", email="s2@test.com", password="Pass1234")
        buyer = create_user(username="b2", email="b2@test.com", password="Pass1234")
        cat = create_category(name="c2")
        product = create_product(seller_id=seller.id, category_id=cat.id, title="p2")
        product.status = ProductStatus.RESERVED
        db.session.commit()

        from app.models.order import Order
        order = Order(
            order_no=Order.generate_order_no(),
            product_id=product.id,
            buyer_id=buyer.id,
            seller_id=seller.id,
            amount="10.00",
            status=OrderStatus.PENDING,
            created_at=datetime.utcnow() - timedelta(minutes=120),
        )
        db.session.add(order)
        db.session.commit()

        expired = expire_pending_orders(expire_minutes=60, now=datetime.utcnow())
        assert expired == 1

        order = db.session.get(Order, order.id)
        from app.models.product import Product
        product = db.session.get(Product, product.id)
        assert order.status == OrderStatus.CANCELLED
        assert product.status == ProductStatus.ON_SALE
