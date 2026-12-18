#!/usr/bin/env python3
"""Un-blind the panel's verdicts and tally them per case and per judge family.

Usage: python3 -I score_blind_panel.py BUNDLE_DIR

Reads BUNDLE_DIR/results.tsv (pair, lane, verdict) and BUNDLE_DIR/unblind.json,
and prints a Markdown table: each case with every lane's preferred arm, the
majority, and a per-lane total. NONE means the judge returned no verdict line.
"""
import collections
import json
import os
import sys


def main():
    d = sys.argv[1]
    with open(os.path.join(d, "unblind.json")) as f:
        unblind = json.load(f)
    rows = collections.defaultdict(dict)
    with open(os.path.join(d, "results.tsv")) as f:
        for line in f:
            pair, lane, verdict = line.rstrip("\n").split("\t")
            m = unblind[pair]
            rows[pair][lane] = m[verdict] if verdict in ("A", "B") else verdict.lower()
    lanes = sorted({lane for r in rows.values() for lane in r})
    totals = {lane: collections.Counter() for lane in lanes}
    print("| case | " + " | ".join(lanes) + " | majority |")
    print("|---" * (len(lanes) + 2) + "|")
    overall = collections.Counter()
    for pair in sorted(rows):
        r = rows[pair]
        votes = collections.Counter(v for v in r.values() if v in ("old", "new"))
        top = votes.most_common()
        if top and (len(top) == 1 or top[0][1] > top[1][1]) and top[0][1] * 2 > len(lanes):
            majority = top[0][0]
        else:
            majority = "no majority"
        overall[majority] += 1
        for lane in lanes:
            totals[lane][r.get(lane, "missing")] += 1
        print(f"| {unblind[pair]['case']} | " + " | ".join(r.get(lane, "missing") for lane in lanes) + f" | {majority} |")
    print()
    for lane in lanes:
        print(f"- {lane}: " + ", ".join(f"{k} {v}" for k, v in sorted(totals[lane].items())))
    print("- majority: " + ", ".join(f"{k} {v}" for k, v in sorted(overall.items())))


if __name__ == "__main__":
    main()
