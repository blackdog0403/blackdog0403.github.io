#!/usr/bin/env bash
# From a laptop, after setup.sh: runs every measurement on the runner instance
# inside the VPC, so the laptop may sleep or go offline meanwhile. No tunnel.
#   ./remote.sh start    upload this folder to the runner bucket and start
#                        runner/on-runner.sh with SSM Run Command (6 h limit)
#   ./remote.sh status   results/DONE (exit code, once it has ended) and the
#                        last lines of results/runner.log
#   ./remote.sh fetch [dir]  copy results/ from the bucket (to dir, default results)
# SIZES and ROLLOUTS on start pick a subset of runs (see run-all.sh); NODES
# sets the number of test nodes (default 10) and INSTANCE_TYPES their types
# (default m6i.4xlarge, see nodes-up.sh).
# The test nodes must be down before start (cleanup.sh); on-runner.sh brings
# them up and removes them again when it ends, whatever the outcome.
set -Eeuo pipefail
cd "$(dirname "$0")"
REGION=${AWS_REGION:-${AWS_DEFAULT_REGION:-}}
[[ -n $REGION ]] || { echo "set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster" >&2; exit 1; }
A=(${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$REGION")
BUCKET=$(terraform output -raw runner_bucket)
ID=$(terraform output -raw runner_instance_id)

case ${1:-} in
start)
  T=$(mktemp -d)
  trap 'rm -rf "$T"' EXIT
  mkdir "$T/demo"
  # tracked and new files, not results/ or Terraform state
  git ls-files -co --exclude-standard . | COPYFILE_DISABLE=1 tar cf - --no-xattrs -T - | tar xf - -C "$T/demo"
  terraform output -json > "$T/demo/tf-outputs.json"
  COPYFILE_DISABLE=1 tar czf "$T/demo.tgz" --no-xattrs -C "$T/demo" .
  aws "${A[@]}" s3 cp "$T/demo.tgz" "s3://$BUCKET/demo.tgz" --only-show-errors
  aws "${A[@]}" s3 rm "s3://$BUCKET/results" --recursive --only-show-errors
  # NODES, SIZES and ROLLOUTS, when set, pass on to nodes-up.sh and run-all.sh
  SUBSET=$(python3 -c 'import os, shlex; print(" ".join(f"{k}={shlex.quote(os.environ[k])}" for k in ("NODES", "INSTANCE_TYPES", "SIZES", "ROLLOUTS") if k in os.environ))')
  P=$(python3 -c 'import json, sys; b, r, s = sys.argv[1:]; print(json.dumps({"executionTimeout": ["21600"], "commands": [
    "set -e", "rm -rf /opt/sgpp && mkdir -p /opt/sgpp && cd /opt/sgpp",
    f"aws s3 cp s3://{b}/demo.tgz - --region {r} | tar xzf -",
    f"AWS_REGION={r} {s} ./runner/on-runner.sh"]}))' "$BUCKET" "$REGION" "$SUBSET")
  aws "${A[@]}" ssm send-command --instance-ids "$ID" --document-name AWS-RunShellScript \
    --comment "SGPP scale test" --parameters "$P" \
    --output-s3-bucket-name "$BUCKET" --output-s3-key-prefix ssm \
    --query Command.CommandId --output text > .remote-command-id
  echo "started command $(cat .remote-command-id) on $ID"
  ;;
status)
  aws "${A[@]}" s3 cp "s3://$BUCKET/results/DONE" - 2>/dev/null || echo "still running (no results/DONE yet)"
  aws "${A[@]}" s3 cp "s3://$BUCKET/results/runner.log" - 2>/dev/null | tail -n "${LINES:-20}" || true
  ;;
fetch)
  D=${2:-results}
  aws "${A[@]}" s3 sync "s3://$BUCKET/results" "$D" --only-show-errors
  ls "$D"
  ;;
*)
  echo "usage: $0 start|status|fetch" >&2; exit 2
  ;;
esac
