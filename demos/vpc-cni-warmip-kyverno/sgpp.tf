# Security Groups for Pods (SGPP) burst test.
# The VPC Resource Controller (EKS control plane) attaches a trunk ENI to each
# trunk-compatible node and a branch ENI per SGPP Pod; it needs this policy on
# the cluster role. The Pod SG has no ingress (the test Pods are pause
# containers that take no traffic) and allows all egress inside the private,
# NAT-only VPC.
resource "aws_iam_role_policy_attachment" "cluster_vpc_resource_controller" {
  role       = aws_iam_role.cluster.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSVPCResourceController"
}

resource "aws_security_group" "sgpp_pod" {
  name        = "${local.name}-sgpp-pod"
  description = "SGPP test Pods: no ingress, all egress"
  vpc_id      = aws_vpc.this.id
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

output "sgpp_pod_sg_id" {
  value = aws_security_group.sgpp_pod.id
}
