"""Train a tiny delivery-ETA regression model and export it for the receipt-processor Lambda.

Features: [item_count, order_total_rs, is_peak_hour]  ->  target: delivery minutes.
Data is synthetic (no real delivery data available); see docs for the production pipeline.
"""
import json
from pathlib import Path

import numpy as np

rng = np.random.default_rng(42)
n = 5000
items = rng.integers(1, 8, n)
total = items * rng.uniform(60, 220, n)
peak = rng.integers(0, 2, n)
eta = 18 + 2.5 * items + 0.01 * total + 9 * peak + rng.normal(0, 4, n)

X = np.column_stack([np.ones(n), items, total, peak])
split = int(n * 0.8)
w, *_ = np.linalg.lstsq(X[:split], eta[:split], rcond=None)
pred = X[split:] @ w
mae = float(np.mean(np.abs(pred - eta[split:])))

model = {"version": "eta-linreg-v1", "intercept": round(float(w[0]), 4),
         "coef": [round(float(c), 4) for c in w[1:]],
         "features": ["item_count", "order_total_rs", "is_peak_hour"], "test_mae_minutes": round(mae, 2)}
out = Path(__file__).resolve().parents[1] / "infra/lambda/receipt_processor/model.json"
out.write_text(json.dumps(model, indent=2))
print(json.dumps(model, indent=2))
