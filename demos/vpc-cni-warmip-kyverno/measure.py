#!/usr/bin/env python3
"""Measure warm IP behaviour on every Karpenter test node.

Usage: measure.py <label> [--no-ssm]

For each node in NodePool "mixed" it records, and writes to
results/<label>.txt (readable table + legend + raw output):
  1. aws-node Pod on the node and the env the ipamd process really has
     (read from /proc/<pid>/environ over SSM, because the aws-node image has
     no shell or printenv)
  2. ipamd log lines for WARM_IP_TARGET / MINIMUM_IP_TARGET / IP pool manager
  3. ipamd's own count of IPs in its pool and IPs given to Pods (introspection)
  4. ENIs and IPs the instance holds in the subnet (EC2 API)
plus the expected secondary IP count from the v1.23.3 source logic.

AWS credentials come from the environment (AWS_PROFILE is passed as
--profile only when set); the Region from AWS_REGION, then AWS_DEFAULT_REGION.
RESULTS overrides the output directory.
"""
import json, os, re, subprocess, sys, time

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CTX = ["--context", "warmip-tunnel"]
REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
if not REGION:
    sys.exit("set AWS_REGION (or AWS_DEFAULT_REGION) to the Region of the cluster")
AWS = (["--profile", os.environ["AWS_PROFILE"]] if os.environ.get("AWS_PROFILE") else []) \
    + ["--region", REGION, "--output", "json"]

LEGEND = """Legend
- node: instance type and the last octet of the node IP
- aws-node: name of the aws-node DaemonSet whose Pod runs on the node, and its image tag
- CNI default: VPC CNI default. Without WARM_IP_TARGET/MINIMUM_IP_TARGET it runs with WARM_ENI_TARGET=1 (keeps one whole ENI of spare IPs)
- WARM / MIN: WARM_IP_TARGET / MINIMUM_IP_TARGET the ipamd process really has (/proc/<pid>/environ). "-" means not set
- Pod IPs: IPs ipamd gave to Pods (introspection AssignedIPs)
- node IPs: secondary IPs the node took from the subnet (EC2 API, ENI primary IPs not counted)
- spare: node IPs - Pod IPs. The warm pool size
- expected: 'node IPs' computed with the v1.23.3 source rules. With overrides it is exactly max(MIN, Pods + WARM). Without (ENI mode) ipamd adds a whole ENI only when spare drops below one ENI's worth and never returns extra IPs, so it is 'Pods + one ENI's worth or more'
- subnet use: ENIs / subnet IPs including ENI primary IPs. With SGPP on, the trunk ENI counts as an ENI, and each SGPP Pod's branch ENI (one IP each) is added as "+ branch N". SGPP Pods are not in Pod IPs or expected (they do not use the warm pool)
- result: ✅ when node IPs match expected, ❌ otherwise"""


