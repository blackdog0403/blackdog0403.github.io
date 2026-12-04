# Throwaway test: per-instance-size WARM_IP_TARGET / MINIMUM_IP_TARGET for a
# self-managed aws-node DaemonSet (no vpc-cni managed add-on). Test nodes come
# from one Karpenter NodePool that mixes m6i sizes; Karpenter itself, Kyverno
# and CoreDNS run on a small managed node group.
# One account, one Region. No public IPs on nodes, private-only EKS API,
# one NAT gateway for outbound (image pulls, SSM).

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

# Credentials and, unless var.region is set, the Region come from the
# standard AWS environment (AWS_PROFILE, AWS_REGION / AWS_DEFAULT_REGION, ...).
provider "aws" {
  region = var.region
  default_tags { tags = { Project = "vpc-cni-warmip-test" } }
}

data "aws_region" "current" {}

locals {
  name   = "warmip"
  region = data.aws_region.current.region
  azs    = ["${local.region}a", "${local.region}c"]
  cidr   = "10.70.0.0/16"
}

# ---------------- VPC ----------------
resource "aws_vpc" "this" {
  cidr_block           = local.cidr
  enable_dns_hostnames = true
  tags                 = { Name = "${local.name}-vpc" }
}

# NAT gateway only. Nothing else lives here.
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.this.id
  cidr_block        = "10.70.0.0/24"
  availability_zone = local.azs[0]
  tags              = { Name = "${local.name}-public" }
}

# /20 each so subnet size never limits the test. Nodes only use private-0;
# private-1 is there because EKS needs two AZs.
resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.this.id
  cidr_block        = cidrsubnet(local.cidr, 4, count.index + 1) # 10.70.16.0/20, 10.70.32.0/20
  availability_zone = local.azs[count.index]
  tags = merge(
    { Name = "${local.name}-private-${count.index}" },
    count.index == 0 ? { "karpenter.sh/discovery" = local.name } : {}
  )
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
}

resource "aws_eip" "nat" {
  domain = "vpc"
}

# Outbound only. Nothing inbound from the internet.
resource "aws_nat_gateway" "this" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public.id
  depends_on    = [aws_internet_gateway.this]
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.this.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.this.id
  }
}

resource "aws_route_table_association" "private" {
  count          = 2
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

# ---------------- EKS (private API only) ----------------
resource "aws_iam_role" "cluster" {
  name = "${local.name}-cluster"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "eks.amazonaws.com" }, Action = ["sts:AssumeRole", "sts:TagSession"] }]
  })
}

resource "aws_iam_role_policy_attachment" "cluster" {
  role       = aws_iam_role.cluster.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
}

# No aws_eks_addon resources on purpose: bootstrap_self_managed_addons puts in
# plain aws-node / kube-proxy / CoreDNS manifests: the self-managed setup under test.
resource "aws_eks_cluster" "this" {
  name                          = local.name
  version                       = var.kubernetes_version
  role_arn                      = aws_iam_role.cluster.arn
  bootstrap_self_managed_addons = true
  vpc_config {
    subnet_ids              = aws_subnet.private[*].id
    endpoint_private_access = true
    endpoint_public_access  = false
  }
  access_config {
    authentication_mode                         = "API"
    bootstrap_cluster_creator_admin_permissions = true
  }
  depends_on = [aws_iam_role_policy_attachment.cluster]
}

