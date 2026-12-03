#!/usr/bin/env bash
# Usage: [NODE=<node>] sweep.sh <warm> <min> <run-label>... Method 2: sets the
# large-node values in the Kyverno policy, restarts aws-node on the burst node
# so it picks them up, and runs burst.py (regular Pods 3 -> 13) once per run
# label (results/sweep-W<warm>M<min>-<run-label>.txt). NODE defaults to the
# first m6i.large node; keep it the same for every value.
set -Eeuo pipefail
cd "$(dirname "$0")"
[[ $# -ge 3 ]] || { echo "usage: $0 <warm> <min> <run-label>..." >&2; exit 2; }
W=$1 M=$2; shift 2
K="kubectl --context warmip-tunnel"
LARGE_NODES=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large -o jsonpath='{.items[*].metadata.name}')
N=${NODE:-${LARGE_NODES%% *}}
[[ -n $N ]] || { echo "no m6i.large node; set NODE" >&2; exit 1; }
echo "== Test 3 · Pod start latency: regular Pods 3 -> 13 on ${N%%.*}, large $W/$M"
LARGE="$W $M" XL4="4 6" DEFAULT="4 6" python3 k8s/policy.py | $K apply -f - >/dev/null
k8s/pods.sh "$N" 3 >/dev/null
k8s/restart-aws-node.sh "$N"
for r in "$@"; do
  out=$(python3 burst.py "sweep-W${W}M${M}-$r" "$N" 3 13)
  grep -E 'max|median|SandBox|increase|per Pod' <<<"$out" | tr '\n' ' ' || echo -n "run $r: no new Pod became Ready"
  echo
done
