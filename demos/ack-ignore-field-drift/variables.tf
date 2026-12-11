variable "profile" {
  description = "AWS CLI profile to use. Leave null to use AWS_PROFILE or the default credential chain."
  type        = string
  default     = null
}

variable "region" {
  type    = string
  default = "ap-northeast-2"
}

variable "name_prefix" {
  description = "Prefix on every resource name. IAM policies are scoped to it."
  type        = string
  default     = "ackifd"
  validation {
    # ALB and target group names are limited to 32 characters; the scripts add "-alb" and "-tg".
    condition     = can(regex("^[a-z][a-z0-9-]{1,11}$", var.name_prefix))
    error_message = "Use 2-12 lowercase letters, digits or hyphens, starting with a letter."
  }
}

variable "caller_cidr" {
  description = "CIDR allowed to reach the public EKS API endpoints, for example your public IP as x.x.x.x/32."
  type        = string
  validation {
    condition     = can(cidrhost(var.caller_cidr, 0)) && !endswith(var.caller_cidr, "/0")
    error_message = "Give a valid IPv4 CIDR narrower than /0."
  }
}

variable "kubernetes_version" {
  type    = string
  default = "1.37"
}

variable "node_instance_type" {
  description = "Graviton burstable size: fits ACK, LBC, CoreDNS and a few nginx Pods on one node."
  type        = string
  default     = "t4g.medium"
}
