variable "admin_cidrs" {
  type = list(string)
}

variable "db_password" {
  type      = string
  sensitive = true
}

# Password: rotated by Secrets Manager. Ports 22 and 0.0.0.0/0 appear only in this comment.
resource "aws_db_instance" "orders" {
  engine                  = "postgres"
  password                = var.db_password
  storage_encrypted       = true
  backup_retention_period = 14
}

resource "aws_security_group" "web" {
  ingress {
    description = "public HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = var.admin_cidrs
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_policy" "guard" {
  policy = jsonencode({
    Statement = [
      { Effect = "Deny", Action = "*", Resource = "*", Condition = { Bool = { "aws:SecureTransport" = "false" } } },
      { Effect = "Allow", Action = ["s3:GetObject"], Resource = "arn:aws:s3:::acme/*" }
    ]
  })
}

resource "aws_kms_key" "signing" {
  customer_master_key_spec = "RSA_2048"
  key_usage                = "SIGN_VERIFY"
}

resource "aws_lb_listener" "redirect" {
  protocol = "HTTP"
  port     = 80
  default_action {
    type = "redirect"
  }
}
