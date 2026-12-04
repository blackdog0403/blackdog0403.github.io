#!/usr/bin/env bash
# Method 2 value change on the DR fleet (dr-fleet.sh C): change the large
# value in the Kyverno policy WARM 1 -> 2 -> 1 while ping runs between test
# Pods. For each step it shows that aws-node keeps the old value until it is
# restarted, runs `rollout restart ds/aws-node`, and times until every large
# node holds Pods + WARM. After lowering it lists large nodes that still hold
# a second ENI. Writes results/value-change-m2-*.txt.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
E=${RESULTS:-results}
mkdir -p "$E"
$K get mutatingpolicy aws-node-warm-ip >/dev/null \
  || { echo "method 2 is not in place; run ./to-method2.sh first" >&2; exit 1; }
LARGE_NODES=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large -o jsonpath='{.items[*].metadata.name}')
read -r A B _ <<<"$LARGE_NODES _ _"
[[ -n $A && $A != _ && $B != _ ]] || { echo "need at least two m6i.large nodes (dr-fleet.sh C)" >&2; exit 1; }
COUNT=$(wc -w <<<"$LARGE_NODES" | tr -d ' ')
# Leave the policy at large 1/3 if the script stops half-way.
trap 'LARGE="1 3" XL4="4 6" DEFAULT="4 6" python3 k8s/policy.py | $K apply -f - >/dev/null' EXIT

echo "== Test 6 · Value change and upgrade: method 2, WARM 1 -> 2 -> 1 with ping ($COUNT large nodes)"
IPS=$(k8s/pingpods.sh "$A" "$B" 600)
echo "ping targets: $IPS" | tee "$E/value-change-m2-rollout.txt"
sleep 15
for w in 2 1; do
  echo "== WARM -> $w at $(date -u +%T)" | tee -a "$E/value-change-m2-rollout.txt"
  LARGE="$w 3" XL4="4 6" DEFAULT="4 6" python3 k8s/policy.py | $K apply -f - >/dev/null
  sleep 20
  python3 measure.py "value-change-m2-before-restart-W$w" >/dev/null
  echo "before restart (policy already at $w/3):"
  grep -E 'm6i.large' "$E/value-change-m2-before-restart-W$w.txt"
  T0=$(date +%s)
  $K -n kube-system rollout restart ds/aws-node >/dev/null
  $K -n kube-system rollout status ds/aws-node --timeout=400s | tail -1
  T1=$(date +%s)
  echo "rollout took $(( T1 - T0 ))s" | tee -a "$E/value-change-m2-rollout.txt"
  ok=0
  for _ in $(seq 20); do
    python3 measure.py "value-change-m2-after-W$w" >/dev/null
    ok=$(grep -E 'm6i.large' "$E/value-change-m2-after-W$w.txt" | grep -c "$w / 3.*✅" || true)
    [[ $ok == "$COUNT" ]] && break
    sleep 5
  done
  [[ $ok == "$COUNT" ]] || { echo "$ok of $COUNT large nodes at Pod + $w after the rollout" >&2; exit 1; }
  echo "all $COUNT large nodes at Pod + $w: $(( $(date +%s) - T1 ))s after the rollout, $(( $(date +%s) - T0 ))s after the restart" \
    | tee -a "$E/value-change-m2-rollout.txt"
  grep -E 'm6i.large' "$E/value-change-m2-after-W$w.txt"
  sleep 20
done
echo "large nodes still holding more than one ENI after lowering:"
grep -E 'm6i.large' "$E/value-change-m2-after-W1.txt" | grep -E '\| [2-9] ENI /' || echo "(none)"
echo "waiting for ping to finish"
for _ in $(seq 120); do
  [[ $($K -n warmip-test get pod ping-client-same -o jsonpath='{.status.phase}') == Succeeded ]] && break
  sleep 5
done
# shellcheck disable=SC2086 # two IPs
python3 pingloss.py value-change-m2-ping $IPS
