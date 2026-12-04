#!/usr/bin/env bash
# Usage: dr-fleet.sh B|C. Method 2, DR fallback fleet: the m6i.4xlarge node
# plus m6i.large x8 (the small nodes Karpenter falls back to).
#   B: every size 4/6 (one value for all sizes)
#   C: large 1/3, 4xlarge and other sizes 4/6 (per-size values)
# Fresh nodes for each setting, because ENIs and IPs from an earlier setting
# stay on a node: test Pods to 0, apply the policy, replace the test nodes
# (B: all, C: the large ones) while nodewatch.py records how each new aws-node
# got its values (results/dr-join-<B|C>.txt), wait 60 s (ENI minimum
# lifetime), put 3 regular Pods on every test node and measure until the
# counts match (results/dr-<B|C>.txt).
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
case ${1:-} in
  B) LARGE="4 6"; SEL=karpenter.sh/nodepool=mixed ;;
  C) LARGE="1 3"; SEL=karpenter.sh/nodepool=mixed,karpenter.k8s.aws/instance-size=large ;;
  *) echo "usage: $0 B|C" >&2; exit 2 ;;
esac
WANT=9 # 4xlarge x1 + large x8
$K get crd nodeclaims.karpenter.sh >/dev/null \
  || { echo "Karpenter is not installed; run ./setup.sh first" >&2; exit 1; }
$K get mutatingpolicy aws-node-warm-ip >/dev/null \
  || { echo "method 2 is not in place; run ./to-method2.sh first" >&2; exit 1; }

echo "== Test 1 · Per-size injection (method 2, values $1: large $LARGE, other sizes 4/6)"
if $K get ns warmip-test >/dev/null 2>&1; then $K -n warmip-test delete deploy --all --wait=true >/dev/null; fi
LARGE="$LARGE" XL4="4 6" DEFAULT="4 6" python3 k8s/policy.py | $K apply -f - >/dev/null
OLD=$($K get nodeclaims -l "$SEL" -o name)
python3 nodewatch.py "dr-join-$1" 600 &
W=$!
trap 'kill "$W" 2>/dev/null || true' ERR INT TERM
sleep 3
k8s/anchors.sh 4xlarge 1 >/dev/null
k8s/anchors.sh large 8 >/dev/null
# shellcheck disable=SC2086 # one NodeClaim name per word
[[ -z $OLD ]] || $K delete $OLD --wait=false
wait "$W"
trap - ERR INT TERM

# old nodes show "Ready,SchedulingDisabled" until they are gone
total= ready=
for _ in $(seq 60); do
  total=$($K get nodes -l karpenter.sh/nodepool=mixed --no-headers | wc -l | tr -d ' ')
  ready=$($K get nodes -l karpenter.sh/nodepool=mixed --no-headers | awk '$2 == "Ready"' | wc -l | tr -d ' ')
  [[ $total == "$WANT" && $ready == "$WANT" ]] && break
  sleep 5
done
[[ $total == "$WANT" && $ready == "$WANT" ]] \
  || { echo "expected $WANT Ready test nodes, have $ready Ready of $total" >&2; exit 1; }

sleep 60 # ENI minimum lifetime on the new nodes
for n in $($K get nodes -l karpenter.sh/nodepool=mixed -o jsonpath='{.items[*].metadata.name}'); do
  k8s/pods.sh "$n" 3 >/dev/null
done
echo "== Test 2 · IP saving on small nodes (values $1: large $LARGE)"
./wm.sh "dr-$1" 300
