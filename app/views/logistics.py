"""
Logistics callbacks (enterprise integration placeholder).

Enterprises can implement signature verification and carrier payload parsing
via LOGISTICS_PROVIDER_RESOLVER, while this app provides normalized webhook
endpoints and persistence.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..extensions import csrf
from ..utils.logistics import get_logistics_provider, upsert_shipment_event


logistics_bp = Blueprint("logistics", __name__)


@logistics_bp.route("/<provider>/notify", methods=["POST"])
@csrf.exempt
def notify(provider: str):
    prov = get_logistics_provider(provider)
    parsed = prov.verify_and_parse_callback_request(request)
    if not parsed:
        return jsonify({"success": False}), 400

    tracking_no = parsed.get("tracking_no")
    status = parsed.get("status")
    raw = parsed.get("raw")
    try:
        shipment = upsert_shipment_event(tracking_no=tracking_no, provider=prov.name, status=status, raw=raw)
    except Exception:
        return jsonify({"success": False}), 400

    return jsonify({"success": True, "shipment_id": shipment.id})
