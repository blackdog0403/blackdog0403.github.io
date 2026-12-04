#!/usr/bin/env bash
# Usage: anchors.sh <size> <replicas>. One hostNetwork pause Pod per node
# (no Pod IP, so it never shows in the IP counts) makes Karpenter launch
# exactly <replicas> m6i.<size> nodes. replicas=0 removes the Deployment.
# Consolidation is off, so lowering replicas does not remove nodes; delete
# their NodeClaims for that.
set -Eeuo pipefail
[[ $# == 2 ]] || { echo "usage: $0 <size> <replicas>" >&2; exit 2; }
SIZE=$1 N=$2
K="kubectl --context warmip-tunnel"
if [[ $N == 0 ]]; then $K -n default delete deploy "anchor-$SIZE" --ignore-not-found; exit; fi
cat <<YAML | $K apply -f -
apiVersion: apps/v1
kind: Deployment
metadata: { name: anchor-$SIZE, namespace: default }
spec:
  replicas: $N
  selector: { matchLabels: { app: anchor-$SIZE } }
  template:
    metadata: { labels: { app: anchor-$SIZE, anchor: "true" } }
    spec:
      hostNetwork: true
      nodeSelector: { karpenter.sh/nodepool: mixed, karpenter.k8s.aws/instance-size: $SIZE }
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - { topologyKey: kubernetes.io/hostname, labelSelector: { matchLabels: { anchor: "true" } } }
      containers:
        - { name: pause, image: registry.k8s.io/pause:3.10, resources: { requests: { cpu: 100m, memory: 16Mi } } }
YAML
