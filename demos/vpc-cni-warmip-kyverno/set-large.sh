#!/usr/bin/env bash
# Usage: [NODE=<node>] set-large.sh <warm> <min> [pods]. Method 2: sets the
# large-node values in the Kyverno policy (4xlarge 4/6, other sizes DEFAULT,
# default 4/6; FAIL sets failurePolicy, default Fail), pins [pods] test Pods
# (default 3) on one large node, restarts aws-node there and prints the new
# annotations. NODE defaults to the first m6i.large node.
set -Eeuo pipefail
cd "$(dirname "$0")"
[[ $# -ge 2 ]] || { echo "usage: $0 <warm> <min> [pods]" >&2; exit 2; }
K="kubectl --context warmip-tunnel"
LARGE_NODES=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large -o jsonpath='{.items[*].metadata.name}')
N=${NODE:-${LARGE_NODES%% *}}
[[ -n $N ]] || { echo "no m6i.large node; set NODE" >&2; exit 1; }
LARGE="$1 $2" XL4="4 6" DEFAULT="${DEFAULT:-4 6}" FAIL="${FAIL:-Fail}" python3 k8s/policy.py | $K apply -f - >/dev/null
k8s/pods.sh "$N" "${3:-3}" >/dev/null
k8s/restart-aws-node.sh "$N"
