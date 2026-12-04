#!/usr/bin/env bash
# Usage: kyverno-failure.sh scaledown|unreachable-fail|unreachable-ignore
# Method 2, on the DR fleet (dr-fleet.sh C). Each case breaks Kyverno, adds
# one m6i.large node, and starts one regular Pod to show that Pods other than
# aws-node are not affected (the webhook matchConditions only send aws-node
# bindings in kube-system to Kyverno).
#   scaledown           admission controller scaled to 0 (failurePolicy Fail).
#                       Kyverno removes its resource webhook configurations when
#                       it shuts down, so the new aws-node starts without values.
#   unreachable-fail    kyverno-svc selector changed so the Service has no
#                       endpoints; the webhook configurations stay. With
#                       failurePolicy Fail the new node's aws-node cannot be
#                       bound and the node stays NotReady; after the restore it
#                       is bound and gets its values.
#   unreachable-ignore  the same with failurePolicy Ignore: the node is Ready
#                       right away but aws-node has no values, and keeps that
#                       after the restore until aws-node is restarted.
# On exit (also on an error or Ctrl-C) the admission controller replicas, the
# Service selector and the policy (failurePolicy Fail) are put back and the
# added node is removed. Writes results/kyverno-*.txt.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
KN="$K -n kyverno"
E=${RESULTS:-results}
mkdir -p "$E"
CASE=${1:-}
case $CASE in
  scaledown|unreachable-fail|unreachable-ignore) ;;
  *) echo "usage: $0 scaledown|unreachable-fail|unreachable-ignore" >&2; exit 2 ;;
esac
$K get mutatingpolicy aws-node-warm-ip >/dev/null \
  || { echo "method 2 is not in place; run ./to-method2.sh first" >&2; exit 1; }
ANCHORS=$($K -n default get deploy anchor-large -o jsonpath='{.spec.replicas}')
[[ -n $ANCHORS ]] || { echo "no anchor-large Deployment; run dr-fleet.sh C first" >&2; exit 1; }
SELECTOR=$($KN get svc kyverno-svc -o jsonpath='{.spec.selector}')
[[ $SELECTOR == "{"* ]] || { echo "kyverno-svc has no selector" >&2; exit 1; }
echo "$SELECTOR" > "$E/kyverno-svc-selector-original.json"
BEFORE=$($K get nodeclaims -l karpenter.sh/nodepool=mixed -o name | sort)
NEW_NODE= W=

set_selector() { # JSON object
  $KN patch svc kyverno-svc --type=json -p "[{\"op\":\"replace\",\"path\":\"/spec/selector\",\"value\":$1}]" >/dev/null
}
endpoints() { $KN get endpointslices -l kubernetes.io/service-name=kyverno-svc -o jsonpath='{.items[*].endpoints[*].addresses[*]}'; }
wait_endpoints() { # empty|ready
  for _ in $(seq 60); do
    if [[ $1 == empty ]]; then [[ -z $(endpoints) ]] && return 0; else [[ -n $(endpoints) ]] && return 0; fi
    sleep 3
  done
  echo "kyverno-svc endpoints not $1 after 3 min" >&2
  return 1
}
apply_policy() { # Fail|Ignore
  LARGE="1 3" XL4="4 6" DEFAULT="4 6" FAIL=$1 python3 k8s/policy.py | $K apply -f - >/dev/null
}
restore_kyverno() {
  $KN scale deploy kyverno-admission-controller --replicas=1 >/dev/null || echo "restore: scale failed" >&2
  set_selector "$SELECTOR" || echo "restore: Service selector failed" >&2
  $KN rollout status deploy/kyverno-admission-controller --timeout=300s >/dev/null || echo "restore: rollout failed" >&2
  wait_endpoints ready || true
  # the admission controller may need a moment to register its webhooks again
  for _ in $(seq 10); do apply_policy Fail 2>/dev/null && return 0; sleep 6; done
  echo "restore: could not put the policy back to failurePolicy Fail" >&2
}
remove_node() {
  k8s/anchors.sh large "$ANCHORS" >/dev/null || echo "restore: anchors failed" >&2
  [[ -z $NEW_NODE ]] || $K -n warmip-test delete deploy "w-${NEW_NODE%%.*}" --ignore-not-found >/dev/null || true
  local c added=
  for c in $($K get nodeclaims -l karpenter.sh/nodepool=mixed -o name); do
    grep -qx "$c" <<<"$BEFORE" || { added+=" $c"; $K delete "$c" --wait=false || true; }
  done
  # Wait until the added node is gone, so the next test does not pick it up.
  # shellcheck disable=SC2086 # list of NodeClaims
  [[ -z $added ]] || $K wait --for=delete $added --timeout=300s >/dev/null \
    || echo "restore: the added node is still there after 5 min" >&2
}
cleanup() {
  trap '' INT TERM HUP; set +e
  [[ -z $W ]] || kill "$W" 2>/dev/null
  echo "== restoring Kyverno and removing the added node"
  restore_kyverno
  remove_node
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

add_node() { # nodewatch label, max seconds
  python3 nodewatch.py "$1" "$2" &
  W=$!
  sleep 3
  k8s/anchors.sh large $((ANCHORS + 1)) >/dev/null
  wait "$W"
  W=
  local claim
  claim=$(comm -13 <(echo "$BEFORE") <($K get nodeclaims -l karpenter.sh/nodepool=mixed -o name | sort) | head -1)
  [[ -n $claim ]] || { echo "no new NodeClaim" >&2; exit 1; }
  NEW_NODE=$($K get "$claim" -o jsonpath='{.status.nodeName}')
  [[ -n $NEW_NODE ]] || { echo "the new node ($claim) did not register" >&2; exit 1; }
  echo "new node: $NEW_NODE"
}
aws_node_on() {
  [[ -n $NEW_NODE ]] || { echo "aws_node_on: no new node yet" >&2; exit 1; }
  $K -n kube-system get pods -l k8s-app=aws-node --field-selector spec.nodeName="$NEW_NODE" \
    -o jsonpath='{range .items[*]}{.metadata.name} {.status.phase} {.metadata.annotations}{"\n"}{end}'
}
node_ready() { $K get node "$NEW_NODE" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}'; }
regular_pod() {
  $K get ns warmip-test >/dev/null 2>&1 || $K create ns warmip-test >/dev/null
  $K -n warmip-test delete pod regular-check --ignore-not-found --wait=true >/dev/null
  $K -n warmip-test run regular-check --image=registry.k8s.io/pause:3.10 --restart=Never >/dev/null
  if $K -n warmip-test wait --for=condition=Ready pod/regular-check --timeout=90s >/dev/null 2>&1; then
    echo "regular Pod: Ready (not affected)"
  else
    echo "regular Pod: NOT Ready after 90 s"
  fi
  $K -n warmip-test delete pod regular-check --wait=false >/dev/null
}
break_service() {
  set_selector '{"app.kubernetes.io/component":"unreachable-test"}'
  wait_endpoints empty
  sleep 60 # let the API server see the empty endpoints
}

case $CASE in
scaledown)
  echo "== Test 4 · Kyverno failure: admission controller scaled to 0 (failurePolicy Fail)"
  $KN scale deploy kyverno-admission-controller --replicas=0 >/dev/null
  left=
  for _ in $(seq 60); do
    left=$($KN get pods -l app.kubernetes.io/component=admission-controller -o name)
    [[ -z $left ]] && break
    sleep 3
  done
  [[ -z $left ]] || { echo "admission controller Pods still running after 3 min" >&2; exit 1; }
  sleep 10
  echo "webhook configurations during the outage:"
  $K get validatingwebhookconfigurations,mutatingwebhookconfigurations -o name | tee "$E/kyverno-scaledown-webhooks.txt"
  add_node kyverno-scaledown-join 300
  regular_pod
  sleep 60 # ENI minimum lifetime
  k8s/pods.sh "$NEW_NODE" 3 >/dev/null
  ./wm.sh kyverno-scaledown 150
  restore_kyverno
  sleep 30
  echo "aws-node on the new node after Kyverno is back (not bound again, so no values):"
  aws_node_on | tee "$E/kyverno-scaledown-after-restore.txt"
  ;;
