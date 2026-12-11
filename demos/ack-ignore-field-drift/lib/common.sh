# Shared helpers for setup-addons.sh, run-test-*.sh and cleanup.sh. Source it:
#   . "$(dirname "$0")/lib/common.sh"
# Credentials come from the environment: --profile is passed only when AWS_PROFILE is set.
# shellcheck shell=bash
set -Eeuo pipefail
DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$DIR"
REGION=${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-northeast-2}}
export KUBECONFIG="$DIR/.kubeconfig"

# Pinned versions. README "Versions" lists the source for each.
ACK_ELBV2_CHART=oci://public.ecr.aws/aws-controllers-k8s/elbv2-chart
ACK_ELBV2_VERSION=1.11.0
ACK_SQS_CHART=oci://public.ecr.aws/aws-controllers-k8s/sqs-chart
ACK_SQS_VERSION=1.10.0
LBC_REPO=https://aws.github.io/eks-charts
LBC_VERSION=3.7.0
NGINX_IMAGE=public.ecr.aws/nginx/nginx:1.29

APP_NS=app           # nginx + TargetGroupBinding, both clusters
PLATFORM_NS=platform # ACK LoadBalancer, Listener, TargetGroup, blue only
IFD=services.k8s.aws/ignore-field-drift
RO=services.k8s.aws/read-only
# Fixed non-Pod IPs near the top of private subnet 0 (10.70.16.0/20, AZ a), where
# the VPC CNI on one node does not reach. ip_unused checks no ENI holds them first.
EXT_IP=10.70.31.250 # test E: registered to the shared TG with the local credentials
D3_IP=10.70.31.251  # test D3: spec.targets of a second ACK TargetGroup

