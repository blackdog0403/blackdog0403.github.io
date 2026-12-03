output "name_prefix" { value = var.name_prefix }
output "region" { value = var.region }
output "vpc_id" { value = aws_vpc.this.id }
output "vpc_cidr" { value = aws_vpc.this.cidr_block }
output "private_subnet_ids" { value = aws_subnet.private[*].id }
output "alb_sg_id" { value = aws_security_group.alb.id }
output "cluster_names" { value = { for k, c in aws_eks_cluster.this : k => c.name } }
# Role names only (no ARNs): the test scripts filter CloudTrail events by them.
output "pod_identity_role_names" { value = { for k, r in aws_iam_role.pod_identity : k => r.name } }
