#!/usr/bin/env python3
"""Start latency when <count> SGPP Pods start at once on the test nodes.

Usage: sgpp-scale.py <label> <count>

Deletes Deployment "sgpp" in namespace sgpp-scale, then waits until the
cluster has no branch ENI left and at least MIN_GAP seconds (default 90,
longer than the 60 s branch ENI cooldown) have passed since the deletion, so
the previous run's cooldown never leaks into this one. Creates the Deployment
again with 0 replicas (pause, label sgpp=true so SecurityGroupPolicy "sgpp"
matches, spread evenly over the NodePool "sgpp" nodes), scales it to <count>
in one step and waits until the rollout is complete.

Writes results/<label>/: pods.csv (per Pod: creation, first time the
vpc.amazonaws.com/pod-eni annotation was seen, Ready, node, branch ENI),
branch-enis.csv (every 10 s), summary.txt, run.json (UTC window for
cloudtrail.py), pods.json, events.json and versions.txt. Environment: see
sgpplib.py.
"""
import sys, time

from sgpplib import (DEPLOY, K, EniPoller, PodWatch, TIMEOUT, apply_deployment, finish, require_nodes, run,
                     tf_output, wait_branch_enis, wait_no_pods, wait_rollout)

if len(sys.argv) != 3:
    raise SystemExit("usage: sgpp-scale.py <label> <count>")
label, count = sys.argv[1], int(sys.argv[2])
cluster = tf_output("cluster_name")
nodes = require_nodes()

print(f"== {label}: SGPP Pods 0 -> {count} in one step on {len(nodes)} nodes", flush=True)
run(K + ["delete", "deploy", DEPLOY, "--ignore-not-found", "--wait=true"])
wait_no_pods()
if not wait_branch_enis(cluster, 0, since=time.time()):
    raise SystemExit("branch ENIs of the previous run still there after 15 min")
apply_deployment(0)
watch, enis = PodWatch(), EniPoller(cluster)
time.sleep(3)  # the watch has listed before the first Pod exists
start = time.time()
run(K + ["scale", f"deploy/{DEPLOY}", f"--replicas={count}"])
done = wait_rollout(start + TIMEOUT)
end = time.time()
watch.stop()
enis.stop()
finish(label, "scale", count, cluster, nodes, start, end, watch, enis, done,
       [f"SGPP Pods 0 -> {count} in one step on {len(nodes)} nodes"])