awsx() { aws ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" "$@"; }
TF_OUT=$(terraform output -json 2>/dev/null) || TF_OUT='{}'
jq -e '.name_prefix' <<<"$TF_OUT" > /dev/null || { echo "no Terraform outputs: run terraform apply first" >&2; exit 1; }
out() { jq -r --arg k "$1" '.[$k].value | if type == "array" then join(",") elif type == "object" then tojson else . end' <<<"$TF_OUT"; }
PREFIX=$(out name_prefix)
cluster_name() { jq -r --arg c "$1" '.cluster_names.value[$c]' <<<"$TF_OUT"; }
role_name() { jq -r --arg r "$1" '.pod_identity_role_names.value[$r]' <<<"$TF_OUT"; }
ctx() { echo "$PREFIX-$1"; }
k() { local c=$1; shift; kubectl --context "$(ctx "$c")" "$@"; }
h() { local c=$1; shift; helm --kube-context "$(ctx "$c")" "$@"; }
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
expected_runtime() { # seconds, without CT_WAIT
  echo "expected runtime: about $(( ($1 + 59) / 60 )) min, plus CT_WAIT=${CT_WAIT:-900}s for CloudTrail"
}

# ---------------- evidence (everything saved goes through lib/mask.pl) ----------------
mask() { perl "$DIR/lib/mask.pl"; }
save() { mask > "$RUN/$1"; }         # stdin -> results/<run>/<file>
save_append() { mask >> "$RUN/$1"; }

evidence_dir() { # name -> RUN=results/<name>-<UTC time>/
  # Per-run salt keeps masked tokens stable inside the run; it is never written to disk.
  MASK_SALT=$(openssl rand -hex 16); export MASK_SALT
  RUN="$DIR/results/$1-$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$RUN"
}

evidence_init() { # test id
  evidence_dir "test-$1"
  # tee ignores signals so the cleanup traps can still write after Ctrl-C.
  exec > >(trap '' INT TERM HUP; mask | tee "$RUN/console.txt") 2>&1
  START_ISO=$(now)
  printf 'test=%s\nstart=%s\nregion=%s\n' "$1" "$START_ISO" "$REGION" > "$RUN/meta.env"
  echo "evidence: ${RUN#"$DIR"/}"
}

mark() { echo "== $(now) $*"; echo "$(now) $*" | save_append timeline.txt; }
result() { # name PASS|FAIL detail
  echo "RESULT $1: $2 - $3"
  echo "$1 $2 $3" | save_append summary.txt
}
check() { # name detail cmd... : PASS when cmd succeeds
  local n=$1 d=$2; shift 2
  if "$@"; then result "$n" PASS "$d"; else result "$n" FAIL "$d"; fi
}

wait_until() { # timeout_s description cmd...
  local t=$1 d=$2 s=$SECONDS; shift 2
  until "$@"; do
    if (( SECONDS - s >= t )); then echo "$(now) timeout after ${t}s: $d"; return 1; fi
    sleep 3
  done
  echo "$(now) $d (after $((SECONDS - s))s)"
}

# Logs of the current controller Pods since the run started. Call before each
# restart too: a restarted Pod's logs are gone.
save_logs() { # cluster namespace selector label
  k "$1" -n "$2" logs -l "$3" --all-containers --timestamps --since-time="$START_ISO" --tail=-1 \
    | save_append "logs-$1-$4.txt" || true
}
ack_logs() { save_logs "$1" ack-system "app.kubernetes.io/instance=ack-$2-controller" "ack-$2"; } # cluster elbv2|sqs
lbc_logs() { save_logs "$1" kube-system "app.kubernetes.io/name=aws-load-balancer-controller" lbc; }

# CloudTrail Event history lags by up to ~15 minutes. Events are saved for the
# run window with the caller's role name. Only the test roles ("$PREFIX-*") are
# kept, so other principals' events never land in results/. CT_WAIT=0 skips the wait.
collect_cloudtrail() { # lookup attribute key, then values (e.g. EventName DeregisterTargets ...)
  local key=$1 v; shift
  echo "$(now) waiting ${CT_WAIT:-900}s for CloudTrail delivery"
  sleep "${CT_WAIT:-900}"
  for v in "$@"; do
    awsx cloudtrail lookup-events --start-time "$START_ISO" --end-time "$(now)" \
      --lookup-attributes "AttributeKey=$key,AttributeValue=$v" --output json \
      | jq -c --arg p "$PREFIX-" '.Events[].CloudTrailEvent | fromjson
          | {eventTime, eventName, role: .userIdentity.sessionContext.sessionIssuer.userName,
             readOnly, errorCode, requestParameters}
          | select((.role // "") | startswith($p))' \
      | sort | save "cloudtrail-$v.jsonl"
  done
}

# ---------------- versions actually in use ----------------
# README "Versions" lists the intended pins. This writes what is really running to
# $RUN/versions.txt with read-only calls. Clusters are labelled blue/green, not by
# name. A failed read leaves its value empty (the error goes to the console) and
# does not stop the run.
pod_images() { # cluster namespace selector -> "<ns>/<pod> <container> image=... imageID=..."
  k "$1" -n "$2" get pod -l "$3" -o json | jq -r --arg ns "$2" '.items[] | .metadata.name as $p
    | .status.containerStatuses[]? | "\($ns)/\($p) \(.name) image=\(.image) imageID=\(.imageID)"' || true
}

record_versions() {
  local c name ng a
  {
    set +e
    echo "recorded $(now) region $REGION"
    echo "intended ack-elbv2 $ACK_ELBV2_VERSION, ack-sqs $ACK_SQS_VERSION, lbc chart $LBC_VERSION, nginx $NGINX_IMAGE"
    echo "== local"
    echo "terraform $(terraform version -json | jq -r .terraform_version)"
    echo "terraform-provider-aws $(awk '/"registry.terraform.io\/hashicorp\/aws"/ {f=1} f && $1 == "version" {gsub(/"/, "", $3); print $3; exit}' .terraform.lock.hcl) (.terraform.lock.hcl)"
    echo "aws $(aws --version 2>&1)"
    echo "kubectl $(kubectl version --client -o json | jq -r .clientVersion.gitVersion)"
    echo "helm $(helm version --short)"
    echo "jq $(jq --version)"
    for c in blue green; do
      name=$(cluster_name "$c")
      echo "== $c eks"
      awsx eks describe-cluster --name "$name" --query 'cluster.[version,platformVersion]' --output text \
        | awk '{print "kubernetes " $1 " platform " $2}'
      for ng in $(awsx eks list-nodegroups --cluster-name "$name" --query nodegroups --output text); do
        awsx eks describe-nodegroup --cluster-name "$name" --nodegroup-name "$ng" \
          --query 'nodegroup.[releaseVersion,amiType,join(`,`,instanceTypes)]' --output text \
          | awk -v n="$ng" '{print "nodegroup " n " release " $1 " amiType " $2 " instanceTypes " $3}'
      done
      for a in $(awsx eks list-addons --cluster-name "$name" --query addons --output text); do
        echo "addon $a $(awsx eks describe-addon --cluster-name "$name" --addon-name "$a" --query addon.addonVersion --output text)"
      done
      echo "== $c helm"
      h "$c" list -A -o json | jq -r '.[] | "\(.namespace)/\(.name) chart \(.chart) app \(.app_version) revision \(.revision) \(.status)"'
      echo "== $c images"
      pod_images "$c" ack-system app.kubernetes.io/instance
      pod_images "$c" kube-system app.kubernetes.io/name=aws-load-balancer-controller
      pod_images "$c" "$APP_NS" app=web
    done
    :
  } | save versions.txt
}

# ---------------- add-ons ----------------
install_ack() { # cluster elbv2|sqs IgnoreFieldDrift(true|false)
  local chart version
  case $2 in
    elbv2) chart=$ACK_ELBV2_CHART version=$ACK_ELBV2_VERSION ;;
    sqs) chart=$ACK_SQS_CHART version=$ACK_SQS_VERSION ;;
    *) echo "install_ack: unknown controller '$2'" >&2; return 1 ;;
  esac
  h "$1" upgrade --install "ack-$2-controller" "$chart" --version "$version" \
    -n ack-system --create-namespace \
    --set fullnameOverride="ack-$2-controller" \
    --set serviceAccount.name="ack-$2-controller" \
    --set aws.region="$REGION" \
    --set featureGates.IgnoreFieldDrift="$3" \
    --wait --timeout 5m
}

