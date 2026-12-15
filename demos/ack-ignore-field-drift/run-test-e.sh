#!/usr/bin/env bash
# Blue's and green's LBC share one TargetGroup
# Proves: blue's and green's LBC remove each other's targets on a shared target
# group with multiClusterTargetGroup=false, and keep them with true. The ACK TG on
# blue carries ignore-field-drift: spec.targets with the gate on, so only the two
# LBCs (and, for the external IP, the local credentials) touch the target list.
# LBC v3.7.0 caches each TG's targets for 5 minutes, so the steps wait past the
# cache or restart LBC.
#
# Steps and expected results, in run order (each step starts from the state the
# last one left):
#   1. Both TGBs multiClusterTargetGroup=false
#      expect: green's first reconcile removes blue's IPs; blue's reconcile within
#      its cache TTL leaves green's IPs. Checks E1-green, E1-blue-cached
#   2. Both false, LBC_CACHE_WAIT past the cache TTL, E_CYCLES rounds
#      expect: every reconcile removes the other cluster's IPs.
#      Checks E1a-<round>-blue, E1a-<round>-green, E1a
#   3. Both false, right after an LBC restart, E_CYCLES rounds
#      expect: the same. Checks E1b-<round>-blue, E1b-<round>-green, E1b
#   4. Register an external (non-Pod) IP with the local credentials
#   5. false -> true on each TGB
#      expect: "Initial data population" log, no deregistration on that reconcile,
#      the external IP stays. Checks E4-blue-keep, E4-blue-log, E4-green-keep,
#      E4-green-log, E6-true-first
#   6. Both true, scale both clusters
#      expect: both clusters' IPs and the external IP stay. Checks E2, E6-true
#   7. Green back to false after its cache TTL
#      expect: green's reconcile removes the external IP. Check E6-false
#   8. Delete green's false TGB within its cache TTL, after blue registered again
#      expect: only IPs in green's cache are removed; blue's stay.
#      Checks E3i-before, E3i
#   9. Delete green's false TGB with an empty cache (green LBC restarted)
#      expect: blue's IPs are removed too. Checks E3ii-before, E3ii
# A reconcile is started by scaling the Deployment (a new or removed endpoint);
# LBC's own resync (--sync-period) is 10 hours.
#
# Evidence: results/test-e-<UTC time>/ (masked)
# Knobs: LBC_CACHE_WAIT=330, E_CYCLES=3, OBSERVE_WAIT=60, SERIES_INTERVAL=5, CT_WAIT=900
. "$(dirname "$0")/lib/common.sh"
CACHE_WAIT=${LBC_CACHE_WAIT:-330}
CYCLES=${E_CYCLES:-3}
OBSERVE=${OBSERVE_WAIT:-60}
evidence_init e
# setup, steps 1-9 above, cleanup; one scale-and-watch is about OBSERVE + 60s
expected_runtime $(( 420 + CYCLES * (CACHE_WAIT + 2 * (OBSERVE + 60)) + CYCLES * 2 * (OBSERVE + 120) + 240 + CACHE_WAIT + 600 ))
record_versions

EXT_REGISTERED=
finish() {
  trap '' INT TERM HUP; set +e
  stop_series
  if [[ -n $EXT_REGISTERED ]]; then
    mark "cleanup: deregister the external target"
    echo "+ aws elbv2 deregister-targets --target-group-arn $TG_ARN --targets Id=$EXT_IP,Port=80"
    awsx elbv2 deregister-targets --target-group-arn "$TG_ARN" --targets "Id=$EXT_IP,Port=80"
  fi
  lbc_logs blue; lbc_logs green
  grep -h "Initial data population" "$RUN"/logs-*-lbc.txt > "$RUN/lbc-initial-population.txt"
  mark "cleanup: delete $APP_NS on green and blue"
  delete_app green
  delete_app blue
}
trap finish EXIT

