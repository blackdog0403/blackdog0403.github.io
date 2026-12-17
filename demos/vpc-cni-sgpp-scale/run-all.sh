#!/usr/bin/env bash
# Every measurement in order, after setup.sh, with ./tunnel.sh running:
#   SGPP Pods 0 -> 50, 100, 200, 400, 500 in one step, twice each
#   rollout restart of 400 Pods (room under the 54 branch ENIs per node)
#   rollout restart of 500 Pods (the surge goes past it)
# After each run cloudtrail.py starts in the background; it waits CT_DELAY
# seconds (default 900) after the run for CloudTrail, so the next run does
# not wait for it. The script ends when the last cloudtrail.py has finished.
# A run whose results/<label>/summary.txt exists is skipped, so after a failure
# the script can be started again and goes on where it stopped.
# Deployment "sgpp" is left with 500 Pods; cleanup.sh removes it.
# SIZES and ROLLOUTS choose a subset; an empty value skips that kind,
# e.g. SIZES="400 500" ROLLOUTS="" or SIZES="" ROLLOUTS="400 500".
set -Eeuo pipefail
cd "$(dirname "$0")"
E=${RESULTS:-results}
mkdir -p "$E"
PIDS=()
nodes_still_running() {
  echo "The 10 test nodes are still running (about \$9.7/h): run ./cleanup.sh when you are done." >&2
}
trap nodes_still_running ERR

cloudtrail_later() {
  [[ -f "$E/$1/cloudtrail.txt" ]] || pgrep -f "cloudtrail.py $1\$" > /dev/null && return
  python3 cloudtrail.py "$1" > "$E/$1/cloudtrail.log" 2>&1 &
  PIDS+=("$!")
}
done_already() { [[ -f "$E/$1/summary.txt" ]]; }

for n in ${SIZES-50 100 200 400 500}; do
  for r in 1 2; do
    done_already "scale-$n-r$r" || python3 sgpp-scale.py "scale-$n-r$r" "$n"
    cloudtrail_later "scale-$n-r$r"
  done
done
for n in ${ROLLOUTS-400 500}; do
  done_already "rollout-$n" || python3 sgpp-rollout.py "rollout-$n" "$n"
  cloudtrail_later "rollout-$n"
done

echo "waiting for the CloudTrail lookups to finish"
failed=0
while pgrep -f "cloudtrail.py " > /dev/null; do sleep 30; done
for p in "${PIDS[@]+"${PIDS[@]}"}"; do wait "$p" || failed=$((failed + 1)); done
cat "$E"/*/cloudtrail.txt
nodes_still_running
(( failed == 0 )) || { echo "$failed cloudtrail.py runs failed; see $E/<label>/cloudtrail.log" >&2; exit 1; }
