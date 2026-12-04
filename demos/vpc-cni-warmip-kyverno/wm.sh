#!/usr/bin/env bash
# Usage: wm.sh <label> [max-seconds]. Runs measure.py every 30 s until every
# node matches the expected secondary IP count (or max-seconds, default 300,
# pass), and prints the table and how long it took. The last run is the saved
# result (results/<label>.txt).
set -Eeuo pipefail
cd "$(dirname "$0")"
[[ $# -ge 1 ]] || { echo "usage: $0 <label> [max-seconds]" >&2; exit 2; }
LABEL=$1 MAX=${2:-300}
start=$(date +%s)
while :; do
  out=$(python3 measure.py "$LABEL")
  el=$(( $(date +%s) - start ))
  if ! grep '^|' <<<"$out" | grep -q '❌' || (( el >= MAX )); then break; fi
  sleep 30
done
grep -E '^(###|\|)' <<<"$out"
echo "converged: $(grep '^|' <<<"$out" | grep -q '❌' && echo no || echo yes) (${el} s)"
