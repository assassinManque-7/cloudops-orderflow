from fastapi.testclient import TestClient

import app as notifications

client = TestClient(notifications.app)


def test_health():
    assert client.get("/health").json()["service"] == "notifications"


def test_notify_records():
    r = client.post("/notify", json={"order_id": "abc", "customer": "jason", "message": "hi"})
    assert r.json() == {"delivered": True}
    assert client.get("/notifications").json()[-1]["order_id"] == "abc"
