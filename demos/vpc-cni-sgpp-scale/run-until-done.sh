#!/usr/bin/env bash
# Runs run-all.sh until it completes, at most 5 times (it skips finished runs).
# When it still fails, removes the test nodes with cleanup.sh so they stop costing.
cd "$(dirname "$0")"
for i in 1 2 3 4 5; do
  echo "=== attempt $i $(date -u +%FT%TZ)"
  ./run-all.sh && exit 0
  sleep 30
done
echo "=== run-all.sh failed 5 times; removing the test nodes"
./cleanup.sh
exit 1
