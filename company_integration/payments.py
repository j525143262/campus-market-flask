from __future__ import annotations

from flask import current_app

from app.utils.payments import PaymentProvider, PaymentInitResult
from app.models.order import PaymentMethod


class EnterpriseWechatPay(PaymentProvider):
    method = PaymentMethod.WECHAT

    def is_configured(self) -> bool:
        return bool(current_app.config.get("WECHAT_MCH_ID") and current_app.config.get("WECHAT_API_KEY"))

    def init_payment(self, order, payment):
        return PaymentInitResult(message="Enterprise WeChat Pay integration not implemented")

    def verify_and_parse_callback_request(self, request):
        # Enterprise should verify signature using raw body + headers.
        # Example keeps compatibility by accepting JSON/form in non-prod environments.
        data = {}
        if request.is_json:
            data = request.get_json(silent=True) or {}
        else:
            data = request.form.to_dict(flat=True)
        return self.verify_and_parse_callback(data)

    def verify_and_parse_callback(self, raw: dict):
        # Enterprise should parse WeChat payload into normalized dict.
        if not raw:
            return None
        return {
            "order_no": str(raw.get("order_no") or raw.get("out_trade_no") or ""),
            "trade_no": str(raw.get("trade_no") or raw.get("transaction_id") or ""),
            "amount": raw.get("amount") or raw.get("total_fee"),
            "success": bool(raw.get("success", True)),
            "raw": raw,
        }


class EnterpriseAlipay(PaymentProvider):
    method = PaymentMethod.ALIPAY

    def is_configured(self) -> bool:
        return bool(current_app.config.get("ALIPAY_APP_ID") and current_app.config.get("ALIPAY_PUBLIC_KEY"))

    def init_payment(self, order, payment):
        return PaymentInitResult(message="Enterprise Alipay integration not implemented")

    def verify_and_parse_callback_request(self, request):
        # Alipay notify is typically form-urlencoded.
        data = request.form.to_dict(flat=True)
        return self.verify_and_parse_callback(data)

    def verify_and_parse_callback(self, raw: dict):
        if not raw:
            return None
        return {
            "order_no": str(raw.get("order_no") or raw.get("out_trade_no") or ""),
            "trade_no": str(raw.get("trade_no") or ""),
            "amount": raw.get("amount") or raw.get("total_amount"),
            "success": str(raw.get("trade_status") or "").lower() in {"trade_success", "trade_finished"},
            "raw": raw,
        }


def resolve_provider(method: str):
    method = (method or "").strip().lower()
    if method in {"wechat", PaymentMethod.WECHAT}:
        return EnterpriseWechatPay()
    if method in {"alipay", PaymentMethod.ALIPAY}:
        return EnterpriseAlipay()
    return None
