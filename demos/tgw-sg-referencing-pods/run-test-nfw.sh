#!/usr/bin/env bash
# NFW test, after `terraform apply -var nfw_enabled=true` (strict mode, EXTERNALSNAT=true).
#   sg-db allows only sg-pod. with-sg Pod -> target through the firewall endpoint in VPC A
#   Evidence: VPC B Flow Logs (srcaddr/action) and the firewall's own flow log.
#   Needs ./tunnel.sh running.
set -Eeuo pipefail
cd "$(dirname "$0")"
# Credentials come from the environment: --profile is passed only when AWS_PROFILE is set.
REGION=${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-northeast-2}}
K="kubectl --context sgref-tunnel"
NS=sgref
out() { terraform output -raw "$1"; }
POD_SG=$(out pod_sg_id); CLUSTER_SG=$(out cluster_sg_id); TARGET=$(out target_ip)
LOG_GROUP=$(out flow_log_group); NFW_LOG=$(out nfw_log_group)
[[ -n "$NFW_LOG" ]] || { echo "nfw_enabled is false in this state" >&2; exit 1; }
mkdir -p results
RESULT=results/nfw-$(date -u +%Y%m%dT%H%M%SZ).txt
exec > >(tee "$RESULT") 2>&1
START_MS=$(( $(date +%s) * 1000 ))

cat <<EOF | $K apply -f -
apiVersion: v1
kind: Namespace
metadata: { name: $NS }
---
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata: { name: with-sg, namespace: $NS }
spec:
  podSelector: { matchLabels: { app: with-sg } }
  securityGroups:
    groupIds: [ $POD_SG, $CLUSTER_SG ]
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: with-sg, namespace: $NS }
spec:
  replicas: 1
  selector: { matchLabels: { app: with-sg } }
  template:
    metadata: { labels: { app: with-sg } }
    spec:
      containers:
        - { name: c, image: public.ecr.aws/amazonlinux/amazonlinux:2023, command: [sleep, infinity] }
EOF
echo "== aws-node env"
$K -n kube-system get ds aws-node -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}={.value}{"\n"}{end}' \
  | grep -E 'ENABLE_POD_ENI|POD_SECURITY_GROUP_ENFORCING_MODE|EXTERNALSNAT'
# A Pod left over from test 4 keeps standard mode; recreate it.
$K -n $NS rollout restart deploy/with-sg
$K -n $NS rollout status deploy/with-sg --timeout=180s
# Old pods stay phase=Running while terminating; wait until one is left.
for _ in $(seq 60); do [[ $($K -n $NS get pod -l app=with-sg --no-headers | wc -l) -eq 1 ]] && break; sleep 3; done
[[ $($K -n $NS get pod -l app=with-sg --no-headers | wc -l) -eq 1 ]] || { echo "with-sg still has more than one pod after 180s" >&2; exit 1; }
WITH=$($K -n $NS get pod -l app=with-sg -o jsonpath='{.items[0].metadata.name}')
$K -n $NS get pod -o wide
echo "pod-eni: $($K -n $NS get pod "$WITH" -o jsonpath='{.metadata.annotations.vpc\.amazonaws\.com/pod-eni}')"

probe() {
  local code
  code=$($K -n $NS exec "$WITH" -- curl -s -m 5 -o /dev/null -w '%{http_code}' "http://$TARGET:8080/" || true)
  # curl -w prints 000 when it got no HTTP response (here: the -m 5 timeout);
  # an empty code means kubectl exec itself failed.
  case "$code" in
    200) echo "$1: OK (HTTP 200)" ;;
    000) echo "$1: FAIL (timeout)" ;;
    "")  echo "$1: FAIL (exec error)" ;;
    *)   echo "$1: FAIL (HTTP $code)" ;;
  esac
}

echo "== $(date -u +%T) NFW test: sg-db allows sg-pod only, path via NFW endpoint"
probe "NFW test"

echo "== logs (wait 120s for delivery)"
sleep 120
echo "-- VPC B flow logs, dstport 8080: interface-id srcaddr dstaddr srcport dstport protocol action direction"
aws logs filter-log-events ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --log-group-name "$LOG_GROUP" \
  --start-time "$START_MS" --filter-pattern '[iface, src, dst, sport, dport=8080, ...]' \
  --query 'events[].message' --output text | tr '\t' '\n'
echo "-- NFW flow log entries to $TARGET:8080"
NFW_ENTRIES=$(aws logs filter-log-events ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" --log-group-name "$NFW_LOG" \
  --start-time "$START_MS" --filter-pattern "\"$TARGET\"" --query 'events[].message' --output text \
  | tr '\t' '\n' | grep '"dest_port":8080' || true)
if [[ -n "$NFW_ENTRIES" ]]; then head -10 <<< "$NFW_ENTRIES"; else echo "(none)"; fi
echo "pod IP: $($K -n $NS get pod "$WITH" -o jsonpath='{.status.podIP}')"
echo "saved: $RESULT"
