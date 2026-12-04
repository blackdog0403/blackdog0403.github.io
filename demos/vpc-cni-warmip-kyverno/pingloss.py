#!/usr/bin/env python3
"""Count lost pings in the ping-client Pods (k8s/pingpods.sh).

Usage: pingloss.py <label> <same-ip> <cross-ip>
Only replies from each client's own target count (DUP lines are skipped).
Writes results/<label>.txt.
"""
import os, re, subprocess, sys

RESULTS = os.environ.get("RESULTS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
if len(sys.argv) != 4:
    raise SystemExit("usage: pingloss.py <label> <same-ip> <cross-ip>")
label, same, cross = sys.argv[1:4]
out = [f"### {label}", ""]
for c, ip in (("same", same), ("cross", cross)):
    log = subprocess.run(["kubectl", "--context", "warmip-tunnel", "-n", "warmip-test", "logs", f"ping-client-{c}"],
                         capture_output=True, text=True).stdout
    seqs = [int(m.group(1)) for line in log.splitlines()
            if f"from {ip}:" in line and "DUP" not in line and (m := re.search(r"seq=(\d+)", line))]
    gaps = [(a, b) for a, b in zip(seqs, seqs[1:]) if b != a + 1]
    lost = sum(b - a - 1 for a, b in gaps)
    out.append(f"- {c} ({ip}): seq {seqs[0] if seqs else '-'}..{seqs[-1] if seqs else '-'}, "
               f"{len(seqs)} replies, {lost} missing sequence numbers, {len(gaps)} gaps {gaps[:5]}")
    summary = [l for l in log.splitlines() if "transmitted" in l or "loss" in l]
    out += [f"  - {s}" for s in summary]
text = "\n".join(out) + "\n"
os.makedirs(RESULTS, exist_ok=True)
with open(os.path.join(RESULTS, f"{label}.txt"), "w") as f:
    f.write(text)
print(text)
