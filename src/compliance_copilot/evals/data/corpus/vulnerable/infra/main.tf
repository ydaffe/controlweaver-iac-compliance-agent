variable "open_cidr" {
  default = "0.0.0.0/0"
}

variable "db_name" {
  type = string
}

resource "aws_s3_bucket" "uploads" {
  bucket = "acme-uploads"
}

resource "aws_s3_bucket_acl" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  acl    = "public-read"
}

resource "aws_security_group" "bastion" {
  name = "bastion"

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.open_cidr]
  }
}

resource "aws_db_instance" "orders" {
  identifier              = var.db_name
  engine                  = "postgres"
  password                = "correct-horse"
  publicly_accessible     = true
  backup_retention_period = 1
}

resource "aws_iam_policy" "deploy" {
  name = "deploy"
  policy = jsonencode({
    Statement = [{ Effect = "Allow", Action = "*", Resource = "*" }]
  })
}

resource "aws_kms_key" "app" {
  description = "app"
}

resource "aws_instance" "worker" {
  ami           = "ami-0123456789"
  instance_type = "t3.small"
}

resource "aws_lb_listener" "web" {
  protocol = "HTTP"
  port     = 80
  default_action {
    type = "forward"
  }
}
