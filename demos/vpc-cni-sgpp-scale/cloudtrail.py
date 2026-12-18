#!/usr/bin/env python3
"""EC2 calls the VPC Resource Controller made during one run, from CloudTrail.

Usage: cloudtrail.py <label>

Reads results/<label>/run.json and looks up, with the read-only CloudTrail
LookupEvents API, the events below from 5 seconds before the run's start to
its end. CloudTrail delivers events some minutes late, so it
first sleeps until CT_DELAY seconds (default 900) after the run's end. Keeps
only events from the cluster IAM role (terraform output cluster_role_name),
which the VPC Resource Controller uses.

Writes results/<label>/: events.csv (time, name, errorCode, ENI, description),
calls-per-second.csv (per second and API: calls and errors),
cloudtrail-raw.json (the kept events) and cloudtrail.txt (totals, highest
calls per second, error codes, first throttling error, the top callers that
were dropped), and prints
cloudtrail.txt. Several cloudtrail.py processes take turns (lock file), so
together they stay under the LookupEvents limit of 2 requests per second.
"""
import csv, fcntl, json, os, sys, time
from collections import Counter, defaultdict

from sgpplib import AWS, RESULTS, iso, parse_time, run, tf_output

# The controller calls these with the cluster role, so they land in this account's CloudTrail.
# AssociateTrunkInterface and DisassociateTrunkInterface go through its instance client (the account
# EKS runs it in, after CreateNetworkInterfacePermission grants that account INSTANCE-ATTACH), so
# this account's CloudTrail never shows them.
EVENTS = ["CreateNetworkInterface", "CreateNetworkInterfacePermission", "DeleteNetworkInterface"]
# Pod start goes through these two; peak rate and first throttling are taken from them inside the run.
START_PATH = {"CreateNetworkInterface", "CreateNetworkInterfacePermission"}
# The window ends with the run: the next run starts at least MIN_GAP (90 s) later, and a rollout
# run waits for its own branch ENI deletes before it ends.
START_MARGIN, END_MARGIN = 5, 1
CALL_GAP = 0.6  # LookupEvents allows 2 requests per second per account and Region


def lookup(name, start, end):
    events, token = [], None
    while True:
        args = ["aws", "cloudtrail", "lookup-events", *AWS,
                "--lookup-attributes", f"AttributeKey=EventName,AttributeValue={name}",
                "--start-time", iso(start), "--end-time", iso(end), "--max-items", "50", "--page-size", "50"]
        out = json.loads(run(args + (["--starting-token", token] if token else [])))
        events += out.get("Events", [])
        token = out.get("NextToken")
        time.sleep(CALL_GAP)
        if not token:
            return events


def eni_of(d):
    req, resp = d.get("requestParameters") or {}, d.get("responseElements") or {}
    return (req.get("networkInterfaceId") or req.get("branchInterfaceId")
            or (resp.get("networkInterface") or {}).get("networkInterfaceId") or "")


def from_role(d, role):
    ui = d.get("userIdentity") or {}
    issuer = ((ui.get("sessionContext") or {}).get("sessionIssuer") or {}).get("userName")
    return issuer == role or f":assumed-role/{role}/" in (ui.get("arn") or "")


def caller(d):
    ui = d.get("userIdentity") or {}
    return ui.get("arn") or ui.get("invokedBy") or ui.get("type") or "unknown"


def throttled(code):
    return code.endswith("RequestLimitExceeded")


if len(sys.argv) != 2:
    raise SystemExit("usage: cloudtrail.py <label>")
label = sys.argv[1]
out = os.path.join(RESULTS, label)
with open(os.path.join(out, "run.json")) as f:
    meta = json.load(f)
role = tf_output("cluster_role_name")
run_start, run_end = meta["start_epoch"], meta["end_epoch"]
start, end = run_start - START_MARGIN, run_end + END_MARGIN

wait = run_end + float(os.environ.get("CT_DELAY", "900")) - time.time()
if wait > 0:
    print(f"{label}: waiting {wait:.0f} s for CloudTrail to catch up", flush=True)
    time.sleep(wait)

with open(os.path.join(RESULTS, ".cloudtrail.lock"), "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    found = {}
    for name in EVENTS:
        for e in lookup(name, start, end):
            found[e["EventId"]] = json.loads(e["CloudTrailEvent"])

kept = sorted((d for d in found.values() if from_role(d, role)), key=lambda d: (d["eventTime"], d["eventName"]))
dropped = Counter(caller(d) for d in found.values() if not from_role(d, role))
# The description tells branch ENIs (aws-k8s-branch-eni) from other ENIs the cluster role creates.
rows = [{"time": d["eventTime"], "name": d["eventName"], "errorCode": d.get("errorCode", ""), "eni": eni_of(d),
         "description": (d.get("requestParameters") or {}).get("description", "")} for d in kept]
with open(os.path.join(out, "events.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["time", "name", "errorCode", "eni", "description"])
    w.writeheader()
    w.writerows(rows)
with open(os.path.join(out, "cloudtrail-raw.json"), "w") as f:
    json.dump(kept, f)

calls, errors = defaultdict(Counter), defaultdict(Counter)
for r in rows:
    sec = int(parse_time(r["time"]))
    calls[r["name"]][sec] += 1
    if r["errorCode"]:
        errors[r["name"]][sec] += 1
fields = ["time"] + [f"{n}{s}" for n in EVENTS for s in ("", "_errors")]
with open(os.path.join(out, "calls-per-second.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(fields)
    for sec in range(int(start), int(end) + 1):
        w.writerow([iso(sec)[:19] + "Z"] + [c[sec] for n in EVENTS for c in (calls[n], errors[n])])



def in_run(sec):
    # eventTime has 1 s resolution, so the second the run started in counts as inside it.
    return int(run_start) <= sec <= run_end


codes = Counter((r["name"], r["errorCode"]) for r in rows if r["errorCode"])
throttles = Counter(r["name"] for r in rows if throttled(r["errorCode"]))
first = next((r for r in rows if r["name"] in START_PATH and throttled(r["errorCode"])
              and in_run(int(parse_time(r["time"])))), None)
lines = [f"### {label} CloudTrail  ({iso(start)} to {iso(end)}, role {role})", "",
         "| API | calls | errors | throttling errors | most calls in one second during the run |",
         "| --- | --- | --- | --- | --- |"]
lines += [f"| {n} | {sum(calls[n].values())} | {sum(errors[n].values())} | {throttles[n]} | "
          f"{max((c for sec, c in calls[n].items() if in_run(sec)), default=0) if n in START_PATH else '-'} |"
          for n in EVENTS]
lines += ["", "error codes: " + (", ".join(f"{n} {c}: {k}" for (n, c), k in sorted(codes.items())) or "none"),
          "first throttling error during the run (CreateNetworkInterface, CreateNetworkInterfacePermission): "
          + (f"{first['time']} ({first['name']} {first['errorCode']}, "
             f"{max(0.0, parse_time(first['time']) - run_start):.0f} s after start)" if first else "none"),
          f"events from other callers, not kept: {sum(dropped.values())}"]
lines += [f"  {k}  {a}" for a, k in dropped.most_common(5)]
text = "\n".join(lines) + "\n"
with open(os.path.join(out, "cloudtrail.txt"), "w") as f:
    f.write(text)
print(text)
