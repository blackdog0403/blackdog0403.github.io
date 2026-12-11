# ACK ignore-field-drift: splitting one target group between ACK and LBC

Test code for the post on ACK `ignore-field-drift`. A platform team creates an internal ALB, Listener and TargetGroup with AWS Controllers for Kubernetes (ACK). An app platform team attaches Pod IPs to the same TargetGroup with an AWS Load Balancer Controller (LBC) `TargetGroupBinding` (TGB). The tests show who removes whose targets, how `services.k8s.aws/ignore-field-drift` stops it, and how read-only and adoption behave.

| Test | Script | What it changes | What it proves |
|------|--------|-----------------|----------------|
| D | `run-test-d.sh` | TG CR spec and ACK controller restarts on blue, with and without `ignore-field-drift: spec.targets`; a second TG CR `<prefix>-tg-d3` with `spec.targets` and the ignore (D3) | Without ignore, ACK deregisters the Pod IPs LBC registered, and LBC does not put them back while nothing else changes (watched for `D_RECOVERY_WAIT`). With ignore, the Pod IPs stay and the health check change still applies. D3 shows whether ACK registers `spec.targets` on a new TG when that field is ignored |
| E | `run-test-e.sh` | `multiClusterTargetGroup` on blue and green TGBs for the same TG; waits past the LBC targets cache or restarts LBC before a reconcile; registers one non-Pod IP with the local credentials; deletes a `false` TGB twice | Two LBCs with `false` remove each other's IPs once their 5-minute targets cache has expired or after a restart, on every reconcile; within the cache TTL they miss IPs added after the cache was filled. `true` lets them coexist and leaves the external IP; a `false` reconcile removes it. Deleting a `false` TGB removes only the targets in that LBC's cache: within the TTL its own IPs plus any other-cluster IPs the cache still holds, every IP with an empty cache |
| E5 | `run-test-e5.sh` | An LBC blue/green handover in the post's order, then in a wrong order (green created `false`) | The post's order keeps a healthy Pod target in every sample; the wrong order leaves a gap with no healthy target. Reports the longest gap and Pods missing for more than one sample |
| A | `run-test-a.sh` | Two read-only Queue CRs on green for a queue blue created | `adopt` + read-only adds a finalizer and `adopted`, and overwrites spec with AWS values. `adopt-or-create` + read-only keeps spec and only logs the diff. Green's role makes no AWS write |
| B | `run-test-b.sh` | Removes only the read-only annotation, with the IgnoreFieldDrift gate off, then on | Gate off: the annotation change alone does not reconcile, a spec change does. Gate on: the annotation change reconciles at once |

```text
D  ACK TG CR (blue) ──spec change / restart──> ACK reconciles ──> DeregisterTargets(Pod IPs)
   + ignore spec.targets ──same changes──────> ACK reconciles ──> ModifyTargetGroup only, Pod IPs stay

   D3 new TG CR, spec.targets [non-Pod IP] + ignore spec.targets ──> CreateTargetGroup, RegisterTargets or not

E  blue LBC (false) ─register blue IPs─┐
                                       ├─ same TG ─> a reconcile with a fresh cache (expired or restarted)
   green LBC (false) ─register green IPs┘           removes the other cluster's IPs; a cached one misses them
   external IP (local credentials) ─> true leaves it, false removes it
   both true ─> each removes only IPs in its own aws-lbc-targets-* ConfigMap ─> both stay
   delete a false TGB ─> cleanup deregisters every target in that LBC's cache

E5 blue false -> true, green created true, blue 2->0 / green 0->2 one at a time, delete blue TGB ─> no gap
   green created false instead ─> green's first reconcile removes blue's IPs ─> gap until green's Pods are healthy

A  blue Queue CR ──CreateQueue──> SQS queue (VisibilityTimeout 30)
   green adopt + RO (45)           ─read─> finalizer, adopted=true, spec becomes 30
   green adopt-or-create + RO (45) ─read─> no finalizer, spec stays 45, "read-only - skipping update"

B  green adopt-or-create + RO (40), remove RO
   gate off ─> no reconcile (AWS stays 30) ─> spec change ─> AWS 41
   gate on  ─> reconcile at once ───────────────────────────> AWS 40
```

