"""S3-triggered Lambda: reads a new order receipt, predicts delivery ETA, writes it to DynamoDB."""
import json
import os
import urllib.parse
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import boto3

S3 = boto3.client("s3")
TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
MODEL = json.loads((Path(__file__).parent / "model.json").read_text())


def features(order):
    hour = datetime.fromisoformat(order["created_at"]).hour
    ist_hour = (hour + 5) % 24  # rough UTC -> IST
    peak = 1.0 if ist_hour in (12, 13, 19, 20, 21) else 0.0
    return [len(order["items"]), float(order["total"]), peak]


def predict(x):
    return MODEL["intercept"] + sum(w * v for w, v in zip(MODEL["coef"], x))


def handler(event, _context):
    for rec in event["Records"]:
        bucket = rec["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(rec["s3"]["object"]["key"])
        order = json.loads(S3.get_object(Bucket=bucket, Key=key)["Body"].read())
        eta = max(10, round(predict(features(order))))
        TABLE.update_item(
            Key={"order_id": order["order_id"]},
            UpdateExpression="SET eta_minutes = :e, model_version = :v",
            ExpressionAttributeValues={":e": Decimal(eta), ":v": MODEL["version"]},
        )
        print(json.dumps({"event": "eta_predicted", "order_id": order["order_id"], "eta_minutes": eta}))
    return {"processed": len(event["Records"])}
