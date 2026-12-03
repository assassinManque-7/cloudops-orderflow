"""Orders service: create and fetch food orders; notifies the notifications service."""
import logging
import os
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

NOTIFY_URL = os.getenv("NOTIFY_URL", "http://notifications:8000/notify")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s orders %(message)s")
log = logging.getLogger("orders")

app = FastAPI(title="orders-service")
ORDERS: dict[str, dict] = {}  # DESIGN: in-memory store; swap for RDS/DynamoDB later


class OrderIn(BaseModel):
    customer: str = Field(min_length=1)
    items: list[str] = Field(min_length=1)
    total: float = Field(gt=0)


def notify(order: dict) -> bool:
    """Best-effort notification: an order must not fail because notifications is down."""
    try:
        r = httpx.post(NOTIFY_URL, json={
            "order_id": order["id"],
            "customer": order["customer"],
            "message": f"Order {order['id']} confirmed ({len(order['items'])} items, Rs {order['total']})",
        }, timeout=2.0)
        r.raise_for_status()
        return True
    except httpx.HTTPError as e:
        log.warning("notify failed for %s: %s", order["id"], e)
        return False


@app.get("/health")
def health():
    return {"status": "ok", "service": "orders"}


@app.post("/orders", status_code=201)
def create_order(body: OrderIn):
    order = {
        "id": uuid.uuid4().hex[:8],
        **body.model_dump(),
        "status": "CONFIRMED",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    ORDERS[order["id"]] = order
    order["notified"] = notify(order)
    log.info("order created id=%s notified=%s", order["id"], order["notified"])
    return order


@app.get("/orders/{order_id}")
def get_order(order_id: str):
    if order_id not in ORDERS:
        raise HTTPException(404, "order not found")
    return ORDERS[order_id]


@app.get("/orders")
def list_orders():
    return list(ORDERS.values())
