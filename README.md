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

## Cloud infrastructure (Terraform, AWS `ap-southeast-2`)
`infra/terraform` provisions: VPC (2 public + 2 private subnets, IGW, S3/DynamoDB gateway
endpoints, NACL), EC2 web server (nginx, IMDSv2, encrypted EBS, SSM instead of SSH), S3 receipts
bucket (encryption, versioning, TLS-only policy, lifecycle → IA → Glacier IR → expire),
DynamoDB orders table, HTTP API Gateway → order-api Lambda, S3-triggered receipt-processor
Lambda (ETA model from `ml/train.py`), least-privilege IAM roles + permission boundary,
MFA-gated read-only auditor role, SNS notifications/alerts, CloudWatch alarms + dashboard, AWS Budget.

Run from **AWS CloudShell** (already authenticated):
```bash
git clone https://github.com/<you>/cloudops-orderflow.git && cd cloudops-orderflow
bash scripts/cloudshell-setup.sh && source ~/.bashrc
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # set alert_email
terraform init
terraform plan -out tfplan
terraform apply tfplan
terraform output smoke_test                   # run the printed curl commands
# when done (after screenshots):
terraform destroy
```
