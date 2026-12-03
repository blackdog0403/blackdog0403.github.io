#!/usr/bin/env python3
"""Print the Kyverno policies for method 2 (pipe into kubectl apply -f -).

Kyverno v1.20 no longer accepts kyverno.io/v1 ClusterPolicy, so this writes
the CEL policy types (policies.kyverno.io/v1):
  ValidatingPolicy aws-node-size-gate   deny an aws-node binding to a node that
                                        has neither a Karpenter size label nor
                                        an MNG nodegroup label (yet)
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

table = {}
for size, var, dflt in [("large", "LARGE", "1 3"), ("4xlarge", "XL4", "4 6")]:
    table[size] = env.get(var, dflt).split()
default = env.get("DEFAULT", "4 6")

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
            "variables": NODE_VARS,
            "validations": [{
                "expression": "variables.size != '' || variables.nodegroup != ''",
                "messageExpression": "'node ' + object.target.name + ' has no instance-size label yet'",
            }],
        },
    })

values = "{" + ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in table.items()) + "}"
mvars = NODE_VARS + [{"name": "table", "expression": values}]
conditions = list(IS_AWS_NODE)
patch = ('Object{metadata: Object.metadata{annotations: {'
         '"aws-vpc-cni/warm-ip-target": variables.v[0], '
         '"aws-vpc-cni/minimum-ip-target": variables.v[1]}}}')
if default == "none":
    # no annotation at all for sizes outside the table
    mvars.append({"name": "v", "expression": "variables.table[?variables.size].orValue(['', ''])"})
    patch = f"variables.size in variables.table ? {patch} : Object{{}}"
else:
    mvars.append({"name": "v", "expression":
                  f"variables.table[?variables.size].orValue({json.dumps(default.split())})"})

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