Each script prints `RESULT <check>: PASS|FAIL - <what>` and a summary at the end. Test E runs its steps in the order E1, E1a, E1b, E6 (register), E4, E2, E6 (false), E3i, E3ii, so each step starts from the state the last one left.

## What it creates

Terraform (`main.tf`, `iam.tf`):

- One VPC (`10.70.0.0/16`) in AZs `a` and `c`: public and private subnets, one NAT gateway.
- EKS clusters `<prefix>-blue` and `<prefix>-green` (Kubernetes 1.37), each with one `t4g.medium` node (Graviton; all images used are multi-arch) and the `vpc-cni`, `kube-proxy`, `coredns` and `eks-pod-identity-agent` add-ons. The public API endpoint only accepts `caller_cidr`; the private endpoint is on.
- A security group for the internal ALB (HTTP from the VPC only) and a rule that lets it reach the Pods on port 80.
- EKS Pod Identity roles: ACK elbv2 (blue), ACK sqs (blue, green), LBC (blue, green). Write actions are limited to resources named `<prefix>-*`, and the LBC role can only describe and register or deregister targets.

`setup-addons.sh` (Helm, after apply): ACK elbv2-controller on blue, ACK sqs-controller on both, LBC on both. The test scripts create the ALB, Listener and TargetGroup with ACK on blue (`scheme: internal`), and the SQS queues. Test D also creates and deletes a second TargetGroup `<prefix>-tg-d3` through ACK (no listener).

Two scripts make AWS writes with your own credentials, not through a controller:

- `run-test-e.sh` registers `10.70.31.250:80` to `<prefix>-tg` (`aws elbv2 register-targets`) and deregisters it at the end, even on an error or Ctrl-C.
- `run-test-d.sh` puts `10.70.31.251:80` into the `spec.targets` of `<prefix>-tg-d3`; any registration is made by ACK's role.

Both IPs sit near the top of private subnet 0 (`10.70.16.0/20`, AZ `a`) and are not Pods. They are set in `lib/common.sh` (`EXT_IP`, `D3_IP`), and the scripts stop if a network interface in the VPC already holds one of them. Your credentials need `elasticloadbalancing:RegisterTargets` and `DeregisterTargets` on `<prefix>-tg`, and `ec2:DescribeNetworkInterfaces`.

All resources are tagged `Project = <prefix>-test`. The default prefix is `ackifd`.

## Versions

