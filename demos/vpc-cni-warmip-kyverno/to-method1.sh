#!/usr/bin/env bash
# Switch to method 1 (one aws-node DaemonSet per size, fixed env). Removes the
# two Kyverno policies, rewrites aws-node with a NotIn size affinity and the
# default values, and creates aws-node-large and aws-node-4xlarge from it.
# Values: DEFAULT="4 6" LARGE="1 3" XL4="4 6" (WARM MIN).
set -Eeuo pipefail
cd "$(dirname "$0")"
K="kubectl --context warmip-tunnel"
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT
echo "== Test 1 · Per-size injection: switch to method 1 (DaemonSet per size)"
$K delete validatingpolicy aws-node-size-gate --ignore-not-found
$K delete mutatingpolicy aws-node-warm-ip --ignore-not-found
$K -n kube-system get ds aws-node -o json \
  | DEFAULT="${DEFAULT:-4 6}" LARGE="${LARGE:-1 3}" XL4="${XL4:-4 6}" python3 k8s/ds.py method1 > "$OUT/m1.yaml"
python3 - "$OUT" <<'EOF'
import sys, yaml
out = sys.argv[1]
d = yaml.safe_load(open(f"{out}/m1.yaml"))
for name, items in (("base", d["items"][:1]), ("copies", d["items"][1:])):
    yaml.safe_dump({"apiVersion": "v1", "kind": "List", "items": items},
                   open(f"{out}/m1-{name}.yaml", "w"), sort_keys=False, width=200)
EOF
$K replace -f "$OUT/m1-base.yaml"
$K apply -f "$OUT/m1-copies.yaml"
sleep 5
for ds in aws-node aws-node-large aws-node-4xlarge; do
  $K -n kube-system rollout status "ds/$ds" --timeout=300s | tail -1
done
$K -n kube-system get ds
