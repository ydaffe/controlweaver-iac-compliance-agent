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
