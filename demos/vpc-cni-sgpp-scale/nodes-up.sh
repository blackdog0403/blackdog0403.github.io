#!/usr/bin/env bash
# Brings up the test nodes after Karpenter and NodePool "sgpp" exist (setup.sh
# runs it once; runner/on-runner.sh runs it again after cleanup.sh removed them):
#   anchors: exactly $NODES m6i.4xlarge nodes, each with a trunk ENI
#   namespace sgpp-scale and SecurityGroupPolicy "sgpp" for Pods labelled sgpp=true
set -Eeuo pipefail
cd "$(dirname "$0")"
NODES=${NODES:-10}
# Space-separated 16 vCPU types; every one must hold 54 branch ENIs like m6i.4xlarge
INSTANCE_TYPES=${INSTANCE_TYPES:-m6i.4xlarge}
K="kubectl --context ${KUBE_CONTEXT:-sgppscale-tunnel}"

TYPES=$(python3 -c 'import json, sys; print(json.dumps(sys.argv[1].split()))' "$INSTANCE_TYPES")
# NodePool CPU limit = exactly NODES x 16 vCPU, so Karpenter never launches one more
$K patch nodepool sgpp --type merge -p "{\"spec\":{\"limits\":{\"cpu\":\"$((NODES * 16))\"},
  \"template\":{\"spec\":{\"requirements\":[
    {\"key\":\"node.kubernetes.io/instance-type\",\"operator\":\"In\",\"values\":$TYPES},
    {\"key\":\"karpenter.sh/capacity-type\",\"operator\":\"In\",\"values\":[\"on-demand\"]}]}}}}"
k8s/anchors.sh "$NODES"
$K -n default rollout status deploy/anchor --timeout=900s

n=
for _ in $(seq 60); do
  # The VPC Resource Controller advertises vpc.amazonaws.com/pod-eni once the
  # trunk ENI is attached (the has-trunk-attached label is not always set).
  n=$($K get nodes -l karpenter.sh/nodepool=sgpp \
    -o jsonpath='{range .items[*]}{.status.allocatable.vpc\.amazonaws\.com/pod-eni}{"\n"}{end}' 2>/dev/null \
    | awk '$1 > 0' | wc -l | tr -d ' ')
  [[ $n == "$NODES" ]] && break
  sleep 10
done
[[ $n == "$NODES" ]] || { echo "$n of $NODES test nodes have a trunk ENI after 10 min" >&2; exit 1; }
mkdir -p "${RESULTS:-results}"
$K get nodes -l karpenter.sh/nodepool=sgpp -L node.kubernetes.io/instance-type,topology.kubernetes.io/zone \
  > "${RESULTS:-results}/nodes.txt"

SG=$(python3 -c 'import sgpplib; print(sgpplib.tf_output("sgpp_pod_sg_id"))')
$K create ns sgpp-scale --dry-run=client -o yaml | $K apply -f -
cat <<YAML | $K apply -f -
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata: { name: sgpp, namespace: sgpp-scale }
spec:
  podSelector: { matchLabels: { sgpp: "true" } }
  securityGroups: { groupIds: [ "$SG" ] }
YAML
