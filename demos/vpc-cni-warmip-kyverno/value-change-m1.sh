#!/usr/bin/env bash
# Method 1 value change: change WARM_IP_TARGET on the aws-node-large DaemonSet
# while ping runs between test Pods, then change it back. Start with no test
# nodes (k8s/clean-test-nodes.sh).
#   value-change-m1.sh setup   launch 2 large nodes, switch to method 1, 3 Pods per node
#   value-change-m1.sh change  ping loop + WARM 1 -> 2 -> 1 with timings
# Writes results/value-change-m1-*.txt.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
E=${RESULTS:-results}
mkdir -p "$E"
nodes() { $K get nodes -l node.kubernetes.io/instance-type=m6i.large -o jsonpath='{.items[*].metadata.name}'; }
case ${1:-} in
setup)
  echo "== Test 6 · Value change and upgrade: method 1 setup (2 large nodes, large 1/3)"
  k8s/anchors.sh large 2 >/dev/null
  r=
  for _ in $(seq 60); do
    r=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large --no-headers 2>/dev/null | awk '$2 == "Ready"' | wc -l | tr -d ' ')
    [[ $r == 2 ]] && break
    sleep 5
  done
  [[ $r == 2 ]] || { echo "expected 2 Ready large nodes, have $r" >&2; exit 1; }
  DEFAULT="4 6" LARGE="1 3" XL4="4 6" ./to-method1.sh | tail -5
  sleep 60  # ENI minimum lifetime on the new nodes
  for n in $(nodes); do k8s/pods.sh "$n" 3 >/dev/null; done
  ./wm.sh value-change-m1-before 150 | grep -E 'm6i.large|converged'
  ;;
change)
  read -r A B _ <<<"$(nodes) _ _"
  [[ -n $A && -n $B && $B != _ ]] || { echo "need two m6i.large nodes; run '$0 setup' first" >&2; exit 1; }
  echo "== Test 6 · Value change and upgrade: method 1, WARM 1 -> 2 -> 1 with ping"
  IPS=$(k8s/pingpods.sh "$A" "$B" 330)
  echo "ping targets: $IPS" | tee "$E/value-change-m1-rollout.txt"
  sleep 15
  for w in 2 1; do
    T0=$(date +%s)
    echo "== WARM -> $w at $(date -u +%T)" | tee -a "$E/value-change-m1-rollout.txt"
    $K -n kube-system set env ds/aws-node-large -c aws-node WARM_IP_TARGET=$w >/dev/null
    $K -n kube-system rollout status ds/aws-node-large --timeout=300s | tail -1
    echo "rollout done after $(( $(date +%s) - T0 ))s (no manual restart)" | tee -a "$E/value-change-m1-rollout.txt"
    ok=0
    for _ in $(seq 20); do
      python3 measure.py "value-change-m1-after-W$w" >/dev/null
      ok=$(grep -E 'm6i.large' "$E/value-change-m1-after-W$w.txt" | grep -c "$w / 3.*✅" || true)
      [[ $ok == 2 ]] && break
      sleep 5
    done
    [[ $ok == 2 ]] || { echo "large nodes not at Pod + $w after the rollout" >&2; exit 1; }
    echo "both large nodes at Pod + $w after $(( $(date +%s) - T0 ))s" | tee -a "$E/value-change-m1-rollout.txt"
    grep -E 'm6i.large' "$E/value-change-m1-after-W$w.txt"
    sleep 20
  done
  echo "waiting for ping to finish"
  for _ in $(seq 60); do
    [[ $($K -n warmip-test get pod ping-client-same -o jsonpath='{.status.phase}') == Succeeded ]] && break
    sleep 5
  done
  # shellcheck disable=SC2086 # two IPs
  python3 pingloss.py value-change-m1-ping $IPS
  ;;
*) echo "usage: $0 setup|change" >&2; exit 2 ;;
esac
