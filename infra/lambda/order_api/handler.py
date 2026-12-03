"""Serverless order API (API Gateway HTTP API -> Lambda -> DynamoDB + S3 receipt + SNS)."""
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
S3 = boto3.client("s3")
SNS = boto3.client("sns")
BUCKET = os.environ["BUCKET_NAME"]
TOPIC_ARN = os.environ.get("NOTIFY_TOPIC_ARN", "")


def _json_default(o):
    return float(o) if isinstance(o, Decimal) else str(o)


def _resp(code, body):
    return {"statusCode": code, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, default=_json_default)}


def create_order(raw_body):
    try:
        body = json.loads(raw_body or "{}", parse_float=Decimal)
    except json.JSONDecodeError:
        return _resp(400, {"error": "invalid JSON"})
    customer, items, total = body.get("customer"), body.get("items"), body.get("total")
    if not customer or not isinstance(items, list) or not items or not total or Decimal(str(total)) <= 0:
        return _resp(422, {"error": "customer, non-empty items[] and positive total are required"})

    order = {
        "order_id": uuid.uuid4().hex[:8],
        "customer": str(customer),
        "items": [str(i) for i in items],
        "total": Decimal(str(total)),
        "status": "CONFIRMED",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    TABLE.put_item(Item=order)
    # Receipt lands in S3 -> triggers the receipt-processor Lambda (ETA model).
    S3.put_object(Bucket=BUCKET, Key=f"receipts/{order['order_id']}.json",
                  Body=json.dumps(order, default=_json_default), ContentType="application/json")
    if TOPIC_ARN:
        try:
            SNS.publish(TopicArn=TOPIC_ARN, Subject="Order confirmed",
                        Message=f"Order {order['order_id']} for {order['customer']} confirmed.")
        except Exception as e:  # best-effort, same as the microservice
            print(f"notify failed: {e}")
    print(json.dumps({"event": "order_created", "order_id": order["order_id"]}))
    return _resp(201, order)


def handler(event, _context):
    route = event.get("routeKey", "")
    if route == "GET /health":
        return _resp(200, {"status": "ok", "service": "order-api-lambda"})
    if route == "POST /orders":
        return create_order(event.get("body"))
    if route == "GET /orders/{id}":
        item = TABLE.get_item(Key={"order_id": event["pathParameters"]["id"]}).get("Item")
        return _resp(200, item) if item else _resp(404, {"error": "order not found"})
    return _resp(404, {"error": f"no route {route}"})
