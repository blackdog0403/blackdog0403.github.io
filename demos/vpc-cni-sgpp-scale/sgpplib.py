"""Shared code for sgpp-scale.py and sgpp-rollout.py.

`python3 sgpplib.py` prints the number of branch ENIs the cluster has now
(cleanup.sh uses it).

AWS credentials come from the environment (AWS_PROFILE is passed as --profile
only when set); the Region from AWS_REGION, then AWS_DEFAULT_REGION.
RESULTS overrides the output directory. NODES (default 10) is the number of
test nodes a run expects, MIN_GAP (default 90) the seconds a scale run waits
after deleting the previous Deployment, TIMEOUT (default 1800) the seconds a
run waits for its Pods.
"""
import csv, json, math, os, re, statistics, subprocess, sys, threading, time
from collections import Counter
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.environ.get("RESULTS") or os.path.join(HERE, "results"))
NODES = int(os.environ.get("NODES", "10"))
MIN_GAP = float(os.environ.get("MIN_GAP", "90"))
TIMEOUT = int(os.environ.get("TIMEOUT", "1800"))
NS, DEPLOY, NODEPOOL = "sgpp-scale", "sgpp", "sgpp"
# sgppscale-tunnel from tunnel.sh on a laptop; runner/on-runner.sh sets sgppscale-runner.
KUBECTL = ["kubectl", "--context", os.environ.get("KUBE_CONTEXT", "sgppscale-tunnel")]
K = KUBECTL + ["-n", NS]
REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
if not REGION:
    sys.exit("set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster")
AWS = (["--profile", os.environ["AWS_PROFILE"]] if os.environ.get("AWS_PROFILE") else []) \
    + ["--region", REGION, "--output", "json"]
ENI_ANNOTATION = "vpc.amazonaws.com/pod-eni"
# Connection drops on the SSM tunnel or the network; the command is tried again.
TRANSIENT = re.compile(r"connection (lost|refused|reset)|Could not connect|EOF|i/o timeout|TLS handshake|"
                       r"Unable to connect|context deadline exceeded|Please retry", re.I)


def run(args, stdin=None, check=True):
    """Run a command and return its stdout, trying again up to 5 times after a connection error.
    Stops with the command and its stderr when it fails, unless check is False."""
    for _ in range(5):
        p = subprocess.run(args, input=stdin, capture_output=True, text=True)
        if p.returncode == 0 or not TRANSIENT.search(p.stderr):
            break
        time.sleep(3)
    if check and p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(args)}\n{p.stderr.strip()}")
    return p.stdout


def tf_output(name):
    """terraform output, or tf-outputs.json where there is no Terraform state (the runner instance)."""
    saved = os.path.join(HERE, "tf-outputs.json")
    if os.path.exists(saved):
        with open(saved) as fh:
            return json.load(fh)[name]["value"]
    return run(["terraform", f"-chdir={HERE}", "output", "-raw", name]).strip()


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def branch_eni_filters(cluster):
    # Tags the VPC Resource Controller puts on the branch ENIs it creates, from
    # amazon-vpc-resource-controller-k8s v1.8.4: every ENI it creates gets
    # kubernetes.io/cluster/<cluster>=owned and eks:eni:owner=eks-vpc-resource-controller
    # (pkg/aws/ec2/api/helper.go, CreateNetworkInterface); only branch ENIs get
    # vpcresources.k8s.aws/trunk-eni-id and vpcresources.k8s.aws/vlan-id
    # (pkg/provider/branch/trunk/trunk.go, CreateAndAssociateBranchENIs). Key names:
    # https://github.com/aws/amazon-vpc-resource-controller-k8s/blob/v1.8.4/pkg/config/type.go
    return [f"Name=tag:kubernetes.io/cluster/{cluster},Values=owned",
            "Name=tag:eks:eni:owner,Values=eks-vpc-resource-controller",
            "Name=tag-key,Values=vpcresources.k8s.aws/trunk-eni-id"]


def branch_enis(cluster):
    statuses = json.loads(run(["aws", "ec2", "describe-network-interfaces", *AWS,
                               "--filters", *branch_eni_filters(cluster),
                               "--query", "NetworkInterfaces[].Status"]) or "[]")
    c = Counter(statuses)
    return {"total": len(statuses), "in_use": c["in-use"], "available": c["available"]}


