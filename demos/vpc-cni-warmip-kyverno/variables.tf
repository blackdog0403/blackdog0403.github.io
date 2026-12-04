variable "region" {
  description = "AWS Region. Leave null to use AWS_REGION or AWS_DEFAULT_REGION."
  type        = string
  default     = null
}

# Karpenter v1.15 supports up to 1.36.
variable "kubernetes_version" {
  type    = string
  default = "1.36"
}
