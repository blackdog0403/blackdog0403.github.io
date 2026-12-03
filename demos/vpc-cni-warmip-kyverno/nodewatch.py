#!/usr/bin/env python3
"""Watch new Karpenter nodes join and record, per node, when each step happened.

Usage: nodewatch.py <label> [max-seconds]

Polls every 2 s until every NodeClaim in NodePool "mixed" created after the
start has a Ready node with a Running aws-node Pod (or max-seconds, default
600, passes). Times are seconds after the NodeClaim was created:
  node        Node object exists
  size label  karpenter.k8s.aws/instance-size is on the Node
  untainted   karpenter.sh/unregistered taint is gone
  aws-node    an aws-node Pod is bound to the node (spec.nodeName set)
  running     that aws-node Pod is Running
  ready       Node Ready=True
Also counts gate denials (FailedScheduling events from the Kyverno size gate)
per aws-node Pod and writes results/<label>.txt.
"""
import json, os, subprocess, sys, time
from datetime import datetime, timezone

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CTX = ["--context", "warmip-tunnel"]


def kj(*args):
    r = subprocess.run(["kubectl", *CTX, *args, "-o", "json"], capture_output=True, text=True)
    return json.loads(r.stdout or '{"items": []}')


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: nodewatch.py <label> [max-seconds]")
    label, mx = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 600
    start, seen = time.time(), {}
    while True:
        now = time.time()
        claims = [c for c in kj("get", "nodeclaims", "-l", "karpenter.sh/nodepool=mixed")["items"]
                  if not c["metadata"].get("deletionTimestamp") and ts(c["metadata"]["creationTimestamp"]) >= start - 5]
        nodes = {n["metadata"]["name"]: n for n in kj("get", "nodes")["items"]}
        pods = [p for p in kj("-n", "kube-system", "get", "pods", "-l", "k8s-app=aws-node")["items"]]
        done = bool(claims)
        for c in claims:
            cn = c["metadata"]["name"]
            s = seen.setdefault(cn, {"created": ts(c["metadata"]["creationTimestamp"]),
                                     "type": c["metadata"].get("labels", {}).get("node.kubernetes.io/instance-type", "?")})
            node = nodes.get(c.get("status", {}).get("nodeName", ""))
            if not node:
                done = False
                continue
            s["node_name"] = node["metadata"]["name"]
            s.setdefault("node", now)
            if "karpenter.k8s.aws/instance-size" in node["metadata"].get("labels", {}):
                s.setdefault("size label", now)
            if not any(t["key"] == "karpenter.sh/unregistered" for t in node["spec"].get("taints", [])):
                s.setdefault("untainted", now)
            mine = [p for p in pods if p["spec"].get("nodeName") == s["node_name"]]
            if mine:
                s.setdefault("aws-node", now)
                s["pod"] = mine[0]["metadata"]["name"]
                s["annotations"] = {k: v for k, v in (mine[0]["metadata"].get("annotations") or {}).items()
                                    if k.startswith("aws-vpc-cni/")}
                if mine[0]["status"].get("phase") == "Running":
                    s.setdefault("running", now)
            if any(x["type"] == "Ready" and x["status"] == "True" for x in node["status"].get("conditions", [])):
                s.setdefault("ready", now)
            else:
                done = False
            if "running" not in s:
                done = False
        if done or now - start > mx:
            break
        time.sleep(2)
    ev = kj("-n", "kube-system", "get", "events", "--field-selector", "reason=FailedScheduling")["items"]
    deny = {}
    for e in ev:
        if "aws-node-size-gate" in e.get("message", ""):
            n = e["involvedObject"]["name"]
            deny[n] = deny.get(n, 0) + e.get("count", 1)
    steps = ["node", "size label", "untainted", "aws-node", "running", "ready"]
    hdr = ["NodeClaim", "type", "node"] + [f"{x}(s)" for x in steps] + ["gate denials", "annotation"]
    rows = []
    for cn, s in sorted(seen.items(), key=lambda kv: kv[1]["created"]):
        rows.append([cn, s["type"], s.get("node_name", "-").split(".")[0]]
                    + [f"{s[x] - s['created']:.0f}" if x in s else "-" for x in steps]
                    + [str(deny.get(s.get("pod", ""), 0)), json.dumps(s.get("annotations", {}))])
    table = "\n".join("| " + " | ".join(r) + " |" for r in [hdr, ["---"] * len(hdr)] + rows)
    text = (f"### {label}  ({time.strftime('%H:%M:%S UTC', time.gmtime())})\n\n"
            "Seconds are from NodeClaim creation. aws-node = when the aws-node Pod was bound to the node; "
            "gate denials = how often the Kyverno gate denied the binding because the node had no size label yet.\n\n"
            + table + "\n")
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
