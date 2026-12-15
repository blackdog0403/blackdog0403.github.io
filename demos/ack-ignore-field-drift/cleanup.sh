#!/usr/bin/env bash
# Clean up the resources the tests created
# Does: deletes what the tests created inside the clusters while the controllers
# still run, so they remove their AWS resources. Run it before destroying the
# stack (destroy.sh does both).
#
# Steps and expected results:
#   1. test namespaces (TargetGroupBindings, nginx Pods, Queue CRs)
#   2. ACK Listener, TargetGroups (tg, and tg-d3 if run-test-d.sh stopped early),
#      LoadBalancer on blue. The external target run-test-e.sh registers goes with
#      the shared target group.
#   3. leftovers
#      expect: no ALB, target group, queue or ALB network interface with the prefix;
#      otherwise exit 1 before Terraform
#
# Evidence: none (console only)
# Knobs: none
. "$(dirname "$0")/lib/common.sh"

for c in green blue; do
  echo "== $c: $APP_NS"
  delete_app "$c"
done

# green CRs are read-only or manage the queue; blue CRs are made writable first
# so that deleting them deletes the queue.
for ns in "$PREFIX-a" "$PREFIX-b"; do
  echo "== $ns"
  k green delete namespace "$ns" --ignore-not-found --wait=true --timeout=180s
  if k blue get namespace "$ns" > /dev/null 2>&1; then
    k blue -n "$ns" annotate queue --all "$RO-" > /dev/null 2>&1 || true
    k blue delete namespace "$ns" --wait=true --timeout=180s
  fi
done

echo "== $PLATFORM_NS: Listener, then TargetGroups and LoadBalancer"
if k blue get namespace "$PLATFORM_NS" > /dev/null 2>&1; then
  k blue -n "$PLATFORM_NS" delete listener --all --wait=true --timeout=300s
  k blue -n "$PLATFORM_NS" delete targetgroup,loadbalancer --all --wait=true --timeout=600s
  k blue delete namespace "$PLATFORM_NS" --wait=true --timeout=180s
fi

echo "== leftovers"
left=0
if awsx elbv2 describe-load-balancers --names "$PREFIX-alb" > /dev/null 2>&1; then echo "ALB $PREFIX-alb still exists"; left=1; fi
for tg in "$PREFIX-tg" "$PREFIX-tg-d3"; do
  if awsx elbv2 describe-target-groups --names "$tg" > /dev/null 2>&1; then echo "target group $tg still exists"; left=1; fi
done
# SQS can still list a deleted queue for up to about 60 seconds.
queue_urls() { awsx sqs list-queues --queue-name-prefix "$PREFIX-" --query 'QueueUrls' --output text; }
if ! wait_until 120 "no queues left" eval 'q=$(queue_urls) && [[ -z $q || $q == None ]]'; then
  echo "queues left:"; queue_urls | mask || true; left=1
fi
# ALB network interfaces are released a few minutes after the ALB is deleted.
eni_count() {
  awsx ec2 describe-network-interfaces --filters "Name=vpc-id,Values=$(out vpc_id)" "Name=description,Values=ELB app/$PREFIX-alb/*" \
    --query 'length(NetworkInterfaces)' --output text
}
wait_until 600 "no ALB network interfaces left" eval '[[ "$(eni_count)" == 0 ]]' || left=1
if (( left )); then echo "cleanup incomplete: fix the items above before destroying the stack" >&2; exit 1; fi
echo "cleanup done"
