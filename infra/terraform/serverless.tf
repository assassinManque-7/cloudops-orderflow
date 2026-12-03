# ---------- Serverless: HTTP API -> order-api Lambda; S3 receipt -> receipt-processor Lambda ----------
data "archive_file" "order_api" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda/order_api"
  output_path = "${path.module}/build/order_api.zip"
}

data "archive_file" "receipt_processor" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda/receipt_processor"
  output_path = "${path.module}/build/receipt_processor.zip"
}

resource "aws_cloudwatch_log_group" "order_api" {
  name              = "/aws/lambda/${var.project}-order-api"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "receipt_processor" {
  name              = "/aws/lambda/${var.project}-receipt-processor"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "api_access" {
  name              = "/aws/apigateway/${var.project}-http-api"
  retention_in_days = 7
}

resource "aws_lambda_function" "order_api" {
  function_name    = "${var.project}-order-api"
  role             = aws_iam_role.order_api.arn
  runtime          = "python3.12"
  handler          = "handler.handler"
  filename         = data.archive_file.order_api.output_path
  source_code_hash = data.archive_file.order_api.output_base64sha256
  timeout          = 10
  memory_size      = 256

  environment {
    variables = {
      TABLE_NAME       = aws_dynamodb_table.orders.name
      BUCKET_NAME      = aws_s3_bucket.receipts.bucket
      NOTIFY_TOPIC_ARN = aws_sns_topic.notifications.arn
    }
  }
  tracing_config { mode = "Active" }
  depends_on = [aws_cloudwatch_log_group.order_api]
}

resource "aws_lambda_function" "receipt_processor" {
  function_name    = "${var.project}-receipt-processor"
  role             = aws_iam_role.receipt_processor.arn
  runtime          = "python3.12"
  handler          = "handler.handler"
  filename         = data.archive_file.receipt_processor.output_path
  source_code_hash = data.archive_file.receipt_processor.output_base64sha256
  timeout          = 15
  memory_size      = 256

  environment {
    variables = { TABLE_NAME = aws_dynamodb_table.orders.name }
  }
  depends_on = [aws_cloudwatch_log_group.receipt_processor]
}

# S3 event trigger
resource "aws_lambda_permission" "s3_invoke" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.receipt_processor.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.receipts.arn
}

resource "aws_s3_bucket_notification" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  lambda_function {
    lambda_function_arn = aws_lambda_function.receipt_processor.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "receipts/"
    filter_suffix       = ".json"
  }
  depends_on = [aws_lambda_permission.s3_invoke]
}

# API Gateway (HTTP API)
resource "aws_apigatewayv2_api" "http" {
  name          = "${var.project}-http-api"
  protocol_type = "HTTP"
  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST"]
    allow_headers = ["content-type"]
  }
}

resource "aws_apigatewayv2_integration" "order_api" {
  api_id                 = aws_apigatewayv2_api.http.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.order_api.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "routes" {
  for_each  = toset(["GET /health", "POST /orders", "GET /orders/{id}"])
  api_id    = aws_apigatewayv2_api.http.id
  route_key = each.value
  target    = "integrations/${aws_apigatewayv2_integration.order_api.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.http.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = 20
    throttling_rate_limit  = 10
  }

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_access.arn
    format = jsonencode({
      requestId = "$context.requestId", ip = "$context.identity.sourceIp", route = "$context.routeKey",
      status = "$context.status", latencyMs = "$context.responseLatency"
    })
  }
}

resource "aws_lambda_permission" "apigw_invoke" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.order_api.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http.execution_arn}/*/*"
}
