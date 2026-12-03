#!/usr/bin/env bash
# Removes the test workload and every Karpenter test node: namespace
# warmip-test (test Pods, ping Pods, SecurityGroupPolicy), all anchor
# Deployments, and the NodeClaims of NodePool "mixed". Waits until no test node
# is left. The system node, Karpenter, Kyverno and the policies stay.
set -Eeuo pipefail
K="kubectl --context warmip-tunnel"
$K delete ns warmip-test --ignore-not-found --wait=true --timeout=300s
for s in large xlarge 4xlarge; do "$(dirname "$0")/anchors.sh" "$s" 0 >/dev/null; done
$K delete nodeclaim -l karpenter.sh/nodepool=mixed --wait=false
n=
for _ in $(seq 60); do
  n=$($K get nodes -l karpenter.sh/nodepool=mixed --no-headers 2>/dev/null | wc -l | tr -d ' ')
  [[ $n == 0 ]] && break
  sleep 5
done
[[ $n == 0 ]] || { echo "$n test nodes still there after 5 min" >&2; exit 1; }
$K get nodes --no-headers
