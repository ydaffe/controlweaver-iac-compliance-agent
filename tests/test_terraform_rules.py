from helpers import tf

BUCKET = 'resource "aws_s3_bucket" "b" {\n bucket = "b"\n}\n'
BLOCK = """resource "aws_s3_bucket_public_access_block" "b" {
  bucket                  = aws_s3_bucket.b.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = %s
}
"""


def test_tf001_public_access_block():
    assert "TF001" in tf(BUCKET)
    assert "TF001" in tf(BUCKET + BLOCK % "false")
    assert "TF001" not in tf(BUCKET + BLOCK % "true")


def test_tf002_public_acl():
    acl = 'resource "aws_s3_bucket_acl" "b" {\n bucket = "b"\n acl = "%s"\n}\n'
    assert "TF002" in tf(acl % "public-read")
    assert "TF002" not in tf(acl % "private")


def test_tf003_bucket_encryption():
    config = """resource "aws_s3_bucket_server_side_encryption_configuration" "b" {
  bucket = "b"
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "%s"
    }
  }
}
"""
    assert "TF003" in tf(BUCKET)
    assert "TF003" in tf(BUCKET + config % "AES256")
    assert "TF003" not in tf(BUCKET + config % "aws:kms")
    by_reference = config.replace('"b"\n  rule', "aws_s3_bucket.b.id\n  rule")
    assert "TF003" in tf(BUCKET + by_reference % "AES256")


def test_tf004_bucket_versioning():
    versioning = """resource "aws_s3_bucket_versioning" "b" {
  bucket = aws_s3_bucket.b.id
  versioning_configuration {
    status = "%s"
  }
}
"""
    assert "TF004" in tf(BUCKET)
    assert "TF004" in tf(BUCKET + versioning % "Suspended")
    assert "TF004" not in tf(BUCKET + versioning % "Enabled")


def test_tf005_open_ingress():
    group = """resource "aws_security_group" "g" {
  ingress {
    from_port   = %d
    to_port     = %d
    protocol    = "tcp"
    cidr_blocks = ["%s"]
  }
}
"""
    assert "TF005" in tf(group % (22, 22, "0.0.0.0/0"))
    assert "TF005" in tf(group % (0, 65535, "0.0.0.0/0"))
    assert "TF005" not in tf(group % (443, 443, "0.0.0.0/0"))
    assert "TF005" not in tf(group % (22, 22, "10.0.0.0/8"))


def test_tf005_ignores_egress_rules():
    egress = """resource "aws_security_group_rule" "r" {
  type        = "egress"
  from_port   = 0
  to_port     = 0
  protocol    = "-1"
  cidr_blocks = ["0.0.0.0/0"]
}
"""
    assert "TF005" not in tf(egress)
    assert "TF005" in tf(egress.replace('"egress"', '"ingress"'))


def db(line: str = "") -> set[str]:
    return tf(f'resource "aws_db_instance" "d" {{\n engine = "postgres"\n {line}\n}}\n')


def test_tf006_database_encryption():
    assert "TF006" in db()
    assert "TF006" not in db("storage_encrypted = true")
    assert "TF006" not in db("storage_encrypted = var.encrypt")


def test_tf007_public_database():
    assert "TF007" in db("publicly_accessible = true")
    assert "TF007" not in db()


def test_tf008_database_backups():
    assert "TF008" in db()
    assert "TF008" in db("backup_retention_period = 1")
    assert "TF008" not in db("backup_retention_period = 14")


def test_tf009_iam_wildcard():
    policy = """resource "aws_iam_policy" "p" {
  policy = jsonencode({
    Statement = [{
      Effect   = "%s"
      Action   = "%s"
      Resource = "*"
    }]
  })
}
"""
    assert "TF009" in tf(policy % ("Allow", "*"))
    assert "TF009" not in tf(policy % ("Deny", "*"))
    assert "TF009" not in tf(policy % ("Allow", "s3:GetObject"))


def test_tf009_reads_heredocs_and_policy_documents():
    heredoc = """resource "aws_iam_role_policy" "p" {
  policy = <<EOF
{"Statement": [{"Effect": "Allow", "Action": ["*"], "Resource": "*"}]}
EOF
}
"""
    document = """data "aws_iam_policy_document" "p" {
  statement {
    actions   = ["*"]
    resources = ["*"]
  }
}
"""
    assert "TF009" in tf(heredoc)
    assert "TF009" in tf(document)


def test_tf010_cloudtrail_validation():
    trail = 'resource "aws_cloudtrail" "t" {\n name = "t"\n %s\n}\n'
    assert "TF010" in tf(trail % "")
    assert "TF010" not in tf(trail % "enable_log_file_validation = true")


def test_tf011_kms_rotation():
    key = 'resource "aws_kms_key" "k" {\n description = "k"\n %s\n}\n'
    assert "TF011" in tf(key % "")
    assert "TF011" not in tf(key % "enable_key_rotation = true")
    # Asymmetric keys do not support automatic rotation.
    assert "TF011" not in tf(key % 'customer_master_key_spec = "RSA_2048"')


def eks(vpc: str = "", extra: str = "") -> set[str]:
    config = f"vpc_config {{\n  {vpc}\n }}"
    return tf(f'resource "aws_eks_cluster" "c" {{\n name = "c"\n {extra}\n {config}\n}}\n')


def test_tf012_eks_endpoint():
    assert "TF012" in eks()
    assert "TF012" not in eks("endpoint_public_access = false")
    assert "TF012" not in eks('public_access_cidrs = ["203.0.113.0/24"]')


def test_tf013_eks_logging():
    assert "TF013" in eks()
    assert "TF013" in eks(extra='enabled_cluster_log_types = ["api"]')
    assert "TF013" not in eks(extra='enabled_cluster_log_types = ["api", "audit", "authenticator"]')


def test_tf014_imdsv1():
    vm = 'resource "aws_instance" "i" {\n ami = "ami-1"\n %s\n}\n'
    assert "TF014" in tf(vm % "")
    assert "TF014" not in tf(vm % 'metadata_options {\n  http_tokens = "required"\n }')
    assert "TF014" not in tf(vm % 'metadata_options {\n  http_endpoint = "disabled"\n }')


def test_tf015_log_retention():
    group = 'resource "aws_cloudwatch_log_group" "g" {\n name = "g"\n %s\n}\n'
    assert "TF015" in tf(group % "")
    assert "TF015" in tf(group % "retention_in_days = 30")
    assert "TF015" not in tf(group % "retention_in_days = 365")


def test_tf016_http_listener():
    listener = """resource "aws_lb_listener" "l" {
  protocol = "%s"
  default_action {
    type = "%s"
  }
}
"""
    assert "TF016" in tf(listener % ("HTTP", "forward"))
    assert "TF016" not in tf(listener % ("HTTP", "redirect"))
    assert "TF016" not in tf(listener % ("HTTPS", "forward"))


def test_tf017_ecr_scanning():
    repo = 'resource "aws_ecr_repository" "r" {\n name = "r"\n %s\n}\n'
    assert "TF017" in tf(repo % "")
    assert "TF017" not in tf(repo % "image_scanning_configuration {\n  scan_on_push = true\n }")


def test_tf018_hardcoded_password():
    assert "TF018" in db('password = "hunter2-literal"')
    assert "TF018" not in db("password = var.db_password")


def test_tf018_does_not_leak_the_password():
    from helpers import scan_text

    text = 'resource "aws_db_instance" "d" {\n password = "hunter2-literal"\n}\n'
    assert "hunter2" not in "".join(f.model_dump_json() for f in scan_text(text, "main.tf"))
