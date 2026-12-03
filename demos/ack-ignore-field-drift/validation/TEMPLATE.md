# Validation YYYY-MM-DD

Copy this file to `YYYY-MM-DD.md` and fill it in from `results/` (already masked). Keep account IDs, ARNs and resource IDs out.

## Environment

| Item | Value |
|------|-------|
| Region | ap-northeast-2 |
| Kubernetes | |
| ACK elbv2-controller / runtime | 1.11.0 / v0.68.0 |
| ACK sqs-controller / runtime | 1.10.0 / v0.68.0 |
| AWS Load Balancer Controller | v3.7.0 (chart 3.7.0) |
| Nodes | 1 x t4g.medium per cluster |

## Results

| Test | Check | Result | Measured | Evidence file |
|------|-------|--------|----------|---------------|
| D | D1a spec change without ignore deregisters Pod IPs | | | |
| D | D1b controller restart without ignore deregisters Pod IPs | | | |
| D | D2 restart with ignore keeps Pod IPs | | | |
| D | D2 healthCheckPath change applied, Pod IPs kept | | | |
| E | E1 both false: each reconcile removes the other cluster's IPs | | | |
| E | E4 false -> true: Initial data population, no deregistration | | | |
| E | E2 both true: both clusters' IPs stay | | | |
| E | E3 deleting a false TGB removes the other cluster's IPs | | | |
| A | adopt + read-only: finalizer, adopted, spec from AWS | | | |
| A | adopt-or-create + read-only: no finalizer, spec kept, skip log | | | |
| A | green role write calls in CloudTrail = 0 | | | |
| B | gate off: annotation-only change does not reconcile | | | |
| B | gate off: spec change reconciles | | | |
| B | gate on: annotation-only change reconciles | | | |

## Notes

- Differences from the code reading, and their cause:
- Not tested:
