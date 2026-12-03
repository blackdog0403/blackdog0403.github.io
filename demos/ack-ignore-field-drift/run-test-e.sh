#!/usr/bin/env bash
# Test E: blue and green LBC share one target group through TargetGroupBindings.
# The ACK TG on blue carries ignore-field-drift: spec.targets with the gate on,
# so only the two LBCs touch the target list.
#   E1  both TGBs multiClusterTargetGroup=false   expect each reconcile removes the other cluster's IPs, again and again
#   E4  false -> true on each TGB                  expect "Initial data population" log, no deregistration on that reconcile
#   E2  both true                                  expect both clusters' IPs stay through reconciles
#   E3  delete a TGB that is false                 expect the other cluster's IPs are removed too
# A reconcile is started by scaling the Deployment (a new endpoint); LBC's own
# periodic reconcile is 30-45 minutes. Evidence goes to results/test-e-<time>/.
. "$(dirname "$0")/lib/common.sh"
evidence_init e
record_versions

finish() {
  trap '' INT TERM HUP; set +e
  stop_series
  lbc_logs blue; lbc_logs green
  grep -h "Initial data population" "$RUN"/logs-*-lbc.txt > "$RUN/lbc-initial-population.txt"
  mark "cleanup: delete $APP_NS on green and blue"
  delete_app green
  delete_app blue
}
trap finish EXIT

snapshot() { # label
  local c
  for c in blue green; do
    k "$c" -n "$APP_NS" get targetgroupbinding -o yaml | save "$1-$c-tgb.yaml"
    # LBC's record of the IPs it registered (multiClusterTargetGroup=true only)
    k "$c" -n "$APP_NS" get configmap -o json \
      | jq '[.items[] | select(.metadata.name | startswith("aws-lbc-targets-")) | {name: .metadata.name, data}]' \
      | save "$1-$c-lbc-targets-configmap.json"
  done
  awsx elbv2 describe-target-health --target-group-arn "$TG_ARN" --output json | save "$1-target-health.json"
}
set_mc() { # cluster true|false
  mark "$1 TGB multiClusterTargetGroup=$2"
  k "$1" -n "$APP_NS" patch targetgroupbinding web --type merge -p "{\"spec\":{\"multiClusterTargetGroup\":$2}}"
}
lbc_log_has() { # cluster pattern
  k "$1" -n kube-system logs -l app.kubernetes.io/name=aws-load-balancer-controller --since-time="$START_ISO" --tail=-1 \
    | grep "$2" > /dev/null # not grep -q: an early exit fails the pipe under pipefail
}

mark "setup: ACK steps aside (gate on + $IFD=spec.targets), fresh apps on both clusters"
if ! k blue -n "$PLATFORM_NS" get targetgroup tg > /dev/null 2>&1; then apply_platform; fi
load_tg_arn
tg_cr annotate "$IFD=spec.targets" --overwrite
set_gate blue elbv2 true
delete_app green
delete_app blue
apply_app blue 2
apply_app green 2
start_series

mark "E1: blue TGB false"
apply_tgb blue false
wait_until 180 "blue Pods registered" pods_registered blue
mark "E1: green TGB false (the webhook only checks TGBs in its own cluster)"
apply_tgb green false
wait_until 180 "green Pods registered" pods_registered green
check E1-green "green LBC removes blue's IPs" wait_until 120 "blue Pods gone" pods_absent blue
mark "E1: scale blue 2 -> 3 (blue reconciles)"
scale_app blue 3
wait_until 180 "blue Pods registered" pods_registered blue
check E1-blue "blue LBC removes green's IPs" wait_until 120 "green Pods gone" pods_absent green
mark "E1: scale green 2 -> 3 (green reconciles)"
scale_app green 3
wait_until 180 "green Pods registered" pods_registered green
check E1-repeat "green LBC removes blue's IPs again" wait_until 120 "blue Pods gone" pods_absent blue
snapshot e1

# The TG now holds green's IPs only.
set_mc blue true
wait_until 180 "blue Pods registered" pods_registered blue
check E4-blue-keep "blue's first true reconcile leaves green's IPs" pods_registered green
check E4-blue-log "blue LBC logs Initial data population" lbc_log_has blue "Initial data population"
set_mc green true
sleep 30
check E4-green-keep "green's first true reconcile leaves blue's IPs" pods_registered blue
check E4-green-log "green LBC logs Initial data population" lbc_log_has green "Initial data population"
snapshot e4

mark "E2: both true, scale blue 3 -> 2 and green 3 -> 2"
scale_app blue 2
scale_app green 2
sleep 30
check E2 "both clusters' IPs stay registered" eval 'pods_registered blue && pods_registered green'
snapshot e2

set_mc green false
wait_until 120 "green (false) removes blue's IPs" pods_absent blue || true
mark "E3: scale blue 2 -> 3 so blue (true) registers its IPs again"
scale_app blue 3
wait_until 180 "blue Pods registered" pods_registered blue
check E3-before "TG holds both clusters' IPs before the delete" eval 'pods_registered blue && pods_registered green'
snapshot e3-before
mark "E3: delete green TGB (false)"
k green -n "$APP_NS" delete targetgroupbinding web --wait=true --timeout=180s
check E3 "deleting the false TGB removes blue's IPs too" \
  wait_until 120 "blue and green Pods gone" eval 'pods_absent blue && pods_absent green'
snapshot e3-after

trap - EXIT
finish
collect_cloudtrail EventName RegisterTargets DeregisterTargets
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
