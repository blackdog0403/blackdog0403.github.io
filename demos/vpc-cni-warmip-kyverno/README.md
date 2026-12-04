# Per-instance-size VPC CNI warm IP values with Karpenter and Kyverno

Test code for a post on giving each instance size its own `WARM_IP_TARGET` /
`MINIMUM_IP_TARGET` in a self-managed `aws-node` DaemonSet on Amazon EKS.

One Karpenter NodePool mixes `m6i.large`, `m6i.xlarge` and `m6i.4xlarge`. When
large instances are scarce (a DR fallback), Karpenter launches many small nodes
instead, and a single cluster-wide warm IP value then reserves more subnet IPs
than the small nodes need. The code compares two ways to set the values per
size:

- **Method 1**: one `aws-node` DaemonSet per size (`aws-node-large`,
  `aws-node-4xlarge`), each with node affinity on the size label and fixed env;
  the original `aws-node` keeps a `NotIn` affinity and the default values.
- **Method 2**: one `aws-node` DaemonSet whose env comes from Pod annotations
  (downward API). A Kyverno `MutatingPolicy` on `pods/binding` reads the node's
  `karpenter.k8s.aws/instance-size` label and puts the size's values on the
  Binding; the API server copies Binding annotations onto the Pod. A Kyverno
  `ValidatingPolicy` denies the binding while a Karpenter node has no size
  label yet, or when the values on the Binding don't match the node's size
  (validation runs after mutation, so it sees the annotations the mutation
  added; this catches the case where the two policies read the Node on either
  side of the label update).

## What each test checks

| Test | What it checks |
|------|----------------|
| Test 1 · Per-size injection | Each new node's `aws-node` gets its size's values, with method 1 (DaemonSet per size) and method 2 (Kyverno). About 20 new Karpenter nodes in total. With method 2, how often the gate denies the binding because it came before the size label, or because the added values did not match the size. |
| Test 2 · IP saving on small nodes | The DR fallback fleet (`m6i.4xlarge` x1 plus `m6i.large` x8, 3 regular Pods per node): IP pool and subnet use per node and in total with one value for all sizes (4/6) and with 1/3 on the small nodes. |
| Test 3 · Pod start latency | The cost of fewer spare IPs: regular Pods 3 -> 13 at once on one large node with WARM/MIN 4/6, 3/3, 2/3 and 1/3; SGPP Pods 0 -> 9 with 1/3 and 4/6, with and without waiting out the branch ENI cooldown. |
| Test 4 · Kyverno failure | A new node while Kyverno is down: admission controller at 0 replicas, and Kyverno unreachable with `failurePolicy` `Fail` and `Ignore`. Whether other Pods are affected and what happens after Kyverno is back. |
| Test 5 · Value mistakes | A size that is not in the table when there is no default rule (`m6i.xlarge`), and the values 0/0 and 0/3 on the small nodes. |
| Test 6 · Value change and upgrade | Changing a value (method 2: policy change plus `rollout restart`; method 1: `kubectl set env`) while ping runs, and the ENI left after lowering. Upgrading aws-node v1.23.2 -> v1.23.3 with `kubectl apply -f` and with a whole-manifest `kubectl replace -f`. |

WARM/MIN values are written `WARM/MIN`, for example 1/3 is
`WARM_IP_TARGET=1`, `MINIMUM_IP_TARGET=3`. "B" is one value for every size
(4/6) and "C" is the per-size setting (large 1/3, 4xlarge and other sizes 4/6).

## Script output and test names

Scripts print a header that starts with the test name. Measurement scripts
write `results/<label>.txt` and print it with a `### <label>` heading.

