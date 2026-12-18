variable "profile" {
  description = "AWS CLI profile. Leave null to use AWS_PROFILE or the default credential chain."
  type        = string
  default     = null
}

variable "region" {
  type    = string
  default = "ap-northeast-2"
}

# Karpenter v1.15 supports up to 1.36.
variable "kubernetes_version" {
  type    = string
  default = "1.36"
}
