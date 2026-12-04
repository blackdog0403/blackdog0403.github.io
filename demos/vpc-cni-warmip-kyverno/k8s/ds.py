#!/usr/bin/env python3
"""Rewrite the aws-node DaemonSet(s) for each method. Reads the live aws-node
DaemonSet JSON on stdin and prints a YAML List for `kubectl replace` (aws-node)
or `kubectl apply` (copies).

  ds.py method1   aws-node (default) + aws-node-large + aws-node-4xlarge
                  values from env LARGE="1 2" XL4="2 8" DEFAULT="3 5" (WARM MIN)
  ds.py method2   aws-node only, env from Pod annotations via downward API
"""
import copy, json, os, sys, yaml

SIZE_KEY = "karpenter.k8s.aws/instance-size"
DROP = ("WARM_IP_TARGET", "MINIMUM_IP_TARGET")


def clean(ds):
    m = ds["metadata"]
    ds["metadata"] = {k: m[k] for k in ("name", "namespace", "labels") if k in m}
    ds.pop("status", None)
    return ds


def container(ds):
    return next(c for c in ds["spec"]["template"]["spec"]["containers"] if c["name"] == "aws-node")


def set_env(ds, entries):
    c = container(ds)
    c["env"] = [e for e in c.get("env", []) if e["name"] not in DROP] + entries


def fixed(w, m):
    return [{"name": "WARM_IP_TARGET", "value": str(w)}, {"name": "MINIMUM_IP_TARGET", "value": str(m)}]


def downward():
    return [{"name": n, "valueFrom": {"fieldRef": {"fieldPath": f"metadata.annotations['aws-vpc-cni/{a}']"}}}
            for n, a in (("WARM_IP_TARGET", "warm-ip-target"), ("MINIMUM_IP_TARGET", "minimum-ip-target"))]


def set_size_affinity(ds, op, values):
    """Add (or with op=None remove) a size expression in every nodeSelectorTerm."""
    terms = (ds["spec"]["template"]["spec"].setdefault("affinity", {}).setdefault("nodeAffinity", {})
             .setdefault("requiredDuringSchedulingIgnoredDuringExecution", {}).setdefault("nodeSelectorTerms", [{}]))
    for t in terms:
        ex = [e for e in t.get("matchExpressions", []) if e["key"] != SIZE_KEY]
        if op:
            ex.append({"key": SIZE_KEY, "operator": op, "values": values})
        t["matchExpressions"] = ex


def rename(ds, name):
    ds = copy.deepcopy(ds)
    ds["metadata"]["name"] = name
    for obj in (ds["metadata"], ds["spec"]["template"]["metadata"]):
        obj.setdefault("labels", {})["k8s-app"] = name
    ds["spec"]["selector"] = {"matchLabels": {"k8s-app": name}}
    return ds


def pair(var, default):
    """WARM MIN from an env var such as LARGE="1 3": exactly two non-negative integers."""
    raw = os.environ.get(var, default)
    parts = raw.split()
    if len(parts) != 2 or not all(x.isdigit() for x in parts):
        raise SystemExit(f'{var}="{raw}": expected two numbers, WARM and MIN, for example {var}="1 3"')
    return parts


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("method1", "method2"):
        raise SystemExit("usage: ds.py method1|method2 < aws-node.json")
    base = clean(json.load(sys.stdin))
    env = os.environ
    if mode == "method2":
        set_size_affinity(base, None, None)
        set_env(base, downward())
        out = [base]
    else:
        dflt = copy.deepcopy(base)
        set_size_affinity(dflt, "NotIn", ["large", "4xlarge"])
        set_env(dflt, fixed(*pair("DEFAULT", "3 5")))
        out = [dflt]
        for size, var, d in (("large", "LARGE", "1 2"), ("4xlarge", "XL4", "2 8")):
            cp = rename(base, f"aws-node-{size}")
            set_size_affinity(cp, "In", [size])
            set_env(cp, fixed(*pair(var, d)))
            out.append(cp)
    print(yaml.safe_dump({"apiVersion": "v1", "kind": "List", "items": out}, sort_keys=False, width=200))


if __name__ == "__main__":
    main()
