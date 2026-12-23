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
