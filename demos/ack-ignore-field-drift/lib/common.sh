# Shared helpers for setup-addons.sh, run-test-*.sh and cleanup.sh. Source it:
#   . "$(dirname "$0")/lib/common.sh"
# Credentials come from the environment: --profile is passed only when AWS_PROFILE is set.
# Sections: config and pins; kubectl, helm and aws helpers; evidence and masking;
# CloudTrail; ACK; LBC; app; target-group checks; waits.
# shellcheck shell=bash

# ================ config and pins ================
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
EXT_IP=10.70.31.250 # run-test-e.sh: registered to the shared TG with the local credentials
D3_IP=10.70.31.251  # run-test-d.sh: spec.targets of a second ACK TargetGroup

# Terraform outputs, read once at source time. Stops when there are none.
TF_OUT=$(terraform output -json 2>/dev/null) || TF_OUT='{}'
jq -e '.name_prefix' <<<"$TF_OUT" > /dev/null || { echo "no Terraform outputs: run terraform apply first" >&2; exit 1; }
# out <name>: one Terraform output value (arrays joined with commas, objects as JSON).
# Defined before PREFIX, which calls it at source time.
out() { jq -r --arg k "$1" '.[$k].value | if type == "array" then join(",") elif type == "object" then tojson else . end' <<<"$TF_OUT"; }
PREFIX=$(out name_prefix)
# cluster_name <blue|green>: the EKS cluster name.
cluster_name() { jq -r --arg c "$1" '.cluster_names.value[$c]' <<<"$TF_OUT"; }
# role_name <key>: a Pod Identity role name, e.g. green-ack-sqs.
role_name() { jq -r --arg r "$1" '.pod_identity_role_names.value[$r]' <<<"$TF_OUT"; }

# ================ kubectl, helm and aws helpers ================
# awsx <args...>: aws with the Region, and --profile only when AWS_PROFILE is set.
awsx() { aws ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION" "$@"; }
# ctx <blue|green>: the kubeconfig context name.
ctx() { echo "$PREFIX-$1"; }
# k <cluster> <args...>: kubectl against that cluster.
k() { local c=$1; shift; kubectl --context "$(ctx "$c")" "$@"; }
# h <cluster> <args...>: helm against that cluster.
h() { local c=$1; shift; helm --kube-context "$(ctx "$c")" "$@"; }
# now: the current UTC time in ISO 8601.
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
# expected_runtime <seconds>: prints the expected runtime. <seconds> excludes
# CT_WAIT; the message adds it.
expected_runtime() {
  echo "expected runtime: about $(( ($1 + 59) / 60 )) min, plus CT_WAIT=${CT_WAIT:-900}s for CloudTrail"
}

# ================ evidence and masking ================
# Everything saved goes through lib/mask.pl.

# mask: stdin -> stdout with account IDs, ARNs, IDs, IPs and hostnames masked.
mask() { perl "$DIR/lib/mask.pl"; }
# save <file>: masked stdin -> results/<run>/<file>.
save() { mask > "$RUN/$1"; }
# save_append <file>: like save, but appends.
save_append() { mask >> "$RUN/$1"; }

# evidence_dir <name>: sets RUN=results/<name>-<UTC time>/ and a new mask salt.
evidence_dir() {
  # Per-run salt keeps masked tokens stable inside the run; it is never written to disk.
  MASK_SALT=$(openssl rand -hex 16); export MASK_SALT
  RUN="$DIR/results/$1-$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$RUN"
}

# evidence_init <test id>: creates results/test-<id>-<time>/, sends the console
# (masked) to console.txt, sets START_ISO and writes meta.env.
evidence_init() {
  evidence_dir "test-$1"
  # tee ignores signals so the cleanup traps can still write after Ctrl-C.
  exec > >(trap '' INT TERM HUP; mask | tee "$RUN/console.txt") 2>&1
  START_ISO=$(now)
  printf 'test=%s\nstart=%s\nregion=%s\n' "$1" "$START_ISO" "$REGION" > "$RUN/meta.env"
  echo "evidence: ${RUN#"$DIR"/}"
}

# mark <text>: prints a step marker and appends it to timeline.txt.
mark() { echo "== $(now) $*"; echo "$(now) $*" | save_append timeline.txt; }
# result <name> <PASS|FAIL> <detail>: prints a RESULT line and appends it to summary.txt.
result() {
  echo "RESULT $1: $2 - $3"
  echo "$1 $2 $3" | save_append summary.txt
}
# check <name> <detail> <cmd...>: PASS when cmd succeeds, FAIL otherwise.
check() {
  local n=$1 d=$2; shift 2
  if "$@"; then result "$n" PASS "$d"; else result "$n" FAIL "$d"; fi
}

# save_logs <cluster> <namespace> <selector> <label>: appends the current Pods'
# logs since the run started to logs-<cluster>-<label>.txt. Call it before each
# restart too: a restarted Pod's logs are gone.
save_logs() {
  k "$1" -n "$2" logs -l "$3" --all-containers --timestamps --since-time="$START_ISO" --tail=-1 \
    | save_append "logs-$1-$4.txt" || true
}
# ack_logs <cluster> <elbv2|sqs>: saves the ACK controller logs.
ack_logs() { save_logs "$1" ack-system "app.kubernetes.io/instance=ack-$2-controller" "ack-$2"; }
# lbc_logs <cluster>: saves the LBC logs.
lbc_logs() { save_logs "$1" kube-system "app.kubernetes.io/name=aws-load-balancer-controller" lbc; }

# Versions actually in use. README "Versions" lists the intended pins.
# pod_images <cluster> <namespace> <selector>: prints
# "<ns>/<pod> <container> image=... imageID=..." per container.
pod_images() {
  k "$1" -n "$2" get pod -l "$3" -o json | jq -r --arg ns "$2" '.items[] | .metadata.name as $p
    | .status.containerStatuses[]? | "\($ns)/\($p) \(.name) image=\(.image) imageID=\(.imageID)"' || true
}

# record_versions: writes what is really running to $RUN/versions.txt with
# read-only calls. Clusters are labelled blue/green, not by name. A failed read
# leaves its value empty (the error goes to the console) and does not stop the run.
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

# ================ CloudTrail ================
# collect_cloudtrail <lookup attribute key> <values...>, e.g. EventName DeregisterTargets:
# waits CT_WAIT seconds (Event history lags by up to ~15 minutes; 0 skips the wait),
# then saves each value's events in the run window to cloudtrail-<value>.jsonl with
# the caller's role name. Only the test roles ("$PREFIX-*") are kept, so other
# principals' events never land in results/.
collect_cloudtrail() {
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

# ================ ACK ================
# install_ack <cluster> <elbv2|sqs> <IgnoreFieldDrift true|false>: Helm install or upgrade.
install_ack() {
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

# ifd_gate <cluster> <elbv2|sqs>: prints the IgnoreFieldDrift gate (true|false).
ifd_gate() {
  k "$1" -n ack-system get deploy "ack-$2-controller" \
    -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="FEATURE_GATES")].value}' \
    | tr ',' '\n' | sed -n 's/^IgnoreFieldDrift=//p'
}

