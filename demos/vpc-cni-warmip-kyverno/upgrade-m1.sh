#!/usr/bin/env bash
# Method 1 upgrade: set all three aws-node DaemonSets to v1.23.2, then do the
# usual upgrade (kubectl apply -f upstream v1.23.3 manifest) and show which
# version runs on which node afterwards, and how many aws-node Pods are stuck
# Pending. Run after ./to-method1.sh. ./to-method1.sh again repairs it (puts
# the size affinity back and rebuilds the copies from the upgraded aws-node).
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
MANIFEST=k8s/aws-k8s-cni-v1.23.3.yaml
[[ -f $MANIFEST ]] || { echo "$MANIFEST not found; setup.sh writes it" >&2; exit 1; }
$K -n kube-system get ds aws-node-large >/dev/null \
  || { echo "method 1 is not in place; run ./to-method1.sh first" >&2; exit 1; }
versions() {
  $K -n kube-system get pods -o json | python3 -c '
import json,sys,collections
c=collections.Counter()
for p in json.load(sys.stdin)["items"]:
    n=p["metadata"]["name"]
    if not n.startswith("aws-node"): continue
    ds=n.rsplit("-",1)[0]
    img=[x["image"].rsplit(":",1)[-1] for x in p["spec"]["containers"] if x["name"]=="aws-node"][0]
    c[(ds,img,p["status"].get("phase"))]+=1
for (ds,img,ph),k in sorted(c.items()): print(f"  {ds:18} {img}  {ph:8} x{k}")'
}
echo "== Test 6 · Value change and upgrade: method 1, kubectl apply -f upstream v1.23.3"
IMG=$($K -n kube-system get ds aws-node -o jsonpath='{.spec.template.spec.containers[?(@.name=="aws-node")].image}')
R=${IMG%/amazon-k8s-cni:*}
[[ $R != "$IMG" ]] || { echo "unexpected aws-node image $IMG" >&2; exit 1; }
for ds in aws-node aws-node-large aws-node-4xlarge; do
  $K -n kube-system set image "ds/$ds" aws-node="$R/amazon-k8s-cni:v1.23.2" aws-vpc-cni-init="$R/amazon-k8s-cni-init:v1.23.2" >/dev/null
done
for ds in aws-node aws-node-large aws-node-4xlarge; do $K -n kube-system rollout status "ds/$ds" --timeout=400s | tail -1; done
echo "== before upgrade"; versions
if ! out=$($K apply -f "$MANIFEST" 2>&1); then echo "$out" >&2; exit 1; fi
grep daemonset <<<"$out" || true
# Expected to time out: the manifest drops the NotIn size affinity, so aws-node
# also targets the large/4xlarge nodes, where hostPort clashes with the copy.
$K -n kube-system rollout status ds/aws-node --timeout=300s | tail -1 \
  || echo "aws-node rollout did not finish within 300 s"
sleep 10
echo "== after kubectl apply -f aws-k8s-cni-v1.23.3.yaml"; versions
echo "aws-node affinity now:"
$K -n kube-system get ds aws-node -o jsonpath='{.spec.template.spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms}{"\n"}'
