"""Unit tests for both Lambdas with AWS calls stubbed (no AWS account needed)."""
import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FakeTable:
    def __init__(self):
        self.items = {}
    def put_item(self, Item):
        self.items[Item["order_id"]] = dict(Item)
    def get_item(self, Key):
        it = self.items.get(Key["order_id"])
        return {"Item": it} if it else {}
    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues):
        self.items.setdefault(Key["order_id"], {})["eta_minutes"] = ExpressionAttributeValues[":e"]


class FakeS3:
    def __init__(self):
        self.objects = {}
    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[(Bucket, Key)] = Body
    def get_object(self, Bucket, Key):
        body = self.objects[(Bucket, Key)]
        return {"Body": types.SimpleNamespace(read=lambda: body)}


class FakeSNS:
    def __init__(self):
        self.sent = []
    def publish(self, **kw):
        self.sent.append(kw)


TABLE, S3, SNS = FakeTable(), FakeS3(), FakeSNS()
fake_boto3 = types.ModuleType("boto3")
fake_boto3.resource = lambda name: types.SimpleNamespace(Table=lambda n: TABLE)
fake_boto3.client = lambda name: {"s3": S3, "sns": SNS}[name]
sys.modules["boto3"] = fake_boto3


def load(name, monkeypatch):
    monkeypatch.setenv("TABLE_NAME", "orders")
    monkeypatch.setenv("BUCKET_NAME", "bucket")
    monkeypatch.setenv("NOTIFY_TOPIC_ARN", "arn:aws:sns:x:1:t")
    spec = importlib.util.spec_from_file_location(name, ROOT / name / "handler.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_order_flow_end_to_end(monkeypatch):
    api = load("order_api", monkeypatch)
    proc = load("receipt_processor", monkeypatch)

    r = api.handler({"routeKey": "POST /orders",
                     "body": json.dumps({"customer": "jason", "items": ["dosa", "chai"], "total": 120.5})}, None)
    assert r["statusCode"] == 201
    order = json.loads(r["body"])
    key = f"receipts/{order['order_id']}.json"
    assert ("bucket", key) in S3.objects and SNS.sent

    # simulate the S3 trigger
    proc.handler({"Records": [{"s3": {"bucket": {"name": "bucket"}, "object": {"key": key}}}]}, None)
    got = json.loads(api.handler({"routeKey": "GET /orders/{id}", "pathParameters": {"id": order["order_id"]}}, None)["body"])
    assert 10 <= got["eta_minutes"] <= 90


def test_validation_and_404(monkeypatch):
    api = load("order_api", monkeypatch)
    assert api.handler({"routeKey": "POST /orders", "body": '{"customer":"a","items":[],"total":5}'}, None)["statusCode"] == 422
    assert api.handler({"routeKey": "POST /orders", "body": "not json"}, None)["statusCode"] == 400
    assert api.handler({"routeKey": "GET /orders/{id}", "pathParameters": {"id": "nope"}}, None)["statusCode"] == 404
    assert api.handler({"routeKey": "GET /health"}, None)["statusCode"] == 200
