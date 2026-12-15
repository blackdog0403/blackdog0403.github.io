# ACK ignore-field-drift test code

Shows who removes whose targets when AWS Controllers for Kubernetes (ACK) and the AWS Load Balancer Controller (LBC) share one TargetGroup, how `services.k8s.aws/ignore-field-drift` stops it, and how ACK read-only and adoption behave. The background and the results are in the [blog post](https://blackdog0403.github.io/kubernetes/ack-ignore-field-drift/) (source in this repository: `assets/reports/ack-ignore-field-drift.html`).

## Prerequisites

- Terraform >= 1.6, AWS CLI v2, kubectl, Helm 3.8+ (OCI charts), jq, perl, openssl.
- AWS credentials from the standard environment (`AWS_PROFILE` or any method the AWS CLI and Terraform support). The scripts use `AWS_REGION`, then `AWS_DEFAULT_REGION`, default `ap-northeast-2`; Terraform uses the `region` variable with the same default. The Run block sets both from `AWS_REGION`.
- An account where you may create billable resources: one VPC with a NAT gateway and its public IPv4 address, EKS clusters `<prefix>-blue` and `<prefix>-green` (one `t4g.medium` node each), and an internal ALB with a Listener and a TargetGroup that `run-test-d.sh` creates and that stay, billed, until `cleanup.sh` (no test script deletes them, so they also run through `run-test-a.sh` and `run-test-b.sh`). Destroy everything when you are done. The default prefix is `ackifd`; every resource is tagged `Project = <prefix>-test`.
- Your own credentials also need `elasticloadbalancing:RegisterTargets` and `DeregisterTargets` on `<prefix>-tg`, and `ec2:DescribeNetworkInterfaces`: `run-test-e.sh` registers the non-Pod IP `10.70.31.250:80` itself and deregisters it at the end, even on an error or Ctrl-C.

## Run

```bash
export AWS_PROFILE=your-profile   # omit if you use other credentials
export AWS_REGION=ap-northeast-2
export TF_VAR_region=$AWS_REGION   # Terraform and the scripts use the same Region
export TF_VAR_caller_cidr="$(curl -s https://checkip.amazonaws.com)/32"

terraform init
terraform plan -out=ackifd.tfplan
terraform apply ackifd.tfplan

./setup-addons.sh
export KUBECONFIG=$PWD/.kubeconfig

./run-test-d.sh    # ACK and LBC share one TargetGroup
./run-test-e.sh    # blue's and green's LBC share one TargetGroup
./run-test-e5.sh   # order of an LBC handover from blue to green
./run-test-a.sh    # read-only with adopt and with adopt-or-create
./run-test-b.sh    # removing only the read-only annotation

./destroy.sh
```

`setup-addons.sh` writes the contexts `<prefix>-blue` and `<prefix>-green` to `./.kubeconfig` and installs, with Helm and the IgnoreFieldDrift gate off, ACK elbv2-controller on blue, ACK sqs-controller on both clusters and LBC on both clusters. Run the scripts in this order: `run-test-e.sh` and `run-test-e5.sh` reuse the ALB, Listener and TargetGroup that `run-test-d.sh` creates through ACK in namespace `platform`. Each script deletes its own namespaces when it ends, even on an error or Ctrl-C, and prints `RESULT <check>: PASS|FAIL - <what>` per check and a summary at the end. The ALB, Listener and TargetGroup in namespace `platform` stay until `cleanup.sh`.

## Tests

| Script | What it changes | What it checks | Runtime |
|--------|-----------------|----------------|---------|
| `run-test-d.sh`: ACK and LBC share one TargetGroup | On blue: a TargetGroup CR spec change and an ACK controller restart, without and then with `ignore-field-drift: spec.targets`; a second TargetGroup CR `<prefix>-tg-d3` with `spec.targets` set to the non-Pod IP `10.70.31.251` and the ignore | Without the ignore, ACK deregisters the Pod IPs LBC registered, and LBC does not put them back while nothing else changes (`D_RECOVERY_WAIT`). With it, the Pod IPs stay and the health check change still applies. On a new TargetGroup with `spec.targets` ignored, ACK does not register that target | about 23 min |
| `run-test-e.sh`: blue's and green's LBC share one TargetGroup | Blue and green TargetGroupBindings for the same TargetGroup with `multiClusterTargetGroup` `false`, then `true`, then green `false` again; waits past the LBC targets cache or restarts LBC before a reconcile; registers one non-Pod IP with your credentials; deletes green's `false` TargetGroupBinding twice | With `false`, a reconcile with a fresh cache removes the other cluster's IPs, and one within the cache TTL misses them. With `true`, both clusters' IPs and the external IP stay; a `false` reconcile removes the external IP. Deleting green's `false` TargetGroupBinding deregisters the targets in green's LBC cache: within the TTL that cache does not list the IPs blue registered after it was filled, so they stay; with an empty cache LBC reads the TargetGroup from AWS first, so blue's IPs go too | about 73 min |
| `run-test-e5.sh`: order of an LBC handover from blue to green | A handover in the post's order, then with green's TargetGroupBinding created with `multiClusterTargetGroup: false` | The post's order keeps a healthy Pod target in every sample and no Pod missing for more than one sample; the wrong order leaves samples with no healthy Pod target | about 26 min |
| `run-test-a.sh`: read-only with adopt and with adopt-or-create | Blue creates an SQS queue (VisibilityTimeout 30); green adds two read-only Queue CRs for it (45), one `adopt`, one `adopt-or-create` | `adopt` + read-only adds a finalizer and `adopted=true` and overwrites spec with 30. `adopt-or-create` + read-only keeps 45 and logs `read-only - skipping update`. Green's role makes no AWS write; deleting the CRs leaves the queue | about 4 min, then up to `CT_WAIT` for blue's DeleteQueue |
| `run-test-b.sh`: removing only the read-only annotation | Removes only the read-only annotation from green's `adopt-or-create` CRs (40), with the gate off, then on | Gate off: the annotation change alone does not reconcile, a spec change (41) does. Gate on: the annotation change reconciles at once (40) | about 7 min |

Runtimes are with the default settings, plus `CT_WAIT`; each script prints its expected runtime at the start. `run-test-e.sh` waits or restarts LBC before each reconcile because LBC v3.7.0 caches each TargetGroup's targets for 5 minutes; the details are in the [blog post](https://blackdog0403.github.io/kubernetes/ack-ignore-field-drift/).

## Settings

| Variable | Default | Used by | What it sets |
|----------|---------|---------|--------------|
| `CT_WAIT` | 900 | every `run-test-*.sh` | Seconds to wait for CloudTrail Event history before saving events. `0` skips the wait; the CloudTrail files may then be incomplete |
| `SERIES_INTERVAL` | 5 | `run-test-d.sh`, `run-test-e.sh`, `run-test-e5.sh` | Seconds between target health samples |
| `D_RECOVERY_WAIT` | 600 | `run-test-d.sh` | Seconds to watch, after ACK removes the Pod IPs on the first spec change, for LBC to register them again |
| `D3_WAIT` | 120 | `run-test-d.sh` | Seconds to wait for ACK to register the non-Pod IP on the second TargetGroup |
| `LBC_CACHE_WAIT` | 330 | `run-test-e.sh` | Seconds to wait so the LBC targets cache (5 min per TargetGroup) has expired |
| `E_CYCLES` | 3 | `run-test-e.sh` | Rounds of waiting past the cache, and rounds of restarting LBC; each round starts one reconcile on blue and one on green |
| `OBSERVE_WAIT` | 60 | `run-test-e.sh` | Seconds to watch, after each scale, for the other cluster's IPs to leave |
| `E5_STEP_WAIT` | 30 | `run-test-e5.sh` | Pause after creating green's TargetGroupBinding and after each blue scale-down |
| `E5_HEALTHY_WAIT` | 180 | `run-test-e5.sh` | Upper bound on waiting for green's new targets to turn healthy |
| `E5_SETTLE` | 60 | `run-test-e5.sh` | Watch after deleting blue's TargetGroupBinding |
| `B_WAIT` | 120 | `run-test-b.sh` | Observation window for each annotation or spec change |

## Evidence

Each `run-test-<id>.sh` writes to `results/test-<id>-<UTC time>/`, and `setup-addons.sh` to `results/setup-<UTC time>/` (`results/` is gitignored). A run folder holds `console.txt`, `timeline.txt`, `summary.txt`, CR, TargetGroupBinding and target health snapshots per step, the target health time series (`target-health-series.txt`; for `run-test-e5.sh`, `e5-<order>-series.txt` and `e5-<order>-gaps.txt`), controller logs (`logs-<cluster>-<controller>.txt`) and `cloudtrail-<lookup value>.jsonl` (an event name, or `sqs.amazonaws.com` for `run-test-a.sh`). `run-test-e.sh` also writes `e1-triggers.txt` (one line per scale: whether the other cluster's IPs were removed, after how many seconds, and whether the scaled cluster's own Pods were registered) and, per TargetGroupBinding delete, `e3i-targets-*.txt` and `e3ii-targets-*.txt` (targets by owner before the delete and the ones it removed).

Everything passes through `lib/mask.pl` before it is written: account IDs, ARNs, resource IDs, IPs, access keys and endpoint hostnames are masked. Within one run a value always maps to the same token (for example `<ip:3fa2c1>`); the per-run salt is not saved.

`versions.txt` in each run folder records the versions actually in use: EKS and node group, EKS add-ons, Helm releases, controller and nginx image digests, and the local CLIs.

To write up a run, copy `validation/TEMPLATE.md` to `validation/YYYY-MM-DD.md` and fill it in from `results/`.

## Cleanup

```bash
./destroy.sh
```

`destroy.sh` runs `cleanup.sh`, then `terraform destroy`, which asks for confirmation; extra arguments go to Terraform. `cleanup.sh` deletes the test namespaces and the ACK Listener, TargetGroups and LoadBalancer while the controllers still run, waits until no ALB network interface is left, and stops before Terraform if an ALB, target group or queue with the prefix remains, or if ALB network interfaces are still there after 600 seconds.

If the clusters are already gone, `cleanup.sh` cannot run: run `terraform destroy` directly.

## Versions

| Component | Version | Source |
|-----------|---------|--------|
| ACK elbv2-controller | 1.11.0 (chart `oci://public.ecr.aws/aws-controllers-k8s/elbv2-chart`) | [7bd6ec2](https://github.com/aws-controllers-k8s/elbv2-controller/tree/7bd6ec229387599798c1b02e2cf186464a8d2890), [go.mod](https://github.com/aws-controllers-k8s/elbv2-controller/blob/7bd6ec229387599798c1b02e2cf186464a8d2890/go.mod), [helm/values.yaml `featureGates`](https://github.com/aws-controllers-k8s/elbv2-controller/blob/7bd6ec229387599798c1b02e2cf186464a8d2890/helm/values.yaml) |
| ACK sqs-controller | 1.10.0 (chart `oci://public.ecr.aws/aws-controllers-k8s/sqs-chart`) | [3a05c88](https://github.com/aws-controllers-k8s/sqs-controller/tree/3a05c88b64da670a1a8aaea33148279da43fbade), [go.mod](https://github.com/aws-controllers-k8s/sqs-controller/blob/3a05c88b64da670a1a8aaea33148279da43fbade/go.mod), [helm/values.yaml `featureGates`](https://github.com/aws-controllers-k8s/sqs-controller/blob/3a05c88b64da670a1a8aaea33148279da43fbade/helm/values.yaml) |
| ACK runtime (in both controllers) | v0.68.0 | [72e623a](https://github.com/aws-controllers-k8s/runtime/tree/72e623ac0503426a85efeac86cb36bc9e179ee87), [features.go](https://github.com/aws-controllers-k8s/runtime/blob/72e623ac0503426a85efeac86cb36bc9e179ee87/pkg/featuregate/features.go) |
| AWS Load Balancer Controller | v3.7.0 (chart 3.7.0, `https://aws.github.io/eks-charts`) | [a440fb6](https://github.com/kubernetes-sigs/aws-load-balancer-controller/tree/a440fb69c1da8846fe6a2b338c0ef7c733829039), [multicluster_manager.go](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/a440fb69c1da8846fe6a2b338c0ef7c733829039/pkg/targetgroupbinding/multicluster_manager.go), [targets_manager.go](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/a440fb69c1da8846fe6a2b338c0ef7c733829039/pkg/targetgroupbinding/targets_manager.go) |
| nginx | `public.ecr.aws/nginx/nginx:1.29` | |
| Kubernetes (EKS) | 1.37 (`kubernetes_version` in `variables.tf`) | |

The pins are set in `lib/common.sh`. The IgnoreFieldDrift gate is the Helm value `featureGates.IgnoreFieldDrift` (default `false`); changing it restarts the controller, which then reconciles every CR.
