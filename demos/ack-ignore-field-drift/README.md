# ACK ignore-field-drift: splitting one target group between ACK and LBC

Test code for the post on ACK `ignore-field-drift`. A platform team creates an internal ALB, Listener and TargetGroup with AWS Controllers for Kubernetes (ACK). An app platform team attaches Pod IPs to the same TargetGroup with an AWS Load Balancer Controller (LBC) `TargetGroupBinding` (TGB). The tests show who removes whose targets, how `services.k8s.aws/ignore-field-drift` stops it, and how read-only and adoption behave.

| Test | Script | What it changes | What it proves |
|------|--------|-----------------|----------------|
| D | `run-test-d.sh` | TG CR spec and ACK controller restarts on blue, with and without `ignore-field-drift: spec.targets` | Without ignore, ACK deregisters the Pod IPs LBC registered. With ignore, the Pod IPs stay and the health check change still applies |
| E | `run-test-e.sh` | `multiClusterTargetGroup` on blue and green TGBs for the same TG; deletes a TGB | Two LBCs with `false` keep removing each other's IPs; `true` lets them coexist; deleting a `false` TGB removes the other cluster's IPs |
| A | `run-test-a.sh` | Two read-only Queue CRs on green for a queue blue created | `adopt` + read-only adds a finalizer and `adopted`, and overwrites spec with AWS values. `adopt-or-create` + read-only keeps spec and only logs the diff. Green's role makes no AWS write |
| B | `run-test-b.sh` | Removes only the read-only annotation, with the IgnoreFieldDrift gate off, then on | Gate off: the annotation change alone does not reconcile, a spec change does. Gate on: the annotation change reconciles at once |

```text
D  ACK TG CR (blue) ──spec change / restart──> ACK reconciles ──> DeregisterTargets(Pod IPs)
   + ignore spec.targets ──same changes──────> ACK reconciles ──> ModifyTargetGroup only, Pod IPs stay

E  blue LBC (false) ─register blue IPs─┐
                                       ├─ same TG ─> each reconcile removes the other cluster's IPs
   green LBC (false) ─register green IPs┘
   both true ─> each removes only IPs in its own aws-lbc-targets-* ConfigMap ─> both stay
   delete a false TGB ─> cleanup deregisters every target in the TG

A  blue Queue CR ──CreateQueue──> SQS queue (VisibilityTimeout 30)
   green adopt + RO (45)           ─read─> finalizer, adopted=true, spec becomes 30
   green adopt-or-create + RO (45) ─read─> no finalizer, spec stays 45, "read-only - skipping update"

B  green adopt-or-create + RO (40), remove RO
   gate off ─> no reconcile (AWS stays 30) ─> spec change ─> AWS 41
   gate on  ─> reconcile at once ───────────────────────────> AWS 40
```

Each script prints `RESULT <check>: PASS|FAIL - <what>` and a summary at the end. Test E runs its steps in the order E1, E4, E2, E3, so each step starts from the state the last one left.

## What it creates

Terraform (`main.tf`, `iam.tf`):

- One VPC (`10.70.0.0/16`) in AZs `a` and `c`: public and private subnets, one NAT gateway.
- EKS clusters `<prefix>-blue` and `<prefix>-green` (Kubernetes 1.37), each with one `t4g.medium` node (Graviton; all images used are multi-arch) and the `vpc-cni`, `kube-proxy`, `coredns` and `eks-pod-identity-agent` add-ons. The public API endpoint only accepts `caller_cidr`; the private endpoint is on.
- A security group for the internal ALB (HTTP from the VPC only) and a rule that lets it reach the Pods on port 80.
- EKS Pod Identity roles: ACK elbv2 (blue), ACK sqs (blue, green), LBC (blue, green). Write actions are limited to resources named `<prefix>-*`, and the LBC role can only describe and register or deregister targets.

`setup-addons.sh` (Helm, after apply): ACK elbv2-controller on blue, ACK sqs-controller on both, LBC on both. The test scripts create the ALB, Listener and TargetGroup with ACK on blue (`scheme: internal`), and the SQS queues.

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
- An AWS account where you may create these resources. They are billable: two EKS clusters, two EC2 nodes, a NAT gateway, a public IPv4 address, an ALB while tests D and E run. Destroy everything when you are done.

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
./run-test-a.sh
./run-test-b.sh
```

Each script deletes its own test namespaces when it ends, even on an error or Ctrl-C. The ACK ALB, Listener and TargetGroup in namespace `platform` stay until `cleanup.sh`.

Each script ends by waiting `CT_WAIT` seconds (default 900) for CloudTrail Event history and then saves the matching events. `CT_WAIT=0` skips the wait, and the CloudTrail files may then be incomplete. Other knobs: `SERIES_INTERVAL` (target health sample interval, default 5s) and `B_WAIT` (test B observation window, default 120s).

## Evidence

Each run writes to `results/test-<id>-<UTC time>/` (gitignored):

- `console.txt`, `timeline.txt`, `summary.txt`
- `target-health-series.txt`: one line per sample, `<cluster>:<ip>:<port>:<state>` per target (D, E)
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

`destroy.sh` runs `cleanup.sh` first. That script deletes the test namespaces, then the ACK Listener, TargetGroup and LoadBalancer, while the controllers still run. It waits until no ALB network interface is left. It stops before Terraform if an ALB, target group or queue with the prefix remains. Then Terraform destroys the stack and asks for confirmation.

If the clusters are already gone, `cleanup.sh` cannot run, so run `terraform destroy` directly.