# set_gate <cluster> <elbv2|sqs> <true|false>: sets the gate unless it already has
# that value. Changing the gate changes the Deployment, so the controller restarts
# and reconciles every CR it watches. Saves the logs first.
set_gate() {
  if [[ "$(ifd_gate "$1" "$2")" == "$3" ]]; then echo "$(now) $1 ack-$2 IgnoreFieldDrift already $3"; return; fi
  ack_logs "$1" "$2"
  mark "$1 ack-$2: IgnoreFieldDrift=$3 (controller restarts)"
  install_ack "$1" "$2" "$3" > /dev/null
  k "$1" -n ack-system rollout status "deploy/ack-$2-controller" --timeout=180s
}

# Platform team: ALB, Listener and TargetGroup on blue through ACK.
# TG_ARN is set by load_tg_arn.
TG_ARN=
# apply_platform: applies the LoadBalancer, TargetGroup and Listener CRs, waits for
# them to sync and loads TG_ARN.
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
# load_tg_arn: sets TG_ARN from the TargetGroup CR status; fails if it has none yet.
load_tg_arn() {
  TG_ARN=$(k blue -n "$PLATFORM_NS" get targetgroup tg -o jsonpath='{.status.ackResourceMetadata.arn}')
  [[ $TG_ARN == arn:* ]] || { echo "TargetGroup CR has no ARN yet" >&2; return 1; }
}

# tg_cr <verb> [args...]: kubectl <verb> on the TargetGroup CR tg.
tg_cr() { local verb=$1; shift; k blue -n "$PLATFORM_NS" "$verb" targetgroup tg "$@"; }
# tg_health_check_path: prints the TG's HealthCheckPath in AWS.
tg_health_check_path() {
  awsx elbv2 describe-target-groups --target-group-arns "$TG_ARN" --query 'TargetGroups[0].HealthCheckPath' --output text
}

