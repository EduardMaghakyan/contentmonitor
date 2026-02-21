# --- ECR Repository ---

resource "aws_ecr_repository" "app" {
  name                 = local.name_prefix
  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

# --- DynamoDB Table ---

resource "aws_dynamodb_table" "results" {
  name         = "${local.name_prefix}-results"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "job_id"

  attribute {
    name = "job_id"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

# --- S3 Bucket ---

resource "aws_s3_bucket" "archives" {
  bucket_prefix = "${local.name_prefix}-archives-"
  force_destroy = true
}

resource "aws_s3_bucket_lifecycle_configuration" "archives" {
  bucket = aws_s3_bucket.archives.id

  rule {
    id     = "transition-to-ia"
    status = "Enabled"

    filter {}

    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }

    expiration {
      days = 365
    }
  }
}

# --- Secrets Manager ---

resource "aws_secretsmanager_secret" "api_keys" {
  name                    = "${local.name_prefix}-api-keys"
  recovery_window_in_days = 0 # Immediate delete for demo
}

resource "aws_secretsmanager_secret_version" "api_keys" {
  secret_id = aws_secretsmanager_secret.api_keys.id
  secret_string = jsonencode({
    ASSEMBLYAI_API_KEY    = "placeholder-set-via-console"
    SIGHTENGINE_API_USER  = "placeholder-set-via-console"
    SIGHTENGINE_API_SECRET = "placeholder-set-via-console"
    ANTHROPIC_API_KEY     = "placeholder-set-via-console"
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}

# --- CloudWatch Log Group ---

resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/${local.name_prefix}"
  retention_in_days = 14
}
