#!/usr/bin/env bash
# Usage: restart-aws-node.sh <node-name>. Deletes the aws-node Pod (method 2,
# DaemonSet aws-node) on one node so it is bound again and picks up the
# current policy values. Fails unless the old Pod is gone and a new one is
# Running within 2 minutes. Prints the new Pod, its phase and annotations.
set -Eeuo pipefail
[[ $# == 1 ]] || { echo "usage: $0 <node-name>" >&2; exit 2; }
N=$1
K="kubectl --context warmip-tunnel -n kube-system"
on_node() { $K get pods -l k8s-app=aws-node --field-selector spec.nodeName="$N" "$@"; }
OLD=$(on_node -o jsonpath='{.items[0].metadata.name}')
[[ -n $OLD ]] || { echo "no aws-node Pod on $N" >&2; exit 1; }
$K delete pod "$OLD" --wait=true --timeout=120s >/dev/null
NEW=
for _ in $(seq 60); do
  NEW=$(on_node -o jsonpath='{.items[?(@.status.phase=="Running")].metadata.name}')
  [[ -n $NEW && $NEW != *"$OLD"* ]] && break
  NEW=; sleep 2
done
[[ -n $NEW ]] || { echo "no new Running aws-node Pod on $N after 120 s (old: $OLD)" >&2; exit 1; }
$K get pod "$NEW" -o jsonpath='{.metadata.name} {.status.phase} {.metadata.annotations}{"\n"}'