# ================ LBC ================
# install_lbc <cluster>: Helm install or upgrade of LBC, one replica.
install_lbc() {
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

# lbc_leader_is_new <cluster> <old pod>: succeeds when a running Pod other than
# <old pod> holds the LBC leader lease.
lbc_leader_is_new() {
  local h
  h=$(k "$1" -n kube-system get lease aws-load-balancer-controller-leader -o jsonpath='{.spec.holderIdentity}') || return 1
  h=${h%%_*}
  [[ -n $h && $h != "$2" ]] && k "$1" -n kube-system get pod "$h" > /dev/null 2>&1
}
# restart_lbc <cluster>: saves the logs, restarts LBC and waits for the new leader.
# A restarted LBC starts with an empty targets cache (5 minutes per TG). It does
# not reconcile a TGB on start: the checkpoint annotation still matches.
restart_lbc() {
  local old
  old=$(k "$1" -n kube-system get pod -l app.kubernetes.io/name=aws-load-balancer-controller -o jsonpath='{.items[0].metadata.name}')
  lbc_logs "$1"
  mark "$1 LBC restart (empty targets cache)"
  k "$1" -n kube-system rollout restart deploy/aws-load-balancer-controller
  k "$1" -n kube-system rollout status deploy/aws-load-balancer-controller --timeout=180s
  wait_until 120 "$1 new LBC Pod holds the leader lease" lbc_leader_is_new "$1" "$old"
}

# ================ app: nginx + TargetGroupBinding ================
# apply_app <cluster> <replicas>: applies the app namespace, nginx Deployment and
# Service, waits for the rollout and appends the nginx image to versions.txt.
apply_app() {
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

# apply_tgb <cluster> <multiClusterTargetGroup true|false>: applies TGB web for TG_ARN.
apply_tgb() {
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

# scale_app <cluster> <replicas>: scales nginx and waits for the rollout.
scale_app() {
  k "$1" -n "$APP_NS" scale deploy/web --replicas="$2"
  k "$1" -n "$APP_NS" rollout status deploy/web --timeout=180s
}

# delete_app <cluster>: deletes the TGB first so LBC removes its targets, then the namespace.
delete_app() {
  k "$1" -n "$APP_NS" delete targetgroupbinding --all --ignore-not-found --wait=true --timeout=180s 2>/dev/null || true
  k "$1" delete namespace "$APP_NS" --ignore-not-found --wait=true --timeout=300s
}

# ================ target-group checks ================
# pod_ips <cluster>: IPs of ready, non-terminating web Pods, sorted.
pod_ips() {
  k "$1" -n "$APP_NS" get pod -l app=web -o json 2>/dev/null | jq -r '.items[]
    | select(.metadata.deletionTimestamp == null)
    | select(any(.status.conditions[]?; .type == "Ready" and .status == "True"))
    | .status.podIP' | sort
}
# tg_targets: "id port state" per target of TG_ARN, draining included.
tg_targets() {
  awsx elbv2 describe-target-health --target-group-arn "$TG_ARN" \
    --query 'TargetHealthDescriptions[].[Target.Id,Target.Port,TargetHealth.State]' --output text | sort
}
# active_targets: IDs of the non-draining targets.
active_targets() { tg_targets | awk '$3 != "draining" {print $1}'; }

# pods_registered <cluster>: every ready Pod IP is a non-draining target.
pods_registered() {
  local t ip ips; ips=$(pod_ips "$1"); t=$(active_targets)
  [[ -n $ips ]] || return 1
  for ip in $ips; do grep -qx "$ip" <<<"$t" || return 1; done
}
# pods_absent <cluster>: no ready Pod IP is a non-draining target. A failed read or
# no ready Pod fails.
pods_absent() {
  local t ip ips
  ips=$(pod_ips "$1") && [[ -n $ips ]] || return 1
  t=$(tg_targets) || return 1
  t=$(awk '$3 != "draining" {print $1}' <<<"$t")
  for ip in $ips; do grep -qx "$ip" <<<"$t" && return 1; done
  return 0
}
# ext_registered: EXT_IP is a non-draining target.
ext_registered() { local t; t=$(active_targets) && grep -qx "$EXT_IP" <<<"$t"; }
# ext_absent: EXT_IP is not a non-draining target (a failed read fails).
ext_absent() { local t; t=$(active_targets) && ! grep -qx "$EXT_IP" <<<"$t"; }

# owned_targets: "<owner> <ip>" per non-draining target; owner is blue, green, ext or other.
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

# ip_unused <ip>: no network interface in the VPC holds it (Pods use ENI secondary IPs).
ip_unused() {
  local n
  n=$(awsx ec2 describe-network-interfaces \
    --filters "Name=vpc-id,Values=$(out vpc_id)" "Name=addresses.private-ip-address,Values=$1" \
    --query 'length(NetworkInterfaces)' --output text)
  [[ $n == 0 ]] || { echo "$1 is in use by a network interface; pick another IP in lib/common.sh" | mask >&2; return 1; }
}

# Target health time series in target-health-series.txt, one line per sample:
# <time> <owner>:<ip>:<port>:<state> ...  (IPs masked)
SERIES_PID=
# start_series: starts the sampler in the background, every SERIES_INTERVAL seconds.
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
# stop_series: stops the sampler, if one runs.
stop_series() { [[ -n $SERIES_PID ]] && kill "$SERIES_PID" 2>/dev/null; wait "$SERIES_PID" 2>/dev/null || true; SERIES_PID=; }

# ================ waits ================
# wait_until <timeout s> <description> <cmd...>: runs cmd every 3s until it succeeds;
# returns 1 after the timeout.
wait_until() {
  local t=$1 d=$2 s=$SECONDS; shift 2
  until "$@"; do
    if (( SECONDS - s >= t )); then echo "$(now) timeout after ${t}s: $d"; return 1; fi
    sleep 3
  done
  echo "$(now) $d (after $((SECONDS - s))s)"
}
