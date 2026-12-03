#!/usr/bin/env bash
# Undo the SGPP burst inside the cluster: remove the test Pods and the
# SecurityGroupPolicy, turn ENABLE_POD_ENI back off, and remove the test
# nodes. The IAM policy attachment and the Pod SG stay in Terraform (sgpp.tf)
# until the environment is destroyed.
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
if $K get ns warmip-test >/dev/null 2>&1; then
  $K -n warmip-test delete deploy --all --wait=true >/dev/null
  $K -n warmip-test delete pod --all --wait=true >/dev/null
  $K -n warmip-test delete securitygrouppolicy sgpp-test --ignore-not-found
fi
$K -n kube-system set env ds/aws-node -c aws-node ENABLE_POD_ENI=false >/dev/null
$K -n kube-system rollout status ds/aws-node --timeout=300s | tail -1
k8s/clean-test-nodes.sh