ifd_gate() { # cluster elbv2|sqs -> prints true|false
  k "$1" -n ack-system get deploy "ack-$2-controller" \
    -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="FEATURE_GATES")].value}' \
    | tr ',' '\n' | sed -n 's/^IgnoreFieldDrift=//p'
}

# Changing the gate changes the Deployment, so the controller restarts and
# reconciles every CR it watches.
set_gate() { # cluster elbv2|sqs true|false
  if [[ "$(ifd_gate "$1" "$2")" == "$3" ]]; then echo "$(now) $1 ack-$2 IgnoreFieldDrift already $3"; return; fi
  ack_logs "$1" "$2"
  mark "$1 ack-$2: IgnoreFieldDrift=$3 (controller restarts)"
  install_ack "$1" "$2" "$3" > /dev/null
  k "$1" -n ack-system rollout status "deploy/ack-$2-controller" --timeout=180s
}

install_lbc() { # cluster
  h "$1" upgrade --install aws-load-balancer-controller aws-load-balancer-controller \
    --repo "$LBC_REPO" --version "$LBC_VERSION" -n kube-system \
    --set clusterName="$(cluster_name "$1")" \
    --set region="$REGION" \
    --set vpcId="$(out vpc_id)" \
    --set replicaCount=1 \
    --set serviceAccount.name=aws-load-balancer-controller \
    --set enableShield=false --set enableWaf=false --set enableWafv2=false \
    --set enableBackendSecurityGroup=false \
    --set createIngressClassResource=false \
    --wait --timeout 5m
}

# A restarted LBC starts with an empty targets cache (5 minutes per TG). It does
# not reconcile a TGB on start: the checkpoint annotation still matches.
lbc_leader_is_new() { # cluster old-pod
  local h
  h=$(k "$1" -n kube-system get lease aws-load-balancer-controller-leader -o jsonpath='{.spec.holderIdentity}') || return 1
  h=${h%%_*}
  [[ -n $h && $h != "$2" ]] && k "$1" -n kube-system get pod "$h" > /dev/null 2>&1
}
restart_lbc() { # cluster
  local old
  old=$(k "$1" -n kube-system get pod -l app.kubernetes.io/name=aws-load-balancer-controller -o jsonpath='{.items[0].metadata.name}')
  lbc_logs "$1"
  mark "$1 LBC restart (empty targets cache)"
  k "$1" -n kube-system rollout restart deploy/aws-load-balancer-controller
  k "$1" -n kube-system rollout status deploy/aws-load-balancer-controller --timeout=180s
  wait_until 120 "$1 new LBC Pod holds the leader lease" lbc_leader_is_new "$1" "$old"
}

# ---------------- platform team: ALB, Listener, TargetGroup on blue (ACK) ----------------
TG_ARN=
apply_platform() {
  cat <<EOF | k blue apply -f -
apiVersion: v1
kind: Namespace
metadata: { name: $PLATFORM_NS }
---
apiVersion: elbv2.services.k8s.aws/v1alpha1
kind: LoadBalancer
metadata: { name: alb, namespace: $PLATFORM_NS }
spec:
  name: $PREFIX-alb
  type: application
  scheme: internal
  ipAddressType: ipv4
  subnets: [$(out private_subnet_ids)]
  securityGroups: [$(out alb_sg_id)]
---
apiVersion: elbv2.services.k8s.aws/v1alpha1
kind: TargetGroup
metadata: { name: tg, namespace: $PLATFORM_NS }
spec:
  name: $PREFIX-tg
  targetType: ip
  protocol: HTTP
  port: 80
  vpcID: $(out vpc_id)
  healthCheckPath: /
  attributes:
    - { key: deregistration_delay.timeout_seconds, value: "30" }
---
apiVersion: elbv2.services.k8s.aws/v1alpha1
kind: Listener
metadata: { name: http, namespace: $PLATFORM_NS }
spec:
  protocol: HTTP
  port: 80
  loadBalancerRef: { from: { name: alb } }
  defaultActions:
    - type: forward
      targetGroupRef: { from: { name: tg } }
EOF
  k blue -n "$PLATFORM_NS" wait --for=condition=ACK.ResourceSynced=True \
    loadbalancer/alb targetgroup/tg listener/http --timeout=600s
  load_tg_arn
}
load_tg_arn() {
  TG_ARN=$(k blue -n "$PLATFORM_NS" get targetgroup tg -o jsonpath='{.status.ackResourceMetadata.arn}')
  [[ $TG_ARN == arn:* ]] || { echo "TargetGroup CR has no ARN yet" >&2; return 1; }
}

tg_cr() { local verb=$1; shift; k blue -n "$PLATFORM_NS" "$verb" targetgroup tg "$@"; } # verb [args]
tg_health_check_path() {
  awsx elbv2 describe-target-groups --target-group-arns "$TG_ARN" --query 'TargetGroups[0].HealthCheckPath' --output text
}

# ---------------- app platform team: nginx + TargetGroupBinding ----------------
apply_app() { # cluster replicas
  cat <<EOF | k "$1" apply -f -
apiVersion: v1
kind: Namespace
metadata: { name: $APP_NS }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: web, namespace: $APP_NS }
spec:
  replicas: $2
  selector: { matchLabels: { app: web } }
  template:
    metadata: { labels: { app: web } }
    spec:
      containers:
        - name: nginx
          image: $NGINX_IMAGE
          ports: [{ containerPort: 80 }]
          readinessProbe: { httpGet: { path: /, port: 80 } }
          resources: { requests: { cpu: 10m, memory: 16Mi } }
---
apiVersion: v1
kind: Service
metadata: { name: web, namespace: $APP_NS }
spec:
  selector: { app: web }
  ports: [{ port: 80, targetPort: 80 }]
EOF
  k "$1" -n "$APP_NS" rollout status deploy/web --timeout=180s
  # record_versions runs before the test creates nginx, so add its digest here.
  [[ -z ${RUN:-} ]] || { echo "== $1 images after apply_app"; pod_images "$1" "$APP_NS" app=web; } | save_append versions.txt
}

apply_tgb() { # cluster multiClusterTargetGroup(true|false)
  cat <<EOF | k "$1" apply -f -
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata: { name: web, namespace: $APP_NS }
spec:
  serviceRef: { name: web, port: 80 }
  targetGroupARN: $TG_ARN
  targetType: ip
  multiClusterTargetGroup: $2
EOF
}

