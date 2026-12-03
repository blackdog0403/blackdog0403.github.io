#!/usr/bin/env bash
# Usage: pingpods.sh <client-node> <other-node> <seconds>. Starts two target
# Pods (one on each node) and two client Pods on <client-node> that ping one
# target each every 0.2 s for <seconds>, so an aws-node restart in between
# shows up as missing sequence numbers. One client per target, because two
# pings in one Pod share the network namespace and mix up each other's replies.
# Prints "<same-node-ip> <other-node-ip>". Read the result with pingloss.py.
set -Eeuo pipefail
[[ $# == 3 ]] || { echo "usage: $0 <client-node> <other-node> <seconds>" >&2; exit 2; }
A=$1 B=$2 SEC=$3
K="kubectl --context warmip-tunnel -n warmip-test"
IMG=public.ecr.aws/docker/library/busybox:stable
$K delete pod -l app=ping --ignore-not-found --wait=true >/dev/null
pod() { # name node command...
  local name=$1 node=$2; shift 2
  local cmd; cmd=$(printf '"%s", ' "$@"); cmd="[${cmd%, }]"
  cat <<YAML | $K apply -f - >/dev/null
apiVersion: v1
kind: Pod
metadata: { name: $name, labels: { app: ping } }
spec:
  nodeSelector: { kubernetes.io/hostname: $node }
  terminationGracePeriodSeconds: 0
  restartPolicy: Never
  containers: [ { name: c, image: $IMG, command: $cmd } ]
YAML
}
pod ping-same "$A" sleep 86400
pod ping-cross "$B" sleep 86400
$K wait --for=condition=Ready pod/ping-same pod/ping-cross --timeout=120s >/dev/null
SAME=$($K get pod ping-same -o jsonpath='{.status.podIP}')
CROSS=$($K get pod ping-cross -o jsonpath='{.status.podIP}')
[[ -n $SAME && -n $CROSS ]] || { echo "ping target Pods have no IP" >&2; exit 1; }
pod ping-client-same "$A" ping -i 0.2 -w "$SEC" "$SAME"
pod ping-client-cross "$A" ping -i 0.2 -w "$SEC" "$CROSS"
$K wait --for=condition=Ready pod/ping-client-same pod/ping-client-cross --timeout=120s >/dev/null
echo "$SAME $CROSS"
