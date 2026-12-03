#!/usr/bin/env bash
# Test D: an ACK TargetGroup (platform team) and an LBC TargetGroupBinding (app
# platform team) on the same target group, blue cluster only.
#   D1a  gate off, no ignore: change the TG CR spec      expect ACK deregisters the Pod IPs
#   D1b  gate off, no ignore: restart the ACK controller expect ACK deregisters the Pod IPs
#   D2   gate on + ignore-field-drift: spec.targets:
#        restart, then change healthCheckPath            expect Pod IPs stay, health check changes
# Evidence (masked) goes to results/test-d-<time>/.
. "$(dirname "$0")/lib/common.sh"
evidence_init d
record_versions

finish() {
  trap '' INT TERM HUP; set +e
  stop_series
  ack_logs blue elbv2; lbc_logs blue
  grep -h "desired resource state has changed" "$RUN/logs-blue-ack-elbv2.txt" > "$RUN/ack-update-diffs.txt"
  mark "cleanup: delete $APP_NS on blue"
  delete_app blue
}
trap finish EXIT

# LBC registers every ready Pod again: scale up by one (a new endpoint starts a
# TGB reconcile), then back down.
reregister() {
  scale_app blue 3
  wait_until 180 "blue Pods registered" pods_registered blue
  scale_app blue 2
  wait_until 180 "blue Pods registered" pods_registered blue
}
snapshot() { # label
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
snapshot d1a
sleep 30
check D1a-stays "Pod IPs stay deregistered until LBC reconciles again (30s)" pods_absent blue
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

trap - EXIT
finish
collect_cloudtrail EventName DeregisterTargets RegisterTargets ModifyTargetGroup
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
