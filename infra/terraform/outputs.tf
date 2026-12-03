output "api_url" {
  value = aws_apigatewayv2_api.http.api_endpoint
}

output "web_url" {
  value = "http://${aws_instance.web.public_dns}"
}

output "receipts_bucket" {
  value = aws_s3_bucket.receipts.bucket
}

output "orders_table" {
  value = aws_dynamodb_table.orders.name
}

output "dashboard_url" {
  value = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards/dashboard/${aws_cloudwatch_dashboard.main.dashboard_name}"
}

output "smoke_test" {
  value = <<-EOT
    curl -s ${aws_apigatewayv2_api.http.api_endpoint}/health
    curl -s -X POST ${aws_apigatewayv2_api.http.api_endpoint}/orders -H 'content-type: application/json' -d '{"customer":"jason","items":["dosa","chai"],"total":120}'
    # wait ~3s, then GET /orders/<order_id> to see eta_minutes added by the S3-triggered ML Lambda
  EOT
}
