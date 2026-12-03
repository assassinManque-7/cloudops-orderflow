"""Notifications service: receives order events and records/sends notifications."""
import logging
from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s notifications %(message)s")
log = logging.getLogger("notifications")

app = FastAPI(title="notifications-service")
SENT: list[dict] = []  # DESIGN: in-memory; in cloud this becomes SNS/SES or a queue consumer


class NotifyIn(BaseModel):
    order_id: str
    customer: str
    message: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "notifications"}


@app.post("/notify")
def notify(body: NotifyIn):
    record = {**body.model_dump(), "channel": "log", "sent_at": datetime.now(timezone.utc).isoformat()}
    SENT.append(record)
    log.info("notify customer=%s order=%s", body.customer, body.order_id)
    return {"delivered": True}


@app.get("/notifications")
def list_notifications():
    return SENT
