from __future__ import annotations

from flask import current_app

from app.models.shipment import ShipmentStatus
from app.utils.logistics import LogisticsProvider


class EnterpriseShunfeng(LogisticsProvider):
    name = "shunfeng"

    def is_configured(self) -> bool:
        return bool(current_app.config.get("SF_EXPRESS_CONFIGURED", False))

    def verify_and_parse_callback_request(self, request):
        data = {}
        if request.is_json:
            data = request.get_json(silent=True) or {}
        else:
            data = request.form.to_dict(flat=True)
        return self.verify_and_parse_callback(data)

    def verify_and_parse_callback(self, raw: dict):
        # Enterprise should verify signature and map carrier states.
        if not raw:
            return None

        tracking_no = str(raw.get("tracking_no") or raw.get("mailNo") or "").strip()
        if not tracking_no:
            return None

        status = str(raw.get("status") or "").strip().lower()
        status_map = {
            "created": ShipmentStatus.CREATED,
            "in_transit": ShipmentStatus.IN_TRANSIT,
            "delivered": ShipmentStatus.DELIVERED,
            "exception": ShipmentStatus.EXCEPTION,
            "cancelled": ShipmentStatus.CANCELLED,
        }

        return {
            "tracking_no": tracking_no,
            "order_no": raw.get("order_no"),
            "status": status_map.get(status) or ShipmentStatus.IN_TRANSIT,
            "occurred_at": raw.get("occurred_at"),
            "raw": raw,
        }


def resolve_provider(name: str):
    name = (name or "").strip().lower()
    if name in {"shunfeng", "sf"}:
        return EnterpriseShunfeng()
    return None
