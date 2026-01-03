from __future__ import annotations

import abc
from dataclasses import dataclass
from datetime import datetime

from flask import current_app

from ..extensions import db
from ..models.shipment import Shipment, ShipmentStatus
from .plugins import load_object


@dataclass
class ShipmentCreateResult:
    tracking_no: str | None = None
    message: str | None = None
    raw: dict | None = None


class LogisticsProvider(abc.ABC):
    name: str

    @abc.abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    def create_shipment(self, shipment: Shipment) -> ShipmentCreateResult:
        return ShipmentCreateResult(message="not implemented")

    @abc.abstractmethod
    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        """
        Return normalized dict:
        {
          "tracking_no": str,
          "order_no": str|None,
          "status": str,  # see ShipmentStatus
          "occurred_at": str|None,  # ISO timestamp
          "raw": dict
        }
        """
        raise NotImplementedError

    def verify_and_parse_callback_request(self, request) -> dict | None:
        data = {}
        try:
            if getattr(request, "is_json", False):
                data = request.get_json(silent=True) or {}
            else:
                data = (request.form.to_dict(flat=True) if hasattr(request, "form") else {}) or {}
        except Exception:
            data = {}
        return self.verify_and_parse_callback(data or {})


class ManualLogisticsProvider(LogisticsProvider):
    name = "manual"

    def is_configured(self) -> bool:
        return True

    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        return None


class ShunfengLogisticsProvider(LogisticsProvider):
    name = "shunfeng"

    def is_configured(self) -> bool:
        # Enterprise should implement real credentials + signature verification.
        return bool(current_app.config.get("SF_EXPRESS_CONFIGURED", False))

    def verify_and_parse_callback(self, raw: dict) -> dict | None:
        if not raw:
            return None

        allow_insecure = bool(current_app.config.get("LOGISTICS_INSECURE_CALLBACKS", False))
        if not allow_insecure and not self.is_configured():
            return None

        try:
            tracking_no = str(raw.get("tracking_no") or raw.get("mailNo") or "").strip()
            if not tracking_no:
                return None

            status = str(raw.get("status") or raw.get("state") or "").strip().lower()
            status_map = {
                "created": ShipmentStatus.CREATED,
                "in_transit": ShipmentStatus.IN_TRANSIT,
                "delivered": ShipmentStatus.DELIVERED,
                "exception": ShipmentStatus.EXCEPTION,
                "cancelled": ShipmentStatus.CANCELLED,
            }
            normalized_status = status_map.get(status) or ShipmentStatus.IN_TRANSIT

            occurred_at = raw.get("occurred_at") or raw.get("acceptTime") or None
            order_no = raw.get("order_no") or raw.get("orderNo") or None

            return {
                "tracking_no": tracking_no,
                "order_no": str(order_no).strip() if order_no else None,
                "status": normalized_status,
                "occurred_at": str(occurred_at).strip() if occurred_at else None,
                "raw": raw,
            }
        except Exception:
            return None


def _get_resolver():
    spec = current_app.config.get("LOGISTICS_PROVIDER_RESOLVER")
    if not spec:
        return None
    resolver = load_object(spec)
    if not callable(resolver):
        raise RuntimeError("LOGISTICS_PROVIDER_RESOLVER must be callable")
    return resolver


def get_logistics_provider(name: str) -> LogisticsProvider:
    name = (name or "").strip()
    if not name:
        name = "manual"

    resolver = _get_resolver()
    if resolver:
        provider = resolver(name)
        if provider:
            return provider

    providers = {
        "manual": ManualLogisticsProvider(),
        "shunfeng": ShunfengLogisticsProvider(),
    }
    return providers.get(name) or providers["manual"]


def upsert_shipment_event(*, tracking_no: str, provider: str, status: str, raw: dict | None = None) -> Shipment:
    tracking_no = (tracking_no or "").strip()
    if not tracking_no:
        raise ValueError("tracking_no required")

    provider = (provider or "").strip() or "manual"

    shipment = Shipment.query.filter_by(tracking_no=tracking_no, provider=provider).first()
    if not shipment:
        shipment = Shipment(
            provider=provider,
            tracking_no=tracking_no,
            status=ShipmentStatus.CREATED,
            last_event_at=None,
            last_event_raw=None,
        )
        db.session.add(shipment)
        db.session.flush()

    shipment.status = status or shipment.status
    shipment.last_event_at = datetime.utcnow()
    if raw is not None:
        shipment.last_event_raw = str(raw)
    db.session.commit()
    return shipment
