#!/usr/bin/env python3
"""Build anonymised A/B bundles for the blind judge panel, and tally the verdicts.

    make_bundles.py build <iteration-dir> <out-dir> [--seed N]
    make_bundles.py tally <out-dir>

`build` pairs each eval's with_skill and without_skill triage (the newest .md in each run folder
that is not the source, the context file or a coverage ledger), shuffles the order per eval with
a seeded RNG, and writes <eval>.txt bundles plus unblinding-map.json. Judges see the source, the
task and two outputs labelled A and B, never which is which, and are not told one is a baseline.

`tally` reads <eval>.<lane>.md answers (first line `VERDICT: A` or `VERDICT: B`), unblinds them,
and prints per-eval and overall wins.
"""
import json
import random
import re
import sys
from pathlib import Path

QUESTION = """You are judging two triages of the same feedback document about a design mock.
The person who gave the feedback will send the triage to the engineer who builds the mock.
A good triage: (1) keeps every change the person actually asked for, stated so the builder can act
on it; (2) separates the person's own points from points an AI reviewer added; (3) keeps pixel-level
polish and demo-data nitpicks out of the list of changes to make; (4) raises the few questions only
the builder can decide; (5) drops nothing silently: everything not kept is accounted for with a reason;
(6) is short.

Answer on the first line with exactly `VERDICT: A` or `VERDICT: B`, then one paragraph of reasons."""


def pick(run: Path) -> Path | None:
    skip = re.compile(r"(coverage|context)\.md$|^(tallow|harbour|quill|ledgerly)-feedback\.md$")
    cands = [p for p in run.glob("*.md") if not skip.search(p.name)]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def build(it: Path, out: Path, seed: int) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    evals = json.loads((it.parent.parent / "evals.json").read_text())["evals"]
    by_name = {e["name"]: e for e in evals}
    mapping = {}
    for d in sorted(p for p in it.iterdir() if p.is_dir()):
        e = by_name.get(d.name)
        if not e or e.get("note", "").startswith("Contaminated"):
            continue
        ws, wo = pick(d / "with_skill"), pick(d / "without_skill")
        if not ws or not wo:
            print(f"skip {d.name}: missing output"); continue
        sources = "\n\n".join(f"--- {p.name} ---\n{p.read_text()}" for p in sorted((d / "with_skill").glob("*.md"))
                              if re.search(r"-feedback\.md$|-context\.md$", p.name))
        order = ["with_skill", "without_skill"]
        rng.shuffle(order)
        texts = {"with_skill": ws.read_text(), "without_skill": wo.read_text()}
        task = e["prompt"].replace("{FIX}/", "")
        bundle = (f"{QUESTION}\n\n## The task the person gave\n\n{task}\n\n## The source\n\n{sources}\n\n"
                  f"## Triage A\n\n{texts[order[0]]}\n\n## Triage B\n\n{texts[order[1]]}\n")
        (out / f"{d.name}.txt").write_text(bundle)
        mapping[d.name] = {"A": order[0], "B": order[1]}
    (out / "unblinding-map.json").write_text(json.dumps(mapping, indent=2) + "\n")
    print(f"{len(mapping)} bundles in {out}")
    return 0


def tally(out: Path) -> int:
    mapping = json.loads((out / "unblinding-map.json").read_text())
    wins = {"with_skill": 0, "without_skill": 0}
    for name, m in mapping.items():
        row = []
        for ans in sorted(out.glob(f"{name}.*.md")):
            lane = ans.name[len(name) + 1:-3]
            first = ans.read_text().strip().splitlines()[0] if ans.read_text().strip() else ""
            v = re.search(r"VERDICT:\s*([AB])", first)
            if not v:
                row.append(f"{lane}=?"); continue
            side = m[v.group(1)]
            wins[side] += 1
            row.append(f"{lane}={'skill' if side == 'with_skill' else 'baseline'}")
        print(f"{name}: " + ", ".join(row))
    print(f"overall: skill {wins['with_skill']}, baseline {wins['without_skill']}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["build"] and len(a) >= 3:
        seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 20261203
        sys.exit(build(Path(a[1]), Path(a[2]), seed))
    if a[:1] == ["tally"] and len(a) == 2:
        sys.exit(tally(Path(a[1])))
    print(__doc__); sys.exit(2)
