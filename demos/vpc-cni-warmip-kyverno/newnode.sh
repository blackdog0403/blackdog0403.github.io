#!/usr/bin/env bash
# Usage: newnode.sh <label> <large-anchor-count>. Starts dswatch.py, raises the
# large anchor Deployment to <large-anchor-count> so Karpenter launches one
# more node, and waits for the watch to finish.
set -Eeuo pipefail
cd "$(dirname "$0")"
[[ $# == 2 ]] || { echo "usage: $0 <label> <large-anchor-count>" >&2; exit 2; }
echo "== Test 1 · Per-size injection: new node $1 (large anchors -> $2)"
python3 dswatch.py "$1" 420 &
W=$!
trap 'kill "$W" 2>/dev/null || true' ERR INT TERM
sleep 3
k8s/anchors.sh large "$2" >/dev/null
wait "$W"
