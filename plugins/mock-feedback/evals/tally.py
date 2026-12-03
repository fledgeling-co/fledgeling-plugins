#!/usr/bin/env python3
"""Tally grading.json and timing.json across an iteration: pass rate, tokens and time per configuration."""
import json, sys
from pathlib import Path
it = Path(sys.argv[1]); skip = set(sys.argv[2:])
rows, tot = [], {}
for e in sorted(p for p in it.iterdir() if p.is_dir() and p.name != "blind"):
    for c in ("with_skill", "without_skill"):
        g, t = e / c / "grading.json", e / c / "timing.json"
        if not g.exists():
            continue
        ex = json.loads(g.read_text())["expectations"]
        p = sum(1 for x in ex if x["passed"])
        tm = json.loads(t.read_text()) if t.exists() else {}
        rows.append((e.name, c, p, len(ex), tm.get("total_tokens"), tm.get("total_duration_seconds")))
        if e.name not in skip:
            a = tot.setdefault(c, [0, 0, 0, 0, 0]); a[0] += p; a[1] += len(ex); a[2] += tm.get("total_tokens", 0); a[3] += tm.get("total_duration_seconds", 0); a[4] += 1
print("| Eval | Configuration | Passed | Tokens | Seconds |\n| --- | --- | --- | --- | --- |")
for r in rows:
    print(f"| {r[0]}{' (excluded)' if r[0] in skip else ''} | {r[1]} | {r[2]}/{r[3]} | {r[4]:,} | {r[5]:.0f} |")
for c, a in tot.items():
    print(f"\n{c}: {a[0]}/{a[1]} ({100*a[0]/a[1]:.0f}%), mean {a[2]/a[4]:,.0f} tokens, mean {a[3]/a[4]:.0f} s over {a[4]} evals")
