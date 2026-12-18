#!/usr/bin/env bash
# Usage: versions.sh <label>. Writes results/<label>/versions.txt: EKS version
# and platform version, node AMIs, aws-node image and digest and its env,
# Karpenter chart and image, and the local tool versions. sgpp-scale.py and
# sgpp-rollout.py call it at the end of every run.
set -Eeuo pipefail
cd "$(dirname "$0")"
[[ $# == 1 ]] || { echo "usage: $0 <label>" >&2; exit 2; }
# Credentials come from the environment: --profile is passed only when AWS_PROFILE is set.
REGION=${AWS_REGION:-${AWS_DEFAULT_REGION:-}}
[[ -n $REGION ]] || { echo "set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster" >&2; exit 1; }
CTX=${KUBE_CONTEXT:-sgppscale-tunnel}
K="kubectl --context $CTX"
OUT=${RESULTS:-results}/$1
mkdir -p "$OUT"
CLUSTER=$(python3 -c 'import sgpplib; print(sgpplib.tf_output("cluster_name"))')

{
  echo "# versions $(date -u +%FT%TZ)"
  echo "## EKS version, platform version"
  aws eks describe-cluster ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --name "$CLUSTER" \
    --query 'cluster.[version, platformVersion]' --output text
  echo "## Kubernetes client and server"
  $K version
  echo "## nodes"
  $K get nodes -o wide -L node.kubernetes.io/instance-type,karpenter.sh/nodepool
  echo "## node AMIs"
  # providerID is aws:///<az>/<instance-id>. read returns 1 at an input without a final newline,
  # which set -e would treat as a failure.
  read -ra IDS < <($K get nodes -o jsonpath='{range .items[*]}{.spec.providerID}{" "}{end}' | tr ' ' '\n' | sed 's#.*/##' | tr '\n' ' ') || true
  aws ec2 describe-instances ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --instance-ids "${IDS[@]}" \
    --query 'Reservations[].Instances[].[InstanceId, InstanceType, ImageId]' --output text | sort -k3
  read -ra AMIS < <(aws ec2 describe-instances ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --instance-ids "${IDS[@]}" \
    --query 'Reservations[].Instances[].ImageId' --output text | tr '\t' '\n' | sort -u | tr '\n' ' ') || true
  aws ec2 describe-images ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --image-ids "${AMIS[@]}" \
    --query 'Images[].[ImageId, Name]' --output text
  echo "## aws-node images and digests (container, image, imageID)"
  $K -n kube-system get pods -l k8s-app=aws-node \
    -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.name}{"\t"}{.image}{"\t"}{.imageID}{"\n"}{end}{end}' | sort -u
  echo "## aws-node env"
  $K -n kube-system get ds aws-node -o jsonpath='{range .spec.template.spec.containers[?(@.name=="aws-node")].env[*]}{.name}={.value}{"\n"}{end}'
  echo "## Karpenter chart and image"
  helm --kube-context "$CTX" list -n kube-system --filter '^karpenter$' || true
  $K -n kube-system get pods -l app.kubernetes.io/name=karpenter \
    -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.image}{"\t"}{.imageID}{"\n"}{end}{end}' | sort -u
  echo "## local tools (the runner instance has no terraform, helm or session-manager-plugin)"
  hostname
  terraform version 2>/dev/null | head -1 || true
  aws --version
  helm version --short || true
  session-manager-plugin --version || true
  kubectl version --client | head -1
  python3 --version
} > "$OUT/versions.txt" 2>&1
echo "wrote $OUT/versions.txt"
