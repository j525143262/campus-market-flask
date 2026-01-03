from __future__ import annotations

import abc
from dataclasses import dataclass
from datetime import datetime

from flask import current_app, url_for

from ..extensions import db
from ..models.order import Order, Payment, PaymentMethod, PaymentStatus, OrderStatus
from .plugins import load_object


@dataclass
class PaymentInitResult:
    pay_url: str | None = None
    payload: dict | None = None
    message: str | None = None


class PaymentProvider(abc.ABC):
    method: str

    @abc.abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def init_payment(self, order: Order, payment: Payment) -> PaymentInitResult:
        raise NotImplementedError

    @abc.abstractmethod
    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        """
        Return normalized result dict:
        {
          "order_no": str,
          "trade_no": str,
          "amount": str|float,
          "success": bool,
          "raw": dict
        }
        """
        raise NotImplementedError

    def verify_and_parse_callback_request(self, request) -> dict | None:
        """
        Optional request-aware callback handler.

        Enterprise integrations can override this to verify signatures using:
        - request.get_data()
        - request.headers
        - request.values / request.form
        """
        data = {}
        try:
            if getattr(request, "is_json", False):
                data = request.get_json(silent=True) or {}
            else:
                data = (request.form.to_dict(flat=True) if hasattr(request, "form") else {}) or {}
        except Exception:
            data = {}
        return self.verify_and_parse_callback(data or {})

    def refund(self, order: Order, reason: str | None = None) -> bool:
        raise NotImplementedError


class MockPaymentProvider(PaymentProvider):
    method = "mock"

    def is_configured(self) -> bool:
        return bool(current_app.config.get("PAYMENT_MOCK_ENABLED", True))

    def init_payment(self, order: Order, payment: Payment) -> PaymentInitResult:
        pay_url = url_for("payment.mock_pay", order_no=order.order_no, _external=True)
        return PaymentInitResult(pay_url=pay_url, message="mock payment")

    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        return None

    def refund(self, order: Order, reason: str | None = None) -> bool:
        return True


class WechatPaymentProvider(PaymentProvider):
    method = PaymentMethod.WECHAT

    def is_configured(self) -> bool:
        return bool(current_app.config.get("WECHAT_MCH_ID") and current_app.config.get("WECHAT_API_KEY") and current_app.config.get("WECHAT_NOTIFY_URL"))

    def init_payment(self, order: Order, payment: Payment) -> PaymentInitResult:
        # TODO: implement unified order API call + sign + return QR/URL
        return PaymentInitResult(message="微信支付未接入：请配置并实现第三方调用")

    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        # TODO: implement signature verification for real callback payload
        if not raw:
            return None

        # Minimal interface for enterprise integration: accept normalized JSON in dev/staging
        try:
            return {
                "order_no": str(raw.get("order_no") or raw.get("out_trade_no")),
                "trade_no": str(raw.get("trade_no") or raw.get("transaction_id")),
                "amount": raw.get("amount") or raw.get("total_fee"),
                "success": bool(raw.get("success", True)),
                "raw": raw,
            }
        except Exception:
            return None

    def refund(self, order: Order, reason: str | None = None) -> bool:
        # TODO: implement refund API
        return False


class AlipayPaymentProvider(PaymentProvider):
    method = PaymentMethod.ALIPAY

    def is_configured(self) -> bool:
        return bool(current_app.config.get("ALIPAY_APP_ID") and current_app.config.get("ALIPAY_PRIVATE_KEY") and current_app.config.get("ALIPAY_PUBLIC_KEY") and current_app.config.get("ALIPAY_NOTIFY_URL"))

    def init_payment(self, order: Order, payment: Payment) -> PaymentInitResult:
        # TODO: implement alipay trade page pay API + sign
        return PaymentInitResult(message="支付宝未接入：请配置并实现第三方调用")

    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        # TODO: implement alipay signature verification
        if not raw:
            return None

        try:
            return {
                "order_no": str(raw.get("order_no") or raw.get("out_trade_no")),
                "trade_no": str(raw.get("trade_no") or raw.get("trade_no")),
                "amount": raw.get("amount") or raw.get("total_amount"),
                "success": str(raw.get("trade_status") or raw.get("success", "success")).lower() in {"success", "trade_success", "true", "paid"},
                "raw": raw,
            }
        except Exception:
            return None

    def refund(self, order: Order, reason: str | None = None) -> bool:
        return False


def _get_resolver():
    spec = current_app.config.get("PAYMENT_PROVIDER_RESOLVER")
    if not spec:
        return None
    resolver = load_object(spec)
    if not callable(resolver):
        raise RuntimeError("PAYMENT_PROVIDER_RESOLVER must be callable")
    return resolver


def get_provider(method: str) -> PaymentProvider:
    method = (method or "").strip() or "mock"

    resolver = _get_resolver()
    if resolver:
        provider = resolver(method)
        if provider:
            return provider

    providers = {
        "mock": MockPaymentProvider(),
        PaymentMethod.WECHAT: WechatPaymentProvider(),
        PaymentMethod.ALIPAY: AlipayPaymentProvider(),
    }
    return providers.get(method) or providers["mock"]


def create_payment(order: Order, pay_method: str) -> Payment:
    payment = Payment(
        order_id=order.id,
        trade_no=None,
        amount=order.amount,
        pay_method=pay_method,
        status=PaymentStatus.PENDING,
        callback_data=None,
    )
    db.session.add(payment)
    db.session.flush()
    return payment


def mark_payment_success(order: Order, payment: Payment, trade_no: str | None, raw: dict | None):
    # 幂等：已成功则直接返回
    if payment.status == PaymentStatus.SUCCESS:
        return

    # 已取消订单不再接受成功回调（避免把取消单“打回已支付”）
    if order.status == OrderStatus.CANCELLED:
        return

    # 如果订单仍待支付，则推进订单状态；否则仅补齐 payment 状态（多次支付/重复回调场景）
    if order.status == OrderStatus.PENDING:
        order.status = OrderStatus.PAID
        order.pay_method = payment.pay_method
        order.pay_time = datetime.utcnow()
    else:
        if not order.pay_method:
            order.pay_method = payment.pay_method
        if not order.pay_time:
            order.pay_time = datetime.utcnow()

    if trade_no:
        payment.trade_no = trade_no
    payment.status = PaymentStatus.SUCCESS
    if raw is not None:
        payment.callback_data = str(raw)

    db.session.commit()


def mark_payment_failed(payment: Payment, raw: dict | None = None):
    if payment.status == PaymentStatus.SUCCESS:
        return

    payment.status = PaymentStatus.FAILED
    if raw is not None:
        payment.callback_data = str(raw)
    db.session.commit()
