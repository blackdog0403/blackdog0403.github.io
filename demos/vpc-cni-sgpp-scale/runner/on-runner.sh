#!/usr/bin/env bash
# Runs on the runner instance as root; remote.sh start sends it with SSM Run
# Command. Installs kubectl, brings up the 10 test nodes, checks the tools with
# 10 SGPP Pods, runs every measurement (run-until-done.sh), then removes the
# test nodes with cleanup.sh in every case, so they never keep running after
# the measurements. results/ goes to the bucket every 5 minutes and at the end;
# results/DONE holds the exit code.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export HOME=${HOME:-/root} PATH=/usr/local/bin:$PATH KUBE_CONTEXT=sgppscale-runner
: "${AWS_REGION:?set AWS_REGION}"
tf() { python3 -c "import sgpplib; print(sgpplib.tf_output('$1'))"; }
CLUSTER=$(tf cluster_name)
BUCKET=$(tf runner_bucket)
mkdir -p results
exec > >(tee -a results/runner.log) 2>&1

sync_results() { aws s3 sync results "s3://$BUCKET/results" --only-show-errors || true; }
( while sleep 300; do sync_results; done ) &
SYNC=$!
finish() {
  echo "=== cleanup.sh $(date -u +%FT%TZ)"
  ./cleanup.sh || { sleep 60; ./cleanup.sh; } || echo "=== cleanup.sh failed: remove the test nodes by hand"
  kill "$SYNC" 2>/dev/null || true
  echo "rc=$rc $(date -u +%FT%TZ)" > results/DONE
  sync_results
}
rc=1
trap 'finish; exit $rc' EXIT

# kubectl for the cluster's minor version, checked against its published sha256
MINOR=$(aws eks describe-cluster --name "$CLUSTER" --query cluster.version --output text)
V=$(curl -fsSL "https://dl.k8s.io/release/stable-$MINOR.txt")
curl -fsSLo /usr/local/bin/kubectl "https://dl.k8s.io/release/$V/bin/linux/amd64/kubectl"
echo "$(curl -fsSL "https://dl.k8s.io/release/$V/bin/linux/amd64/kubectl.sha256")  /usr/local/bin/kubectl" | sha256sum -c
chmod +x /usr/local/bin/kubectl
aws eks update-kubeconfig --name "$CLUSTER" --alias "$KUBE_CONTEXT"

echo "=== nodes-up.sh $(date -u +%FT%TZ)"
./nodes-up.sh
echo "=== smoke test with 10 SGPP Pods"
python3 sgpp-scale.py smoke 10
set +e
./run-until-done.sh
rc=$?
