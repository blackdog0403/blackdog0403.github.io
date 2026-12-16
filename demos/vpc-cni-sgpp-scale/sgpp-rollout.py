#!/usr/bin/env python3
"""Start latency when <count> running SGPP Pods are replaced with kubectl rollout restart.

Usage: sgpp-rollout.py <label> <count>

Sets Deployment "sgpp" in namespace sgpp-scale to <count> replicas (creating
it if needed), waits until they are all Ready and the cluster has no more
branch ENIs than <count> (nothing left in cooldown), then runs kubectl
rollout restart with the Deployment defaults (maxSurge 25%, maxUnavailable
25%). With 500 Pods on 10 m6i.4xlarge nodes the surge goes past the 54 branch
ENIs a node can hold, so new Pods wait for the replaced Pods' branch ENIs to
leave the cooldown. After the rollout it keeps counting branch ENIs until they
are back to <count> (at most 10 min), so the DeleteNetworkInterface calls for
the replaced Pods fall inside the run's CloudTrail window.

Writes the same files as sgpp-scale.py for the new Pods, plus old-pods.csv
(replaced Pods, their branch ENI and when their deletion was seen).
"""
import sys, time

from sgpplib import (DEPLOY, K, EniPoller, PodWatch, TIMEOUT, apply_deployment, current_pods, finish, iso,
                     require_nodes, run, tf_output, wait_branch_enis, wait_rollout)

if len(sys.argv) != 3:
    raise SystemExit("usage: sgpp-rollout.py <label> <count>")
label, count = sys.argv[1], int(sys.argv[2])
cluster = tf_output("cluster_name")
nodes = require_nodes()

print(f"== {label}: rollout restart of {count} SGPP Pods on {len(nodes)} nodes", flush=True)
apply_deployment(count)
if not wait_rollout(time.time() + TIMEOUT):
    raise SystemExit(f"{count} SGPP Pods not Ready after {TIMEOUT} s")
if not wait_branch_enis(cluster, count):
    raise SystemExit("branch ENIs still in cooldown after 15 min")
old = {p["metadata"]["name"] for p in current_pods()}
watch, enis = PodWatch(), EniPoller(cluster)
time.sleep(3)  # the watch has listed the old Pods before the restart
start = time.time()
run(K + ["rollout", "restart", f"deploy/{DEPLOY}"])
done = wait_rollout(start + TIMEOUT)
rollout_done = time.time()
drained = wait_branch_enis(cluster, count, timeout=600)
end = time.time()
watch.stop()
enis.stop()
finish(label, "rollout", count, cluster, nodes, start, end, watch, enis, done,
       [f"kubectl rollout restart of {count} SGPP Pods on {len(nodes)} nodes (maxSurge 25%, maxUnavailable 25%)",
        f"rollout total: {rollout_done - start:.1f} s",
        f"branch ENIs back to {count}: {f'{end - start:.1f} s after start' if drained else 'no, after 10 min'}"],
       old=old, extra={"rollout_done": iso(rollout_done)})
