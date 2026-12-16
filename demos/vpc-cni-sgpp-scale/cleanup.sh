#!/usr/bin/env bash
# Removes the test workload and every Karpenter test node, with ./tunnel.sh
# running: the SGPP Deployment, then waits until the VPC Resource Controller
# has deleted every branch ENI (while the nodes still exist, so none is left
# behind to block the subnet deletion), then the namespace with the
# SecurityGroupPolicy, the anchors and the NodeClaims of NodePool "sgpp".
# Waits until no test node is left. The system node and Karpenter stay;
# terraform destroy removes the rest.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context ${KUBE_CONTEXT:-sgppscale-tunnel}"
$K -n sgpp-scale delete deploy --all --ignore-not-found --wait=true
n=
for _ in $(seq 60); do
  n=$(python3 sgpplib.py)
  [[ $n == 0 ]] && break
  sleep 10
done
[[ $n == 0 ]] || { echo "$n branch ENIs still there after 10 min" >&2; exit 1; }
$K delete ns sgpp-scale --ignore-not-found --wait=true --timeout=300s
k8s/anchors.sh 0 >/dev/null
$K delete nodeclaim -l karpenter.sh/nodepool=sgpp --wait=false
for _ in $(seq 60); do
  n=$($K get nodes -l karpenter.sh/nodepool=sgpp --no-headers 2>/dev/null | wc -l | tr -d ' ')
  [[ $n == 0 ]] && break
  sleep 5
done
[[ $n == 0 ]] || { echo "$n test nodes still there after 5 min" >&2; exit 1; }
$K get nodes --no-headers
