output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.main.dns_name
}

output "ecr_repository_url" {
  description = "URL of the ECR repository"
  value       = aws_ecr_repository.app.repository_url
}

output "dynamodb_table_name" {
  description = "Name of the DynamoDB results table"
  value       = aws_dynamodb_table.results.name
}

output "api_gateway_url" {
  description = "URL of the Lambda API Gateway (alternative deployment)"
  value       = aws_apigatewayv2_stage.lambda.invoke_url
}
