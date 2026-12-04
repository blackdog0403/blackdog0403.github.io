#!/usr/bin/env bash
# Method 2 upgrade: start aws-node one version down, upgrade to v1.23.3 with
# the upstream manifest, and check whether the downward API env (per-size
# values) survives.
#   upgrade-m2.sh downgrade  kubectl set image to v1.23.2 (the starting point)
#   upgrade-m2.sh apply      kubectl apply -f   (client-side merge, what most runbooks do)
#   upgrade-m2.sh replace    kubectl replace -f (whole-object write, like a full re-render)
# After replace, ./to-method2.sh puts the downward API env back.
set -Eeuo pipefail
cd "$(dirname "$0")"
MODE=${1:-}
K="kubectl --context warmip-tunnel"
MANIFEST=k8s/aws-k8s-cni-v1.23.3.yaml
envs() {
  $K -n kube-system get ds aws-node -o json | python3 -c '
import json,sys
d=json.load(sys.stdin); c=[c for c in d["spec"]["template"]["spec"]["containers"] if c["name"]=="aws-node"][0]
print("image:", c["image"].rsplit(":",1)[-1])
for e in c.get("env",[]):
    if e["name"] in ("WARM_IP_TARGET","MINIMUM_IP_TARGET","WARM_ENI_TARGET"):
        print(" ", e["name"], "=", e.get("value") or e.get("valueFrom"))'
}
case $MODE in
downgrade)
  echo "== Test 6 · Value change and upgrade: method 2, aws-node -> v1.23.2"
  IMG=$($K -n kube-system get ds aws-node -o jsonpath='{.spec.template.spec.containers[?(@.name=="aws-node")].image}')
  R=${IMG%/amazon-k8s-cni:*}
  [[ $R != "$IMG" ]] || { echo "unexpected aws-node image $IMG" >&2; exit 1; }
  $K -n kube-system set image ds/aws-node aws-node="$R/amazon-k8s-cni:v1.23.2" \
    aws-vpc-cni-init="$R/amazon-k8s-cni-init:v1.23.2" >/dev/null
  $K -n kube-system rollout status ds/aws-node --timeout=500s | tail -1
  envs
  ;;
apply|replace)
  [[ -f $MANIFEST ]] || { echo "$MANIFEST not found; setup.sh writes it" >&2; exit 1; }
  echo "== Test 6 · Value change and upgrade: method 2, kubectl $MODE -f upstream v1.23.3"
  echo "== before ($MODE)"; envs
  if ! out=$($K "$MODE" -f "$MANIFEST" 2>&1); then echo "$out" >&2; exit 1; fi
  grep -E 'daemonset|Warning' <<<"$out" | head -3 || true
  echo "== after ($MODE)"; envs
  $K -n kube-system rollout status ds/aws-node --timeout=500s | tail -1
  ;;
*) echo "usage: $0 downgrade|apply|replace" >&2; exit 2 ;;
esac
