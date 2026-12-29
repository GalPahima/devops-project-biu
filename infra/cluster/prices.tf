# The price file, and the only identity in the app that can read it.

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
  name = "read-prices"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:GetObject"
      Resource = "${aws_s3_bucket.prices.arn}/prices.csv"
    }]
  })
}

resource "aws_eks_pod_identity_association" "app" {
  for_each = toset(["staging", "production"])

  cluster_name    = module.eks.cluster_name
  namespace       = each.key
  service_account = "api"
  role_arn        = aws_iam_role.app.arn
}
