output "cluster_name" { value = aws_eks_cluster.this.name }
output "cluster_endpoint" { value = aws_eks_cluster.this.endpoint }
output "cluster_role_name" { value = aws_iam_role.cluster.name }
output "vpc_id" { value = aws_vpc.this.id }
output "node_subnet_id" { value = aws_subnet.private[0].id }
output "node_role_name" { value = aws_iam_role.node.name }
output "karpenter_role_arn" { value = aws_iam_role.karpenter.arn }