scale_app() { # cluster replicas
  k "$1" -n "$APP_NS" scale deploy/web --replicas="$2"
  k "$1" -n "$APP_NS" rollout status deploy/web --timeout=180s
}

delete_app() { # cluster: TGB first so LBC removes its targets, then the namespace
  k "$1" -n "$APP_NS" delete targetgroupbinding --all --ignore-not-found --wait=true --timeout=180s 2>/dev/null || true
  k "$1" delete namespace "$APP_NS" --ignore-not-found --wait=true --timeout=300s
}

# ---------------- target group state ----------------
pod_ips() { # cluster: IPs of ready, non-terminating web Pods
  k "$1" -n "$APP_NS" get pod -l app=web -o json 2>/dev/null | jq -r '.items[]
    | select(.metadata.deletionTimestamp == null)
    | select(any(.status.conditions[]?; .type == "Ready" and .status == "True"))
    | .status.podIP' | sort
}
tg_targets() { # "id port state", draining included
  awsx elbv2 describe-target-health --target-group-arn "$TG_ARN" \
    --query 'TargetHealthDescriptions[].[Target.Id,Target.Port,TargetHealth.State]' --output text | sort
}
active_targets() { tg_targets | awk '$3 != "draining" {print $1}'; }

pods_registered() { # cluster: every ready Pod IP is a non-draining target
  local t ip ips; ips=$(pod_ips "$1"); t=$(active_targets)
  [[ -n $ips ]] || return 1
  for ip in $ips; do grep -qx "$ip" <<<"$t" || return 1; done
}
pods_absent() { # cluster: no ready Pod IP is a non-draining target. A failed read or no ready Pod fails.
  local t ip ips
  ips=$(pod_ips "$1") && [[ -n $ips ]] || return 1
  t=$(tg_targets) || return 1
  t=$(awk '$3 != "draining" {print $1}' <<<"$t")
  for ip in $ips; do grep -qx "$ip" <<<"$t" && return 1; done
  return 0
}
ext_registered() { local t; t=$(active_targets) && grep -qx "$EXT_IP" <<<"$t"; }
ext_absent() { local t; t=$(active_targets) && ! grep -qx "$EXT_IP" <<<"$t"; }

# "<owner> <ip>" per non-draining target; owner is blue, green, ext or other.
owned_targets() {
  local b g t id c
  b=" $(pod_ips blue | tr '\n' ' ') "
  g=" $(pod_ips green | tr '\n' ' ') "
  t=$(active_targets) || return 1
  for id in $t; do
    c=other
    [[ $b == *" $id "* ]] && c=blue
    [[ $g == *" $id "* ]] && c=green
    [[ $id == "$EXT_IP" ]] && c=ext
    echo "$c $id"
  done
}

ip_unused() { # ip: no network interface in the VPC holds it (Pods use ENI secondary IPs)
  local n
  n=$(awsx ec2 describe-network-interfaces \
    --filters "Name=vpc-id,Values=$(out vpc_id)" "Name=addresses.private-ip-address,Values=$1" \
    --query 'length(NetworkInterfaces)' --output text)
  [[ $n == 0 ]] || { echo "$1 is in use by a network interface; pick another IP in lib/common.sh" | mask >&2; return 1; }
}

# One line per sample: <time> <owner>:<ip>:<port>:<state> ...  (IPs masked)
SERIES_PID=
start_series() {
  (
    set +e
    trap 'exit 0' TERM
    while :; do
      line=
      b=" $(pod_ips blue | tr '\n' ' ') "
      g=" $(pod_ips green | tr '\n' ' ') "
      while read -r id port st; do
        [[ -n $id ]] || continue
        c=other
        [[ $b == *" $id "* ]] && c=blue
        [[ $g == *" $id "* ]] && c=green
        [[ $id == "$EXT_IP" ]] && c=ext
        line+="$c:$id:$port:$st "
      done < <(tg_targets)
      echo "$(now) ${line:-<none>}" | save_append target-health-series.txt
      sleep "${SERIES_INTERVAL:-5}"
    done
  ) &
  SERIES_PID=$!
}
stop_series() { [[ -n $SERIES_PID ]] && kill "$SERIES_PID" 2>/dev/null; wait "$SERIES_PID" 2>/dev/null || true; SERIES_PID=; }
