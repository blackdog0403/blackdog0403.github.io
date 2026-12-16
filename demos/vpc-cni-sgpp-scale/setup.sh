#!/usr/bin/env bash
# After terraform apply, with ./tunnel.sh running in another shell.
#   1. record the bootstrap state (no managed add-ons, plain aws-node DaemonSet)
#   2. aws-node -> upstream manifest $CNI_VERSION (images from this Region's ECR), ENABLE_POD_ENI=true
#   3. Karpenter $KARPENTER_VERSION on the system node, NodePool "sgpp"
#   4. anchors: exactly $NODES m6i.4xlarge nodes, each with a trunk ENI
#   5. namespace sgpp-scale and SecurityGroupPolicy "sgpp" for Pods labelled sgpp=true
set -Eeuo pipefail
cd "$(dirname "$0")"
# Credentials come from the environment: --profile is passed only when AWS_PROFILE is set.
REGION=${AWS_REGION:-${AWS_DEFAULT_REGION:-}}
[[ -n $REGION ]] || { echo "set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster" >&2; exit 1; }
CNI_VERSION=${CNI_VERSION:-v1.23.3}
KARPENTER_VERSION=${KARPENTER_VERSION:-1.15.3}
NODES=${NODES:-10}
K="kubectl --context sgppscale-tunnel"
CLUSTER=$(terraform output -raw cluster_name)
E=${RESULTS:-results}/setup
mkdir -p "$E"

{
  echo "# bootstrap state $(date -u +%FT%TZ)"
  echo "## aws eks list-addons"
  aws eks list-addons ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --cluster-name "$CLUSTER" --output json
  echo "## aws-node DaemonSet"; $K -n kube-system get ds aws-node -o jsonpath='{.metadata.labels}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'
  echo "## nodes"; $K get nodes -L node.kubernetes.io/instance-type,eks.amazonaws.com/nodegroup
} 2>&1 | tee "$E/bootstrap-state.txt"

# The upstream manifest points at the us-west-2 registry; use this Region's.
MANIFEST=k8s/aws-k8s-cni-$CNI_VERSION.yaml
curl -fsSL "https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/$CNI_VERSION/config/master/aws-k8s-cni.yaml" \
  | sed "s/\.dkr\.ecr\.us-west-2\./.dkr.ecr.$REGION./g" > "$MANIFEST"
grep -q "\.dkr\.ecr\.$REGION\." "$MANIFEST" || { echo "no image references rewritten in $MANIFEST" >&2; exit 1; }
$K apply -f "$MANIFEST"
# Set before the test nodes exist, so each one gets its trunk ENI when it joins.
$K -n kube-system set env ds/aws-node -c aws-node ENABLE_POD_ENI=true >/dev/null
$K -n kube-system rollout status ds/aws-node --timeout=300s

helm --kube-context sgppscale-tunnel upgrade --install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" --namespace kube-system \
  --set settings.clusterName="$CLUSTER" \
  --set "serviceAccount.annotations.eks\.amazonaws\.com/role-arn=$(terraform output -raw karpenter_role_arn)" \
  --set replicas=1 --set nodeSelector.role=system \
  --set controller.resources.requests.cpu=500m --set controller.resources.requests.memory=512Mi \
  --wait --timeout 5m
$K apply -f k8s/nodepool.yaml

k8s/anchors.sh "$NODES"
$K -n default rollout status deploy/anchor --timeout=900s

n=
for _ in $(seq 60); do
  # The VPC Resource Controller advertises vpc.amazonaws.com/pod-eni once the
  # trunk ENI is attached (the has-trunk-attached label is not always set).
  n=$($K get nodes -l karpenter.sh/nodepool=sgpp \
    -o jsonpath='{range .items[*]}{.status.allocatable.vpc\.amazonaws\.com/pod-eni}{"\n"}{end}' 2>/dev/null \
    | awk '$1 > 0' | wc -l | tr -d ' ')
  [[ $n == "$NODES" ]] && break
  sleep 10
done
[[ $n == "$NODES" ]] || { echo "$n of $NODES test nodes have a trunk ENI after 10 min" >&2; exit 1; }

SG=$(terraform output -raw sgpp_pod_sg_id)
$K create ns sgpp-scale --dry-run=client -o yaml | $K apply -f -
cat <<YAML | $K apply -f -
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata: { name: sgpp, namespace: sgpp-scale }
spec:
  podSelector: { matchLabels: { sgpp: "true" } }
  securityGroups: { groupIds: [ "$SG" ] }
YAML

{
  echo "## test nodes"
  $K get nodes -l karpenter.sh/nodepool=sgpp \
    -o 'custom-columns=NODE:.metadata.name,TYPE:.metadata.labels.node\.kubernetes\.io/instance-type,TRUNK:.metadata.labels.vpc\.amazonaws\.com/has-trunk-attached,POD-ENI:.status.allocatable.vpc\.amazonaws\.com/pod-eni'
  # The controller puts the same cluster and owner tags on trunk and branch
  # ENIs; sgpplib.py counts branch ENIs by them.
  echo "## tags on one trunk ENI"
  aws ec2 describe-network-interfaces ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" \
    --filters "Name=vpc-id,Values=$(terraform output -raw vpc_id)" "Name=interface-type,Values=trunk" \
    --query 'NetworkInterfaces[0].TagSet' --output table
} 2>&1 | tee -a "$E/bootstrap-state.txt"
