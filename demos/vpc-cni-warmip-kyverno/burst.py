#!/usr/bin/env python3
"""Pod start latency when regular Pods arrive at once on one node.

Usage: burst.py <label> <node-name> <from> <to>

Scales the node's test Deployment (k8s/pods.sh naming) from <from> to <to>
Pods in one step, waits until all are Ready (up to 3 minutes), and records
for the new Pods: seconds from creation to Ready (max, median),
FailedCreatePodSandBox events, and how often ipamd started to grow its pool
after the scale-up ("Starting to increase pool size" in ipamd.log, read over
SSM). Writes results/<label>.txt.

AWS credentials come from the environment (AWS_PROFILE is passed as
--profile only when set); the Region from AWS_REGION, then AWS_DEFAULT_REGION.
"""
import json, os, statistics, subprocess, sys, time
from datetime import datetime, timezone

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
K = ["kubectl", "--context", "warmip-tunnel"]
REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
if not REGION:
    sys.exit("set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster")
AWS = (["--profile", os.environ["AWS_PROFILE"]] if os.environ.get("AWS_PROFILE") else []) \
    + ["--region", REGION, "--output", "json"]


def run(args, check=True):
    """Run a command and return its stdout. Stops with the command and its stderr when it fails,
    unless check is False (polling calls that are expected to fail until the result is ready)."""
    p = subprocess.run(args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(args)}\n{p.stderr.strip()}")
    return p.stdout


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: burst.py <label> <node-name> <from> <to>")
    label, node, n0, n1 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    dep = "w-" + node.split(".")[0]
    # fails loudly if the baseline Pods do not come up
    subprocess.run(["bash", os.path.join(os.path.dirname(os.path.abspath(__file__)), "k8s/pods.sh"), node, str(n0)],
                   check=True, stdout=subprocess.DEVNULL)
    time.sleep(45)  # let ipamd settle on the warm target for n0 Pods
    before = {p["metadata"]["name"] for p in json.loads(run(
        K + ["-n", "warmip-test", "get", "pods", "-l", f"app={dep}", "-o", "json"]))["items"]}
    t0 = time.time()
    t0iso = datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    run(K + ["-n", "warmip-test", "scale", f"deploy/{dep}", f"--replicas={n1}"])
    new = []
    for _ in range(90):
        time.sleep(2)
        items = json.loads(run(K + ["-n", "warmip-test", "get", "pods", "-l", f"app={dep}", "-o", "json"]))["items"]
        new = [p for p in items if p["metadata"]["name"] not in before]
        ready = [p for p in new if any(c["type"] == "Ready" and c["status"] == "True"
                                       for c in p["status"].get("conditions", []))]
        if len(new) == n1 - n0 and len(ready) == len(new):
            break
    durs = []
    for p in new:
        r = next((c for c in p["status"].get("conditions", []) if c["type"] == "Ready" and c["status"] == "True"), None)
        if r:
            durs.append(ts(r["lastTransitionTime"]) - ts(p["metadata"]["creationTimestamp"]))
    names = {p["metadata"]["name"] for p in new}
    ev = json.loads(run(K + ["-n", "warmip-test", "get", "events", "--field-selector",
                             "reason=FailedCreatePodSandBox", "-o", "json"]))["items"]
    sandbox_fail = sum(e.get("count", 1) for e in ev if e["involvedObject"]["name"] in names)
    node_obj = json.loads(run(K + ["get", "node", node, "-o", "json"]))
    iid = node_obj["spec"]["providerID"].rsplit("/", 1)[-1]
    script = (f"awk -v t='{t0iso}' 'match($0,/\"ts\":\"[^\"]+\"/){{s=substr($0,RSTART+6,19); if (s>=t) print}}' "
              "/var/log/aws-routed-eni/ipamd.log | grep -c 'Starting to increase pool size'")
    cid = json.loads(run(["aws", "ssm", "send-command", "--instance-ids", iid, "--document-name",
                          "AWS-RunShellScript", "--parameters", json.dumps({"commands": [script]})] + AWS))["Command"]["CommandId"]
    time.sleep(4)
    inc = "?"
    for _ in range(10):
        r = json.loads(run(["aws", "ssm", "get-command-invocation", "--command-id", cid, "--instance-id", iid] + AWS, check=False) or "{}")
        if r.get("Status") in ("Success", "Failed"):
            inc = r.get("StandardOutputContent", "").strip() or "0"
            break
        time.sleep(2)
    ok = len(durs) == n1 - n0
    text = (f"### {label}  ({time.strftime('%H:%M:%S UTC', time.gmtime())})\n\n"
            f"node {node.split('.')[0]}, Pods {n0} -> {n1} in one step ({n1 - n0} new Pods)\n\n"
            "| item | value |\n| --- | --- |\n"
            f"| all new Pods Ready | {'yes' if ok else 'no (only ' + str(len(durs)) + ')'} |\n")
    if durs:
        text += (f"| creation -> Ready max | {max(durs):.0f} s |\n"
                 f"| creation -> Ready median | {statistics.median(durs):.0f} s |\n"
                 f"| FailedCreatePodSandBox events | {sandbox_fail} |\n"
                 f"| ipamd 'Starting to increase pool size' (after scale-up) | {inc} |\n"
                 f"\nseconds per Pod: {sorted(int(d) for d in durs)}\n")
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
