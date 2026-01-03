from app.extensions import db
from app.models.order import OrderStatus, PaymentStatus

from .helpers import create_user, create_category, create_product, create_pending_order, create_payment


def test_wechat_notify_idempotent(client, app):
    with app.app_context():
        seller = create_user(username="seller3", email="seller3@test.com", password="Pass1234")
        buyer = create_user(username="buyer3", email="buyer3@test.com", password="Pass1234")
        cat = create_category(name="c3")
        product = create_product(seller_id=seller.id, category_id=cat.id, title="p3")
        order = create_pending_order(product_id=product.id, buyer_id=buyer.id, seller_id=seller.id)
        payment = create_payment(order_id=order.id, pay_method="wechat")
        order_no = order.order_no
        payment_id = payment.id

    payload = {"order_no": order_no, "trade_no": "tx123", "success": True}
    r1 = client.post("/payments/wechat/notify", json=payload)
    assert r1.status_code == 200
    r2 = client.post("/payments/wechat/notify", json=payload)
    assert r2.status_code == 200

    with app.app_context():
        from app.models.order import Order, Payment
        order_db = Order.query.filter_by(order_no=order_no).first()
        assert order_db.status == OrderStatus.PAID
        payment_db = Payment.query.get(payment_id)
        assert payment_db.status == PaymentStatus.SUCCESS


def test_notify_rejects_unknown_order(client, app):
    r = client.post("/payments/wechat/notify", json={"order_no": "not-exist", "trade_no": "t", "success": True})
    assert r.status_code in (400, 404)
