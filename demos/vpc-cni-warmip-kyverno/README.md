# Per-instance-size VPC CNI warm IP values with Karpenter and Kyverno

Test code for the post [Per-instance-size node IP cache (VPC CNI warm IP) with Kyverno](https://blackdog0403.github.io/kubernetes/vpc-cni-warmip-kyverno/). It builds a small EKS cluster where one Karpenter NodePool mixes `m6i.large`, `m6i.xlarge` and `m6i.4xlarge`, gives each size its own `WARM_IP_TARGET` / `MINIMUM_IP_TARGET`, and measures what that saves and what it costs.

| | |
|---|---|
| Time | About 3.5 hours for every test, plus about 20 minutes to create the cluster |
| Cost | About $0.27/h idle, about $2.2/h while the test fleet runs (Seoul prices, see [Cost](#cost)) |
| You need | An AWS account, Terraform, AWS CLI with the Session Manager plugin, kubectl, Helm, python3 with PyYAML |
| Clean up | [Cleanup](#cleanup): delete the test Pods and nodes first, then `terraform destroy` |

Values are written as `WARM 1 / MIN 3`, meaning `WARM_IP_TARGET=1` and `MINIMUM_IP_TARGET=3`.

## The two methods

| Method | How it sets per-size values |
|---|---|
| Method 1 · One DaemonSet per size | Copies `aws-node` per size (`aws-node-large`, `aws-node-4xlarge`) with fixed values and node affinity on the size label. The original `aws-node` excludes those sizes (`NotIn`) and keeps the default values. |
| Method 2 · Kyverno injection | Keeps one `aws-node`, whose env comes from Pod annotations through the downward API. When an `aws-node` Pod is bound to a node, a Kyverno `MutatingPolicy` reads the node's `karpenter.k8s.aws/instance-size` label and puts that size's values on the Binding, and the API server copies them to the Pod. A Kyverno `ValidatingPolicy` (the gate) denies the binding while the node has no size label yet, or while the values on the Binding don't match the node's size. Validation runs after mutation, so the gate sees the values the mutation added. |

## Tests

| Test | Question | Scripts | Takes about | Results |
|---|---|---|---|---|
| Test 1 · Per-size injection | Does every new node get the values for its size? | `to-method2.sh`, `dr-fleet.sh`, `to-method1.sh`, `newnode.sh` | 40 min | `results/dr-join-*.txt`, `results/method1-newnode-*.txt` |
| Test 2 · IP saving on small nodes | How many IPs does lowering only the small nodes save? | `dr-fleet.sh` (same run as Test 1) | included above | `results/dr-B.txt`, `results/dr-C.txt` |
| Test 3 · Pod start latency | How much slower do Pods start in exchange? | `sweep.sh`, `sgpp-setup.sh`, `sgpp-burst.py` | 40 min | `results/sweep-*.txt`, `results/sgpp-*.txt` |
| Test 4 · Kyverno failure | What happens to a new node when Kyverno fails? | `kyverno-failure.sh` | 20 min | `results/kyverno-*.txt` |
| Test 5 · Value mistakes | What does a wrong value in the policy do? | `value-mistakes.sh` | 20 min | `results/value-mistakes-*.txt` |
| Test 6 · Value change and upgrade | Do the values survive a value change and an aws-node upgrade? | `value-change-m2.sh`, `upgrade-m2.sh`, `upgrade-m1.sh`, `value-change-m1.sh` | 60 min | `results/value-change-*.txt`, `results/upgrade-*.txt` |

Every script prints a header that starts with its test name, for example `== Test 4 · Kyverno failure: Kyverno unreachable, failurePolicy Fail`. Measurement scripts write `results/<label>.txt` and print it under a `### <label>` heading.

## What was checked, and when

On 2026-12-04 (UTC) this folder was run from an empty account: [Step 1](#step-1--create-the-resources) to [Step 12](#step-12--test-3-sgpp-pods) in this order, then [Cleanup](#cleanup) including `terraform destroy`. One problem showed up: the Test 4 and Test 5 scripts removed the node they add without waiting for it to go away, so Step 8 picked that node while it was still terminating. They now wait for it: Steps 6 and 7 were run again after the fix, and Steps 8 to 12 and Cleanup then passed. Apart from the README steps, the only manual action was restarting `tunnel.sh` when the Session Manager session stopped answering, which also meant running Step 11 a second time (see [Troubleshooting](#troubleshooting)).

## Before you start

```bash
export AWS_REGION=<region>        # required: the scripts stop if neither AWS_REGION nor AWS_DEFAULT_REGION is set
# export AWS_PROFILE=<profile>    # optional: the scripts pass --profile only when this is set
```

Credentials come from the standard AWS environment, and Terraform uses the same environment unless you set its `region` variable. Run every command from this folder. The scripts are bash; run them as files, not pasted into zsh (see [Troubleshooting](#troubleshooting)).

Tools: Terraform 1.6 or later, AWS CLI v2 with the Session Manager plugin, kubectl, Helm 3.8 or later, curl, and python3. `k8s/ds.py`, `k8s/policy.py` and `to-method1.sh` need PyYAML; the other Python scripts use the standard library only.

## Steps

Each step says what it does, the command, and what you see when it worked. The order is the order the tests ran in.

### Step 1 · Create the resources

```bash
terraform init
terraform apply
```

Creates the VPC, the EKS cluster and the system node (see [What it creates](#what-it-creates)). Takes about 20 minutes.

### Step 2 · Open the tunnel

```bash
./tunnel.sh        # in a separate terminal; leave it running
```

The EKS API endpoint is private, so this opens a Session Manager port forward through the system node and writes the kubeconfig context `warmip-tunnel` (`https://127.0.0.1:8446`; set `PORT` to change it). Every script uses that context. It worked when it prints `Port 8446 opened` and `kubectl --context warmip-tunnel get nodes` lists the system node.

### Step 3 · Install aws-node, Karpenter and Kyverno

```bash
./setup.sh
```

Applies the upstream aws-node v1.23.3 manifest (image registry rewritten to your Region), installs Karpenter 1.15.3 and the NodePool `mixed`, installs Kyverno chart 3.10.0 (Kyverno v1.20.0) with the Node read permission, and starts anchor Pods that bring up 2 `m6i.large` and 1 `m6i.4xlarge`. It worked when the last command lists those 3 nodes besides the system node.

### Step 4 · Tests 1 and 2: the small-node fleet

```bash
./to-method2.sh
./dr-fleet.sh B      # every size WARM 4 / MIN 6
./dr-fleet.sh C      # m6i.large WARM 1 / MIN 3, other sizes WARM 4 / MIN 6
```

`dr-fleet.sh` takes one argument:

| Argument | Values in the policy |
|---|---|
| `B` | The same value for every size: WARM 4 / MIN 6 |
| `C` | Per-size values: `large` WARM 1 / MIN 3, `4xlarge` and other sizes WARM 4 / MIN 6 |

Each run replaces the `m6i.large` nodes with fresh ones (8 in all, plus the `m6i.4xlarge`), records how every new `aws-node` got its values, then starts 3 regular Pods per node and measures.

You see, for each run:
- `### dr-join-B` (or `-C`): per new NodeClaim, the seconds until the size label, the aws-node binding, Running and Ready, the gate denials split into `gate: no label` and `gate: mismatch`, and the annotations. A NodeClaim that failed to launch (for example `InsufficientInstanceCapacity`) shows as `launch failed, replaced`.
- `### dr-B` (or `-C`): a table per node with the values aws-node runs with, the IPs it holds, the subnet use and ✅ when it matches `max(MIN, Pods + WARM)`, then `fleet totals` and `converged: yes`. With `C`, the 8 small nodes use 40 subnet IPs; with `B`, 64.

### Step 5 · Test 3: regular Pod bursts

```bash
export NODE=$(kubectl --context warmip-tunnel get nodes -l node.kubernetes.io/instance-type=m6i.large \
  -o jsonpath='{.items[0].metadata.name}')
./sweep.sh 4 6 r1 r2
./sweep.sh 3 3 r1 r2 r3
./sweep.sh 2 3 r1 r2 r3
./sweep.sh 1 3 r1 r2 r3
unset NODE
```

`sweep.sh <WARM> <MIN> <run labels…>` sets one large node to those values and scales its regular Pods from 3 to 13 at once, once per run label. It ends back at WARM 1 / MIN 3. You see one line per run with the slowest and median seconds to Ready, the `FailedCreatePodSandBox` events and how often ipamd grew its pool (`results/sweep-W1M3-r1.txt` and so on).

### Step 6 · Test 5: value mistakes

```bash
./value-mistakes.sh no-default   # a size not in the table, with no default rule
./value-mistakes.sh zero         # WARM 0 / MIN 0, then WARM 0 / MIN 3 with a burst
```

`no-default` adds one `m6i.xlarge`, which gets no annotations and falls back to the CNI default; then it puts the default rule back. `zero` shows WARM 0 / MIN 0 falling back to the default and WARM 0 / MIN 3 leaving 10 new Pods without an IP; it ends with `running=13 after <n>s` once the value is fixed. On exit the policy goes back to `large` WARM 1 / MIN 3, and `no-default` removes the `m6i.xlarge` node.

### Step 7 · Test 4: Kyverno failure

```bash
./kyverno-failure.sh scaledown            # admission controller scaled to 0
./kyverno-failure.sh unreachable-fail     # Service without endpoints, failurePolicy Fail
./kyverno-failure.sh unreachable-ignore   # the same with failurePolicy Ignore
```

Each case breaks Kyverno, adds one `m6i.large` and one regular Pod, then brings Kyverno back. You see `regular Pod: Ready (not affected)` in every case, and:

| Case | What it shows |
|---|---|
| `scaledown` | The webhook list without Kyverno's resource webhooks; the new node's aws-node starts with the defaults |
| `unreachable-fail` | `node Ready=False; aws-node Pods bound to it: 0`, the denied bindings, then `aws-node bound after <n>s, node Ready after <n>s` |
| `unreachable-ignore` | The new aws-node without annotations, `same Pod as before the restore: yes`, then the values after a restart |

On exit, also on an error or Ctrl-C, the script restores the admission controller replicas, the `kyverno-svc` selector and `failurePolicy: Fail`, and removes the node it added.

### Step 8 · Test 6: value change and upgrade with method 2

```bash
./value-change-m2.sh                          # WARM 1 -> 2 -> 1 on the large nodes, with ping running
./upgrade-m2.sh downgrade                     # start from aws-node v1.23.2
./upgrade-m2.sh apply                         # kubectl apply -f the upstream v1.23.3 manifest
python3 measure.py upgrade-m2-after-apply     # values kept
./upgrade-m2.sh replace                       # kubectl replace -f the same manifest
python3 measure.py upgrade-m2-after-replace   # every node back on the defaults
./to-method2.sh                               # puts the downward API env back
python3 measure.py upgrade-m2-restored        # extra ENIs stay on the nodes
```

`value-change-m2.sh` shows that aws-node keeps the old value until `rollout restart`, the rollout time, when every large node reached Pods + WARM, the large nodes still holding a second ENI after lowering, and the ping loss. `upgrade-m2.sh` prints the image tag and the `WARM_IP_TARGET` / `MINIMUM_IP_TARGET` env before and after.

### Step 9 · Test 1 with method 1

```bash
./to-method1.sh
for n in 9 10 11 12; do ./newnode.sh "method1-newnode-$n" "$n"; done
```

Each `newnode.sh` adds one large node and prints which `aws-node*` Pods landed on it over time. Only `aws-node-large` should appear.

### Step 10 · Test 6: upgrade with method 1

```bash
./upgrade-m1.sh
./newnode.sh upgrade-m1-newnode-race 13
./to-method1.sh                               # repair
```

`upgrade-m1.sh` applies the upstream manifest over method 1 and prints the DaemonSets, image tags and Pod phases before and after, and the `aws-node` affinity afterwards. The affinity that excluded the sized nodes is gone, and the new node then gets the default `aws-node` first.

### Step 11 · Test 6: value change with method 1

```bash
k8s/clean-test-nodes.sh
./value-change-m1.sh setup
./value-change-m1.sh change
```

`setup` brings up 2 fresh large nodes, switches to method 1 and starts 3 Pods per node; `change` sets WARM 1 -> 2 -> 1 with ping running. You see `rollout done after <n>s (no manual restart)`, `both large nodes at Pod + 2 after <n>s` and the ping loss.

### Step 12 · Test 3: SGPP Pods

```bash
./sgpp-setup.sh
export NODE=$(kubectl --context warmip-tunnel get nodes -l node.kubernetes.io/instance-type=m6i.large \
  -o jsonpath='{.items[0].metadata.name}')
for v in "1 3" "4 6"; do
  read -r w m <<<"$v"
  ./set-large.sh "$w" "$m"
  for r in r1 r2; do python3 sgpp-burst.py "sgpp-W${w}M${m}-$r" "$NODE" 9; done
  WAIT=0 python3 sgpp-burst.py "sgpp-W${w}M${m}-nocooldown" "$NODE" 9   # the previous branch ENIs are still in cooldown
  python3 measure.py "sgpp-W${w}M${m}-ips"
done
unset NODE
./sgpp-cleanup.sh
```

`sgpp-setup.sh` goes back to method 2, turns on `ENABLE_POD_ENI`, waits until the large nodes advertise `vpc.amazonaws.com/pod-eni`, and creates a `SecurityGroupPolicy`. Each `sgpp-burst.py` run prints the seconds until all 9 SGPP Pods are Ready and `Pods with a branch ENI`; by default it first waits out the branch ENI cooldown, `WAIT=0` does not. `measure.py` shows `+ branch N` in the subnet use column. `sgpp-cleanup.sh` turns SGPP off again and removes the test nodes.

## Helper scripts

| Script | What it does |
|---|---|
| `k8s/policy.py` | Prints the two Kyverno policies. Values come from `LARGE`, `XL4` and `DEFAULT` (`"WARM MIN"`, for example `LARGE="1 3"`; `DEFAULT=none` adds no annotation for other sizes), `FAIL=Fail` or `Ignore`, `GATE=off` |
| `k8s/ds.py` | Rewrites `aws-node` for method 1 or method 2 |
| `set-large.sh` | `set-large.sh <WARM> <MIN> [pods]`: sets the `large` value in the policy, pins test Pods (3 by default) on one large node and restarts aws-node there |
| `measure.py` | Per-node table: the env ipamd runs with and its introspection (through `aws ssm send-command`), and the ENIs (`aws ec2 describe-network-interfaces`) |
| `nodewatch.py`, `dswatch.py` | Follow new nodes and the `aws-node*` Pods on them |
| `k8s/pods.sh` | Regular test Pods pinned to one node |
| `k8s/anchors.sh` | hostNetwork Pods that make Karpenter launch a given number of nodes of one size |
| `k8s/pingpods.sh`, `pingloss.py` | Ping between Pods during a change, and the loss count |
| `k8s/restart-aws-node.sh` | Restarts aws-node on one node |
| `k8s/clean-test-nodes.sh` | Deletes the test namespace, the anchors and every Karpenter test node |

Results go to `results/`; set `RESULTS` to write them somewhere else.

## What it creates

| Resource | Details |
|---|---|
| VPC | `10.70.0.0/16`, a public subnet for the NAT gateway only, and two private `/20` subnets in Availability Zones `a` and `c`. Nodes use the first; the second is there because EKS needs two AZs |
| EKS cluster | Kubernetes 1.36, private-only API endpoint, `bootstrap_self_managed_addons = true`: plain `aws-node`, `kube-proxy` and CoreDNS manifests, no managed add-ons |
| System node group | One `t3.large` (label `role=system`) for Karpenter, Kyverno, CoreDNS and the tunnel |
| IAM | Roles for the cluster, the nodes and the Karpenter controller (IRSA), an OIDC provider, and the `karpenter.sh/discovery` tag on the cluster security group |
| For the SGPP test (`sgpp.tf`) | `AmazonEKSVPCResourceController` on the cluster role, and a Pod security group with no ingress |
| In the cluster (`setup.sh`) | aws-node from the upstream v1.23.3 manifest; Karpenter 1.15.3 with NodePool `mixed` (m6i large / xlarge / 4xlarge, on-demand, CPU limit 48, no consolidation or expiry); Kyverno chart 3.10.0 with `k8s/kyverno-values.yaml` and `k8s/kyverno-node-read.yaml` |

All AWS resources are tagged `Project = vpc-cni-warmip-test`. Nothing is reachable from the internet: nodes have no public IPs, the EKS API endpoint is private, and the internet gateway serves only the NAT gateway.

## Cost

Approximate on-demand prices in Seoul (`ap-northeast-2`). Check the prices for your Region before you start.

| Item | About |
|---|---|
| Idle: EKS control plane ($0.10/h), NAT gateway, `t3.large` system node | $0.27/h, plus NAT data processing |
| `m6i.large` test node, each | $0.12/h |
| `m6i.xlarge` test node (Test 5) | $0.24/h |
| `m6i.4xlarge` test node | $0.94/h |
| The test fleet (`m6i.4xlarge` × 1 + `m6i.large` × 8) | $2.2/h in total |

Test nodes stay until you remove them, because consolidation is off. Run `k8s/clean-test-nodes.sh` when you pause.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Creating a `kyverno.io/v1` `ClusterPolicy` fails with "Kyverno v1.20 removed execution of legacy kyverno.io policy types" | Kyverno 1.20 accepts only the CEL policy types | Use `k8s/policy.py`, which writes `policies.kyverno.io/v1` `ValidatingPolicy` and `MutatingPolicy` |
| Every aws-node binding is denied and new nodes never get a CNI | The policies read the Node with `resource.Get()`, and the Kyverno admission controller cannot read Nodes by default | Apply `k8s/kyverno-node-read.yaml` (`setup.sh` and `to-method2.sh` do) |
| The policy never runs for aws-node | The Kyverno chart's defaults skip `kube-system`, `Binding` and `Pod/binding` | Install with `k8s/kyverno-values.yaml`, which removes those filters and the webhook `namespaceSelector` |
| `command not found: kubectl --context warmip-tunnel` | A script line was pasted into zsh, which does not split unquoted variables | Run the scripts as files, or paste such lines into bash |
| kubectl hangs or says `TLS handshake timeout` while `tunnel.sh` still looks connected ("Connection to destination port failed") | EKS replaced the API server endpoints ("apiserver is shutting down"), or the Session Manager session timed out or stopped answering | Stop `tunnel.sh` with Ctrl-C and start it again. If the new one cannot open port 8446, an old `session-manager-plugin` still holds it: find it with `lsof -nP -iTCP:8446 -sTCP:LISTEN` and stop it |
| A new node got the default values although the policy has its size | The mutation and the gate read the Node on either side of the label update | Already handled: the gate also checks that the values match the size, so the binding is denied and retried. To see the rule work, apply the gate with `LARGE="1 3"` and the mutation with `LARGE="2 3"`: the binding is denied with "values on the binding do not match size large" until both agree |
| `dr-fleet.sh` or `newnode.sh` waits longer than usual | Karpenter got `InsufficientInstanceCapacity` for one type and launches a replacement NodeClaim a few minutes later | Wait. `nodewatch.py` waits 60 s without a change before it finishes, and lists the failed NodeClaims |
| A script stops with `LARGE="1": expected two numbers, WARM and MIN` | A value variable is not two numbers | Set it as `"WARM MIN"`, for example `LARGE="1 3"` |
| The upgrade scripts say `k8s/aws-k8s-cni-v1.23.3.yaml not found` | `setup.sh` writes that file and was not run | Run `setup.sh`, or download the manifest the same way it does |
| Images for aws-node fail to pull in your Region | `setup.sh` rewrites the image registry from `us-west-2` to your Region, which works only where the registry account is the same | See [Amazon container image registries for Amazon EKS add-ons](https://docs.aws.amazon.com/eks/latest/userguide/add-ons-images.html) and edit `k8s/aws-k8s-cni-v1.23.3.yaml` |

If `kyverno-failure.sh` was killed with `kill -9` before it could restore, put Kyverno back by hand:

```bash
K="kubectl --context warmip-tunnel"
$K -n kyverno scale deploy kyverno-admission-controller --replicas=1
$K -n kyverno patch svc kyverno-svc --type=json \
  -p "[{\"op\":\"replace\",\"path\":\"/spec/selector\",\"value\":$(cat results/kyverno-svc-selector-original.json)}]"
LARGE="1 3" XL4="4 6" DEFAULT="4 6" FAIL=Fail python3 k8s/policy.py | $K apply -f -
```

## Cleanup

Delete the test Pods and nodes first, while `tunnel.sh` is still running, so the VPC CNI and the VPC Resource Controller release their ENIs. Then delete the Karpenter objects and destroy the rest.

```bash
./sgpp-cleanup.sh                 # only if the SGPP setup is still on
k8s/clean-test-nodes.sh           # test namespace, anchors, every Karpenter test node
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

If an ENI in the VPC is still `available` (for example a branch ENI from an SGPP Pod deleted after its node), delete it first, or the subnet deletion fails. You can also remove the `warmip-tunnel` context, cluster and user from your kubeconfig.

## License

MIT, see the repository root `LICENSE.txt`.