| Component | Version | Source |
|-----------|---------|--------|
| ACK elbv2-controller | 1.11.0 (chart `oci://public.ecr.aws/aws-controllers-k8s/elbv2-chart`) | [7bd6ec2](https://github.com/aws-controllers-k8s/elbv2-controller/tree/7bd6ec229387599798c1b02e2cf186464a8d2890), [go.mod](https://github.com/aws-controllers-k8s/elbv2-controller/blob/7bd6ec229387599798c1b02e2cf186464a8d2890/go.mod), [helm/values.yaml `featureGates`](https://github.com/aws-controllers-k8s/elbv2-controller/blob/7bd6ec229387599798c1b02e2cf186464a8d2890/helm/values.yaml) |
| ACK sqs-controller | 1.10.0 (chart `oci://public.ecr.aws/aws-controllers-k8s/sqs-chart`) | [3a05c88](https://github.com/aws-controllers-k8s/sqs-controller/tree/3a05c88b64da670a1a8aaea33148279da43fbade), [go.mod](https://github.com/aws-controllers-k8s/sqs-controller/blob/3a05c88b64da670a1a8aaea33148279da43fbade/go.mod), [helm/values.yaml `featureGates`](https://github.com/aws-controllers-k8s/sqs-controller/blob/3a05c88b64da670a1a8aaea33148279da43fbade/helm/values.yaml) |
| ACK runtime (in both controllers) | v0.68.0 | [72e623a](https://github.com/aws-controllers-k8s/runtime/tree/72e623ac0503426a85efeac86cb36bc9e179ee87), [features.go](https://github.com/aws-controllers-k8s/runtime/blob/72e623ac0503426a85efeac86cb36bc9e179ee87/pkg/featuregate/features.go) |
| AWS Load Balancer Controller | v3.7.0 (chart 3.7.0, `https://aws.github.io/eks-charts`) | [a440fb6](https://github.com/kubernetes-sigs/aws-load-balancer-controller/tree/a440fb69c1da8846fe6a2b338c0ef7c733829039), [multicluster_manager.go](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/a440fb69c1da8846fe6a2b338c0ef7c733829039/pkg/targetgroupbinding/multicluster_manager.go) |
| nginx | `public.ecr.aws/nginx/nginx:1.29` | |

These are the intended versions. Each run records the versions actually in use (EKS, node AMI, add-ons, Helm releases, controller and nginx image digests, local CLIs) in `results/<run>/versions.txt`, and `setup-addons.sh` does the same in `results/setup-<UTC time>/versions.txt`.

The gate is the Helm value `featureGates.IgnoreFieldDrift`. The chart renders it into `--feature-gates` (default `false`). Changing it restarts the controller, and the restart reconciles every CR. The scripts take that into account.

## Prerequisites

- Terraform >= 1.6, AWS CLI v2, kubectl, Helm 3.8+ (OCI charts), jq, perl, openssl
- An AWS account where you may create these resources. They are billable: two EKS clusters, two EC2 nodes, a NAT gateway, a public IPv4 address, an ALB while tests D, E and E5 run. Destroy everything when you are done.

Credentials come from the standard AWS environment (`AWS_PROFILE` or any other method the AWS CLI and Terraform support). The scripts use `AWS_REGION`, then `AWS_DEFAULT_REGION`, default `ap-northeast-2`. Terraform uses the `region` variable, same default. If you change the Region, set both.

## Steps

```bash
export AWS_PROFILE=<your profile> AWS_REGION=ap-northeast-2
export TF_VAR_caller_cidr="$(curl -s https://checkip.amazonaws.com)/32"

# 1. Plan and apply
terraform init
terraform plan -out=ackifd.tfplan
terraform apply ackifd.tfplan

# 2. Kubeconfig (./.kubeconfig, contexts ackifd-blue / ackifd-green) and add-ons
./setup-addons.sh
export KUBECONFIG=$PWD/.kubeconfig

# 3. Tests, in this order (E reuses the ALB and TargetGroup that D creates)
./run-test-d.sh
./run-test-e.sh
./run-test-e5.sh
./run-test-a.sh
./run-test-b.sh
```

Each script deletes its own test namespaces when it ends, even on an error or Ctrl-C. The ACK ALB, Listener and TargetGroup in namespace `platform` stay until `cleanup.sh`.

Each script ends by waiting `CT_WAIT` seconds (default 900) for CloudTrail Event history and then saves the matching events. `CT_WAIT=0` skips the wait, and the CloudTrail files may then be incomplete. Each script prints its expected runtime at the start.

| Script | Expected runtime with the defaults, plus `CT_WAIT` |
|--------|-------------------------------------|
| `run-test-d.sh` | about 23 min (10 of them the D1a recovery watch) |
| `run-test-e.sh` | about 73 min (E1a waits `LBC_CACHE_WAIT` 3 times, E6 once more) |
| `run-test-e5.sh` | about 26 min |
| `run-test-a.sh` | about 4 min, then up to `CT_WAIT` for blue's DeleteQueue |
| `run-test-b.sh` | about 7 min |

| Knob | Default | Used by | What it sets |
|------|---------|---------|--------------|
| `CT_WAIT` | 900 | all | Seconds to wait for CloudTrail before saving events |
| `SERIES_INTERVAL` | 5 | D, E, E5 | Seconds between target health samples |
| `B_WAIT` | 120 | B | Test B observation window |
| `D_RECOVERY_WAIT` | 600 | D | Seconds after D1a's removal to watch for LBC to register the Pod IPs again |
| `D3_WAIT` | 120 | D | Seconds to wait for ACK to register the D3 target |
| `LBC_CACHE_WAIT` | 330 | E | Seconds to wait so the LBC targets cache (5 min per TG) has expired |
| `E_CYCLES` | 3 | E | Cycles in E1a and E1b; each cycle starts one reconcile on blue and one on green |
| `OBSERVE_WAIT` | 60 | E | Seconds to watch, after each scale, for the other cluster's IPs to leave |
| `E5_STEP_WAIT` | 30 | E5 | Pause after creating green's TGB and after each blue scale-down |
| `E5_HEALTHY_WAIT` | 180 | E5 | Upper bound on waiting for green's new targets to turn healthy |
| `E5_SETTLE` | 60 | E5 | Watch after deleting blue's TGB |

### Why test E waits or restarts LBC

LBC v3.7.0 keeps each target group's targets in a cache for 5 minutes ([targets_manager.go](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/a440fb69c1da8846fe6a2b338c0ef7c733829039/pkg/targetgroupbinding/targets_manager.go), `defaultTargetsCacheTTL`). Until the entry expires, a reconcile reads AWS again only for the cached targets that are not healthy, so it does not see targets another cluster added after the cache was filled. TGB deletion (`cleanupTargets`) uses the same cached list. A restarted LBC starts with an empty cache, and it does not reconcile a TGB on start because the checkpoint annotation still matches; the scripts scale the Deployment to start a reconcile. LBC's own resync (`--sync-period`) is 10 hours.

## Evidence

Each run writes to `results/test-<id>-<UTC time>/` (gitignored):

- `console.txt`, `timeline.txt`, `summary.txt`
- `target-health-series.txt`: one line per sample, `<owner>:<ip>:<port>:<state>` per target, owner `blue`, `green`, `ext` (the external IP) or `other` (D, E)
- `e1-triggers.txt` (E): one line per scale in E1, E1a and E1b: whether the other cluster's IPs were removed, after how many seconds, and whether the scaled cluster's own Pods were all registered
- `e3i-targets-*.txt`, `e3ii-targets-*.txt` (E): targets by owner before a TGB delete and the ones it removed
- `e5-<order>-series.txt` (E5): per sample, the ready Pod IPs of both clusters and every target with its state; `e5-<order>-gaps.txt`: samples with no healthy or no registered Pod target, the longest such gap, and every Pod missing from the TG for more than one sample
- `d3-tg-cr.yaml`, `d3-target-health.json` (D)
- CR and TGB YAML or JSON before and after each step, `describe-target-*` output, LBC `aws-lbc-targets-*` ConfigMaps (E)
- controller logs (`logs-<cluster>-<controller>.txt`), captured before every controller restart
- `cloudtrail-<event>.jsonl`: event time, name, caller role name, readOnly, error and request parameters

Everything goes through `lib/mask.pl` before it is written. Account IDs, ARNs (type and test names kept), resource IDs, IPs, access keys and endpoint hostnames are masked. Within one run, a value always maps to the same token (for example `<ip:3fa2c1>`), so the time series still shows which IP came and went. The per-run salt is not saved. Write the dated summary for the post to `validation/YYYY-MM-DD.md` from `validation/TEMPLATE.md`.

## Not in the code yet

- **C, a full blue-green handover:** green prepares read-only CRs (`adopt-or-create`, plus `ignore-field-drift` where an outside owner manages a field) for the Queue and the TargetGroup, blue freezes (read-only), green drops read-only, blue is deleted with `deletion-policy: retain`. It would measure the unmanaged window, show the diff logs and check that undoing the annotations rolls back. It needs ACK elbv2-controller on green as well.
- **F, EKS managed ACK capability:** a capability on each cluster instead of self-managed ACK. It would check whether the `eks:eks-capability-arn` tag changes when green takes over, compare an IAM condition on the capability ARN with one on the namespace tag, and check that read-only and `ignore-field-drift` work on the managed capability. It costs more.

## Cleanup

```bash
./destroy.sh
```

`destroy.sh` runs `cleanup.sh` first. That script deletes the test namespaces, then the ACK Listener, TargetGroups (`tg`, and `tg-d3` if test D stopped before deleting it) and LoadBalancer, while the controllers still run. An external target test E left behind goes with `<prefix>-tg`. It waits until no ALB network interface is left. It stops before Terraform if an ALB, target group or queue with the prefix remains. Then Terraform destroys the stack and asks for confirmation.

If the clusters are already gone, `cleanup.sh` cannot run, so run `terraform destroy` directly.