def wait_branch_enis(cluster, at_most, since=None, timeout=900):
    """Waits until the cluster has at most `at_most` branch ENIs and, with `since`, MIN_GAP seconds
    have passed since then. Returns False on timeout."""
    deadline, last = time.time() + timeout, None
    while True:
        n = branch_enis(cluster)["total"]
        if n <= at_most and (since is None or time.time() - since >= MIN_GAP):
            return True
        if time.time() > deadline:
            return False
        if n != last:
            print(f"  waiting: {n} branch ENIs, want at most {at_most}", flush=True)
            last = n
        time.sleep(10)


def require_nodes():
    """Names of the test nodes that advertise vpc.amazonaws.com/pod-eni; stops unless there are NODES."""
    items = json.loads(run(KUBECTL + ["get", "nodes", "-l", f"karpenter.sh/nodepool={NODEPOOL}", "-o", "json"]))["items"]
    nodes = sorted(n["metadata"]["name"] for n in items
                   if int(n["status"].get("allocatable", {}).get(ENI_ANNOTATION, "0")) > 0)
    if len(nodes) != NODES:
        raise SystemExit(f"{len(nodes)} test nodes with a trunk ENI, want {NODES}; run setup.sh")
    return nodes


def apply_deployment(replicas):
    manifest = {
        "apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": DEPLOY, "namespace": NS},
        "spec": {"replicas": replicas, "selector": {"matchLabels": {"app": DEPLOY}},
                 "template": {"metadata": {"labels": {"app": DEPLOY, "sgpp": "true"}},
                              "spec": {"nodeSelector": {"karpenter.sh/nodepool": NODEPOOL},
                                       "topologySpreadConstraints": [{
                                           "maxSkew": 1, "topologyKey": "kubernetes.io/hostname",
                                           "whenUnsatisfiable": "DoNotSchedule",
                                           "labelSelector": {"matchLabels": {"app": DEPLOY}}}],
                                       "terminationGracePeriodSeconds": 0,
                                       "containers": [{"name": "pause", "image": "registry.k8s.io/pause:3.10",
                                                       "resources": {"requests": {"cpu": "10m", "memory": "8Mi"}}}]}}}}
    run(K + ["apply", "-f", "-"], stdin=json.dumps(manifest))


def current_pods():
    return json.loads(run(K + ["get", "pods", "-l", f"app={DEPLOY}", "-o", "json", "--show-managed-fields"]))["items"]


def wait_no_pods(timeout=600):
    deadline = time.time() + timeout
    while current_pods():
        if time.time() > deadline:
            raise SystemExit(f"Pods of {DEPLOY} still there after {timeout} s")
        time.sleep(2)


def wait_rollout(deadline):
    """Polls the Deployment until the rollout is complete or the deadline passes; a kubectl watch
    (rollout status) can stall silently on the SSM tunnel. Returns whether the rollout completed."""
    while time.time() < deadline:
        d = json.loads(run(K + ["get", "deploy", DEPLOY, "-o", "json"], check=False) or "{}")
        want, st = d.get("spec", {}).get("replicas"), d.get("status", {})
        if (want is not None and st.get("observedGeneration", 0) >= d["metadata"]["generation"]
                and st.get("replicas", 0) == st.get("updatedReplicas", 0) == st.get("availableReplicas", 0) == want):
            return True
        time.sleep(2)
    return False


def eni_id(annotation):
    try:
        return json.loads(annotation)[0]["eniId"]
    except (ValueError, LookupError, TypeError):
        return ""


