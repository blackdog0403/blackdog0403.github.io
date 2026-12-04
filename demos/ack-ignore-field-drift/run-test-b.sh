#!/usr/bin/env bash
# Removing only the read-only annotation
# Proves: whether removing only the read-only annotation starts a reconcile, with
# the IgnoreFieldDrift gate off and on.
#
# Steps and expected results:
#   1. Blue creates two queues, b-off and b-on (VisibilityTimeout 30), and is then
#      frozen (read-only); green has one adopt-or-create + read-only CR per queue
#      with VisibilityTimeout 40
#      expect: no change (both 30). Check B-setup
#   2. Gate off: remove read-only on green's b-off CR, then change its spec to 41
#      expect: no AWS change within B_WAIT; after the spec change AWS shows 41.
#      Checks B-off-annotation, B-off-spec
#   3. Gate on (controller restart): remove read-only on green's b-on CR
#      expect: the restart leaves b-on at 30; then AWS shows 40 within B_WAIT.
#      Checks B-on-restart, B-on-annotation
# Times are measured by polling GetQueueAttributes every 2s.
#
# Evidence: results/test-b-<UTC time>/ (masked)
# Knobs: B_WAIT=120, CT_WAIT=900
. "$(dirname "$0")/lib/common.sh"
B_WAIT=${B_WAIT:-120}
evidence_init b
expected_runtime $(( 180 + 2 * B_WAIT ))
record_versions
NS=$PREFIX-b
QURL_B_OFF= QURL_B_ON=
# qurl <b-off|b-on>: prints that queue's URL.
qurl() {
  case $1 in
    b-off) echo "$QURL_B_OFF" ;;
    b-on) echo "$QURL_B_ON" ;;
    *) echo "qurl: unknown queue '$1'" >&2; return 1 ;;
  esac
}

finish() {
  trap '' INT TERM HUP; set +e
  ack_logs blue sqs; ack_logs green sqs
  mark "cleanup: green CRs (green deletes the queues it now manages), then blue CRs, then namespaces"
  k green delete namespace "$NS" --ignore-not-found --wait=true --timeout=180s
  k blue -n "$NS" annotate queue --all "$RO-" > /dev/null 2>&1
  k blue delete namespace "$NS" --ignore-not-found --wait=true --timeout=180s
}
trap finish EXIT

# vt <queue>: the queue's VisibilityTimeout in AWS.
vt() { awsx sqs get-queue-attributes --queue-url "$(qurl "$1")" --attribute-names VisibilityTimeout --query Attributes.VisibilityTimeout --output text; }
# time_until_vt <queue> <want> <timeout s>: polls every 2s until VisibilityTimeout
# is <want>; prints the seconds, returns 1 on timeout.
time_until_vt() {
  local s=$SECONDS
  while (( SECONDS - s < $3 )); do
    if [[ "$(vt "$1")" == "$2" ]]; then echo "$(now) $1 VisibilityTimeout=$2 after $((SECONDS - s))s"; return 0; fi
    sleep 2
  done
  echo "$(now) $1 VisibilityTimeout still $(vt "$1") after $3s"; return 1
}
# green_cr <queue> <label>: saves green's Queue CR as <label>-green-<queue>.json.
green_cr() { k green -n "$NS" get queue "$1" -o json | save "$2-green-$1.json"; }

set_gate green sqs false

mark "setup: blue creates $PREFIX-b-off and $PREFIX-b-on (VisibilityTimeout 30), then freezes them"
k blue create namespace "$NS" --dry-run=client -o yaml | k blue apply -f -
for q in b-off b-on; do
  cat <<EOF | k blue apply -f -
apiVersion: sqs.services.k8s.aws/v1alpha1
kind: Queue
metadata: { name: $q, namespace: $NS }
spec:
  queueName: $PREFIX-$q
  visibilityTimeout: "30"
EOF
done
k blue -n "$NS" wait --for=condition=ACK.ResourceSynced=True queue/b-off queue/b-on --timeout=180s
QURL_B_OFF=$(k blue -n "$NS" get queue b-off -o jsonpath='{.status.queueURL}')
QURL_B_ON=$(k blue -n "$NS" get queue b-on -o jsonpath='{.status.queueURL}')
k blue -n "$NS" annotate queue b-off b-on "$RO=true" --overwrite

mark "green: adopt-or-create + read-only CRs, VisibilityTimeout 40"
k green create namespace "$NS" --dry-run=client -o yaml | k green apply -f -
for q in b-off b-on; do
  cat <<EOF | k green apply -f -
apiVersion: sqs.services.k8s.aws/v1alpha1
kind: Queue
metadata:
  name: $q
  namespace: $NS
  annotations:
    services.k8s.aws/adoption-policy: adopt-or-create
    services.k8s.aws/adoption-fields: '{"queueURL": "$(qurl "$q")"}'
    $RO: "true"
spec:
  queueName: $PREFIX-$q
  visibilityTimeout: "40"
EOF
done
sleep 30
check B-setup "green read-only CRs made no change (both 30)" eval '[[ "$(vt b-off)" == 30 && "$(vt b-on)" == 30 ]]'
for q in b-off b-on; do green_cr "$q" b0; done

mark "B-off: remove read-only on green b-off (gate off)"
k green -n "$NS" annotate queue b-off "$RO-"
check B-off-annotation "gate off: annotation change alone does not reconcile (${B_WAIT}s)" \
  eval '! time_until_vt b-off 40 "$B_WAIT"'
green_cr b-off b1
mark "B-off: change spec visibilityTimeout 40 -> 41"
k green -n "$NS" patch queue b-off --type merge -p '{"spec":{"visibilityTimeout":"41"}}'
check B-off-spec "gate off: a spec change reconciles" time_until_vt b-off 41 "$B_WAIT"
green_cr b-off b2

set_gate green sqs true
sleep 30
check B-on-restart "restart with gate on: read-only b-on unchanged (30)" eval '[[ "$(vt b-on)" == 30 ]]'
mark "B-on: remove read-only on green b-on (gate on)"
k green -n "$NS" annotate queue b-on "$RO-"
check B-on-annotation "gate on: annotation change alone reconciles" time_until_vt b-on 40 "$B_WAIT"
green_cr b-on b3

trap - EXIT
finish
collect_cloudtrail EventName SetQueueAttributes TagQueue
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