| Test | Script | What it prints / writes |
|------|--------|-------------------------|
| Test 1 · Per-size injection | `to-method2.sh` | `== Test 1 · Per-size injection: switch to method 2 (Kyverno, large 1 3)` |
| Test 1 · Per-size injection | `dr-fleet.sh B`, `dr-fleet.sh C` | `== Test 1 · Per-size injection (method 2, values B: large 4 6, other sizes 4/6)`, then `### dr-join-B` (or `-C`): seconds to size label, aws-node bound, Running, Ready, and `gate: no label` / `gate: mismatch` denials per new node (a NodeClaim that failed to launch, for example on `InsufficientInstanceCapacity`, shows as `launch failed, replaced`) |
| Test 1 · Per-size injection | `to-method1.sh` | `== Test 1 · Per-size injection: switch to method 1 (DaemonSet per size)` |
| Test 1 · Per-size injection | `newnode.sh` (uses `dswatch.py`) | `== Test 1 · Per-size injection: new node method1-newnode-9 (large anchors -> 9)`, then `### method1-newnode-9`: which `aws-node*` Pods landed on the node over time |
| Test 2 · IP saving on small nodes | `dr-fleet.sh B`, `dr-fleet.sh C` (uses `wm.sh`, `measure.py`) | `== Test 2 · IP saving on small nodes (values B: large 4 6)`, then `### dr-B` (or `dr-C`): per-node table, `fleet totals`, `converged: yes` |
| Test 3 · Pod start latency | `sweep.sh <warm> <min> <runs...>` (uses `burst.py`) | `== Test 3 · Pod start latency: regular Pods 3 -> 13 on <node>, large 1/3`, then one line per run with max / median seconds, sandbox failures and pool increases (`results/sweep-W1M3-r1.txt`, ...) |
| Test 3 · Pod start latency | `sgpp-setup.sh`, `sgpp-burst.py`, `sgpp-cleanup.sh` | `== Test 3 · Pod start latency: SGPP setup`; `sgpp-burst.py` prints `### sgpp-W1M3-r1` with Ready times and `Pods with a branch ENI`; `measure.py sgpp-W1M3-ips` shows `+ branch N` in the subnet use column |
| Test 4 · Kyverno failure | `kyverno-failure.sh scaledown` | `== Test 4 · Kyverno failure: admission controller scaled to 0 (failurePolicy Fail)`, webhook list, `### kyverno-scaledown-join`, `regular Pod: Ready (not affected)`, `### kyverno-scaledown` |
| Test 4 · Kyverno failure | `kyverno-failure.sh unreachable-fail` | `== Test 4 · Kyverno failure: Kyverno unreachable, failurePolicy Fail`, `node Ready=False; aws-node Pods bound to it: 0`, the denied bindings, then `aws-node bound after <n>s, node Ready after <n>s` |
| Test 4 · Kyverno failure | `kyverno-failure.sh unreachable-ignore` | `== Test 4 · Kyverno failure: Kyverno unreachable, failurePolicy Ignore`, `### kyverno-unreachable-ignore-node` (`<empty> / <empty>`), `same Pod as before the restore: yes`, `### kyverno-unreachable-ignore-restarted` |
| Test 5 · Value mistakes | `value-mistakes.sh no-default` | `== Test 5 · Value mistakes: size not in the table, no default rule`, `### value-mistakes-xlarge-pods00`, `-pods03`, then `== Test 5 · Value mistakes: default rule back, ...` and `### value-mistakes-xlarge-recover` |
| Test 5 · Value mistakes | `value-mistakes.sh zero` | `== Test 5 · Value mistakes: large WARM 0 / MIN 0 on <node>`, `### value-mistakes-W0M0`, `== ... WARM 0 / MIN 3, then regular Pods 3 -> 13`, `### value-mistakes-W0M3-burst`, `running=13 after <n>s` |
| Test 6 · Value change and upgrade | `value-change-m2.sh` | `== Test 6 · Value change and upgrade: method 2, WARM 1 -> 2 -> 1 with ping (8 large nodes)`, `before restart (policy already at 2/3):`, `rollout took <n>s`, `all 8 large nodes at Pod + 2: ...`, `large nodes still holding more than one ENI after lowering:`, `### value-change-m2-ping` |
| Test 6 · Value change and upgrade | `value-change-m1.sh setup`, `value-change-m1.sh change` | `== Test 6 · Value change and upgrade: method 1, WARM 1 -> 2 -> 1 with ping`, `rollout done after <n>s (no manual restart)`, `both large nodes at Pod + 2 after <n>s`, `### value-change-m1-ping` |
| Test 6 · Value change and upgrade | `upgrade-m2.sh downgrade`, `apply`, `replace` | `== Test 6 · Value change and upgrade: method 2, kubectl apply -f upstream v1.23.3`, then `== before (apply)` / `== after (apply)` with the image tag and the `WARM_IP_TARGET` / `MINIMUM_IP_TARGET` env |
| Test 6 · Value change and upgrade | `upgrade-m1.sh` | `== Test 6 · Value change and upgrade: method 1, kubectl apply -f upstream v1.23.3`, `== before upgrade` / `== after ...` with DaemonSet, image tag and phase counts, and the `aws-node` affinity after the upgrade |

