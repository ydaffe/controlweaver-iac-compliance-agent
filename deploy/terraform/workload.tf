resource "aws_ecr_repository" "main" {
  name                 = var.name
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = aws_kms_key.main.arn
  }
}

# The pod may call the listed models and nothing else in AWS.
data "aws_iam_policy_document" "bedrock" {
  count = length(var.bedrock_model_arns) > 0 ? 1 : 0
  statement {
    actions   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
    resources = var.bedrock_model_arns
  }
}

resource "aws_iam_role" "workload" {
  name               = "${var.name}-workload"
  assume_role_policy = data.aws_iam_policy_document.pod_identity.json
}

resource "aws_iam_role_policy" "bedrock" {
  count  = length(var.bedrock_model_arns) > 0 ? 1 : 0
  name   = "invoke-listed-models"
  role   = aws_iam_role.workload.id
  policy = data.aws_iam_policy_document.bedrock[0].json
}

resource "aws_eks_pod_identity_association" "workload" {
  cluster_name    = aws_eks_cluster.main.name
  namespace       = var.name
  service_account = var.name
  role_arn        = aws_iam_role.workload.arn
}

output "repository_url" {
  value = aws_ecr_repository.main.repository_url
}

output "connect" {
  value = "aws eks update-kubeconfig --name ${aws_eks_cluster.main.name} --region ${var.region}"
}
