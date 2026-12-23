variable "name" {
  type    = string
  default = "compliance-copilot"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "admin_cidrs" {
  description = "Networks that may reach the Kubernetes API, such as your office or VPN"
  type        = list(string)
  validation {
    condition     = length(var.admin_cidrs) > 0 && !contains(var.admin_cidrs, "0.0.0.0/0")
    error_message = "List specific networks. The API must not be open to the internet."
  }
}

variable "bedrock_model_arns" {
  description = "Models the copilot may call. Empty means no Bedrock access."
  type        = list(string)
  default     = []
}

variable "kubernetes_version" {
  description = "An EKS version that is in standard support"
  type        = string
}
