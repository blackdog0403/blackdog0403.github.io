#!/usr/bin/env bash
# Order of an LBC handover from blue to green
# Proves: an LBC blue/green handover on one target group in the post's order keeps
# a healthy Pod target throughout; a wrong order leaves a gap. The ACK TG on blue
# carries ignore-field-drift: spec.targets with the gate on, as in run-test-e.sh.
#
# Steps and expected results:
#   1. The post's order ("right"): blue TGB multiClusterTargetGroup false -> true,
#      green TGB created true, replicas blue 2->0 and green 0->2 one at a time,
#      then delete blue's TGB
#      expect: no sample without a healthy Pod target, no running Pod missing from
#      the TG for more than one sample. Checks E5-right-healthy, E5-right-missing
#   2. A wrong order ("wrong"): the same, but green's TGB is created false
#      (green 0 Pods)
#      expect: green's first reconcile removes blue's IPs, so some samples have no
#      healthy Pod target. Check E5-wrong-gap
# Green's LBC is restarted before each run so its targets cache is empty, as on a
# newly built cluster. Every SERIES_INTERVAL a sampler records the ready Pod IPs
# of both clusters and the TG's targets (e5-<order>-series.txt); the analysis is
# in e5-<order>-gaps.txt.
#
# Evidence: results/test-e5-<UTC time>/ (masked)
# Knobs: E5_STEP_WAIT=30, E5_HEALTHY_WAIT=180, E5_SETTLE=60, SERIES_INTERVAL=5, CT_WAIT=900
. "$(dirname "$0")/lib/common.sh"
STEP_WAIT=${E5_STEP_WAIT:-30}       # pause after creating green's TGB and after each blue scale-down
HEALTHY_WAIT=${E5_HEALTHY_WAIT:-180} # bound on waiting for blue's targets at setup and green's new targets to turn healthy
SETTLE=${E5_SETTLE:-60}             # watch after deleting blue's TGB
evidence_init e5
expected_runtime $(( 2 * (420 + 3 * STEP_WAIT + 2 * 60 + SETTLE) + 180 ))
record_versions

SAMPLER_PID=
finish() {
  trap '' INT TERM HUP; set +e
  stop_sampler
  lbc_logs blue; lbc_logs green
  mark "cleanup: delete $APP_NS on green and blue"
  delete_app green
  delete_app blue
}
trap finish EXIT

# start_sampler <file>: starts the sampler in the background. One line per sample:
#   <epoch> <time> blue=<ip>,.. green=<ip>,.. targets=<ip>/<state>,..
# A failed read is written as ERR and the analysis skips that sample.
start_sampler() {
  (
    set +e
    trap 'exit 0' TERM
    while :; do
      b=$(pod_ips blue) || b=ERR
      g=$(pod_ips green) || g=ERR
      if t=$(tg_targets); then t=$(awk '{printf "%s%s/%s", (NR > 1 ? "," : ""), $1, $3}' <<<"$t"); else t=ERR; fi
      echo "$(date +%s) $(now) blue=$(paste -s -d, - <<<"$b") green=$(paste -s -d, - <<<"$g") targets=$t" | save_append "$1"
      sleep "${SERIES_INTERVAL:-5}"
    done
  ) &
  SAMPLER_PID=$!
}
# stop_sampler: stops the sampler, if one runs.
stop_sampler() { [[ -n $SAMPLER_PID ]] && kill "$SAMPLER_PID" 2>/dev/null; wait "$SAMPLER_PID" 2>/dev/null || true; SAMPLER_PID=; }

# analyze <series file> <gaps file>: reads the masked series (a value keeps its
# token within the run) and writes the gaps. A gap runs from the first sample where
# the count is 0 to the next sample where it is not. A Pod is missing while it is
# ready but has no non-draining target.
analyze() {
  awk '
    function close_miss(ip, t) {
      if (mc[ip] > 1) { streaks++; d = t - ms[ip]; if (d > mmax) mmax = d
        printf "missing %s from %d for %ds (%d samples)\n", ip, ms[ip], d, mc[ip] }
      delete ms[ip]; delete mc[ip]
    }
    function zero(kind, isz, t) {
      if (isz) { zn[kind]++; if (zs[kind] == "") zs[kind] = t }
      else if (zs[kind] != "") { d = t - zs[kind]; if (d > zmax[kind]) zmax[kind] = d; zs[kind] = "" }
    }
    {
      t = $1; bad = 0; split("", ready); split("", st)
      for (i = 3; i <= NF; i++) {
        p = index($i, "="); key = substr($i, 1, p - 1); val = substr($i, p + 1)
        if (val == "ERR") { bad = 1; break }
        n = split(val, a, ",")
        for (j = 1; j <= n; j++) {
          if (a[j] == "") continue
          if (key == "targets") { q = index(a[j], "/"); st[substr(a[j], 1, q - 1)] = substr(a[j], q + 1) }
          else ready[a[j]] = key
        }
      }
      if (bad) { skipped++; next }
      samples++; last = t; reg = 0; hl = 0
      for (ip in ready) {
        on = (ip in st) && st[ip] != "draining"
        if (on) reg++
        if ((ip in st) && st[ip] == "healthy") hl++
        if (!on) { if (!(ip in ms)) ms[ip] = t; mc[ip]++ }
      }
      nk = 0; for (ip in ms) if (!(ip in ready) || ((ip in st) && st[ip] != "draining")) gone[++nk] = ip
      for (j = 1; j <= nk; j++) close_miss(gone[j], t)
      zero("healthy", hl == 0, t); zero("registered", reg == 0, t)
    }
    END {
      for (ip in ms) left[++nl] = ip
      for (j = 1; j <= nl; j++) close_miss(left[j], last)
      zero("healthy", 0, last); zero("registered", 0, last)
      printf "samples=%d\nskipped=%d\n", samples, skipped
      printf "healthy_zero_samples=%d\nmax_healthy_gap_s=%d\n", zn["healthy"], zmax["healthy"]
      printf "registered_zero_samples=%d\nmax_registered_gap_s=%d\n", zn["registered"], zmax["registered"]
      printf "missing_pod_streaks=%d\nmax_missing_s=%d\n", streaks, mmax
    }' "$RUN/$1" | save "$2"
}
# gap <key> <gaps file>: prints one value from the gaps file.
gap() { awk -F= -v k="$1" '$1 == k {print $2}' "$RUN/$2"; }

