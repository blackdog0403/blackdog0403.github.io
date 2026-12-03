#!/usr/bin/env python3
"""Method 1 new-node check: which aws-node DaemonSet Pods land on a new node.

Usage: dswatch.py <label> [max-seconds]
Waits for the next NodeClaim created after start, then every 2 s records the
node's size label and every aws-node* Pod on it (name, phase), until an
aws-node Pod is Running there and the node is Ready, plus 60 s more to catch a
late swap. Writes the timeline to results/<label>.txt.
"""
import json, os, subprocess, sys, time
from datetime import datetime, timezone

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
K = ["kubectl", "--context", "warmip-tunnel"]


def kj(*a):
    r = subprocess.run(K + list(a) + ["-o", "json"], capture_output=True, text=True)
    return json.loads(r.stdout or '{"items": []}')


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


if len(sys.argv) < 2:
    raise SystemExit("usage: dswatch.py <label> [max-seconds]")
label, mx = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 420
start = time.time()
lines, last, ready_at, claim, t0 = [], None, None, None, start
while time.time() - start < mx:
    if not claim:
        cs = [c for c in kj("get", "nodeclaims")["items"]
              if ts(c["metadata"]["creationTimestamp"]) >= start - 5 and not c["metadata"].get("deletionTimestamp")]
        claim = cs[0] if cs else None
        if not claim:
            time.sleep(2)
            continue
        t0 = ts(claim["metadata"]["creationTimestamp"])
    c = kj("get", "nodeclaim", claim["metadata"]["name"])
    node = c.get("status", {}).get("nodeName")
    state = "no node yet"
    if node:
        n = kj("get", "node", node)
        size = n.get("metadata", {}).get("labels", {}).get("karpenter.k8s.aws/instance-size", "-")
        ready = any(x["type"] == "Ready" and x["status"] == "True" for x in n.get("status", {}).get("conditions", []))
        pods = [p for p in kj("-n", "kube-system", "get", "pods")["items"]
                if p["metadata"]["name"].startswith("aws-node") and p["spec"].get("nodeName") == node]
        ps = ", ".join(f"{p['metadata']['name']}({p['status'].get('phase')}"
                       f"{',deleting' if p['metadata'].get('deletionTimestamp') else ''})" for p in pods) or "none"
        state = f"size={size} ready={ready} aws-node pods: {ps}"
        if ready and any(p["status"].get("phase") == "Running" for p in pods) and ready_at is None:
            ready_at = time.time()
    if state != last:
        lines.append(f"+{time.time() - t0:5.0f}s  {state}")
        last = state
    if ready_at and time.time() - ready_at > 60:
        break
    time.sleep(2)
if not claim:
    lines.append(f"no new NodeClaim within {mx} s")
text = (f"### {label}  ({time.strftime('%H:%M:%S UTC', time.gmtime())})\n\n"
        "Seconds are from NodeClaim creation. A line is written only when the state changes.\n\n```\n"
        + "\n".join(lines) + "\n```\n")
os.makedirs(RESULTS, exist_ok=True)
with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
    f.write(text)
print(text)
