#!/usr/bin/env bash
# ACK and LBC share one TargetGroup
# Proves: an ACK TargetGroup CR (platform team) removes the Pod IPs an LBC
# TargetGroupBinding (app platform team) registered on the same target group,
# unless the CR carries ignore-field-drift: spec.targets. Blue cluster only.
#
# Steps and expected results:
#   1. Spec change without the annotation (gate off): change the TG CR spec, then
#      touch nothing for D_RECOVERY_WAIT
#      expect: ACK deregisters the Pod IPs; LBC does not register them again
#      (no endpoint change). Checks D1a, D1a-stays, D1a-recovery
#   2. ACK restart without the annotation (gate off): restart the ACK controller
#      expect: ACK deregisters the Pod IPs. Check D1b
#   3. With the annotation (gate on + ignore-field-drift: spec.targets): restart,
#      then change healthCheckPath
#      expect: Pod IPs stay; the health check change applies.
#      Checks D2-restart, D2-healthcheck, D2-targets
#   4. New TargetGroup with spec.targets ignored (gate on): a second TG CR
#      (<prefix>-tg-d3, no listener) with spec.targets [D3_IP] and
#      ignore-field-drift: spec.targets
#      expect: ACK does not register the IP (targets are registered by the
#      post-create update, and the ignore keeps spec.targets out of that update's
#      delta), and deletes the TG with the CR. Checks D3, D3-deleted
#
# Evidence: results/test-d-<UTC time>/ (masked)
# Knobs: D_RECOVERY_WAIT=600, D3_WAIT=120, SERIES_INTERVAL=5, CT_WAIT=900
. "$(dirname "$0")/lib/common.sh"
RECOVERY_WAIT=${D_RECOVERY_WAIT:-600}
D3_WAIT=${D3_WAIT:-120}
evidence_init d
expected_runtime $(( 480 + RECOVERY_WAIT + D3_WAIT + 180 ))
record_versions

D3_CREATED=
finish() {
  trap '' INT TERM HUP; set +e
  stop_series
  if [[ -n $D3_CREATED ]]; then
    mark "cleanup: delete TargetGroup CR tg-d3 (ACK deletes $PREFIX-tg-d3)"
    k blue -n "$PLATFORM_NS" delete targetgroup tg-d3 --ignore-not-found --wait=true --timeout=300s
  fi
  ack_logs blue elbv2; lbc_logs blue
  grep -h "desired resource state has changed" "$RUN/logs-blue-ack-elbv2.txt" > "$RUN/ack-update-diffs.txt"
  mark "cleanup: delete $APP_NS on blue"
  delete_app blue
}
trap finish EXIT

# reregister: LBC registers every ready Pod again. LBC caches the TG's targets for
# 5 minutes and only re-reads unhealthy ones, so a scale-up alone can leave out the
# Pods that ACK removed. Restart LBC for a fresh cache, then scale up by one (a new
# endpoint starts a TGB reconcile) and back down.
reregister() {
  restart_lbc blue
  scale_app blue 3
  wait_until 180 "blue Pods registered" pods_registered blue
  scale_app blue 2
  wait_until 180 "blue Pods registered" pods_registered blue
}
# snapshot <label>: saves the TG CR, the TG and its target health.
snapshot() {
  tg_cr get -o yaml | save "$1-tg-cr.yaml"
  awsx elbv2 describe-target-groups --target-group-arns "$TG_ARN" --output json | save "$1-describe-tg.json"
  awsx elbv2 describe-target-health --target-group-arn "$TG_ARN" --output json | save "$1-target-health.json"
}

mark "setup: gate off, no ignore annotation, healthCheckPath /"
if k blue -n "$PLATFORM_NS" get targetgroup tg > /dev/null 2>&1; then
  # The CR exists (checked above); removing an annotation it does not have is fine.
  tg_cr annotate "$IFD-" > /dev/null 2>&1 || true
fi
set_gate blue elbv2 false
apply_platform
delete_app green
delete_app blue
apply_app blue 2
apply_tgb blue false
wait_until 180 "blue Pods registered" pods_registered blue
start_series
snapshot d0

mark "D1a: patch healthCheckPath / -> /index.html (gate off, no ignore)"
tg_cr patch --type merge -p '{"spec":{"healthCheckPath":"/index.html"}}'
check D1a "ACK deregisters the LBC-registered Pod IPs after a spec change" \
  wait_until 180 "blue Pods gone from the TG" pods_absent blue