resource "aws_iam_role" "node" {
  name = "${local.name}-node"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "node" {
  for_each = toset([
    "AmazonEKSWorkerNodePolicy",
    "AmazonEKS_CNI_Policy",
    "AmazonEC2ContainerRegistryReadOnly",
    "AmazonSSMManagedInstanceCore", # SSM tunnel to the private EKS API
  ])
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/${each.value}"
}

# Karpenter nodes use the cluster security group, same as the managed nodes.
resource "aws_ec2_tag" "cluster_sg_discovery" {
  resource_id = aws_eks_cluster.this.vpc_config[0].cluster_security_group_id
  key         = "karpenter.sh/discovery"
  value       = local.name
}

# Hosts Karpenter, Kyverno and CoreDNS (and the SSM tunnel). Not measured.
# A different family from the test nodes so it never matches a size rule.
resource "aws_eks_node_group" "system" {
  cluster_name    = aws_eks_cluster.this.name
  node_group_name = "system"
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = [aws_subnet.private[0].id]
  instance_types  = ["t3.large"]
  ami_type        = "AL2023_x86_64_STANDARD"
  labels          = { role = "system" }
  scaling_config {
    desired_size = 1
    min_size     = 1
    max_size     = 1
  }
  depends_on = [aws_iam_role_policy_attachment.node, aws_route_table_association.private]
}

# ---------------- Karpenter controller (IRSA) ----------------
# Karpenter nodes reuse the node role, so the access entry the managed node
# group created already covers them. No interruption queue (on-demand only).
resource "aws_iam_openid_connect_provider" "this" {
  url            = aws_eks_cluster.this.identity[0].oidc[0].issuer
  client_id_list = ["sts.amazonaws.com"]
}

locals {
  oidc = replace(aws_iam_openid_connect_provider.this.url, "https://", "")
}

resource "aws_iam_role" "karpenter" {
  name = "${local.name}-karpenter"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.this.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = { StringEquals = {
        "${local.oidc}:aud" = "sts.amazonaws.com"
        "${local.oidc}:sub" = "system:serviceaccount:kube-system:karpenter"
      } }
    }]
  })
}

# Trimmed from the Karpenter v1.15 getting-started CloudFormation policy.
resource "aws_iam_role_policy" "karpenter" {
  role = aws_iam_role.karpenter.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "EC2"
        Effect = "Allow"
        Action = [
          "ec2:RunInstances", "ec2:CreateFleet", "ec2:CreateLaunchTemplate", "ec2:CreateTags",
          "ec2:DescribeCapacityReservations", "ec2:DescribeImages", "ec2:DescribeInstances",
          "ec2:DescribeInstanceStatus", "ec2:DescribeInstanceTypeOfferings", "ec2:DescribeInstanceTypes",
          "ec2:DescribeLaunchTemplates", "ec2:DescribePlacementGroups", "ec2:DescribeSecurityGroups",
          "ec2:DescribeSpotPriceHistory", "ec2:DescribeSubnets",
        ]
        Resource  = "*"
        Condition = { StringEquals = { "aws:RequestedRegion" = local.region } }
      },
      {
        Sid       = "EC2DeleteOwned"
        Effect    = "Allow"
        Action    = ["ec2:TerminateInstances", "ec2:DeleteLaunchTemplate"]
        Resource  = "*"
        Condition = { StringEquals = { "aws:ResourceTag/kubernetes.io/cluster/${local.name}" = "owned" } }
      },
      {
        Sid      = "PassNodeRole"
        Effect   = "Allow"
        Action   = "iam:PassRole"
        Resource = aws_iam_role.node.arn
      },
      {
        Sid    = "InstanceProfiles"
        Effect = "Allow"
        Action = [
          "iam:CreateInstanceProfile", "iam:TagInstanceProfile", "iam:AddRoleToInstanceProfile",
          "iam:RemoveRoleFromInstanceProfile", "iam:DeleteInstanceProfile",
          "iam:GetInstanceProfile", "iam:ListInstanceProfiles",
        ]
        Resource = "*"
      },
      { Sid = "Cluster", Effect = "Allow", Action = "eks:DescribeCluster", Resource = aws_eks_cluster.this.arn },
      { Sid = "SSM", Effect = "Allow", Action = "ssm:GetParameter", Resource = "arn:aws:ssm:${local.region}::parameter/aws/service/*" },
      { Sid = "Pricing", Effect = "Allow", Action = "pricing:GetProducts", Resource = "*" },
    ]
  })
}