Helpers: `k8s/policy.py` (Kyverno policies; env `LARGE`, `XL4`, `DEFAULT`,
`FAIL`, `GATE`), `k8s/ds.py` (rewrites aws-node for method 1 or 2),
`set-large.sh` (large value on one node), `k8s/pods.sh` (regular test Pods
pinned to a node), `k8s/anchors.sh` (hostNetwork Pods that make Karpenter
launch a given number of nodes of one size), `k8s/pingpods.sh` +
`pingloss.py`, `k8s/restart-aws-node.sh`, `k8s/clean-test-nodes.sh`.

## What it creates

- **VPC** (`10.70.0.0/16`): a public subnet for the NAT gateway only, and two
  private `/20` subnets in Availability Zones `a` and `c` of the Region. Nodes
  use the first private subnet; the second is there because EKS needs two AZs.
- **EKS cluster** (Kubernetes 1.36) with a private-only API endpoint and
  `bootstrap_self_managed_addons = true`: plain `aws-node`, `kube-proxy` and
  CoreDNS manifests, no managed add-ons.
- **System managed node group**: one `t3.large` (label `role=system`) that runs
  Karpenter, Kyverno, CoreDNS and the SSM tunnel.
- IAM roles for the cluster, the nodes, and the Karpenter controller (IRSA),
  an OIDC provider, and the `karpenter.sh/discovery` tag on the cluster
  security group.
- For the SGPP burst (`sgpp.tf`): `AmazonEKSVPCResourceController` on the
  cluster role and a Pod security group with no ingress.
- In the cluster (`setup.sh`): aws-node from the upstream v1.23.3 manifest,
  Karpenter 1.15.3 with NodePool `mixed` (m6i large/xlarge/4xlarge, on-demand,
  CPU limit 48, no consolidation or expiry), and Kyverno chart 3.10.0
  (Kyverno v1.20.0) with `k8s/kyverno-values.yaml` and `k8s/kyverno-node-read.yaml`.

All AWS resources are tagged `Project = vpc-cni-warmip-test`. No inbound path
from the internet is opened: nodes have no public IPs, the EKS API endpoint is
private only, and the internet gateway exists only for the NAT gateway. You
reach the cluster through a Session Manager port-forwarding session on the
system node (`tunnel.sh`).

## Cost

Approximate on-demand prices in Seoul (`ap-northeast-2`); check current AWS
pricing for your Region before you start.

| Item | Approx. cost |
|------|--------------|
| Idle: EKS control plane ($0.10/h) + NAT gateway + `t3.large` system node | about $0.27/h, plus NAT data processing |
| `m6i.large` test node, each | about $0.12/h |
| `m6i.xlarge` test node (Test 5) | about $0.24/h |
| `m6i.4xlarge` test node | about $0.94/h |

With the DR fleet (`m6i.4xlarge` x1 + `m6i.large` x8) running, the total is
about $2.2/h. Test nodes stay until you remove them (consolidation is off), so
run `k8s/clean-test-nodes.sh` when you pause, and destroy everything when you
are done.

## Prerequisites

- Terraform >= 1.6
- AWS CLI v2 and the Session Manager plugin for the AWS CLI
- kubectl
- Helm 3.8 or later (OCI charts)
- python3 with PyYAML (`k8s/ds.py`, `k8s/policy.py`, `to-method1.sh`); the
  other Python scripts use the standard library only
- curl
- An AWS account where you are allowed to create these resources

Credentials come from the standard AWS environment. Set `AWS_PROFILE` (or use
any other method the AWS CLI and Terraform provider support); the scripts pass
`--profile` only when `AWS_PROFILE` is set. The scripts read the Region from
`AWS_REGION`, then `AWS_DEFAULT_REGION`, and stop if neither is set. Terraform
uses the same environment unless you set the `region` variable.

```bash
export AWS_REGION=<region>   # for example the Region you want to test in
# export AWS_PROFILE=<profile>  # only if you use named profiles
```

