# ---------------- Runner instance ----------------
# Runs the measurements inside the VPC: remote.sh start uploads this folder to
# the bucket and starts runner/on-runner.sh with SSM Run Command. Nothing then
# depends on a laptop staying awake or on an SSM tunnel; results go back
# through the same bucket.

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "runner" {
  bucket        = "${local.name}-runner-${data.aws_caller_identity.current.account_id}"
  force_destroy = true # holds only the scripts and test results
}

resource "aws_s3_bucket_public_access_block" "runner" {
  bucket                  = aws_s3_bucket.runner.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_role" "runner" {
  name = "${local.name}-runner"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "runner_ssm" {
  role       = aws_iam_role.runner.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# What the scripts call: describe the cluster (kubeconfig, versions.sh), count
# branch ENIs, read node AMIs, look up CloudTrail, read and write the bucket.
resource "aws_iam_role_policy" "runner" {
  role = aws_iam_role.runner.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "eks:DescribeCluster", Resource = aws_eks_cluster.this.arn },
      {
        Effect   = "Allow"
        Action   = ["ec2:DescribeNetworkInterfaces", "ec2:DescribeInstances", "ec2:DescribeImages", "cloudtrail:LookupEvents"]
        Resource = "*"
      },
      { Effect = "Allow", Action = "s3:ListBucket", Resource = aws_s3_bucket.runner.arn },
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = "${aws_s3_bucket.runner.arn}/*" },
    ]
  })
}

resource "aws_iam_instance_profile" "runner" {
  name = "${local.name}-runner"
  role = aws_iam_role.runner.name
}

# Cluster-wide admin: cleanup.sh deletes the namespace and the NodeClaims.
resource "aws_eks_access_entry" "runner" {
  cluster_name  = aws_eks_cluster.this.name
  principal_arn = aws_iam_role.runner.arn
  type          = "STANDARD"
}

resource "aws_eks_access_policy_association" "runner" {
  cluster_name  = aws_eks_cluster.this.name
  principal_arn = aws_iam_role.runner.arn
  policy_arn    = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"
  access_scope { type = "cluster" }
  depends_on = [aws_eks_access_entry.runner]
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# AL2023 comes with python3, the AWS CLI and the SSM agent; on-runner.sh adds
# kubectl. The cluster security group lets it reach the private EKS API, the
# same way the nodes do. No public IP; outbound through the NAT gateway.
resource "aws_instance" "runner" {
  ami                    = data.aws_ssm_parameter.al2023.insecure_value
  instance_type          = "t3.small"
  subnet_id              = aws_subnet.private[0].id
  vpc_security_group_ids = [aws_eks_cluster.this.vpc_config[0].cluster_security_group_id]
  iam_instance_profile   = aws_iam_instance_profile.runner.name
  metadata_options { http_tokens = "required" }
  root_block_device { encrypted = true }
  tags = { Name = "${local.name}-runner" }
  lifecycle { ignore_changes = [ami] }
  depends_on = [aws_route_table_association.private, aws_iam_role_policy_attachment.runner_ssm]
}