GONE=$SECONDS
snapshot d1a
sleep 30
check D1a-stays "Pod IPs stay deregistered until LBC reconciles again (30s)" pods_absent blue
mark "D1a: touch nothing; watch up to ${RECOVERY_WAIT}s after the removal for LBC to register the Pod IPs again"
LEFT=$(( RECOVERY_WAIT - (SECONDS - GONE) )); (( LEFT > 0 )) || LEFT=0
if wait_until "$LEFT" "blue Pods registered again" pods_registered blue; then
  RECOVERY="re-registered after $((SECONDS - GONE))s"
else
  RECOVERY="not recovered after $((SECONDS - GONE))s"
fi
mark "D1a: $RECOVERY"
check D1a-recovery "LBC does not register the Pod IPs again while no endpoint or TGB changes ($RECOVERY)" \
  eval '[[ $RECOVERY == not* ]]'
reregister

mark "D1b: restart ACK elbv2-controller (gate off, no ignore, no spec change)"
ack_logs blue elbv2
k blue -n ack-system rollout restart deploy/ack-elbv2-controller
k blue -n ack-system rollout status deploy/ack-elbv2-controller --timeout=180s
check D1b "ACK deregisters the Pod IPs on the reconcile after a restart" \
  wait_until 180 "blue Pods gone from the TG" pods_absent blue
snapshot d1b
reregister

mark "D2: annotate $IFD=spec.targets, then gate on (restart)"
tg_cr annotate "$IFD=spec.targets" --overwrite
set_gate blue elbv2 true
sleep 60
check D2-restart "Pod IPs stay registered across an ACK restart with ignore-field-drift (60s)" pods_registered blue
mark "D2: patch healthCheckPath /index.html -> /"
tg_cr patch --type merge -p '{"spec":{"healthCheckPath":"/"}}'
check D2-healthcheck "ACK applies the healthCheckPath change" \
  wait_until 120 "HealthCheckPath is /" eval '[[ "$(tg_health_check_path)" == "/" ]]'
sleep 60
check D2-targets "Pod IPs stay registered after the spec change (60s)" pods_registered blue
snapshot d2

mark "D3: TargetGroup CR tg-d3 ($PREFIX-tg-d3, no listener) with spec.targets [$D3_IP] and $IFD=spec.targets"
ip_unused "$D3_IP"
cat <<EOF | k blue apply -f -
apiVersion: elbv2.services.k8s.aws/v1alpha1
kind: TargetGroup
metadata:
  name: tg-d3
  namespace: $PLATFORM_NS
  annotations: { $IFD: spec.targets }
spec:
  name: $PREFIX-tg-d3
  targetType: ip
  protocol: HTTP
  port: 80
  vpcID: $(out vpc_id)
  healthCheckPath: /
  targets:
    - { id: $D3_IP, port: 80 }
EOF
D3_CREATED=1
d3_arn() { k blue -n "$PLATFORM_NS" get targetgroup tg-d3 -o jsonpath='{.status.ackResourceMetadata.arn}'; }
wait_until 180 "tg-d3 has an ARN" eval '[[ "$(d3_arn)" == arn:* ]]'
D3_ARN=$(d3_arn)
d3_registered() {
  local t
  t=$(awsx elbv2 describe-target-health --target-group-arn "$D3_ARN" --query 'TargetHealthDescriptions[].Target.Id' --output text) \
    && grep -qwF "$D3_IP" <<<"$t"
}
if wait_until "$D3_WAIT" "ACK registers the spec.targets IP" d3_registered; then D3="registered"; else D3="not registered after ${D3_WAIT}s"; fi
mark "D3: $D3"
k blue -n "$PLATFORM_NS" get targetgroup tg-d3 -o yaml | save d3-tg-cr.yaml
awsx elbv2 describe-target-health --target-group-arn "$D3_ARN" --output json | save d3-target-health.json
check D3 "with $IFD=spec.targets on a new TG, ACK does not register spec.targets ($D3)" eval '[[ $D3 == not* ]]'
mark "D3: delete TargetGroup CR tg-d3 (ACK deletes the TG)"
k blue -n "$PLATFORM_NS" delete targetgroup tg-d3 --wait=true --timeout=300s
D3_CREATED=
check D3-deleted "ACK deletes $PREFIX-tg-d3" \
  wait_until 120 "$PREFIX-tg-d3 gone" eval '! awsx elbv2 describe-target-groups --names "$PREFIX-tg-d3" > /dev/null 2>&1'

trap - EXIT
finish
collect_cloudtrail EventName DeregisterTargets RegisterTargets ModifyTargetGroup CreateTargetGroup DeleteTargetGroup
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
