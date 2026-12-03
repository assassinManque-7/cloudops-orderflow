import httpx
from fastapi.testclient import TestClient

import app as orders

client = TestClient(orders.app)


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_create_and_get_order(monkeypatch):
    sent = []
    monkeypatch.setattr(orders.httpx, "post", lambda url, json, timeout: sent.append(json) or httpx.Response(200, request=httpx.Request("POST", url)))
    r = client.post("/orders", json={"customer": "jason", "items": ["dosa", "chai"], "total": 120})
    assert r.status_code == 201
    body = r.json()
    assert body["notified"] is True and sent[0]["order_id"] == body["id"]
    assert client.get(f"/orders/{body['id']}").json()["customer"] == "jason"


def test_order_survives_notification_outage(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(orders.httpx, "post", boom)
    r = client.post("/orders", json={"customer": "a", "items": ["idli"], "total": 40})
    assert r.status_code == 201 and r.json()["notified"] is False


def test_validation():
    assert client.post("/orders", json={"customer": "a", "items": [], "total": 10}).status_code == 422
    assert client.get("/orders/nope").status_code == 404
