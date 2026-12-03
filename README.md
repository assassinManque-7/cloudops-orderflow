# CloudOps Enterprise Platform — Orders + Notifications

A food-ordering backend (Swiggy-style) built as two microservices:

- **orders** — `POST /orders`, `GET /orders`, `GET /orders/{id}`, `GET /health`
- **notifications** — `POST /notify`, `GET /notifications`, `GET /health`

Creating an order calls notifications over HTTP. Notification is **best-effort**:
if notifications is down, the order still succeeds with `"notified": false`.

## Design decisions (and what changes in production)
| Decision | Now | Production path |
|---|---|---|
| Service-to-service | Sync HTTP | SQS/SNS or EventBridge (async, retries) |
| Storage | In-memory | RDS (Postgres) / DynamoDB |
| Notification channel | Log | SNS / SES |
| Orchestration | kind (local K8s) | EKS |
| Registry | GHCR | ECR |

## Run locally
```bash
# 1. unit tests
cd services/orders && pip install -r requirements.txt -r requirements-dev.txt && python -m pytest -q && cd ../..
cd services/notifications && pip install -r requirements.txt -r requirements-dev.txt && python -m pytest -q && cd ../..

# 2. docker compose
docker compose up --build -d
curl -X POST localhost:8001/orders -H 'content-type: application/json' \
  -d '{"customer":"jason","items":["dosa","chai"],"total":120}'
curl localhost:8002/notifications
docker compose down
```

## Run on Kubernetes (kind)
```bash
kind create cluster --name cloudops --config k8s/kind-config.yaml
docker build -t cloudops/orders:local services/orders
docker build -t cloudops/notifications:local services/notifications
kind load docker-image cloudops/orders:local cloudops/notifications:local --name cloudops

# ingress controller
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl wait -n ingress-nginx --for=condition=ready pod -l app.kubernetes.io/component=controller --timeout=180s

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get pods -n cloudops          # screenshot this

curl -X POST localhost:8080/api/orders/orders -H 'content-type: application/json' \
  -d '{"customer":"jason","items":["biryani"],"total":250}'
curl localhost:8080/api/notifications/notifications
```

## CI/CD (GitHub Actions)
`.github/workflows/ci.yml`: unit tests (matrix per service) → compose-based integration
smoke test → build & push images to GHCR on `main`.
