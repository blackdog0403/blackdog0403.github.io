#!/usr/bin/env bash
# Usage: pods.sh <node-name> <replicas>. pause Pods pinned to one node, in
# namespace warmip-test. Waits until exactly <replicas> Pods exist and all are
# available; fails otherwise.
set -Eeuo pipefail
[[ $# == 2 ]] || { echo "usage: $0 <node-name> <replicas>" >&2; exit 2; }
NODE=$1 N=$2
K="kubectl --context warmip-tunnel"
NAME=w-$(echo "$NODE" | cut -d. -f1)
$K get ns warmip-test >/dev/null 2>&1 || $K create ns warmip-test >/dev/null
cat <<YAML | $K apply -f - >/dev/null
apiVersion: apps/v1
kind: Deployment
metadata: { name: $NAME, namespace: warmip-test }
spec:
  replicas: $N
  selector: { matchLabels: { app: $NAME } }
  template:
    metadata: { labels: { app: $NAME } }
    spec:
      nodeSelector: { kubernetes.io/hostname: $NODE }
      terminationGracePeriodSeconds: 0
      containers:
        - { name: pause, image: registry.k8s.io/pause:3.10, resources: { requests: { cpu: 10m, memory: 8Mi } } }
YAML
$K -n warmip-test rollout status "deploy/$NAME" --timeout=180s >/dev/null
# rollout status returns once replicas are available; wait for scale-down too
c=
for _ in $(seq 60); do
  c=$($K -n warmip-test get pods -l "app=$NAME" --no-headers 2>/dev/null | wc -l | tr -d ' ')
  [[ $c == "$N" ]] && break; sleep 2
done
[[ $c == "$N" ]] || { echo "$NAME: $c Pods after 120 s, expected $N" >&2; exit 1; }
echo "$NAME -> $N pods"
