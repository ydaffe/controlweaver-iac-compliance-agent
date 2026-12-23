resource "aws_eks_cluster" "main" {
  name = "main"
  vpc_config {
    subnet_ids = var.subnets
  }
}

resource "aws_cloudtrail" "main" {
  name = "main"
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "app"
  retention_in_days = 14
}

resource "aws_ecr_repository" "app" {
  name = "app"
}
