# Transit Gateway security group referencing with security groups for Pods

Test code for the post [Transit Gateway security group referencing works with security groups for Pods](https://blackdog0403.github.io/networking/tgw-sg-referencing-pods/).

The question: can a security group rule in VPC B use an EKS Pod security group from VPC A as its source, when the two VPCs are connected by a Transit Gateway (TGW) with security group referencing turned on?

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

**Cost**: the EKS control plane, NAT gateway, TGW attachments, two instances and CloudWatch Logs are billed while they exist, and so is the Network Firewall endpoint if you add it. Check current pricing for your Region, and destroy everything when you are done.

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

The default Region is `ap-northeast-2`. The code uses Availability Zones `a` and `c` of the Region.

## Steps

Run every command from this folder.

### 1. Create the environment

```bash
terraform init
terraform apply
```

This creates the setup for tests 1 to 3: strict mode, `EXTERNALSNAT=true`.

### 2. Open the tunnel to the EKS API (separate terminal)

```bash
./tunnel.sh
```

Leave it running. It adds a kubeconfig context `sgref-tunnel` that points to `https://127.0.0.1:8445`. Set `PORT` to use another port.

### 3. Run tests 1 to 3

```bash
./run-tests.sh
```

Expected output:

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

Expected output:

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

Expected output:

```text
== <time> NFW test: sg-db allows sg-pod only, path via NFW endpoint
NFW test: FAIL (timeout)
```

This apply also puts the VPC CNI back in strict mode, because `fallback_mode` returns to its default `false`. Don't set `fallback_mode` and `nfw_enabled` in the same apply. The script recreates the Pod, then also prints the firewall's own flow log entries for the target.

### Reading the results

Each probe prints one of `OK (HTTP 200)`, `FAIL (timeout)`, `FAIL (exec error)` or `FAIL (HTTP <code>)`. In the Flow Logs part of the result file, check `srcaddr`:

- **Pod IP**: the traffic left the Pod's branch ENI without SNAT (tests 1 to 3 and the NFW test).
- **Node IP**: the traffic was SNATed to the node (test 4).

## Clean up

1. Stop `tunnel.sh` with Ctrl-C.
2. Destroy everything:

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

**A script stops with "still has more than one pod after 180s".** The old Pod did not go away after the restart. Check with `kubectl --context sgref-tunnel -n sgref get pods`, then run the script again.
