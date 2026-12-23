# A small insecure system to try the agent on: copilot run examples
resource "aws_s3_bucket" "reports" {
  bucket = "example-reports"
}

resource "aws_db_instance" "app" {
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  publicly_accessible = true
}

resource "aws_kms_key" "app" {
  description = "application data"
}
