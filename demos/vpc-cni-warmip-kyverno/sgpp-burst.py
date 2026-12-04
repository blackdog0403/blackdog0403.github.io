#!/usr/bin/env python3
"""SGPP Pod start latency on one node (security groups for Pods).

Usage: [WAIT=<seconds>] sgpp-burst.py <label> <node-name> <count>

Deletes Deployment s-<node> if it exists, waits WAIT seconds (default 90,
longer than the 60 s default branch ENI cooldown; WAIT=0 reruns right away so
the previous run's branch ENIs are still in cooldown), creates it again (pause,
label sgpp=true so SecurityGroupPolicy sgpp-test matches) with 0 replicas,
scales it to <count> in one step, waits until all are Ready and records
seconds from creation to Ready, sandbox failures, and how many Pods got a
branch ENI (vpc.amazonaws.com/pod-eni). Writes results/<label>.txt. Leaves
the Pods running for measure.py.
"""
import json, os, statistics, subprocess, sys, time
from datetime import datetime, timezone

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
K = ["kubectl", "--context", "warmip-tunnel", "-n", "warmip-test"]


def run(args, stdin=None, check=True):
    """Run a command and return its stdout. Stops with the command and its stderr when it fails,
    unless check is False (polling calls that are expected to fail until the result is ready)."""
    p = subprocess.run(args, input=stdin, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(args)}\n{p.stderr.strip()}")
    return p.stdout


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


if len(sys.argv) != 4:
    raise SystemExit("usage: [WAIT=<seconds>] sgpp-burst.py <label> <node-name> <count>")
label, node, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
dep = "s-" + node.split(".")[0]
run(K + ["delete", "deploy", dep, "--ignore-not-found", "--wait=true"])
time.sleep(int(os.environ.get("WAIT", "90")))  # branch ENI cooldown is 60 s by default
manifest = {
    "apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": dep},
    "spec": {"replicas": 0, "selector": {"matchLabels": {"app": dep}},
             "template": {"metadata": {"labels": {"app": dep, "sgpp": "true"}},
                          "spec": {"nodeSelector": {"kubernetes.io/hostname": node},
                                   "terminationGracePeriodSeconds": 0,
                                   "containers": [{"name": "pause", "image": "registry.k8s.io/pause:3.10",
                                                   "resources": {"requests": {"cpu": "10m", "memory": "8Mi"}}}]}}}}
subprocess.run(K + ["apply", "-f", "-"], input=json.dumps(manifest), text=True, check=True, stdout=subprocess.DEVNULL)
run(K + ["scale", f"deploy/{dep}", f"--replicas={count}"])
items = []
for _ in range(120):
    time.sleep(2)
    items = json.loads(run(K + ["get", "pods", "-l", f"app={dep}", "-o", "json"], check=False) or '{"items":[]}')["items"]
    ready = [p for p in items if any(c["type"] == "Ready" and c["status"] == "True"
                                     for c in p["status"].get("conditions", []))]
    if len(items) == count and len(ready) == count:
        break
durs, eni = [], 0
for p in items:
    r = next((c for c in p["status"].get("conditions", []) if c["type"] == "Ready" and c["status"] == "True"), None)
    if r:
        durs.append(ts(r["lastTransitionTime"]) - ts(p["metadata"]["creationTimestamp"]))
    if "vpc.amazonaws.com/pod-eni" in (p["metadata"].get("annotations") or {}):
        eni += 1
names = {p["metadata"]["name"] for p in items}
ev = json.loads(run(K + ["get", "events", "--field-selector", "reason=FailedCreatePodSandBox", "-o", "json"]))["items"]
fails = sum(e.get("count", 1) for e in ev if e["involvedObject"]["name"] in names)
text = (f"### {label}  ({time.strftime('%H:%M:%S UTC', time.gmtime())})\n\n"
        f"node {node.split('.')[0]}, SGPP Pods 0 -> {count} in one step\n\n| item | value |\n| --- | --- |\n"
        f"| all Ready | {'yes' if len(durs) == count else f'no (only {len(durs)})'} |\n"
        f"| Pods with a branch ENI | {eni} |\n")
if durs:
    text += (f"| creation -> Ready max | {max(durs):.0f} s |\n| creation -> Ready median | {statistics.median(durs):.0f} s |\n"
             f"| FailedCreatePodSandBox events | {fails} |\n\nseconds per Pod: {sorted(int(d) for d in durs)}\n")
os.makedirs(RESULTS, exist_ok=True)
with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
    f.write(text)
print(text)
