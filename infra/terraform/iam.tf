# ---------- IAM: least-privilege Lambda roles + permission boundary + MFA-gated auditor role ----------

# Permission boundary: the MAX any app role in this project can ever do, regardless of attached policies.
resource "aws_iam_policy" "boundary" {
  name        = "${var.project}-permission-boundary"
  description = "Upper bound for ${var.project} workload roles"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowProjectServicesOnly"
        Effect = "Allow"
        Action = ["dynamodb:*", "s3:*", "sns:Publish", "logs:*", "cloudwatch:PutMetricData", "xray:Put*"]
        Resource = "*"
      },
      {
        Sid      = "DenyIamChanges"
        Effect   = "Deny"
        Action   = ["iam:*", "organizations:*", "account:*"]
        Resource = "*"
      }
    ]
  })
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# --- order-api Lambda role: write orders, put receipts, publish notifications ---
resource "aws_iam_role" "order_api" {
  name                 = "${var.project}-order-api-role"
  assume_role_policy   = data.aws_iam_policy_document.lambda_assume.json
  permissions_boundary = aws_iam_policy.boundary.arn
}

resource "aws_iam_role_policy" "order_api" {
  name = "least-privilege"
  role = aws_iam_role.order_api.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["dynamodb:PutItem", "dynamodb:GetItem"], Resource = aws_dynamodb_table.orders.arn },
      { Effect = "Allow", Action = ["s3:PutObject"], Resource = "${aws_s3_bucket.receipts.arn}/receipts/*" },
      { Effect = "Allow", Action = ["sns:Publish"], Resource = aws_sns_topic.notifications.arn },
      { Effect = "Allow", Action = ["xray:PutTraceSegments", "xray:PutTelemetryRecords"], Resource = "*" },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.order_api.arn}:*" }
    ]
  })
}

# --- receipt-processor Lambda role: read receipts, update ETA ---
resource "aws_iam_role" "receipt_processor" {
  name                 = "${var.project}-receipt-processor-role"
  assume_role_policy   = data.aws_iam_policy_document.lambda_assume.json
  permissions_boundary = aws_iam_policy.boundary.arn
}

resource "aws_iam_role_policy" "receipt_processor" {
  name = "least-privilege"
  role = aws_iam_role.receipt_processor.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject"], Resource = "${aws_s3_bucket.receipts.arn}/receipts/*" },
      { Effect = "Allow", Action = ["dynamodb:UpdateItem"], Resource = aws_dynamodb_table.orders.arn },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.receipt_processor.arn}:*" }
    ]
  })
}

# --- Role-based human access: read-only auditor role, assumable only with MFA ---
resource "aws_iam_role" "auditor" {
  name = "${var.project}-auditor"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
      Action    = "sts:AssumeRole"
      Condition = { Bool = { "aws:MultiFactorAuthPresent" = "true" } }
    }]
  })
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "auditor_ro" {
  role       = aws_iam_role.auditor.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}
