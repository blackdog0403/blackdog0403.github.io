#!/usr/bin/env python3
"""Print the Kyverno policies for method 2 (pipe into kubectl apply -f -).

Kyverno v1.20 no longer accepts kyverno.io/v1 ClusterPolicy, so this writes
the CEL policy types (policies.kyverno.io/v1):
  ValidatingPolicy aws-node-size-gate   deny an aws-node binding to a node that
                                        has neither a Karpenter size label nor
                                        an MNG nodegroup label (yet), or whose
                                        annotations don't match the node's size
  MutatingPolicy   aws-node-warm-ip     put warm/minimum annotations on the
                                        Binding; the API server copies Binding
                                        annotations onto the Pod, and the
                                        downward API turns them into env

Values come from env so each test only changes what it needs:
  LARGE="1 3"  XL4="4 6"  DEFAULT="4 6"   WARM MIN per size; DEFAULT=none adds
                                          no annotation for other sizes
  FAIL=Fail|Ignore                        failurePolicy of both policies
  GATE=off                                leave the gate policy out
"""
import json, os, yaml

env = os.environ
FAIL = env.get("FAIL", "Fail")
SIZE_LABEL = "karpenter.k8s.aws/instance-size"
NG_LABEL = "eks.amazonaws.com/nodegroup"

MATCH = {"resourceRules": [{"apiGroups": [""], "apiVersions": ["v1"], "operations": ["CREATE"],
                            "resources": ["pods/binding"]}]}
IS_AWS_NODE = [{"name": "aws-node-binding",
                "expression": "request.namespace == 'kube-system' && object.metadata.name.startsWith('aws-node-')"}]
NODE_VARS = [
    {"name": "node", "expression": 'resource.Get("v1", "nodes", "", object.target.name)'},
    {"name": "size", "expression": f"variables.node.metadata.?labels[?'{SIZE_LABEL}'].orValue('')"},
    {"name": "nodegroup", "expression": f"variables.node.metadata.?labels[?'{NG_LABEL}'].orValue('')"},
]


def pair(var, default):
    """WARM MIN from an env var such as LARGE="1 3": exactly two non-negative integers."""
    raw = os.environ.get(var, default)
    parts = raw.split()
    if len(parts) != 2 or not all(x.isdigit() for x in parts):
        raise SystemExit(f'{var}="{raw}": expected two numbers, WARM and MIN, for example {var}="1 3"')
    return parts

table = {}
for size, var, dflt in [("large", "LARGE", "1 3"), ("4xlarge", "XL4", "4 6")]:
    table[size] = pair(var, dflt)
default = "none" if env.get("DEFAULT") == "none" else " ".join(pair("DEFAULT", "4 6"))
values = "{" + ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in table.items()) + "}"
TABLE_VAR = {"name": "table", "expression": values}
# DEFAULT=none: no annotation at all for sizes outside the table
V_VAR = {"name": "v", "expression": "variables.table[?variables.size].orValue(" +
         ("['', '']" if default == "none" else json.dumps(default.split())) + ")"}

docs = []
if env.get("GATE") != "off":
    docs.append({
        "apiVersion": "policies.kyverno.io/v1", "kind": "ValidatingPolicy",
        "metadata": {"name": "aws-node-size-gate"},
        "spec": {
            "failurePolicy": FAIL,
            "validationActions": ["Deny"],
            "evaluation": {"background": {"enabled": False}},
            "matchConstraints": MATCH,
            "matchConditions": IS_AWS_NODE,
            "variables": NODE_VARS + [TABLE_VAR, V_VAR],
            "validations": [{
                "expression": "variables.size != '' || variables.nodegroup != ''",
                "messageExpression": "'node ' + object.target.name + ' has no instance-size label yet'",
            }, {
                # Validating admission runs after mutating admission, so this sees the
                # annotations the MutatingPolicy put on the Binding. If the two policies
                # read the Node at different moments (the size label arrived in between),
                # the values don't match the size and the binding is retried.
                "expression": "variables.size == '' || ("
                              "object.metadata.?annotations[?'aws-vpc-cni/warm-ip-target'].orValue('') == variables.v[0] && "
                              "object.metadata.?annotations[?'aws-vpc-cni/minimum-ip-target'].orValue('') == variables.v[1])",
                "messageExpression": "'values on the binding do not match size ' + variables.size + ' of node ' + object.target.name",
            }],
        },
    })

mvars = NODE_VARS + [TABLE_VAR, V_VAR]
conditions = list(IS_AWS_NODE)
patch = ('Object{metadata: Object.metadata{annotations: {'
         '"aws-vpc-cni/warm-ip-target": variables.v[0], '
         '"aws-vpc-cni/minimum-ip-target": variables.v[1]}}}')
if default == "none":
    patch = f"variables.size in variables.table ? {patch} : Object{{}}"

docs.append({
    "apiVersion": "policies.kyverno.io/v1", "kind": "MutatingPolicy",
    "metadata": {"name": "aws-node-warm-ip"},
    "spec": {
        "failurePolicy": FAIL,
        "evaluation": {"mutateExisting": {"enabled": False}},
        "matchConstraints": MATCH,
        "matchConditions": conditions,
        "variables": mvars,
        "mutations": [{
            "patchType": "ApplyConfiguration",
            "applyConfiguration": {"expression": patch},
        }],
    },
})

print(yaml.safe_dump_all(docs, sort_keys=False, width=200))
