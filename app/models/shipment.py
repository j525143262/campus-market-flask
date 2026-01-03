"""
Shipment model (enterprise logistics integration placeholder).

For commercial deployments, enterprises can plug in their own carrier/WMS
integration and use this table to persist tracking state and callbacks.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db


class ShipmentStatus:
    PENDING = "pending"
    CREATED = "created"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXCEPTION = "exception"
    CANCELLED = "cancelled"


class Shipment(db.Model):
    __tablename__ = "shipments"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=True, index=True)
    provider = db.Column(db.String(32), nullable=False, index=True, default="manual")
    tracking_no = db.Column(db.String(64), nullable=False, index=True)

    status = db.Column(db.String(32), nullable=False, index=True, default=ShipmentStatus.PENDING)
    last_event_at = db.Column(db.DateTime)
    last_event_raw = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)

    order = db.relationship("Order", backref=db.backref("shipments", lazy="dynamic"))

    __table_args__ = (
        db.UniqueConstraint("provider", "tracking_no", name="uq_shipment_provider_tracking"),
    )

    def __repr__(self):
        return f"<Shipment {self.provider} {self.tracking_no} {self.status}>"