class PodWatch:
    """Follows the test Pods with kubectl get -w and records, on the local clock, when each Pod, its
    vpc.amazonaws.com/pod-eni annotation and its deletionTimestamp were first seen."""
    # "|", not a tab: kubectl get -w passes its output through a tabwriter that turns tabs into spaces.
    TEMPLATE = (r'jsonpath={.metadata.name}{"|"}{.metadata.creationTimestamp}{"|"}{.spec.nodeName}{"|"}'
                r'{.metadata.deletionTimestamp}{"|"}{.metadata.annotations.vpc\.amazonaws\.com/pod-eni}{"\n"}')

    def __init__(self):
        self.pods, self.restarts = {}, 0
        self._stop, self._proc = threading.Event(), None
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while not self._stop.is_set():
            self._proc = subprocess.Popen(K + ["get", "pods", "-l", f"app={DEPLOY}", "-w", "--request-timeout=120s",
                                                   "-o", self.TEMPLATE],
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            for line in self._proc.stdout:
                self._seen(line.rstrip("\n").split("|", 4), time.time())
            self._proc.wait()
            if not self._stop.is_set():
                self.restarts += 1
                time.sleep(1)

    def _seen(self, fields, now):
        if len(fields) != 5:
            return
        name, created, node, deleting, annotation = fields
        p = self.pods.setdefault(name, {"created": created, "seen": now, "node": "",
                                        "eni_seen": None, "eni_id": "", "deleting": None})
        p["node"] = node or p["node"]
        if annotation and p["eni_seen"] is None:
            p["eni_seen"], p["eni_id"] = now, eni_id(annotation)
        if deleting and p["deleting"] is None:
            p["deleting"] = now

    def stop(self):
        time.sleep(2)  # let the last events arrive
        self._stop.set()
        if self._proc:
            self._proc.terminate()
        self._thread.join(10)


class EniPoller:
    """Counts the cluster's branch ENIs every `every` seconds."""

    def __init__(self, cluster, every=10):
        self.cluster, self.every, self.rows = cluster, every, []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while True:
            t = time.time()
            self.poll()
            if self._stop.wait(max(0.0, self.every - (time.time() - t))):
                return

    def poll(self):
        t = time.time()
        try:
            self.rows.append({"epoch": t, **branch_enis(self.cluster)})
        except SystemExit as e:
            print(f"  branch ENI count failed: {e}", file=sys.stderr, flush=True)

    def stop(self):
        self._stop.set()
        self._thread.join(60)
        self.poll()

    def max(self, key="total"):
        return max((r[key] for r in self.rows), default=0)


def seconds(a, b):
    return f"{b - a:.1f}" if a is not None and b is not None else ""


def stats(xs):
    xs = sorted(xs)
    if not xs:
        return "no data"
    p95 = xs[math.ceil(0.95 * len(xs)) - 1]
    return f"max {xs[-1]:.1f} s, median {statistics.median(xs):.1f} s, p95 {p95:.1f} s (n={len(xs)})"


def ready_time(pod):
    return next((parse_time(c["lastTransitionTime"]) for c in pod["status"].get("conditions", [])
                 if c["type"] == "Ready" and c["status"] == "True"), None)


def eni_api_time(pod):
    """When the VPC Resource Controller wrote the annotation, on the API server clock (1 s steps)."""
    key = "f:" + ENI_ANNOTATION
    return next((parse_time(m["time"]) for m in pod["metadata"].get("managedFields", [])
                 if key in m.get("fieldsV1", {}).get("f:metadata", {}).get("f:annotations", {})), None)


def pod_rows(watch, items):
    rows = []
    for p in items:
        name = p["metadata"]["name"]
        w = watch.pods.get(name, {})
        created, seen, eni_seen, ready = (parse_time(p["metadata"]["creationTimestamp"]), w.get("seen"),
                                          w.get("eni_seen"), ready_time(p))
        eni_api = eni_api_time(p)
        rows.append({
            "pod": name, "node": p["spec"].get("nodeName", ""), "created": iso(created),
            "seen": iso(seen) if seen else "", "eni_seen": iso(eni_seen) if eni_seen else "",
            "eni_api": iso(eni_api) if eni_api else "",
            "ready": iso(ready) if ready else "", "create_to_seen_s": seconds(created, seen),
            "create_to_eni_api_s": seconds(created, eni_api), "eni_api_to_ready_s": seconds(eni_api, ready),
            "create_to_eni_s": seconds(created, eni_seen), "create_to_ready_s": seconds(created, ready),
            "eni_to_ready_s": seconds(eni_seen, ready),
            "eni_id": w.get("eni_id") or eni_id((p["metadata"].get("annotations") or {}).get(ENI_ANNOTATION)),
        })
    return sorted(rows, key=lambda r: (r["created"], r["pod"]))


def eni_rows(watch, enis):
    """branch-enis.csv rows. pods_with_eni counts the test Pods that had their annotation and were not
    being deleted at that moment; total minus that is mostly branch ENIs in cooldown or not yet handed out."""
    out = []
    for r in enis.rows:
        t = r["epoch"]
        live = sum(1 for p in watch.pods.values()
                   if p["eni_seen"] is not None and p["eni_seen"] <= t and (p["deleting"] is None or p["deleting"] > t))
        out.append({"time": iso(t), "total": r["total"], "in_use": r["in_use"], "available": r["available"],
                    "pods_with_eni": live, "other": r["total"] - live})
    return out


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def finish(label, kind, count, cluster, nodes, start, end, watch, enis, done, header, old=(), extra=None):
    """Writes results/<label>/ and prints the summary. Exits 1 when the Pods did not all become Ready."""
    out = os.path.join(RESULTS, label)
    os.makedirs(out, exist_ok=True)
    raw = current_pods()
    items = [p for p in raw if p["metadata"]["name"] not in old and not p["metadata"].get("deletionTimestamp")]
    rows = pod_rows(watch, items)
    erows = eni_rows(watch, enis)
    ready = [r for r in rows if r["ready"]]
    per_node = Counter(r["node"] for r in rows)

    def col(key):
        return [float(r[key]) for r in rows if r[key]]

    offsets = col("create_to_seen_s")
    lines = [f"### {label}  (start {iso(start)})", "", *header, "",
             "| item | value |", "| --- | --- |",
             f"| all Ready | {'yes' if done and len(ready) == count else f'no ({len(ready)} of {count})'} |",
             # API server clock, 1 s steps: creationTimestamp, managedFields time of the annotation, Ready.
             f"| creation -> annotation written (API clock) | {stats(col('create_to_eni_api_s'))} |",
             f"| creation -> Ready (API clock) | {stats(col('create_to_ready_s'))} |",
             f"| annotation written -> Ready (API clock) | {stats(col('eni_api_to_ready_s'))} |",
             f"| creation -> annotation seen by the watch (local clock) | {stats(col('create_to_eni_s'))} |",
             f"| last Pod Ready after start | {max((parse_time(r['ready']) for r in ready), default=start) - start:.1f} s |",
             f"| branch ENIs at most | {enis.max()} (available at most {enis.max('available')}) |",
             f"| branch ENIs other than live test Pods at most | {max((r['other'] for r in erows), default=0)} |",
             f"| Pods per node | min {min(per_node.values(), default=0)}, max {max(per_node.values(), default=0)} |",
             f"| watch restarts | {watch.restarts} |",
             # API server clock (creation) to local clock (watch): skew plus tunnel delay, in every annotation time.
             f"| creation -> first seen by the watch, median | "
             f"{f'{statistics.median(offsets):.1f} s' if offsets else 'no data'} |", ""]
    lines += [f"{n.split('.')[0]}: {c}" for n, c in sorted(per_node.items())]
    if enis.max() < count:
        lines += ["", f"WARNING: at most {enis.max()} branch ENIs counted for {count} Pods; check the ENI tags "
                      f"against branch_eni_filters() in sgpplib.py"]
    text = "\n".join(lines) + "\n"

    write_csv(os.path.join(out, "pods.csv"), rows, list(rows[0]) if rows else ["pod"])
    write_csv(os.path.join(out, "branch-enis.csv"), erows,
              ["time", "total", "in_use", "available", "pods_with_eni", "other"])
    if old:
        write_csv(os.path.join(out, "old-pods.csv"),
                  [{"pod": n, "node": p["node"], "eni_id": p["eni_id"],
                    "deleting_seen": iso(p["deleting"]) if p["deleting"] else ""}
                   for n, p in sorted(watch.pods.items()) if n in old],
                  ["pod", "node", "eni_id", "deleting_seen"])
    with open(os.path.join(out, "summary.txt"), "w") as f:
        f.write(text)
    with open(os.path.join(out, "run.json"), "w") as f:
        json.dump({"label": label, "kind": kind, "count": count, "cluster": cluster, "namespace": NS,
                   "deployment": DEPLOY, "nodes": nodes, "start": iso(start), "end": iso(end),
                   "start_epoch": start, "end_epoch": end, "completed": done, **(extra or {})}, f, indent=2)
    with open(os.path.join(out, "pods.json"), "w") as f:
        json.dump(raw, f)
    with open(os.path.join(out, "events.json"), "w") as f:
        f.write(run(K + ["get", "events", "-o", "json"]))
    subprocess.run(["bash", os.path.join(HERE, "versions.sh"), label], env={**os.environ, "RESULTS": RESULTS},
                   check=False)
    print(text)
    if not done:
        sys.exit(1)


if __name__ == "__main__":
    print(branch_enis(tf_output("cluster_name"))["total"])
