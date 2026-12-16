#!/usr/bin/env python3
"""Copies results/<label> to results-masked/<label> with account IDs and
eni- / sg- / vpc- / subnet- / i- / ami- IDs replaced by placeholders.

Usage: mask.py [<label> ...]   (no label: every run in results/)

The same real ID always gets the same placeholder (account-1, eni-masked-0001,
...), across runs and across calls: the mapping is kept in
results/mask-map.json, which holds the real IDs and stays out of
results-masked/. Every standalone 12-digit number is treated as an account
ID. RESULTS overrides results/.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.environ.get("RESULTS") or os.path.join(HERE, "results"))
MASKED = os.path.join(os.path.dirname(RESULTS), "results-masked")
MAP = os.path.join(RESULTS, "mask-map.json")
ACCOUNT = re.compile(r"(?<!\d)\d{12}(?!\d)")
RESOURCE = re.compile(r"\b(eni|sg|vpc|subnet|i|ami)-(?:[0-9a-f]{17}|[0-9a-f]{8})\b")

mapping = json.load(open(MAP)) if os.path.exists(MAP) else {}


def placeholder(kind, real):
    seen = mapping.setdefault(kind, {})
    if real not in seen:
        n = len(seen) + 1
        seen[real] = f"account-{n}" if kind == "account" else f"{kind}-masked-{n:04d}"
    return seen[real]


def mask(text):
    text = RESOURCE.sub(lambda m: placeholder(m.group(1), m.group(0)), text)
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
with open(MAP, "w") as f:
    json.dump(mapping, f, indent=2)