def sh(args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{' '.join(args)}\n{r.stderr}")
    return r.stdout


def kj(*args):
    return json.loads(sh(["kubectl", *CTX, *args, "-o", "json"]))


def aj(*args):
    return json.loads(sh(["aws", *args, *AWS]))


NODE_SCRIPT = r"""
PID=$(pgrep -f aws-k8s-agent | head -1)
echo "## environ (pid $PID)"
if [ -n "$PID" ]; then tr '\0' '\n' < /proc/$PID/environ | grep -E '^(WARM_|MINIMUM_IP)' | sed 's/=$/=<empty>/' ; fi
echo "## ipamd.log"
grep -hE 'Using WARM_IP_TARGET|Using MINIMUM_IP_TARGET|IP pool manager - max pods' /var/log/aws-routed-eni/ipamd.log* 2>/dev/null | tail -4
echo "## introspection"
curl -s --max-time 3 localhost:61679/v1/enis | python3 -c '
import json,sys
d=json.load(sys.stdin)
for c in d.values():
    print("TotalIPs=%s AssignedIPs=%s" % (c.get("TotalIPs"), c.get("AssignedIPs")))' 2>&1
"""


def ssm_run(instance_ids):
    if not instance_ids:
        return {}
    cmd = aj("ssm", "send-command", "--instance-ids", *instance_ids,
             "--document-name", "AWS-RunShellScript",
             "--parameters", json.dumps({"commands": [NODE_SCRIPT]}))
    cid = cmd["Command"]["CommandId"]
    out = {}
    for _ in range(40):
        time.sleep(2)
        for iid in instance_ids:
            if iid in out:
                continue
            r = json.loads(sh(["aws", "ssm", "get-command-invocation", "--command-id", cid,
                               "--instance-id", iid, *AWS], check=False) or "{}")
            if r.get("Status") in ("Success", "Failed", "TimedOut", "Cancelled"):
                out[iid] = r.get("StandardOutputContent", "") + r.get("StandardErrorContent", "")
        if len(out) == len(instance_ids):
            break
    missing = [iid for iid in instance_ids if iid not in out]
    if missing:
        # their rows show "?" and ❌ because the data is missing, not because the values are wrong
        print(f"WARNING: no SSM result after 80 s for {', '.join(missing)}", file=sys.stderr)
    return out


def parse(text):
    env, intro, sec = {}, {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            sec = line
            continue
        if sec and sec.startswith("## environ") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
        if sec == "## introspection":
            intro.update({k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)})
    return env, intro


def as_int(v):
    try:
        n = int(v)
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None


def expected(env, pods, ips_per_eni, max_eni):
    """Secondary IPs ipamd should hold, from the v1.23.3 datastoreTargetState logic."""
    warm, mini = as_int(env.get("WARM_IP_TARGET")), as_int(env.get("MINIMUM_IP_TARGET"))
    warm, mini = warm or 0, mini or 0  # unset, empty, or 0 all mean "not set"
    cap = ips_per_eni * max_eni
    if warm == 0 and mini == 0:
        # WARM_ENI_TARGET mode: ipamd only adds a whole ENI when free IPs drop
        # below WARM_ENI_TARGET x (IPs per ENI) and does not trim extra IPs, so
        # the count depends on history; the check is a floor on free IPs.
        weni = as_int(env.get("WARM_ENI_TARGET"))
        weni = 1 if weni is None else weni
        return ("floor", min(cap, pods + weni * ips_per_eni)), \
            f"ENI mode: spare >= {weni} ENI's worth ({weni * ips_per_eni}), extra IPs not returned"
    return ("exact", min(cap, max(mini, pods + warm))), f"max(MIN {mini}, Pods {pods} + WARM {warm})"


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: measure.py <label> [--no-ssm]")
    label = sys.argv[1]
    use_ssm = "--no-ssm" not in sys.argv
    nodes = kj("get", "nodes", "-l", "karpenter.sh/nodepool=mixed")["items"]
    pods = kj("get", "pods", "-A")["items"]
    info = {}
    for n in nodes:
        name = n["metadata"]["name"]
        lab = n["metadata"]["labels"]
        iid = n["spec"].get("providerID", "").rsplit("/", 1)[-1]
        ready = next((c["status"] for c in n["status"].get("conditions", []) if c["type"] == "Ready"), "?")
        on = [p for p in pods if p["spec"].get("nodeName") == name]
        running = [p for p in on if not p["spec"].get("hostNetwork")
                   and p["status"].get("phase") not in ("Succeeded", "Failed")]
        # SGPP Pods get a branch ENI (one subnet IP each) from the VPC Resource
        # Controller instead of an IP from ipamd's warm pool
        sgpp = [p for p in running if "vpc.amazonaws.com/pod-eni" in (p["metadata"].get("annotations") or {})]
        workload = [p for p in running if p not in sgpp]
        aws_node = [p for p in on if p["metadata"]["namespace"] == "kube-system"
                    and p["metadata"]["name"].startswith("aws-node")]
        info[name] = dict(iid=iid, itype=lab.get("node.kubernetes.io/instance-type", "?"),
                          ready=ready, pods=len(workload), sgpp=len(sgpp), aws_node=aws_node)
    types = sorted({v["itype"] for v in info.values()})
    limits = {}
    if types:
        for t in aj("ec2", "describe-instance-types", "--instance-types", *types)["InstanceTypes"]:
            ni = t["NetworkInfo"]
            limits[t["InstanceType"]] = (ni["Ipv4AddressesPerInterface"] - 1, ni["MaximumNetworkInterfaces"])
    ssm = ssm_run([v["iid"] for v in info.values() if v["ready"] == "True"]) if use_ssm else {}
    rows, raw = [], []
    for name, v in sorted(info.items(), key=lambda kv: (kv[1]["itype"], kv[0])):
        enis = aj("ec2", "describe-network-interfaces", "--filters",
                  f"Name=attachment.instance-id,Values={v['iid']}")["NetworkInterfaces"]
        total = sum(len(e["PrivateIpAddresses"]) for e in enis)
        secondary = total - len(enis)
        env, intro = parse(ssm.get(v["iid"], ""))
        per, mx = limits.get(v["itype"], (0, 0))
        (kind, exp), rule = expected(env, v["pods"], per, mx)
        ds = sorted({p["metadata"]["name"].rsplit("-", 1)[0] for p in v["aws_node"]})
        imgs = sorted({c["image"].rsplit(":", 1)[-1] for p in v["aws_node"] for c in p["spec"]["containers"]
                       if c["name"] == "aws-node"})
        w, m = env.get("WARM_IP_TARGET", "-"), env.get("MINIMUM_IP_TARGET", "-")
        used = intro.get("AssignedIPs", v["pods"])
        rows.append([f"{v['itype']} (.{name.split('.')[0].rsplit('-', 1)[-1]})",
                     f"{','.join(ds) or 'none'} {','.join(imgs)}" + ("" if v["ready"] == "True" else " NotReady"),
                     f"WARM_ENI_TARGET={env.get('WARM_ENI_TARGET', '?')}",
                     f"{w} / {m}" if use_ssm else "?",
                     str(used), str(secondary), str(secondary - used),
                     (f"{exp}" if kind == "exact" else f"{exp} or more") + f"  ({rule})",
                     f"{len(enis)} ENI / {total}" + (f" + branch {v['sgpp']} = {total + v['sgpp']}" if v["sgpp"] else ""),
                     "✅" if (secondary == exp if kind == "exact" else secondary >= exp) else "❌"])
        raw.append(f"===== {name} {v['iid']} {v['itype']}\n"
                   + "\n".join(f"  {e['NetworkInterfaceId']} dev{e['Attachment']['DeviceIndex']}: "
                               f"{len(e['PrivateIpAddresses'])} IPs" for e in enis)
                   + "\n" + ssm.get(v["iid"], "(no ssm)"))
    hdr = ["node", "aws-node", "CNI default", "WARM / MIN", "Pod IPs",
           "node IPs", "spare", "expected", "subnet use", "result"]
    table = "\n".join("| " + " | ".join(r) + " |" for r in
                      [hdr, ["---"] * len(hdr)] + rows)
    # fleet totals per instance type: nodes, IP pool (secondary), warm, subnet use
    tot = {}
    for r in rows:
        t = tot.setdefault(r[0].split(" ")[0], [0, 0, 0, 0])
        t[0] += 1
        t[1] += int(r[5])
        t[2] += int(r[6])
        # "1 ENI / 5" or "2 ENI / 6 + branch 9 = 15": the subnet IPs are the last number
        nums = re.findall(r"\d+", r[8])
        if not nums:
            raise SystemExit(f"unexpected subnet use column for {r[0]}: {r[8]!r}")
        t[3] += int(nums[-1])
    lines = [f"| {k} x{v[0]} | IP pool {v[1]} | spare {v[2]} | subnet use {v[3]} |" for k, v in sorted(tot.items())]
    allv = [sum(v[i] for v in tot.values()) for i in range(4)]
    lines.append(f"| total {allv[0]} nodes | IP pool {allv[1]} | spare {allv[2]} | subnet use {allv[3]} |")
    table += "\n\nfleet totals\n\n| nodes | IP pool | spare | subnet use |\n| --- | --- | --- | --- |\n" + "\n".join(lines)
    stamp = time.strftime("%H:%M:%S UTC", time.gmtime())
    text = f"### {label}  ({stamp})\n\n{table}\n\n{LEGEND}\n\n```\n" + "\n".join(raw) + "```\n"
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
