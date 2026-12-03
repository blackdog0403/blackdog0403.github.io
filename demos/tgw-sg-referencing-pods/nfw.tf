# NFW test (nfw_enabled = true): an AWS Network Firewall endpoint inside VPC A on
# the path to VPC B, routed symmetrically:
#   node/Pod subnets -> firewall endpoint -> (firewall subnet) -> TGW
#   TGW attachment subnets -> firewall endpoint -> node/Pod subnets
# No rules: stateless traffic goes to the stateful engine, whose default is pass.

locals {
  nfw_endpoint_id = var.nfw_enabled ? one([
    for s in aws_networkfirewall_firewall.a[0].firewall_status[0].sync_states :
    s.attachment[0].endpoint_id if s.availability_zone == local.azs[0]
  ]) : null
}

resource "aws_subnet" "a_firewall" {
  count             = var.nfw_enabled ? 1 : 0
  vpc_id            = aws_vpc.a.id
  cidr_block        = "10.50.101.0/28"
  availability_zone = local.azs[0]
  tags              = { Name = "${local.name}-a-firewall" }
}

resource "aws_networkfirewall_firewall_policy" "pass" {
  count = var.nfw_enabled ? 1 : 0
  name  = "${local.name}-pass"
  firewall_policy {
    stateless_default_actions          = ["aws:forward_to_sfe"]
    stateless_fragment_default_actions = ["aws:forward_to_sfe"]
  }
}

resource "aws_networkfirewall_firewall" "a" {
  count               = var.nfw_enabled ? 1 : 0
  name                = "${local.name}-a"
  firewall_policy_arn = aws_networkfirewall_firewall_policy.pass[0].arn
  vpc_id              = aws_vpc.a.id
  subnet_mapping {
    subnet_id = aws_subnet.a_firewall[0].id
  }
}

# Flow log from the firewall itself: evidence that the test traffic went through it.
resource "aws_cloudwatch_log_group" "nfw" {
  count             = var.nfw_enabled ? 1 : 0
  name              = "/${local.name}/nfw-flow"
  retention_in_days = 1
}

resource "aws_networkfirewall_logging_configuration" "a" {
  count        = var.nfw_enabled ? 1 : 0
  firewall_arn = aws_networkfirewall_firewall.a[0].arn
  logging_configuration {
    log_destination_config {
      log_destination_type = "CloudWatchLogs"
      log_type             = "FLOW"
      log_destination      = { logGroup = aws_cloudwatch_log_group.nfw[0].name }
    }
  }
}

# Firewall subnet: to VPC B via TGW (local covers the way back).
resource "aws_route_table" "a_firewall" {
  count  = var.nfw_enabled ? 1 : 0
  vpc_id = aws_vpc.a.id
  route {
    cidr_block         = local.b_cidr
    transit_gateway_id = aws_ec2_transit_gateway.this.id
  }
}

resource "aws_route_table_association" "a_firewall" {
  count          = var.nfw_enabled ? 1 : 0
  subnet_id      = aws_subnet.a_firewall[0].id
  route_table_id = aws_route_table.a_firewall[0].id
}

# TGW attachment subnets: return traffic to the node/Pod subnets via the firewall.
resource "aws_route_table" "a_tgw" {
  count  = var.nfw_enabled ? 1 : 0
  vpc_id = aws_vpc.a.id
  dynamic "route" {
    for_each = aws_subnet.a_private[*].cidr_block
    content {
      cidr_block      = route.value
      vpc_endpoint_id = local.nfw_endpoint_id
    }
  }
}

resource "aws_route_table_association" "a_tgw" {
  count          = var.nfw_enabled ? 2 : 0
  subnet_id      = aws_subnet.a_tgw[count.index].id
  route_table_id = aws_route_table.a_tgw[0].id
}
