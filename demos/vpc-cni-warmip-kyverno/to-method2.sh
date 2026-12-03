#!/usr/bin/env bash
# Switch to method 2 (Kyverno + downward API): put in the Node read RBAC and
# the two Kyverno policies (values from LARGE/XL4/DEFAULT, default large 1/3,
# 4xlarge 4/6, other sizes 4/6), remove the per-size DaemonSet copies, and
# rewrite aws-node with the downward API env and no size affinity.
# Also restores the downward API env after a manifest replace (upgrade-m2.sh).
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT
echo "== Test 1 · Per-size injection: switch to method 2 (Kyverno, large ${LARGE:-1 3})"
$K apply -f k8s/kyverno-node-read.yaml >/dev/null
LARGE="${LARGE:-1 3}" XL4="${XL4:-4 6}" DEFAULT="${DEFAULT:-4 6}" python3 k8s/policy.py | $K apply -f -
sleep 10
$K -n kube-system delete ds aws-node-large aws-node-4xlarge --ignore-not-found
$K -n kube-system get ds aws-node -o json | python3 k8s/ds.py method2 > "$OUT/m2.yaml"
$K replace -f "$OUT/m2.yaml"
$K -n kube-system rollout status ds/aws-node --timeout=400s | tail -1
$K -n kube-system get ds
