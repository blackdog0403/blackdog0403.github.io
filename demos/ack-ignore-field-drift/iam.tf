# EKS Pod Identity roles, one per controller per cluster, so CloudTrail shows
# which cluster's controller made each call. Write actions are scoped to
# resources named "<name_prefix>-*".

locals {
  account = data.aws_caller_identity.current.account_id
  arn_elb = "arn:${data.aws_partition.current.partition}:elasticloadbalancing:${var.region}:${local.account}"
  arn_sqs = "arn:${data.aws_partition.current.partition}:sqs:${var.region}:${local.account}"

  # key = "<cluster>-<controller>"
  pod_identities = {
    blue-ack-elbv2 = { cluster = "blue", namespace = "ack-system", service_account = "ack-elbv2-controller", policy = "ack_elbv2" }
    blue-ack-sqs   = { cluster = "blue", namespace = "ack-system", service_account = "ack-sqs-controller", policy = "ack_sqs" }
    green-ack-sqs  = { cluster = "green", namespace = "ack-system", service_account = "ack-sqs-controller", policy = "ack_sqs" }
    blue-lbc       = { cluster = "blue", namespace = "kube-system", service_account = "aws-load-balancer-controller", policy = "lbc" }
    green-lbc      = { cluster = "green", namespace = "kube-system", service_account = "aws-load-balancer-controller", policy = "lbc" }
  }

  policies = {
    # Platform team on blue: ALB, Listener, TargetGroup through ACK.
    ack_elbv2 = [
      { Effect = "Allow", Action = ["elasticloadbalancing:Describe*"], Resource = "*" },
      {
        Effect = "Allow"
        Action = [
          "elasticloadbalancing:CreateLoadBalancer", "elasticloadbalancing:DeleteLoadBalancer",
          "elasticloadbalancing:ModifyLoadBalancerAttributes", "elasticloadbalancing:SetSecurityGroups",
          "elasticloadbalancing:SetSubnets", "elasticloadbalancing:SetIpAddressType",
          "elasticloadbalancing:CreateTargetGroup", "elasticloadbalancing:DeleteTargetGroup",
          "elasticloadbalancing:ModifyTargetGroup", "elasticloadbalancing:ModifyTargetGroupAttributes",
          "elasticloadbalancing:RegisterTargets", "elasticloadbalancing:DeregisterTargets",
          "elasticloadbalancing:CreateListener", "elasticloadbalancing:DeleteListener",
          "elasticloadbalancing:ModifyListener", "elasticloadbalancing:ModifyListenerAttributes",
          "elasticloadbalancing:AddTags", "elasticloadbalancing:RemoveTags",
        ]
        Resource = [
          "${local.arn_elb}:loadbalancer/app/${local.name}-*/*",
          "${local.arn_elb}:targetgroup/${local.name}-*/*",
          "${local.arn_elb}:listener/app/${local.name}-*/*/*",
        ]
      },
      {
        Effect    = "Allow"
        Action    = "iam:CreateServiceLinkedRole"
        Resource  = "*"
        Condition = { StringEquals = { "iam:AWSServiceName" = "elasticloadbalancing.amazonaws.com" } }
      },
    ]
    # Same permissions on blue and green: run-test-a.sh shows that read-only
    # stops the writes, not IAM.
    ack_sqs = [
      { Effect = "Allow", Action = ["sqs:ListQueues"], Resource = "*" },
      {
        Effect = "Allow"
        Action = [
          "sqs:CreateQueue", "sqs:DeleteQueue", "sqs:GetQueueAttributes", "sqs:SetQueueAttributes",
          "sqs:GetQueueUrl", "sqs:TagQueue", "sqs:UntagQueue", "sqs:ListQueueTags",
        ]
        Resource = "${local.arn_sqs}:${local.name}-*"
      },
    ]
    # TargetGroupBinding only: no Ingress, Service, Gateway, WAF or Shield, and
    # no security group changes (the TGBs have no spec.networking).
    lbc = [
      {
        Effect = "Allow"
        Action = [
          "elasticloadbalancing:DescribeTargetGroups", "elasticloadbalancing:DescribeTargetHealth",
          "elasticloadbalancing:DescribeTargetGroupAttributes", "elasticloadbalancing:DescribeLoadBalancers",
          "elasticloadbalancing:DescribeListeners", "elasticloadbalancing:DescribeRules",
          "elasticloadbalancing:DescribeTags",
          "ec2:DescribeInstances", "ec2:DescribeNetworkInterfaces", "ec2:DescribeSubnets",
          "ec2:DescribeVpcs", "ec2:DescribeSecurityGroups", "ec2:DescribeAvailabilityZones",
          "ec2:DescribeTags", "ec2:DescribeAccountAttributes",
        ]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["elasticloadbalancing:RegisterTargets", "elasticloadbalancing:DeregisterTargets"]
        Resource = "${local.arn_elb}:targetgroup/${local.name}-*/*"
      },
    ]
  }
}

resource "aws_iam_role" "pod_identity" {
  for_each = local.pod_identities
  name     = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "pods.eks.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession"]
      # Session tags Pod Identity adds, as documented under "Setting Conditions":
      # https://docs.aws.amazon.com/eks/latest/userguide/pod-id-role.html
      Condition = {
        StringEquals = {
          "aws:RequestTag/eks-cluster-name"           = aws_eks_cluster.this[each.value.cluster].name
          "aws:RequestTag/kubernetes-namespace"       = each.value.namespace
          "aws:RequestTag/kubernetes-service-account" = each.value.service_account
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "pod_identity" {
  for_each = local.pod_identities
  name     = each.value.policy
  role     = aws_iam_role.pod_identity[each.key].id
  policy   = jsonencode({ Version = "2012-10-17", Statement = local.policies[each.value.policy] })
}

# Associations can exist before the namespace and service account do.
resource "aws_eks_pod_identity_association" "this" {
  for_each        = local.pod_identities
  cluster_name    = aws_eks_cluster.this[each.value.cluster].name
  namespace       = each.value.namespace
  service_account = each.value.service_account
  role_arn        = aws_iam_role.pod_identity[each.key].arn
  depends_on      = [aws_eks_addon.pod_identity_agent]
}
