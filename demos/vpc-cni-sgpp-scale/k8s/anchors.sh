#!/usr/bin/env bash
# Usage: anchors.sh <replicas>. One hostNetwork pause Pod per node (no Pod IP,
# no branch ENI) makes Karpenter launch exactly <replicas> m6i.4xlarge nodes
# in NodePool "sgpp", and puts the pause image on every node before the SGPP
# Pods need it. replicas=0 removes the Deployment. Consolidation is off, so
# lowering replicas does not remove nodes; delete their NodeClaims for that.
set -Eeuo pipefail
[[ $# == 1 ]] || { echo "usage: $0 <replicas>" >&2; exit 2; }
N=$1
K="kubectl --context ${KUBE_CONTEXT:-sgppscale-tunnel}"
if [[ $N == 0 ]]; then $K -n default delete deploy anchor --ignore-not-found; exit; fi
cat <<YAML | $K apply -f -
apiVersion: apps/v1
kind: Deployment
metadata: { name: anchor, namespace: default }
spec:
  replicas: $N
  selector: { matchLabels: { app: anchor } }
  template:
    metadata: { labels: { app: anchor } }
    spec:
      hostNetwork: true
      nodeSelector: { karpenter.sh/nodepool: sgpp }
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - { topologyKey: kubernetes.io/hostname, labelSelector: { matchLabels: { app: anchor } } }
      containers:
        - { name: pause, image: registry.k8s.io/pause:3.10, resources: { requests: { cpu: 100m, memory: 16Mi } } }
YAML