`setup.sh` rewrites the upstream manifest's image registry from `us-west-2` to
your Region. That works for Regions that use the same EKS image registry
account as `us-west-2`; for others, see
[Amazon container image registries for Amazon EKS add-ons](https://docs.aws.amazon.com/eks/latest/userguide/add-ons-images.html)
and edit `k8s/aws-k8s-cni-v1.23.3.yaml` after `setup.sh` writes it.

## Steps

Run everything from this folder. The order is the order the tests ran in;
each step names the test it belongs to. All scripts are bash scripts.

```bash
# 1. Create the resources
terraform init
terraform apply

# 2. In a separate terminal, keep the tunnel to the private EKS API open
./tunnel.sh

# 3. aws-node v1.23.3, Karpenter, Kyverno, NodePool, anchors (m6i.large x2, m6i.4xlarge x1)
./setup.sh

# 4. Test 1 and Test 2 with method 2: one value for all sizes (B), then per size (C)
./to-method2.sh
./dr-fleet.sh B
./dr-fleet.sh C

# 5. Test 3, regular Pods: same large node for every value, ends back at 1/3
export NODE=$(kubectl --context warmip-tunnel get nodes -l node.kubernetes.io/instance-type=m6i.large \
  -o jsonpath='{.items[0].metadata.name}')
./sweep.sh 4 6 r1 r2
./sweep.sh 3 3 r1 r2 r3
./sweep.sh 2 3 r1 r2 r3
./sweep.sh 1 3 r1 r2 r3
unset NODE

# 6. Test 5
./value-mistakes.sh no-default
./value-mistakes.sh zero

# 7. Test 4
./kyverno-failure.sh scaledown
./kyverno-failure.sh unreachable-fail
./kyverno-failure.sh unreachable-ignore

# 8. Test 6, method 2: value change with ping, then the upgrade
./value-change-m2.sh
./upgrade-m2.sh downgrade
./upgrade-m2.sh apply
python3 measure.py upgrade-m2-after-apply
./upgrade-m2.sh replace
python3 measure.py upgrade-m2-after-replace   # every node in ENI mode
./to-method2.sh                               # puts the downward API env back
python3 measure.py upgrade-m2-restored        # extra ENIs stay on the nodes

# 9. Test 1 with method 1: four new large nodes, one at a time
./to-method1.sh
for n in 9 10 11 12; do ./newnode.sh "method1-newnode-$n" "$n"; done

# 10. Test 6, method 1 upgrade, a new node in that state, then repair
./upgrade-m1.sh
./newnode.sh upgrade-m1-newnode-race 13
./to-method1.sh

# 11. Test 6, method 1 value change on two fresh large nodes
k8s/clean-test-nodes.sh
./value-change-m1.sh setup
./value-change-m1.sh change

# 12. Test 3, SGPP Pods 0 -> 9 on one large node (back on method 2)
./sgpp-setup.sh
export NODE=$(kubectl --context warmip-tunnel get nodes -l node.kubernetes.io/instance-type=m6i.large \
  -o jsonpath='{.items[0].metadata.name}')
for v in "1 3" "4 6"; do
  read -r w m <<<"$v"
  ./set-large.sh "$w" "$m"
  for r in r1 r2; do python3 sgpp-burst.py "sgpp-W${w}M${m}-$r" "$NODE" 9; done
  WAIT=0 python3 sgpp-burst.py "sgpp-W${w}M${m}-nocooldown" "$NODE" 9   # previous branch ENIs still in cooldown
  python3 measure.py "sgpp-W${w}M${m}-ips"
done
unset NODE
./sgpp-cleanup.sh
```

`tunnel.sh` writes a kubeconfig context named `warmip-tunnel` that points to
`https://127.0.0.1:8446` (set `PORT` to change it); every script uses that
context. Results go to `results/` (set `RESULTS` to change it for the Python
scripts). `measure.py` reads ipamd's env, log and introspection on each node
with `aws ssm send-command`, and the ENIs with `aws ec2
describe-network-interfaces`.

Scripts that change cluster state for a test put it back when they exit, also
on an error or Ctrl-C: `kyverno-failure.sh` restores the admission controller
replicas, the `kyverno-svc` selector and `failurePolicy: Fail`, and removes the
node it added; `value-mistakes.sh` and `value-change-m2.sh` put the policy back
to large 1/3; `value-mistakes.sh no-default` removes the `m6i.xlarge` node.

## Troubleshooting

**Kyverno 1.20 rejects `kyverno.io/v1` ClusterPolicy.** Creating a legacy
`ClusterPolicy` fails with "Kyverno v1.20 removed execution of legacy
kyverno.io policy types". `k8s/policy.py` writes the CEL policy types
(`policies.kyverno.io/v1` `ValidatingPolicy` and `MutatingPolicy`) instead.

**Every aws-node binding is denied.** The policies read the target Node with
`resource.Get()`. Kyverno's admission controller cannot read Nodes by default,
so with `failurePolicy: Fail` every aws-node binding is denied and new nodes
never get a CNI. `k8s/kyverno-node-read.yaml` adds `get`/`list`/`watch` on
Nodes through the `rbac.kyverno.io/aggregate-to-admission-controller` label;
`setup.sh` and `to-method2.sh` apply it.

**The policy never runs for aws-node.** The Kyverno chart's defaults skip
`kube-system`, `Binding` and `Pod/binding`. `k8s/kyverno-values.yaml` removes
those resource filters and the webhook `namespaceSelector`.

**Commands fail when pasted into zsh.** The scripts are bash. Lines such as
`$K get nodes` (with `K="kubectl --context warmip-tunnel"`) or
`set -- $(nodes)` rely on word splitting, which zsh does not do for unquoted
variables: zsh reports `command not found: kubectl --context warmip-tunnel`.
Run the scripts as they are, or paste such lines into bash.

**kubectl hangs or fails while `tunnel.sh` still looks connected.** When EKS
replaces the API server endpoints (you may see "apiserver is shutting down"),
the SSM port-forwarding session can stay open while every new connection fails
("Connection to destination port failed"). Stop `tunnel.sh` with Ctrl-C and
start it again. The same applies when the session ends on the Session Manager
idle timeout.

**A new node got the default values although the policy has its size.** In
a rerun, 1 of 8 new `m6i.large` nodes got 4/6 instead of 1/3 with no gate
denial: the mutation and the gate read the Node at different moments.
`k8s/policy.py` now also checks in the gate that the annotations match the
size, so such a binding is denied and retried. To check the rule, apply the
gate with `LARGE="1 3"` and the mutation with `LARGE="2 3"`: the binding is
denied with "values on the binding do not match size large" until both agree.

**`dr-fleet.sh` or `newnode.sh` waits longer than usual.** Karpenter can get
`InsufficientInstanceCapacity` for one instance type and launch a replacement
NodeClaim a few minutes later. `nodewatch.py` waits 60 s without a change
before it finishes, and lists the failed NodeClaims.

**A script was killed before it could restore.** If `kyverno-failure.sh` is
stopped with `kill -9`, put Kyverno back by hand:

```bash
K="kubectl --context warmip-tunnel"
$K -n kyverno scale deploy kyverno-admission-controller --replicas=1
$K -n kyverno patch svc kyverno-svc --type=json \
  -p "[{\"op\":\"replace\",\"path\":\"/spec/selector\",\"value\":$(cat results/kyverno-svc-selector-original.json)}]"
LARGE="1 3" XL4="4 6" DEFAULT="4 6" FAIL=Fail python3 k8s/policy.py | $K apply -f -
```

## Cleanup

Delete the test Pods and namespaces first, so the VPC CNI and the VPC
Resource Controller release their ENIs while the nodes still exist, then the
Karpenter nodes, then the Karpenter objects, and destroy the rest with
Terraform. Keep `tunnel.sh` running until the kubectl steps are done.

```bash
./sgpp-cleanup.sh                 # if the SGPP setup is still on; it ends with k8s/clean-test-nodes.sh
k8s/clean-test-nodes.sh           # namespace warmip-test, anchors, all Karpenter test nodes
kubectl --context warmip-tunnel delete nodepool mixed
kubectl --context warmip-tunnel delete ec2nodeclass m6i   # Karpenter removes the instance profile it created

# Only the system node's ENIs should be left, all in-use
aws ec2 describe-network-interfaces ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$(terraform output -raw vpc_id)" \
  --query 'NetworkInterfaces[].[NetworkInterfaceId,Status,Description]' --output table
```

Stop `tunnel.sh`, then:

```bash
terraform destroy
```

If an ENI in the VPC is still `available` (for example a branch ENI from an
SGPP Pod deleted after its node), delete it before `terraform destroy`, or the
subnet deletion fails. You can also remove the `warmip-tunnel` context,
cluster, and user from your kubeconfig.

## License

MIT, see the repository root `LICENSE.txt`.
