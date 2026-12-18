#!/usr/bin/env python3
"""Copies results/<label> to results-masked/<label> with account IDs and AWS
resource IDs (any <prefix>-<17 hex>, plus the 8-hex eni- / eni-attach- /
trunk-assoc- / sg- / vpc- / subnet- / i- / ami- form) replaced by placeholders.

Usage: mask.py [<label> ...]   (no label: every run in results/)

RESULTS picks another results folder; its copy goes to <RESULTS>-masked, e.g.
RESULTS=results-raised-limits writes results-raised-limits-masked/.
The same real ID always gets the same placeholder (account-1, eni-masked-0001,
...), across runs, folders and calls: the mapping is kept in
results/mask-map.json, which holds the real IDs and is never copied. Every
12-digit number not inside a longer word (such as a hex container ID) is
treated as an account ID.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.environ.get("RESULTS") or os.path.join(HERE, "results"))
MASKED = RESULTS + "-masked"
MAP = os.path.join(HERE, "results", "mask-map.json")
ACCOUNT = re.compile(r"(?<![0-9A-Za-z])\d{12}(?![0-9A-Za-z])")
# Any <prefix>-<17 hex> ID (eni-perm-, tgw-attach-, ...), and the short 8-hex form for known prefixes.
RESOURCE = re.compile(
    r"\b([a-z]+(?:-[a-z]+)*)-[0-9a-f]{17}\b"
    r"|\b(eni-attach|trunk-assoc|eni|sg|vpc|subnet|i|ami)-[0-9a-f]{8}\b")

mapping = {}
if os.path.exists(MAP):
    with open(MAP) as fh:
        mapping = json.load(fh)


def placeholder(kind, real):
    seen = mapping.setdefault(kind, {})
    if real not in seen:
        n = len(seen) + 1
        seen[real] = f"account-{n}" if kind == "account" else f"{kind}-masked-{n:04d}"
    return seen[real]


def mask(text):
    text = RESOURCE.sub(lambda m: placeholder(m.group(1) or m.group(2), m.group(0)), text)
    return ACCOUNT.sub(lambda m: placeholder("account", m.group(0)), text)


labels = sys.argv[1:] or sorted(d for d in os.listdir(RESULTS) if os.path.isdir(os.path.join(RESULTS, d)))
for label in labels:
    src = os.path.join(RESULTS, label)
    if not os.path.isdir(src):
        raise SystemExit(f"{src} not found")
    for root, _, files in os.walk(src):
        dst = os.path.join(MASKED, label, os.path.relpath(root, src))
        os.makedirs(dst, exist_ok=True)
        for name in files:
            with open(os.path.join(root, name), encoding="utf-8", errors="surrogateescape") as f:
                text = f.read()
            with open(os.path.join(dst, name), "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write(mask(text))
    print(f"{src} -> {os.path.join(MASKED, label)}")
os.makedirs(os.path.dirname(MAP), exist_ok=True)
with open(MAP, "w") as f:
    json.dump(mapping, f, indent=2)