# snapshot <label>: saves both TGBs, both LBCs' aws-lbc-targets-* ConfigMaps and
# the TG's target health.
snapshot() {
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
# set_mc <cluster> <true|false>: patches multiClusterTargetGroup on that cluster's TGB.
set_mc() {
  mark "$1 TGB multiClusterTargetGroup=$2"
  k "$1" -n "$APP_NS" patch targetgroupbinding web --type merge -p "{\"spec\":{\"multiClusterTargetGroup\":$2}}"
}
# lbc_log_has <cluster> <pattern>: the LBC logs since the run started contain pattern.
lbc_log_has() {
  k "$1" -n kube-system logs -l app.kubernetes.io/name=aws-load-balancer-controller --since-time="$START_ISO" --tail=-1 \
    | grep "$2" > /dev/null # not grep -q: an early exit fails the pipe under pipefail
}
# other_of <blue|green>: prints the other cluster.
other_of() { if [[ $1 == blue ]]; then echo green; else echo blue; fi; }
# bump <cluster>: 2 <-> 3 replicas, so an endpoint is added or removed and LBC reconciles.
bump() {
  local r
  r=$(k "$1" -n "$APP_NS" get deploy web -o jsonpath='{.spec.replicas}')
  if (( r == 2 )); then scale_app "$1" 3; else scale_app "$1" 2; fi
}

# trigger <id> <cluster>: scales <cluster>, watches OBSERVE_WAIT seconds for the
# other cluster's IPs to leave the TG, then up to 60s for all of <cluster>'s Pods
# to be registered. One line per trigger goes to e1-triggers.txt. Sets REMOVED to
# yes, no, or n/a (the other cluster had no IP registered, so nothing to remove).
REMOVED=
trigger() {
  local id=$1 c=$2 o before s t=- own
  o=$(other_of "$c")
  REMOVED=n/a
  if pods_registered "$o"; then before=yes; else before=no; fi
  mark "$id: scale $c to start its reconcile ($o's IPs registered before: $before)"
  s=$SECONDS
  bump "$c"
  if [[ $before == yes ]]; then
    if wait_until "$OBSERVE" "$o Pods gone" pods_absent "$o"; then REMOVED=yes t=$((SECONDS - s)); else REMOVED=no; fi
  fi
  if wait_until 60 "$c Pods registered" pods_registered "$c"; then own=yes; else own=no; fi
  echo "$(now) $id $c removed_$o=$REMOVED after_s=$t own_registered=$own" | save_append e1-triggers.txt
}
TRIGGERS=0 REMOVALS=0
# expect_removal <id> <cluster> <why>: runs trigger and records PASS when it removed
# the other cluster's IPs; counts triggers and removals for count_removals.
expect_removal() {
  local r=FAIL
  trigger "$1" "$2"
  TRIGGERS=$((TRIGGERS + 1))
  if [[ $REMOVED == yes ]]; then r=PASS REMOVALS=$((REMOVALS + 1)); fi
  result "$1" "$r" "$3, $2 LBC removes $(other_of "$2")'s IPs (removed=$REMOVED)"
}
# count_removals <name> <why>: PASS when every trigger since the last call removed
# the other cluster's IPs; resets the counters.
count_removals() {
  local r=FAIL
  if (( TRIGGERS > 0 && REMOVALS == TRIGGERS )); then r=PASS; fi
  result "$1" "$r" "$2: removals in $REMOVALS of $TRIGGERS reconciles"
  TRIGGERS=0 REMOVALS=0
}

# delete_green_tgb <label>: deletes green's TGB and records which targets LBC's
# cleanup removed, by owner (sets REMOVED_COUNTS).
REMOVED_COUNTS=
delete_green_tgb() {
  local before after removed
  before=$(owned_targets | sort)
  echo "$before" | save "$1-targets-before.txt"
  mark "$1: delete green TGB (false)"
  k green -n "$APP_NS" delete targetgroupbinding web --wait=true --timeout=180s
  sleep 10 # cleanup deregistered before the finalizer was removed; let target health catch up
  after=$(owned_targets | sort)
  removed=$(comm -23 <(echo "$before") <(echo "$after"))
  echo "$removed" | save "$1-targets-removed.txt"
  REMOVED_COUNTS=$(awk 'NF {n[$1]++} END {printf "blue=%d green=%d ext=%d other=%d", n["blue"], n["green"], n["ext"], n["other"]}' <<<"$removed")
  mark "$1: removed $REMOVED_COUNTS"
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
check E1-green "green's first reconcile (cache filled now) removes blue's IPs" \
  wait_until 120 "blue Pods gone" pods_absent blue
trigger E1-blue-cached blue
r=FAIL; if [[ $REMOVED == no ]]; then r=PASS; fi
result E1-blue-cached "$r" "within its cache TTL, blue's reconcile leaves green's IPs, added after blue filled its cache (removed=$REMOVED)"
snapshot e1

for n in $(seq 1 "$CYCLES"); do
  mark "E1a cycle $n/$CYCLES: wait ${CACHE_WAIT}s, past both LBCs' 5-minute targets cache"
  sleep "$CACHE_WAIT"
  expect_removal "E1a-$n-blue" blue "after the cache TTL"
  expect_removal "E1a-$n-green" green "after the cache TTL"
done
count_removals E1a "after the cache TTL"
snapshot e1a

for n in $(seq 1 "$CYCLES"); do
  mark "E1b cycle $n/$CYCLES"
  restart_lbc blue
  expect_removal "E1b-$n-blue" blue "after an LBC restart"
  restart_lbc green
  expect_removal "E1b-$n-green" green "after an LBC restart"
done
count_removals E1b "after an LBC restart"
snapshot e1b

# The TG now holds green's IPs, if green's last reconcile removed blue's.
mark "E6: register an external IP (not a Pod) to the shared TG with the local credentials"
ip_unused "$EXT_IP"
echo "+ aws elbv2 register-targets --target-group-arn $TG_ARN --targets Id=$EXT_IP,Port=80"
awsx elbv2 register-targets --target-group-arn "$TG_ARN" --targets "Id=$EXT_IP,Port=80"
EXT_REGISTERED=1
wait_until 60 "external target listed" ext_registered

# Restarted so blue's first true reconcile reads the whole TG (green's IPs, the
# external target) and registers its own Pods again.
restart_lbc blue
set_mc blue true
wait_until 180 "blue Pods registered" pods_registered blue
check E4-blue-keep "blue's first true reconcile leaves green's IPs" pods_registered green
check E4-blue-log "blue LBC logs Initial data population" lbc_log_has blue "Initial data population"
set_mc green true
sleep 30
check E4-green-keep "green's first true reconcile leaves blue's IPs" pods_registered blue
check E4-green-log "green LBC logs Initial data population" lbc_log_has green "Initial data population"
check E6-true-first "the first true reconciles leave the external target" ext_registered
snapshot e4

mark "E2: both true, scale blue and green by one"
bump blue
bump green
sleep 30
check E2 "both clusters' IPs stay registered" eval 'pods_registered blue && pods_registered green'
check E6-true "true TGBs leave the external target through reconciles" ext_registered
snapshot e2

mark "E6: wait ${CACHE_WAIT}s past green's cache TTL, then green TGB false"
sleep "$CACHE_WAIT"
set_mc green false
check E6-false "after the cache TTL, green's false reconcile removes the external target" \
  wait_until 60 "external target gone" ext_absent
wait_until 60 "green (false) removes blue's IPs" pods_absent blue || true
GREEN_FILL=$SECONDS # green's cache was filled by this reconcile
snapshot e6

mark "E3i: blue (true) registers its IPs again; green's cache, filled at its false reconcile, does not list them"
restart_lbc blue
bump blue
wait_until 180 "blue Pods registered" pods_registered blue
AGE=$((SECONDS - GREEN_FILL))
check E3i-before "TG holds both clusters' IPs; green's cache is ${AGE}s old (TTL 300s)" \
  eval 'pods_registered blue && pods_registered green && (( AGE < 300 ))'
snapshot e3i-before
delete_green_tgb e3i
check E3i "within green's cache TTL, deleting its false TGB leaves blue's IPs (removed $REMOVED_COUNTS)" \
  eval 'pods_registered blue && pods_absent green'
snapshot e3i-after

mark "E3ii: green TGB false again, then green LBC restart so its cache is empty"
apply_tgb green false
wait_until 180 "green Pods registered" pods_registered green
restart_lbc green
if ! pods_registered blue; then
  mark "E3ii: green's new TGB removed blue's IPs; blue LBC restart and scale so blue registers them again"
  restart_lbc blue
  bump blue
  wait_until 180 "blue Pods registered" pods_registered blue
fi
check E3ii-before "TG holds both clusters' IPs before the delete" eval 'pods_registered blue && pods_registered green'
snapshot e3ii-before
delete_green_tgb e3ii
check E3ii "with an empty cache, deleting green's false TGB removes blue's IPs too (removed $REMOVED_COUNTS)" \
  eval 'pods_absent blue && pods_absent green'
snapshot e3ii-after

trap - EXIT
finish
collect_cloudtrail EventName RegisterTargets DeregisterTargets
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