# pods_healthy <cluster>: every ready Pod IP is a healthy target.
pods_healthy() {
  local t ip ips
  ips=$(pod_ips "$1"); t=$(tg_targets | awk '$3 == "healthy" {print $1}')
  [[ -n $ips ]] || return 1
  for ip in $ips; do grep -qx "$ip" <<<"$t" || return 1; done
}
# snapshot <label>: saves both TGBs and the TG's target health.
snapshot() {
  local c
  for c in blue green; do k "$c" -n "$APP_NS" get targetgroupbinding -o yaml | save "$1-$c-tgb.yaml"; done
  awsx elbv2 describe-target-health --target-group-arn "$TG_ARN" --output json | save "$1-target-health.json"
}
# step <order> <cluster> <replicas>: scales; green then waits for its new targets to
# be healthy, blue pauses E5_STEP_WAIT.
step() {
  mark "E5-$1: scale $2 to $3"
  scale_app "$2" "$3"
  if [[ $2 == green ]]; then
    wait_until "$HEALTHY_WAIT" "green targets healthy" pods_healthy green \
      || mark "E5-$1: green targets not healthy after ${HEALTHY_WAIT}s, going on"
  else
    sleep "$STEP_WAIT"
  fi
}

# handover <right|wrong>: runs one handover from a fresh setup, samples it and
# writes e5-<order>-series.txt and e5-<order>-gaps.txt.
handover() {
  local o=$1 mc=true
  [[ $o == right ]] || mc=false
  mark "E5-$o: setup: blue 2 Pods with a false TGB (single-cluster start), green 0 Pods"
  delete_app green
  delete_app blue
  apply_app blue 2
  apply_tgb blue false
  wait_until 180 "blue Pods registered" pods_registered blue
  wait_until "$HEALTHY_WAIT" "blue targets healthy" pods_healthy blue
  apply_app green 0
  restart_lbc green
  start_sampler "e5-$o-series.txt"
  sleep 10
  mark "E5-$o: blue TGB multiClusterTargetGroup=true"
  k blue -n "$APP_NS" patch targetgroupbinding web --type merge -p '{"spec":{"multiClusterTargetGroup":true}}'
  sleep 15
  mark "E5-$o: green TGB created with multiClusterTargetGroup=$mc"
  apply_tgb green "$mc"
  sleep "$STEP_WAIT"
  step "$o" green 1
  step "$o" blue 1
  step "$o" green 2
  step "$o" blue 0
  mark "E5-$o: delete blue TGB"
  k blue -n "$APP_NS" delete targetgroupbinding web --wait=true --timeout=180s
  sleep "$SETTLE"
  stop_sampler
  snapshot "e5-$o"
  analyze "e5-$o-series.txt" "e5-$o-gaps.txt"
  mark "E5-$o: $(grep -v '^missing' "$RUN/e5-$o-gaps.txt" | paste -s -d' ' -)"
}

mark "setup: ACK steps aside (gate on + $IFD=spec.targets)"
if ! k blue -n "$PLATFORM_NS" get targetgroup tg > /dev/null 2>&1; then apply_platform; fi
load_tg_arn
tg_cr annotate "$IFD=spec.targets" --overwrite
set_gate blue elbv2 true

handover right
f=e5-right-gaps.txt
check E5-right-healthy "post order: no sample without a healthy Pod target (max gap $(gap max_healthy_gap_s $f)s)" \
  test "$(gap healthy_zero_samples $f)" = 0
check E5-right-missing "post order: no running Pod missing for more than one sample ($(gap missing_pod_streaks $f) streaks, max $(gap max_missing_s $f)s)" \
  test "$(gap missing_pod_streaks $f)" = 0

handover wrong
f=e5-wrong-gaps.txt
check E5-wrong-gap "wrong order: green created false leaves samples with no healthy Pod target ($(gap healthy_zero_samples $f) samples, max gap $(gap max_healthy_gap_s $f)s; $(gap missing_pod_streaks $f) Pod-missing streaks, max $(gap max_missing_s $f)s)" \
  test "$(gap healthy_zero_samples $f)" -gt 0

trap - EXIT
finish
collect_cloudtrail EventName RegisterTargets DeregisterTargets
echo "== summary"; cat "$RUN/summary.txt"
echo "saved: ${RUN#"$DIR"/}"
