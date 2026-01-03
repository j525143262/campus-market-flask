"""
支付回调与模拟支付

第三方支付需要企业资质与真实 SDK/签名验证，这里先把接口与幂等处理框架搭好。
"""

from flask import Blueprint, request, jsonify, current_app, redirect, url_for, render_template
from sqlalchemy.orm import selectinload

from ..extensions import db, csrf
from ..models.order import Order, Payment, PaymentStatus
from ..models.product import Product
from ..utils.payments import get_provider, mark_payment_success, mark_payment_failed


payment_bp = Blueprint('payment', __name__)


def _get_order_by_no(order_no: str) -> Order | None:
    if not order_no:
        return None
    return Order.query.options(selectinload(Order.product).selectinload(Product.images)).filter_by(order_no=order_no).first()


@payment_bp.route('/mock/<order_no>')
def mock_pay(order_no):
    if not current_app.config.get('PAYMENT_MOCK_ENABLED', True):
        return ('Not Found', 404)
    order = _get_order_by_no(order_no)
    if not order:
        return ('Not Found', 404)
    return render_template('payment/mock_pay.html', order=order)


@payment_bp.route('/mock/<order_no>/success', methods=['POST'])
def mock_pay_success(order_no):
    if not current_app.config.get('PAYMENT_MOCK_ENABLED', True):
        return ('Not Found', 404)

    order = _get_order_by_no(order_no)
    if not order:
        return jsonify({'success': False, 'message': '订单不存在'}), 404

    payment = order.payments.order_by(Payment.id.desc()).first()
    if not payment:
        return jsonify({'success': False, 'message': '无支付记录'}), 400

    if payment.status == PaymentStatus.SUCCESS:
        return jsonify({'success': True, 'message': '已支付'})

    mark_payment_success(order, payment, trade_no=f"mock_{order.order_no}", raw={"mock": True})
    return jsonify({'success': True, 'message': '模拟支付成功', 'redirect': url_for('order.detail', id=order.id)})


@payment_bp.route('/wechat/notify', methods=['POST'])
@csrf.exempt
def wechat_notify():
    provider = get_provider('wechat')
    if (not provider.is_configured()) and (not current_app.debug) and (not current_app.config.get('PAYMENT_INSECURE_CALLBACKS')):
        return jsonify({'success': False, 'message': '未配置支付回调验签'}), 400

    parsed = provider.verify_and_parse_callback_request(request)
    if not parsed:
        return jsonify({'success': False}), 400

    order = _get_order_by_no(parsed.get('order_no'))
    if not order:
        return jsonify({'success': False}), 404

    payment = order.payments.filter(Payment.status == PaymentStatus.PENDING).order_by(Payment.id.desc()).first()
    if not payment:
        payment = order.payments.order_by(Payment.id.desc()).first()
    if not payment:
        return jsonify({'success': False}), 400

    if parsed.get('success'):
        mark_payment_success(order, payment, trade_no=parsed.get('trade_no'), raw=parsed.get('raw'))
        return jsonify({'success': True})

    mark_payment_failed(payment, raw=parsed.get('raw'))
    return jsonify({'success': True})


@payment_bp.route('/alipay/notify', methods=['POST'])
@csrf.exempt
def alipay_notify():
    provider = get_provider('alipay')
    if (not provider.is_configured()) and (not current_app.debug) and (not current_app.config.get('PAYMENT_INSECURE_CALLBACKS')):
        return jsonify({'success': False, 'message': '未配置支付回调验签'}), 400

    parsed = provider.verify_and_parse_callback_request(request)
    if not parsed:
        return jsonify({'success': False}), 400

    order = _get_order_by_no(parsed.get('order_no'))
    if not order:
        return jsonify({'success': False}), 404

    payment = order.payments.filter(Payment.status == PaymentStatus.PENDING).order_by(Payment.id.desc()).first()
    if not payment:
        payment = order.payments.order_by(Payment.id.desc()).first()
    if not payment:
        return jsonify({'success': False}), 400

    if parsed.get('success'):
        mark_payment_success(order, payment, trade_no=parsed.get('trade_no'), raw=parsed.get('raw'))
        return jsonify({'success': True})

    mark_payment_failed(payment, raw=parsed.get('raw'))
    return jsonify({'success': True})
