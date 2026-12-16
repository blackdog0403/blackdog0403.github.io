#!/usr/bin/env bash
# Runs run-all.sh until it completes, at most 3 times (it skips finished runs,
# so each attempt goes on where the last one stopped). The caller removes the
# test nodes afterwards (runner/on-runner.sh runs cleanup.sh in every case).
cd "$(dirname "$0")"
for i in 1 2 3; do
  echo "=== attempt $i $(date -u +%FT%TZ)"
  ./run-all.sh && exit 0
  sleep 30
done
echo "=== run-all.sh failed 3 times"
exit 1
