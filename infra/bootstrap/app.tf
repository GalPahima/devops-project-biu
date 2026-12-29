# The price file, and the role the app uses. The role can read that one file and send metrics.

resource "aws_s3_bucket" "prices" {
  bucket        = "devops-biu-prices-galpahima"
  force_destroy = true # the file can be downloaded again, so destroy may delete it
}

resource "aws_s3_bucket_public_access_block" "prices" {
  bucket                  = aws_s3_bucket.prices.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_role" "app" {
  name = "devops-biu-app"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "pods.eks.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession"]
    }]
  })
}

resource "aws_iam_role_policy" "app" {
  name = "app"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${aws_s3_bucket.prices.arn}/prices.csv"
      },
      {
        Effect    = "Allow"
        Action    = "cloudwatch:PutMetricData"
        Resource  = "*" # this action has no resources; the namespace is the limit
        Condition = { StringEquals = { "cloudwatch:namespace" = "PaperEdge" } }
      },
    ]
  })
}
