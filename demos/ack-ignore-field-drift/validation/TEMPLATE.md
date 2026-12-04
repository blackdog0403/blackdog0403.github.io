# Validation YYYY-MM-DD

Copy this file to `YYYY-MM-DD.md` and fill it in from `results/` (already masked). Keep account IDs, ARNs and resource IDs out.

## Environment

Take the values from `results/<run>/versions.txt` of the runs listed below; give blue and green separately when they differ.

| Item | Value |
|------|-------|
| Region | ap-northeast-2 |
| Kubernetes / EKS platform version | |
| Node group AMI release version / AMI type / instance type | / AL2023_ARM_64_STANDARD / t4g.medium |
| Nodes | 1 x t4g.medium per cluster |
| EKS add-on vpc-cni | |
| EKS add-on kube-proxy | |
| EKS add-on coredns | |
| EKS add-on eks-pod-identity-agent | |
| ACK elbv2-controller chart / image / imageID / runtime | 1.11.0 / / / v0.68.0 (go.mod at the tag) |
| ACK sqs-controller chart / image / imageID / runtime | 1.10.0 / / / v0.68.0 (go.mod at the tag) |
| AWS Load Balancer Controller chart / app / image / imageID | 3.7.0 / v3.7.0 / / |
| nginx image / imageID | public.ecr.aws/nginx/nginx:1.29 / |
| Terraform / AWS provider (.terraform.lock.hcl) | |
| AWS CLI / kubectl / Helm / jq | |

## Results

| Script | Check | Result | Measured | Evidence file |
|------|-------|--------|----------|---------------|
| run-test-d.sh | D1a spec change without ignore deregisters Pod IPs | | | |
| run-test-d.sh | D1a-recovery LBC does not register the Pod IPs again within D_RECOVERY_WAIT (time or not recovered) | | | |
| run-test-d.sh | D1b controller restart without ignore deregisters Pod IPs | | | |
| run-test-d.sh | D2 restart with ignore keeps Pod IPs | | | |
| run-test-d.sh | D2 healthCheckPath change applied, Pod IPs kept | | | |
| run-test-d.sh | D3 new TG with spec.targets + ignore spec.targets: ACK registers the IP or not (D3_IP) | | | |
| run-test-d.sh | D3-deleted ACK deletes tg-d3 | | | |
| run-test-e.sh | E1-green both false: green's first reconcile removes blue's IPs | | | |
| run-test-e.sh | E1-blue-cached within its cache TTL, blue's reconcile leaves green's IPs | | | |
| run-test-e.sh | E1a after LBC_CACHE_WAIT: removals in N of M reconciles (per cycle in e1-triggers.txt) | | | |
| run-test-e.sh | E1b after an LBC restart: removals in N of M reconciles | | | |
| run-test-e.sh | E6-true-first / E6-true true TGBs leave the external IP | | | |
| run-test-e.sh | E6-false after the cache TTL, a false reconcile removes the external IP | | | |
| run-test-e.sh | E4 false -> true: Initial data population, no deregistration | | | |
| run-test-e.sh | E2 both true: both clusters' IPs stay | | | |
| run-test-e.sh | E3i delete green's false TGB within its cache TTL: blue's IPs stay (removed by owner) | | | |
| run-test-e.sh | E3ii delete green's false TGB with an empty cache: blue's IPs removed too (removed by owner) | | | |
| run-test-e5.sh | E5-right-healthy post order: no sample without a healthy Pod target (max gap) | | | |
| run-test-e5.sh | E5-right-missing post order: no running Pod missing for more than one sample | | | |
| run-test-e5.sh | E5-wrong-gap green created false: samples with no healthy Pod target, max gap | | | |
| run-test-a.sh | adopt + read-only: finalizer, adopted, spec from AWS | | | |
| run-test-a.sh | adopt-or-create + read-only: no finalizer, spec kept, skip log | | | |
| run-test-a.sh | green role write calls in CloudTrail = 0 | | | |
| run-test-b.sh | gate off: annotation-only change does not reconcile | | | |
| run-test-b.sh | gate off: spec change reconciles | | | |
| run-test-b.sh | gate on: annotation-only change reconciles | | | |

## Notes

- Differences from the code reading, and their cause:
- Not tested:
