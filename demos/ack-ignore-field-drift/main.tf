# Short-lived test for ACK ignore-field-drift: one VPC, two EKS clusters
# (blue, green). The ACK controllers and the AWS Load Balancer Controller are
# installed afterwards by setup-addons.sh, so `terraform plan` needs no cluster.
# The ALB, Listener and TargetGroup are created by ACK on blue, not here.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

provider "aws" {
  region  = var.region
  profile = var.profile
  default_tags { tags = { Project = "${var.name_prefix}-test" } }
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  name     = var.name_prefix
  azs      = ["${var.region}a", "${var.region}c"]
  vpc_cidr = "10.70.0.0/16"
  clusters = toset(["blue", "green"])
}

# ---------------- VPC: 2 AZs, public + private, one NAT gateway ----------------
resource "aws_vpc" "this" {
  cidr_block           = local.vpc_cidr
  enable_dns_hostnames = true
  tags                 = { Name = "${local.name}-vpc" }
}

resource "aws_subnet" "public" {
  count             = 2
  vpc_id            = aws_vpc.this.id
  cidr_block        = cidrsubnet(local.vpc_cidr, 8, count.index) # 10.70.0.0/24, 10.70.1.0/24
  availability_zone = local.azs[count.index]
  tags              = { Name = "${local.name}-public-${count.index}" }
}

# Nodes, Pods and the internal ALB live here. /20 leaves room for Pod IPs.
resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.this.id
  cidr_block        = cidrsubnet(local.vpc_cidr, 4, count.index + 1) # 10.70.16.0/20, 10.70.32.0/20
  availability_zone = local.azs[count.index]
  tags              = { Name = "${local.name}-private-${count.index}" }
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${local.name}-igw" }
}

resource "aws_eip" "nat" {
  domain = "vpc"
  tags   = { Name = "${local.name}-nat" }
}

# One NAT gateway for both AZs to save cost. Outbound only (image pulls, AWS APIs).
resource "aws_nat_gateway" "this" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public[0].id
  tags          = { Name = "${local.name}-nat" }
  depends_on    = [aws_internet_gateway.this]
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }
  tags = { Name = "${local.name}-public" }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.this.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.this.id
  }
  tags = { Name = "${local.name}-private" }
}

resource "aws_route_table_association" "private" {
  count          = 2
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

# ---------------- Security group for the internal ALB ----------------
# The ALB itself is created by ACK on blue; this SG is passed to its spec.
resource "aws_security_group" "alb" {
  name        = "${local.name}-alb"
  description = "Internal ALB for the ACK ignore-field-drift test"
  vpc_id      = aws_vpc.this.id
  tags        = { Name = "${local.name}-alb" }
}

resource "aws_vpc_security_group_ingress_rule" "alb_http_from_vpc" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = local.vpc_cidr
}

resource "aws_vpc_security_group_egress_rule" "alb_to_vpc" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = local.vpc_cidr
}

# Health checks and traffic from the ALB to nginx Pods (port 80) on both clusters.
# Managed nodes without a launch template use the cluster security group.
resource "aws_vpc_security_group_ingress_rule" "pods_from_alb" {
  for_each                     = local.clusters
  security_group_id            = aws_eks_cluster.this[each.key].vpc_config[0].cluster_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
  referenced_security_group_id = aws_security_group.alb.id
}

# ---------------- EKS clusters: blue and green ----------------
resource "aws_iam_role" "cluster" {
  name = "${local.name}-cluster"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "eks.amazonaws.com" }, Action = ["sts:AssumeRole", "sts:TagSession"] }]
  })
}

resource "aws_iam_role_policy_attachment" "cluster" {
  role       = aws_iam_role.cluster.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonEKSClusterPolicy"
}

resource "aws_eks_cluster" "this" {
  for_each = local.clusters
  name     = "${local.name}-${each.key}"
  version  = var.kubernetes_version
  role_arn = aws_iam_role.cluster.arn
  vpc_config {
    subnet_ids              = aws_subnet.private[*].id
    endpoint_private_access = true
    endpoint_public_access  = true
    public_access_cidrs     = [var.caller_cidr]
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
  ])
  role       = aws_iam_role.node.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/${each.value}"
}

resource "aws_eks_addon" "vpc_cni" {
  for_each                    = local.clusters
  cluster_name                = aws_eks_cluster.this[each.key].name
  addon_name                  = "vpc-cni"
  resolve_conflicts_on_create = "OVERWRITE"
  resolve_conflicts_on_update = "OVERWRITE"
}

resource "aws_eks_addon" "kube_proxy" {
  for_each     = local.clusters
  cluster_name = aws_eks_cluster.this[each.key].name
  addon_name   = "kube-proxy"
}

resource "aws_eks_addon" "pod_identity_agent" {
  for_each     = local.clusters
  cluster_name = aws_eks_cluster.this[each.key].name
  addon_name   = "eks-pod-identity-agent"
}

# One node per cluster is enough for the controllers and up to ~6 nginx Pods.
# t4g.medium: 2 vCPU, 4 GiB, 17 Pod IPs; every image used is multi-arch.
resource "aws_eks_node_group" "this" {
  for_each        = local.clusters
  cluster_name    = aws_eks_cluster.this[each.key].name
  node_group_name = "default"
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = aws_subnet.private[*].id
  instance_types  = [var.node_instance_type]
  ami_type        = "AL2023_ARM_64_STANDARD"
  scaling_config {
    desired_size = 1
    min_size     = 1
    max_size     = 2
  }
  depends_on = [aws_iam_role_policy_attachment.node, aws_eks_addon.vpc_cni, aws_route_table_association.private]
}

resource "aws_eks_addon" "coredns" {
  for_each     = local.clusters
  cluster_name = aws_eks_cluster.this[each.key].name
  addon_name   = "coredns"
  depends_on   = [aws_eks_node_group.this]
}
