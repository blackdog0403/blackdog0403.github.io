# SGPP Pod start latency at scale on EKS

Test code for a blog post about Security Groups for Pods (SGPP) on Amazon EKS. It builds an EKS cluster with 10 `m6i.4xlarge` nodes and measures how long SGPP Pods take to start when hundreds of them start or are replaced at once, and whether the delay comes from the account-level EC2 API limit or from the VPC Resource Controller's own pace.

| | |
|---|---|
| Time | About 3.5 hours: 30 minutes to create the cluster and nodes, about 2.5 hours of measurements, 30 minutes to clean up |
| Cost | About $9.7/h while the 10 test nodes run, about $35 in total (Seoul prices, see [Cost](#cost)) |
| You need | An AWS account, Terraform, AWS CLI v2 with the Session Manager plugin, kubectl, Helm, curl, python3 (standard library only) |
| Clean up | [Cleanup](#cleanup): `cleanup.sh` first, then `terraform destroy` |

## What it measures

Every SGPP Pod gets its own branch ENI. The VPC Resource Controller, which runs in the EKS control plane, sees the new Pod, creates a branch ENI (`CreateNetworkInterface`), grants the EKS-owned account permission to attach it (`CreateNetworkInterfacePermission`), attaches it to the node's trunk ENI and writes the `vpc.amazonaws.com/pod-eni` annotation on the Pod. The VPC CNI on the node then sets up the Pod network and the Pod becomes Ready. When a Pod is deleted, its branch ENI stays in a cooldown (60 s by default) before the controller deletes it (`DeleteNetworkInterface`).

The EC2 API limits requests per account and Region ([Request throttling for the Amazon EC2 API](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-throttling.html)), and the EKS documentation says SGPP Pods that change often can start later because of the VPC Resource Controller's rate limits ([Security groups for Pods](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)). This folder measures both.

| Measurement | What it does | Script |
|---|---|---|
| Starting many SGPP Pods at once | Scales an SGPP Deployment from 0 to 50, 100, 200, 400 and 500 Pods in one step (5 to 50 per node), twice per size. Before each run it deletes the Deployment and waits until the cluster has no branch ENI left and at least 90 s have passed, so the previous run's cooldown does not mix in | `sgpp-scale.py` |
| Replacing SGPP Pods | Runs `kubectl rollout restart` on 400 running SGPP Pods (40 per node, room under the 54 branch ENIs an `m6i.4xlarge` can hold) and on 500 (50 per node, where the 25 % surge goes past 54, so new Pods wait for the replaced Pods' branch ENIs to leave the cooldown) | `sgpp-rollout.py` |
| EC2 calls behind each run | Reads the `CreateNetworkInterface`, `CreateNetworkInterfacePermission` and `DeleteNetworkInterface` events of the run from CloudTrail, keeps the ones made with the cluster IAM role (the VPC Resource Controller's), and counts calls and errors per second. The trunk attach and detach calls are made in the EKS-owned account, so they do not appear in your CloudTrail | `cloudtrail.py` |

For every Pod it records three times: creation, the first time the `vpc.amazonaws.com/pod-eni` annotation was seen, and Ready. Creation to annotation is the time spent in the controller and EC2; annotation to Ready is the time spent on the node. Creation and Ready come from the API server (1 s resolution); the annotation time is when `kubectl get -w` showed it, on the local clock.

How to read the EC2 calls: if `CreateNetworkInterface` calls per second level off and throttling errors (`RequestLimitExceeded`, or a code ending in it) appear, the account-level EC2 limit is what slows the Pods down. If the calls level off at a steady rate without errors, it is the controller's own pace.

## Before you start

```bash
export AWS_PROFILE=<your test account profile>
export AWS_REGION=ap-northeast-2    # required: the scripts stop if neither AWS_REGION nor AWS_DEFAULT_REGION is set
```

Terraform and the scripts take credentials from `AWS_PROFILE` (the scripts pass `--profile` only when it is set). Terraform's Region is `region` in `variables.tf` (`ap-northeast-2`); if you change it, export the same value as `AWS_REGION`. Use a test account: the measurements put load on the account's EC2 API limits. Run every command from this folder. The scripts are bash; run them as files, not pasted into zsh.

The account needs room for 162 On-Demand Standard vCPUs (10 × 16 plus the 2 of the system node).

## Steps

### Step 1 · Create the resources

```bash
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

Creates the VPC, the EKS cluster and the system node (see [What it creates](#what-it-creates)). Takes about 20 minutes.

### Step 2 · Open the tunnel

```bash
./tunnel.sh        # in a separate terminal; leave it running
```

The EKS API endpoint is private, so this opens a Session Manager port forward through the system node and writes the kubeconfig context `sgppscale-tunnel` (`https://127.0.0.1:8447`; set `PORT` to change it). Every script uses that context. It worked when it prints `Port 8447 opened` and `kubectl --context sgppscale-tunnel get nodes` lists the system node.

### Step 3 · Install aws-node and Karpenter, bring up the 10 nodes

```bash
./setup.sh
```

Applies the upstream aws-node v1.23.3 manifest (image registry rewritten to your Region) with `ENABLE_POD_ENI=true`, installs Karpenter 1.15.3 and the NodePool `sgpp`, starts one anchor Pod per node so Karpenter launches exactly 10 `m6i.4xlarge`, waits until all 10 advertise `vpc.amazonaws.com/pod-eni` (their trunk ENI is attached), and creates the namespace `sgpp-scale` with the SecurityGroupPolicy `sgpp` for Pods labelled `sgpp=true`. It worked when the last table lists 10 nodes with `POD-ENI` 54, followed by the tags of one trunk ENI. The output is also in `results/setup/bootstrap-state.txt`.

### Step 4 · Check the tools with one Pod

```bash
python3 sgpp-scale.py smoke 1
```

Starts one SGPP Pod and prints its summary. It worked when `all Ready` is `yes`, the creation to annotation line has `n=1`, and `branch ENIs at most` is 1. A `WARNING` line means no branch ENI matched the tags the scripts count by (see [Troubleshooting](#troubleshooting)).

### Step 5 · Run the measurements

The measurements take about 2.5 hours. Run them on the runner instance inside the VPC, so they do not depend on your laptop staying awake or on the SSM tunnel:

```bash
./cleanup.sh               # the runner brings the test nodes up itself
./remote.sh start
./remote.sh status         # any time; the laptop may sleep in between
./remote.sh fetch          # copies results/ from the bucket
```

`remote.sh start` uploads this folder and the Terraform outputs to the runner bucket and starts `runner/on-runner.sh` with SSM Run Command. On the instance it installs kubectl for the cluster's version (checked against its published sha256), runs `nodes-up.sh` to bring up the 10 test nodes, checks the tools with 10 SGPP Pods (`results/smoke/`), runs `run-until-done.sh` (`run-all.sh`, tried up to 3 times; finished runs are skipped), and then runs `cleanup.sh` whatever the outcome, so the test nodes do not keep running. `results/` goes to the bucket every 5 minutes; `results/DONE` holds the exit code when it has ended, and `results/runner.log` has the whole output.

To run them from your laptop instead, with `./tunnel.sh` running:

```bash
./run-all.sh
```

Either way, `run-all.sh` runs, in this order: `sgpp-scale.py scale-<n>-r<1|2> <n>` for 50, 100, 200, 400 and 500 Pods, then `sgpp-rollout.py rollout-400 400` and `sgpp-rollout.py rollout-500 500`. Each run prints its summary. After each run, `cloudtrail.py <label>` starts in the background and waits until 15 minutes after the run before it reads CloudTrail, because CloudTrail delivers events some minutes late. `run-all.sh` ends after the last lookup and prints every `cloudtrail.txt`. When it ends, or stops on an error, it reminds you that the 10 test nodes are still running. You can run `./cleanup.sh` in another terminal as soon as the last measurement has printed its summary, while the last CloudTrail lookup is still waiting: the lookups only read CloudTrail.

To repeat only some runs, set `SIZES` and `ROLLOUTS` (on `remote.sh start` or `run-all.sh`). For example, after an EC2 API throttling limit change, `SIZES="400 500" ROLLOUTS="" ./remote.sh start` runs only the 400 and 500 Pod scale runs, and `./remote.sh fetch results-raised-limits` keeps them apart from the earlier `results/`. `NODES` (default 10) sets the number of test nodes; `nodes-up.sh` sets the NodePool CPU limit to `NODES` × 16 vCPU. For example, `NODES=63 SIZES="500" ROLLOUTS="500" ./remote.sh start` spreads 500 Pods at 7 to 8 per node. Check the Region's On-Demand vCPU quota first (63 nodes use 1,008 vCPU). If one Availability Zone cannot supply that many `m6i.4xlarge` (`InsufficientInstanceCapacity`), set `INSTANCE_TYPES` to other 16 vCPU types that also hold 54 branch ENIs, for example `INSTANCE_TYPES="m6i.4xlarge m7i.4xlarge m6a.4xlarge m7a.4xlarge m5.4xlarge c6i.4xlarge c7i.4xlarge"`; `results/nodes.txt` lists the types and zones the run got.

To run one measurement by hand:

```bash
python3 sgpp-scale.py scale-200-r3 200
python3 sgpp-rollout.py rollout-500-r2 500
python3 cloudtrail.py scale-200-r3        # waits until 15 minutes after the run
```

### Step 6 · Make the copy to publish

```bash
python3 mask.py            # every run in results/; or name the runs: python3 mask.py scale-500-r1
```

Copies `results/<label>/` to `results-masked/<label>/` with account IDs and `eni-`, `sg-`, `vpc-`, `subnet-`, `i-` and `ami-` IDs replaced by placeholders such as `account-1` and `eni-masked-0001`. The same ID gets the same placeholder in every run. The mapping is in `results/mask-map.json`, which holds the real IDs; publish only `results-masked/`.

### Step 7 · Clean up

See [Cleanup](#cleanup).

## Output

Each run writes `results/<label>/` (set `RESULTS` to write somewhere else):

| File | What is in it |
|---|---|
| `summary.txt` | Whether all Pods became Ready; max, median and 95th percentile of creation to annotation, creation to Ready and annotation to Ready; when the last Pod was Ready; the highest branch ENI count; Pods per node; the median of creation to first seen by the watch, which is the clock skew plus tunnel delay inside every annotation time. Rollout runs add the rollout total time and when the branch ENI count was back to the Pod count |
| `pods.csv` | One row per Pod: name, node, creation, first seen by the watch, annotation seen, Ready, the durations in seconds, branch ENI ID |
| `branch-enis.csv` | Every 10 s: branch ENIs in the cluster (total, `in-use`, `available`), test Pods that held one at that moment, and the difference, which in a rollout is mostly branch ENIs in cooldown |
| `old-pods.csv` | Rollout runs only: the replaced Pods, their branch ENI and when their deletion was seen |
| `run.json` | Label, Pod count, nodes, and the run's start and end in UTC, which `cloudtrail.py` uses |
| `pods.json`, `events.json` | The Pods and the namespace's Kubernetes events at the end of the run |
| `versions.txt` | EKS version and platform version, node AMI IDs and names, aws-node image and digest and its env, Karpenter chart and image, local tool versions |
| `events.csv` | From `cloudtrail.py`: every kept CloudTrail event with time, API, `errorCode`, ENI ID and ENI description (`aws-k8s-branch-eni` for branch ENIs) |
| `calls-per-second.csv` | From `cloudtrail.py`: per second, calls and errors for each of the three APIs, from 5 s before the run's start to 2 minutes after its end |
| `cloudtrail.txt` | From `cloudtrail.py`: calls, errors and throttling errors per API; for `CreateNetworkInterface` and `CreateNetworkInterfacePermission`, the most calls in one second during the run and the first throttling error during the run with its offset from the start; the error codes; and the 5 callers with the most events that were not kept (if the cluster role is among them, the role filter is wrong) |
| `cloudtrail-raw.json`, `cloudtrail.log` | The kept CloudTrail events as returned, and the output of the background lookup |

## Settings

| Variable | Default | Used by |
|---|---|---|
| `NODES` | `10` | `setup.sh` (nodes to launch), `sgpp-scale.py` and `sgpp-rollout.py` (nodes a run expects) |
| `MIN_GAP` | `90` | `sgpp-scale.py`: seconds to wait after deleting the previous Deployment, besides waiting for zero branch ENIs |
| `TIMEOUT` | `1800` | `sgpp-scale.py`, `sgpp-rollout.py`: seconds to wait for the Pods |
| `CT_DELAY` | `900` | `cloudtrail.py`: seconds after the run's end before it reads CloudTrail |
| `RESULTS` | `results` | every script that writes results |
| `PORT` | `8447` | `tunnel.sh` |
| `CNI_VERSION`, `KARPENTER_VERSION` | `v1.23.3`, `1.15.3` | `setup.sh` |

## What it creates

| Resource | Details |
|---|---|
| VPC | `10.71.0.0/16`, a public subnet for the NAT gateway only, and two private `/20` subnets in Availability Zones `a` and `c`. Nodes and branch ENIs use the first; the second is there because EKS needs two AZs |
| EKS cluster `sgppscale` | Kubernetes 1.36, private-only API endpoint, `bootstrap_self_managed_addons = true`: plain `aws-node`, `kube-proxy` and CoreDNS manifests, no managed add-ons |
| System node group | One `t3.large` (label `role=system`) for Karpenter, CoreDNS and the tunnel |
| IAM | Roles for the cluster (with `AmazonEKSVPCResourceController`), the nodes and the Karpenter controller (IRSA), an OIDC provider, and the `karpenter.sh/discovery` tag on the cluster security group |
| Pod security group (`sgpp.tf`) | No ingress, all egress; the SecurityGroupPolicy gives it to the test Pods |
| Runner (`runner.tf`) | One `t3.small` AL2023 instance in the first private subnet with the cluster security group, IMDSv2 only, reached only through SSM; its role can describe the cluster, ENIs, instances and images, look up CloudTrail and use the runner bucket, and has an EKS access entry with `AmazonEKSClusterAdminPolicy`. A private S3 bucket (Block Public Access on) carries the scripts and results |
| In the cluster (`setup.sh`) | aws-node from the upstream v1.23.3 manifest with `ENABLE_POD_ENI=true`; Karpenter 1.15.3 with NodePool `sgpp` (`m6i.4xlarge` only, on-demand, CPU limit 160, no consolidation or expiry); namespace `sgpp-scale` with SecurityGroupPolicy `sgpp` |

The test Pods are `registry.k8s.io/pause:3.10` with `topologySpreadConstraints` (`maxSkew: 1` across `kubernetes.io/hostname`) and a node selector for NodePool `sgpp`, so they spread evenly over the 10 test nodes and never land on the system node.

All AWS resources are tagged `Project = vpc-cni-sgpp-scale-test`. Nothing is reachable from the internet: nodes have no public IPs, the EKS API endpoint is private, and the internet gateway serves only the NAT gateway. The cluster name and CIDR differ from the warm IP demo (`../vpc-cni-warmip-kyverno`), so both can exist in one account.

## Cost

Approximate on-demand prices in Seoul (`ap-northeast-2`). Check the prices for your Region before you start.

| Item | About |
|---|---|
| 10 × `m6i.4xlarge` ($0.944/h each) | $9.44/h |
| EKS control plane, `t3.large` system node, `t3.small` runner, NAT gateway | about $0.30/h (with the NAT public IPv4 address and EBS), plus NAT data processing |
| Total while the test nodes run | $9.7/h |
| With `NODES=63` (63 × `c6i.4xlarge`, $0.768/h each, what Karpenter picked from the wider `INSTANCE_TYPES` list) | about $48/h for the nodes |

CloudTrail event history is free, so the lookups add nothing. Test nodes stay until you remove them, because consolidation is off. Run `cleanup.sh` when you pause.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `summary.txt` has a `WARNING` about branch ENIs, or `branch ENIs at most` stays 0 | The scripts count branch ENIs by the tags the VPC Resource Controller v1.8.4 puts on them (`kubernetes.io/cluster/<cluster>=owned`, `eks:eni:owner=eks-vpc-resource-controller` and the key `vpcresources.k8s.aws/trunk-eni-id`); the controller EKS runs tagged them differently | Look at the tags of a branch ENI while the smoke Pod runs (`aws ec2 describe-network-interfaces --filters Name=vpc-id,Values=$(terraform output -raw vpc_id) Name=description,Values=aws-k8s-branch-eni`) and change `branch_eni_filters()` in `sgpplib.py` |
| `sgpp-scale.py` keeps printing `waiting: <n> branch ENIs` | Branch ENIs of the previous run are still in cooldown or being deleted | Wait; it gives up after 15 minutes. If a branch ENI stays `available` with no node behind it, delete it |
| `cloudtrail.txt` shows far fewer `CreateNetworkInterface` calls than Pods | CloudTrail had not delivered every event yet | Run `CT_DELAY=0 python3 cloudtrail.py <label>` again later |
| `command not found: kubectl --context sgppscale-tunnel` | A script line was pasted into zsh, which does not split unquoted variables | Run the scripts as files, or paste such lines into bash |
| kubectl hangs or says `TLS handshake timeout` while `tunnel.sh` still looks connected | EKS replaced the API server endpoints, or the Session Manager session timed out or stopped answering | Stop `tunnel.sh` with Ctrl-C and start it again. If the new one cannot open port 8447, an old `session-manager-plugin` still holds it: find it with `lsof -nP -iTCP:8447 -sTCP:LISTEN` and stop it. The measurement scripts retry their own watches; `watch restarts` in `summary.txt` says how often the Pod watch had to start again |
| Images for aws-node fail to pull in your Region | `setup.sh` rewrites the image registry from `us-west-2` to your Region, which works only where the registry account is the same | See [Amazon container image registries for Amazon EKS add-ons](https://docs.aws.amazon.com/eks/latest/userguide/add-ons-images.html) and edit `k8s/aws-k8s-cni-v1.23.3.yaml` |

## Cleanup

Delete the test Pods and nodes first, while `tunnel.sh` is still running, so the VPC Resource Controller deletes the branch ENIs while their nodes still exist. Then delete the Karpenter objects and destroy the rest.

```bash
./cleanup.sh       # SGPP Deployment, waits for zero branch ENIs, namespace, anchors, every Karpenter test node
kubectl --context sgppscale-tunnel delete nodepool sgpp
kubectl --context sgppscale-tunnel delete ec2nodeclass m6i   # Karpenter removes the instance profile it created

# Only the system node's ENIs should be left, all in-use
aws ec2 describe-network-interfaces ${AWS_PROFILE:+--profile "$AWS_PROFILE"} --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$(terraform output -raw vpc_id)" \
  --query 'NetworkInterfaces[].[NetworkInterfaceId,Status,Description]' --output table
```

Stop `tunnel.sh`, then:

```bash
terraform destroy
```

If an ENI in the VPC is still `available` (for example a branch ENI whose node went away first), delete it first, or the subnet deletion fails. You can also remove the `sgppscale-tunnel` context, cluster and user from your kubeconfig.

## License

MIT, see the repository root `LICENSE.txt`.
