#!/usr/bin/env bash
# Run after `terraform apply`. Writes kubeconfig contexts <prefix>-blue and
# <prefix>-green to ./.kubeconfig, then installs with Helm:
#   blue:  ACK elbv2-controller, ACK sqs-controller, AWS Load Balancer Controller
#   green: ACK sqs-controller, AWS Load Balancer Controller
# IgnoreFieldDrift starts off everywhere; each test script sets the gate it needs.
# Ends by recording the versions in use to results/setup-<UTC time>/versions.txt.
# Safe to re-run.
. "$(dirname "$0")/lib/common.sh"

for c in blue green; do
  awsx eks update-kubeconfig --name "$(cluster_name "$c")" --alias "$(ctx "$c")" --kubeconfig "$KUBECONFIG" > /dev/null
  echo "== context $(ctx "$c")"
  k "$c" get nodes
done

install_ack blue elbv2 false
install_ack blue sqs false
install_ack green sqs false
install_lbc blue
install_lbc green

for c in blue green; do
  echo "== $c"
  k "$c" -n ack-system get deploy
  k "$c" -n kube-system get deploy aws-load-balancer-controller
done
evidence_dir setup
record_versions
echo "versions: ${RUN#"$DIR"/}/versions.txt"
echo "Next: export KUBECONFIG=$KUBECONFIG  (contexts $(ctx blue), $(ctx green))"
