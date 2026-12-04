#!/usr/bin/env bash
# Kubeconfig and add-ons for both clusters
# Does: prepares both clusters for the tests. Run after `terraform apply`; safe to re-run.
#
# Steps and expected results:
#   1. write kubeconfig contexts <prefix>-blue and <prefix>-green to ./.kubeconfig
#      expect: each cluster lists its node
#   2. install with Helm, IgnoreFieldDrift off everywhere (each test sets the gate it needs):
#        blue:  ACK elbv2-controller, ACK sqs-controller, AWS Load Balancer Controller
#        green: ACK sqs-controller, AWS Load Balancer Controller
#      expect: the controller Deployments are listed
#   3. record the versions in use
#
# Evidence: results/setup-<UTC time>/versions.txt (masked)
# Knobs: none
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
