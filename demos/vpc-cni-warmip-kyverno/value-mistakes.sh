#!/usr/bin/env bash
# Method 2, on the DR fleet (dr-fleet.sh C).
#   value-mistakes.sh no-default  policy without the default rule (DEFAULT=none),
#       add one m6i.xlarge node (a size not in the table): its aws-node gets no
#       annotation, the env is empty and ipamd falls back to ENI mode. Measures
#       with 0 and 3 Pods, then puts the default rule back, restarts aws-node
#       on that node and measures again (the second ENI stays).
#   value-mistakes.sh zero  on one large node (NODE, default the first one):
#       large 0/0 (ENI mode again), then 0/3 and a regular Pod 3 -> 13 burst
#       (the new Pods get no IP), then back to 1/3 and time until all 13 run.
# On exit the policy goes back to large 1/3, other sizes 4/6; no-default also
# removes the xlarge node. Writes results/value-mistakes-*.txt.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
restore_policy() { LARGE="1 3" XL4="4 6" DEFAULT="4 6" python3 k8s/policy.py | $K apply -f - >/dev/null; }
$K get mutatingpolicy aws-node-warm-ip >/dev/null \
  || { echo "method 2 is not in place; run ./to-method2.sh first" >&2; exit 1; }

case ${1:-} in
no-default)
  remove_xlarge() {
    k8s/anchors.sh xlarge 0 >/dev/null || true
    [[ -z ${X:-} ]] || $K -n warmip-test delete deploy "w-${X%%.*}" --ignore-not-found >/dev/null || true
    $K delete nodeclaim -l karpenter.sh/nodepool=mixed,karpenter.k8s.aws/instance-size=xlarge --wait=false || true
    # Wait until the xlarge node is gone, so the next test does not pick it up.
    local left
    left=$($K get nodeclaim -l karpenter.sh/nodepool=mixed,karpenter.k8s.aws/instance-size=xlarge -o name 2>/dev/null || true)
    # shellcheck disable=SC2086 # list of NodeClaims
    [[ -z $left ]] || $K wait --for=delete $left --timeout=300s >/dev/null \
      || echo "the xlarge node is still there after 5 min" >&2
  }
  trap 'restore_policy; remove_xlarge' EXIT
  echo "== Test 5 · Value mistakes: size not in the table, no default rule"
  LARGE="1 3" XL4="4 6" DEFAULT=none python3 k8s/policy.py | $K apply -f - >/dev/null
  python3 nodewatch.py value-mistakes-xlarge-join 600 &
  W=$!
  sleep 3
  k8s/anchors.sh xlarge 1 >/dev/null
  wait "$W"
  XL=$($K get nodes -l node.kubernetes.io/instance-type=m6i.xlarge -o jsonpath='{.items[*].metadata.name}')
  X=${XL%% *}
  [[ -n $X ]] || { echo "no m6i.xlarge node came up" >&2; exit 1; }
  sleep 60 # ENI minimum lifetime
  k8s/pods.sh "$X" 0 >/dev/null
  ./wm.sh value-mistakes-xlarge-pods00 150
  k8s/pods.sh "$X" 3 >/dev/null
  ./wm.sh value-mistakes-xlarge-pods03 150
  echo "== Test 5 · Value mistakes: default rule back, aws-node restarted on the xlarge node"
  restore_policy
  k8s/restart-aws-node.sh "$X"
  ./wm.sh value-mistakes-xlarge-recover 150
  ;;
zero)
  trap restore_policy EXIT
  LARGE_NODES=$($K get nodes -l node.kubernetes.io/instance-type=m6i.large -o jsonpath='{.items[*].metadata.name}')
  N=${NODE:-${LARGE_NODES%% *}}
  [[ -n $N ]] || { echo "no m6i.large node; set NODE" >&2; exit 1; }
  echo "== Test 5 · Value mistakes: large WARM 0 / MIN 0 on ${N%%.*}"
  NODE="$N" ./set-large.sh 0 0 3
  sleep 30
  ./wm.sh value-mistakes-W0M0 150
  echo "== Test 5 · Value mistakes: large WARM 0 / MIN 3, then regular Pods 3 -> 13"
  NODE="$N" ./set-large.sh 0 3 3
  sleep 30
  ./wm.sh value-mistakes-W0M3 150
  python3 burst.py value-mistakes-W0M3-burst "$N" 3 13
  echo "== Test 5 · Value mistakes: back to large 1/3"
  restore_policy
  T0=$(date +%s)
  k8s/restart-aws-node.sh "$N"
  running=
  for _ in $(seq 90); do
    running=$($K -n warmip-test get pods -l "app=w-${N%%.*}" --field-selector=status.phase=Running --no-headers | wc -l | tr -d ' ')
    [[ $running == 13 ]] && break
    sleep 2
  done
  echo "running=$running after $(( $(date +%s) - T0 ))s" | tee -a "${RESULTS:-results}/value-mistakes-W0M3-burst.txt"
  [[ $running == 13 ]] || { echo "not all 13 Pods Running after the restore" >&2; exit 1; }
  k8s/pods.sh "$N" 3 >/dev/null
  ;;
*) echo "usage: $0 no-default|zero" >&2; exit 2 ;;
esac