unreachable-fail)
  echo "== Test 4 · Kyverno failure: Kyverno unreachable, failurePolicy Fail"
  break_service
  add_node kyverno-unreachable-fail-join 150
  regular_pod
  echo "node Ready=$(node_ready); aws-node Pods bound to it: $(aws_node_on | wc -l | tr -d ' ')"
  $K -n kube-system get events --field-selector reason=FailedScheduling \
    -o custom-columns=LAST:.lastTimestamp,POD:.involvedObject.name,COUNT:.count,MESSAGE:.message \
    | grep -E '^LAST|kyverno' | tee "$E/kyverno-unreachable-fail-events.txt" || true
  echo "== restoring the Service selector"
  T0=$(date +%s)
  set_selector "$SELECTOR"
  bound= ready=
  for _ in $(seq 60); do
    [[ -z $bound && -n $(aws_node_on) ]] && bound=$(( $(date +%s) - T0 ))
    [[ -z $ready && $(node_ready) == True ]] && ready=$(( $(date +%s) - T0 ))
    [[ -n $bound && -n $ready ]] && break
    sleep 2
  done
  echo "aws-node bound after ${bound:--}s, node Ready after ${ready:--}s" | tee "$E/kyverno-unreachable-fail-recovery.txt"
  aws_node_on | tee -a "$E/kyverno-unreachable-fail-recovery.txt"
  [[ -n $bound && -n $ready ]] || { echo "the node did not recover within 2 min" >&2; exit 1; }
  ;;
unreachable-ignore)
  echo "== Test 4 · Kyverno failure: Kyverno unreachable, failurePolicy Ignore"
  apply_policy Ignore
  sleep 10
  break_service
  add_node kyverno-unreachable-ignore-join 300
  regular_pod
  sleep 60 # ENI minimum lifetime
  k8s/pods.sh "$NEW_NODE" 3 >/dev/null
  ./wm.sh kyverno-unreachable-ignore-node 150
  OLD_POD=$(aws_node_on | cut -d' ' -f1)
  echo "== restoring the Service selector"
  set_selector "$SELECTOR"
  wait_endpoints ready
  sleep 90
  echo "aws-node on the new node 90 s after the restore:"
  aws_node_on | tee "$E/kyverno-unreachable-ignore-after-restore.txt"
  [[ $(aws_node_on | cut -d' ' -f1) == "$OLD_POD" ]] && echo "same Pod as before the restore: yes" || echo "same Pod as before the restore: no"
  restore_kyverno
  k8s/restart-aws-node.sh "$NEW_NODE"
  ./wm.sh kyverno-unreachable-ignore-restarted 150
  ;;
esac
