from app.models.shipment import Shipment, ShipmentStatus


def test_logistics_notify_creates_or_updates_shipment(client, app):
    payload = {"tracking_no": "SF123", "status": "delivered"}
    r1 = client.post("/logistics/shunfeng/notify", json=payload)
    assert r1.status_code == 200

    r2 = client.post("/logistics/shunfeng/notify", json=payload)
    assert r2.status_code == 200

    with app.app_context():
        s = Shipment.query.filter_by(provider="shunfeng", tracking_no="SF123").first()
        assert s is not None
        assert s.status in {ShipmentStatus.DELIVERED, ShipmentStatus.IN_TRANSIT}

