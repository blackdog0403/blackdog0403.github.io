#!/usr/bin/env bash
# Test A: read-only with the two adoption policies, on an SQS queue.
# blue creates the queue (VisibilityTimeout 30). green declares two read-only
# CRs for it with VisibilityTimeout 45:
#   adopt + read-only           expect finalizer, adopted=true, spec overwritten to 30
#   adopt-or-create + read-only expect no finalizer, no adopted, spec stays 45, "read-only - skipping update" log
# Both: no AWS write by green's role, and deleting the CRs leaves the queue.
# SQS reads a queue by status.queueURL, so both CRs carry adoption-fields.
# Evidence goes to results/test-a-<time>/.
. "$(dirname "$0")/lib/common.sh"
evidence_init a
expected_runtime 240
record_versions
NS=$PREFIX-a
Q=$PREFIX-a-queue
GREEN_ROLE=$(role_name green-ack-sqs)

finish() {
  trap '' INT TERM HUP; set +e
  ack_logs blue sqs; ack_logs green sqs
  grep -h "read-only" "$RUN/logs-green-ack-sqs.txt" > "$RUN/green-read-only-lines.txt"
  mark "cleanup: green CRs, then blue CR (blue deletes the queue), then namespaces"
  k green delete namespace "$NS" --ignore-not-found --wait=true --timeout=180s
  k blue -n "$NS" delete queue queue --ignore-not-found --wait=true --timeout=180s
  k blue delete namespace "$NS" --ignore-not-found --wait=true --timeout=180s
}
trap finish EXIT

queue_vt() { awsx sqs get-queue-attributes --queue-url "$QURL" --attribute-names VisibilityTimeout --query Attributes.VisibilityTimeout --output text; }
cr() { k green -n "$NS" get queue "$1" -o json; }
cr_is() { cr "$1" | jq -e "$2" > /dev/null; } # name jq-expression

mark "setup: blue creates $Q (VisibilityTimeout 30)"
manifest=$(cat <<EOF
apiVersion: v1
kind: Namespace
metadata: { name: $NS }
---
apiVersion: sqs.services.k8s.aws/v1alpha1
kind: Queue
metadata: { name: queue, namespace: $NS }
spec:
  queueName: $Q
  visibilityTimeout: "30"
EOF
)
save a0-blue-queue.yaml <<<"$manifest"
k blue apply -f - <<<"$manifest"
k blue -n "$NS" wait --for=condition=ACK.ResourceSynced=True queue/queue --timeout=180s
QURL=$(k blue -n "$NS" get queue queue -o jsonpath='{.status.queueURL}')
awsx sqs get-queue-attributes --queue-url "$QURL" --attribute-names All --output json | save a0-aws-attributes.json

mark "green: two read-only CRs with VisibilityTimeout 45"
FIELDS="{\"queueURL\": \"$QURL\"}"
k green create namespace "$NS" --dry-run=client -o yaml | k green apply -f -
for policy in adopt adopt-or-create; do
  name=queue-$policy-ro
  manifest=$(cat <<EOF
apiVersion: sqs.services.k8s.aws/v1alpha1
kind: Queue
metadata:
  name: $name
  namespace: $NS
  annotations:
    services.k8s.aws/adoption-policy: $policy
    services.k8s.aws/adoption-fields: '$FIELDS'
    $RO: "true"
spec:
  queueName: $Q
  visibilityTimeout: "45"
EOF
)
  save "a0-green-$name.yaml" <<<"$manifest"
  k green apply -f - <<<"$manifest"
done
wait_until 120 "adopt CR marked adopted" cr_is queue-adopt-ro '.metadata.annotations["services.k8s.aws/adopted"] == "true"' || true
sleep 30
for n in queue-adopt-ro queue-adopt-or-create-ro; do cr "$n" | save "a1-green-$n.json"; done

check A-adopt-finalizer "adopt+RO: finalizer added" cr_is queue-adopt-ro '(.metadata.finalizers // []) | length > 0'
check A-adopt-adopted "adopt+RO: adopted=true" cr_is queue-adopt-ro '.metadata.annotations["services.k8s.aws/adopted"] == "true"'
check A-adopt-spec "adopt+RO: spec overwritten with the AWS value (30)" cr_is queue-adopt-ro '.spec.visibilityTimeout == "30"'
check A-aoc-finalizer "adopt-or-create+RO: no finalizer" cr_is queue-adopt-or-create-ro '(.metadata.finalizers // []) | length == 0'
check A-aoc-adopted "adopt-or-create+RO: not adopted" cr_is queue-adopt-or-create-ro '.metadata.annotations["services.k8s.aws/adopted"] != "true"'
check A-aoc-spec "adopt-or-create+RO: spec keeps the declared value (45)" cr_is queue-adopt-or-create-ro '.spec.visibilityTimeout == "45"'
check A-aoc-log "adopt-or-create+RO: 'read-only - skipping update' logged" \
  eval 'k green -n ack-system logs deploy/ack-sqs-controller --since-time="$START_ISO" | grep "read-only - skipping update" | grep queue-adopt-or-create-ro > /dev/null'
check A-aws "AWS VisibilityTimeout is still 30" eval '[[ "$(queue_vt)" == 30 ]]'

mark "green: delete both read-only CRs"
k green -n "$NS" delete queue --all --wait=true --timeout=180s
sleep 10
check A-delete "the queue still exists after the green CRs are deleted" eval '[[ "$(queue_vt)" == 30 ]]'

trap - EXIT
finish
# blue's DeleteQueue (in finish) is the run's last SQS call. Once it shows up in
# Event history, green's earlier calls have been delivered too. CT_WAIT bounds the wait.
BLUE_ROLE=$(role_name blue-ack-sqs)
blue_delete_seen() {
  awsx cloudtrail lookup-events --start-time "$START_ISO" --end-time "$(now)" \
    --lookup-attributes AttributeKey=EventName,AttributeValue=DeleteQueue --output json \
    | jq -e --arg r "$BLUE_ROLE" 'any(.Events[].CloudTrailEvent | fromjson; .userIdentity.sessionContext.sessionIssuer.userName == $r)' > /dev/null
}
echo "$(now) waiting up to ${CT_WAIT:-900}s for blue's DeleteQueue in CloudTrail"
wait_until "${CT_WAIT:-900}" "blue DeleteQueue delivered to CloudTrail" blue_delete_seen || true
CT_WAIT=0 collect_cloudtrail EventSource sqs.amazonaws.com
ct_count() { jq -s --arg r "$1" "[.[] | select(.role == \$r and $2)] | length" "$RUN/cloudtrail-sqs.amazonaws.com.jsonl"; }
WRITES=$(ct_count "$GREEN_ROLE" '.readOnly == false')
READS=$(ct_count "$GREEN_ROLE" '.readOnly == true')
DELIVERED=$(ct_count "$BLUE_ROLE" '.eventName == "DeleteQueue"')
check A-cloudtrail "green role: $WRITES write and $READS read calls (blue DeleteQueue seen: $DELIVERED)" \
  eval '[[ $WRITES == 0 && $DELIVERED -gt 0 ]]'
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
