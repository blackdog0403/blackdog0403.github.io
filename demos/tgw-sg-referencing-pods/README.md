# Transit Gateway security group referencing with security groups for Pods

Test code for the post [Transit Gateway security group referencing works with security groups for Pods](https://blackdog0403.github.io/networking/tgw-sg-referencing-pods/).

The question: can a security group rule in VPC B use an EKS Pod security group from VPC A as its source, when the two VPCs are connected by a Transit Gateway (TGW) with security group referencing turned on?

## Quick start

All commands run from this folder. Each step is explained in [Steps](#steps).

```bash
export AWS_PROFILE=<your profile> AWS_REGION=ap-northeast-2
export TF_VAR_region=$AWS_REGION

terraform init && terraform apply                       # 1. create (about 11 min)
./tunnel.sh                                             # 2. in a second terminal, leave it running
./run-tests.sh                                          # 3. tests 1-3
terraform apply -var fallback_mode=true && ./run-test4.sh  # 4. test 4
terraform apply -var nfw_enabled=true && ./run-test-nfw.sh # 5. NFW test
terraform destroy                                       # clean up (stop tunnel.sh first)
```

## Read this first

- **It costs money while it runs.** The EKS control plane, NAT gateway, TGW attachments, two instances and CloudWatch Logs are billed while they exist, and so is the Network Firewall endpoint after step 5. Run `terraform destroy` as soon as you are done.
- **Run the steps in order, one at a time.** Each step changes the shared environment. Don't run two scripts at the same time.
- **Use one test option per apply.** Step 4 sets `fallback_mode=true`. Step 5 sets `nfw_enabled=true`, which also turns `fallback_mode` back to `false`. Never set both in the same apply.
- **The scripts change AWS resources for a short time and undo it on exit.** `run-tests.sh` turns referencing off on the VPC A attachment, and `run-test4.sh` adds a temporary `sg-db` rule. Stop a script with Ctrl-C if you need to, not with `kill -9`, or the change stays (see [If something goes wrong](#if-something-goes-wrong)).
- **Keep `tunnel.sh` running** in its own terminal for steps 3 to 5. The scripts reach the private EKS API through it.
- **Mask the result files before you share them.** Files in `results/` contain real resource IDs (ENI, security group and rule IDs).
- **Region and Availability Zones:** the code uses zones `a` and `c` of the Region, `m5.large` for the node and `t4g.nano` for the target. Pick a Region that has all of them.

## The tests

| Test (name in the post) | Script | What it changes | Expected result |
|---|---|---|---|
| Test 1 · Pod with sg-pod | `run-tests.sh` | Nothing. A Pod with the Pod security group `sg-pod` calls the target | HTTP 200 |
| Test 2 · Pod without a Pod SG | `run-tests.sh` | The caller is a Pod without a `SecurityGroupPolicy` | Timeout |
| Test 3 · Referencing turned off / back on | `run-tests.sh` | Referencing is turned off on the VPC A attachment, then on again | Timeout, then HTTP 200 |
| Test 4a · Standard mode, sg-pod rule only | `run-test4.sh` | VPC CNI in standard mode with `EXTERNALSNAT=false` | Timeout |
| Test 4b · Standard mode, node SG rule added | `run-test4.sh` | A temporary `sg-db` rule for the node security group is added | HTTP 200 for both Pods |
| NFW test · NFW endpoint path inside the VPC | `run-test-nfw.sh` | Back to strict mode, with a Network Firewall endpoint in VPC A on the path | Timeout |

Each script saves its output, plus the VPC B Flow Logs for port 8080, to `results/<time>.txt`.

## What it creates

| Where | What |
|---|---|
| VPC A `10.50.0.0/16` | EKS cluster (Kubernetes 1.35, private API endpoint only), one `m5.large` managed node, VPC CNI add-on with `ENABLE_POD_ENI=true`, a NAT gateway for image pulls and SSM |
| VPC B `10.60.0.0/16` | One `t4g.nano` serving HTTP on port 8080, and VPC Flow Logs to CloudWatch Logs (1-day retention) |
| Between them | A TGW with security group referencing on, and one attachment per VPC |
| Security groups | `sg-pod` (the Pod security group) and `sg-db` (the target, inbound 8080 from `sg-pod` only) |
| Only with `nfw_enabled = true` | AWS Network Firewall in a new subnet `10.50.101.0/28` with no rules (passes everything), routes through its endpoint in both directions, and a firewall flow log (1-day retention) |

- Every resource is tagged `Project = tgw-sgref-test`.
- Nothing is reachable from the internet. Instances have no public IP, and the internet gateway exists only for the NAT gateway. You reach the cluster through a Session Manager port forward on the node (`tunnel.sh`).

## Before you start

You need:

- Terraform 1.6 or later
- AWS CLI v2 and the Session Manager plugin
- kubectl
- an AWS account where you can create these resources

Set your credentials and Region in the shell you run everything from:

```bash
export AWS_PROFILE=<your profile>          # or any other credential method the AWS CLI supports
export AWS_REGION=ap-northeast-2           # the scripts read this
export TF_VAR_region=$AWS_REGION           # Terraform reads this
```

The default Region is `ap-northeast-2`.

## Steps

### 1. Create the environment

```bash
terraform init
terraform apply
```

- **Takes**: about 11 minutes. The EKS cluster takes about 9 of them.
- **Result**: the setup for tests 1 to 3, in strict mode with `EXTERNALSNAT=true`.

### 2. Open the tunnel to the EKS API

In a second terminal:

```bash
./tunnel.sh
```

Leave it running. It adds a kubeconfig context `sgref-tunnel` that points to `https://127.0.0.1:8445`. Set `PORT` to use another port. Check it with `kubectl --context sgref-tunnel get nodes`.

### 3. Run tests 1 to 3

```bash
./run-tests.sh
```

- **Takes**: about 5 minutes, mostly waiting for the attachment change and the Flow Logs.
- **Shows**: the Pod security group reference works across the TGW, and only because referencing is on.

Expected output (key lines; the real output has more, such as `command terminated with exit code 28` before each timeout):

```text
== <time> test 1 (sg-pod, branch ENI)
test 1: OK (HTTP 200)
== <time> test 2 (no SGPP, node SG)
test 2: FAIL (timeout)
== test 3 (SG referencing disabled on attachment A)
test 3: FAIL (timeout)
== restore
test 1 after re-enable: OK (HTTP 200)
```

The script turns referencing back on when it exits, even after an error or Ctrl-C.

### 4. Run test 4 (standard mode, EXTERNALSNAT=false)

```bash
terraform apply -var fallback_mode=true
./run-test4.sh
```

- **Takes**: under a minute for the apply, about 3 minutes for the script.
- **Shows**: in this mode the traffic leaves with the node IP, so only a node security group rule allows it, and then it allows every Pod on the node.

Expected output (key lines):

```text
== <time> 4a: sg-db allows sg-pod only
4a with-sg: FAIL (timeout)
== <time> 4b: sg-db also allows node SG
4b with-sg: OK (HTTP 200)
4b no-sg: OK (HTTP 200)
```

The script recreates the Pods so they pick up the new mode. It removes the temporary node security group rule when it exits.

### 5. Run the NFW test

```bash
terraform apply -var nfw_enabled=true
./run-test-nfw.sh
```

- **Takes**: about 6 minutes for the apply (the firewall), about 3 minutes for the script.
- **Shows**: with a Network Firewall endpoint inside VPC A on the path, the same `sg-pod` rule no longer allows the Pod.

Expected output (key lines):

```text
== <time> NFW test: sg-db allows sg-pod only, path via NFW endpoint
NFW test: FAIL (timeout)
```

The script recreates the Pod first. Its `aws-node env` lines no longer list `POD_SECURITY_GROUP_ENFORCING_MODE`, because strict mode is the default.

At the end it prints the firewall's own flow log entries for the target, and for this blocked connection that is usually `(none)`. The firewall writes the record only when the flow times out, about 6 minutes after the attempt, while the script waits 120 seconds. To see it later:

```bash
aws logs filter-log-events --region "$AWS_REGION" --log-group-name "$(terraform output -raw nfw_log_group)" \
  --start-time $(( ($(date +%s) - 1800) * 1000 )) --filter-pattern '{ $.event.dest_port = 8080 }' \
  --query 'events[].message' --output text
```

The entry shows the Pod IP as `src_ip`, the target as `dest_ip`, only SYN packets, and `"reason":"timeout"`. That confirms the attempt went through the firewall endpoint.

To go back to the starting setup without the firewall, run `terraform apply` with no `-var`.

### Reading the results

Each probe prints one of `OK (HTTP 200)`, `FAIL (timeout)`, `FAIL (exec error)` or `FAIL (HTTP <code>)`. In the Flow Logs part of the result file, check `srcaddr`:

- **Pod IP**: the traffic left the Pod's branch ENI without SNAT (tests 1 to 3 and the NFW test).
- **Node IP**: the traffic was SNATed to the node (test 4).

Flow Logs can take a few minutes to arrive, so the result file may miss some lines. In one run, test 4 showed only the 4a REJECT line, and the two 4b ACCEPT lines arrived a few minutes later. To query again:

```bash
aws logs filter-log-events --region "$AWS_REGION" --log-group-name "$(terraform output -raw flow_log_group)" \
  --start-time $(( ($(date +%s) - 1800) * 1000 )) --filter-pattern '[iface, src, dst, sport, dport=8080, ...]' \
  --query 'events[].message' --output text
```

## Clean up

1. Stop `tunnel.sh` with Ctrl-C.
2. Destroy everything. With the firewall in place this also takes several minutes.

   ```bash
   terraform destroy
   ```

3. Optionally, remove the `sgref-tunnel` context, cluster and user from your kubeconfig.

## If something goes wrong

**Test 3 left referencing turned off.** This happens only if `run-tests.sh` was killed hard (for example with `kill -9`) before it could restore it. Turn it back on by hand:

```bash
aws ec2 modify-transit-gateway-vpc-attachment --region "${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-northeast-2}}" \
  --transit-gateway-attachment-id "$(terraform output -raw attachment_a_id)" \
  --options SecurityGroupReferencingSupport=enable
```

**Test 4 left the temporary `sg-db` rule.** Same cause. Find the rule whose source is the node security group in `sg-db` (`terraform output -raw db_sg_id`), and delete it in the console or with `aws ec2 revoke-security-group-ingress`.

**A script stops with "still has more than one pod after 180s".** The old Pod did not go away after the restart. Check with `kubectl --context sgref-tunnel -n sgref get pods`, then run the script again.

**kubectl can't connect.** `tunnel.sh` is not running, or it stopped. Start it again in its own terminal.
