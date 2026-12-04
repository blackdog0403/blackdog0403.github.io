#!/usr/bin/env bash
# SGPP burst setup (needs the two m6i.large nodes from value-change-m1.sh
# setup, or any two): back to method 2 (Kyverno, large 1/3), turn on
# ENABLE_POD_ENI, wait for trunk ENIs on the large nodes, and create the
# SecurityGroupPolicy for Pods labelled sgpp=true in warmip-test.
# Undo with sgpp-cleanup.sh.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
WANT=${WANT:-2} # large nodes that must get a trunk ENI
SG=$(terraform output -raw sgpp_pod_sg_id)
echo "== Test 3 · Pod start latency: SGPP setup"
if $K get ns warmip-test >/dev/null 2>&1; then
  $K -n warmip-test delete deploy --all --wait=true >/dev/null
  $K -n warmip-test delete pod --all --wait=true >/dev/null
else
  $K create ns warmip-test >/dev/null
fi
./to-method2.sh | tail -3
$K -n kube-system set env ds/aws-node -c aws-node ENABLE_POD_ENI=true >/dev/null
$K -n kube-system rollout status ds/aws-node --timeout=400s | tail -1
n=
for _ in $(seq 60); do
  # The VPC Resource Controller advertises vpc.amazonaws.com/pod-eni once the
  # trunk ENI is attached (the has-trunk-attached label is not always set).
  n=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large \
    -o jsonpath='{range .items[*]}{.status.allocatable.vpc\.amazonaws\.com/pod-eni}{"\n"}{end}' 2>/dev/null \
    | awk '$1 > 0' | wc -l | tr -d ' ')
  [[ $n == "$WANT" ]] && break
  sleep 5
done
[[ $n == "$WANT" ]] || { echo "$n of $WANT large nodes have a trunk ENI after 5 min" >&2; exit 1; }
$K get nodes -l node.kubernetes.io/instance-type=m6i.large \
  -o 'custom-columns=NODE:.metadata.name,TRUNK:.metadata.labels.vpc\.amazonaws\.com/has-trunk-attached,POD-ENI:.status.allocatable.vpc\.amazonaws\.com/pod-eni'
cat <<YAML | $K apply -f -
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata: { name: sgpp-test, namespace: warmip-test }
spec:
  podSelector: { matchLabels: { sgpp: "true" } }
  securityGroups: { groupIds: [ "$SG" ] }
YAML
