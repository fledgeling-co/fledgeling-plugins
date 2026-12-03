#!/usr/bin/env python3
"""Coverage and shape checks for a mock-feedback triage.

The triage is judged by people, but two of its promises are mechanical, and those are the
two this script checks:

1. Every item in the source feedback ends up somewhere: in a decision, in one of the two
   parts, in the fix-as-we-go paragraph, in "Deliberately left out", merged into another
   item, or marked as context (a line that describes the product rather than asks for a
   change). A triage that quietly drops an item looks finished and is not.
2. The triage has its sections in order, and each Part heading's "(N items)" matches the
   bullets under it, so a count edited in one place and not the other is caught.

Usage:
    coverage.py extract SOURCE.md [-o LEDGER.md]   # number every candidate item in the source
    coverage.py check LEDGER.md TRIAGE.md          # every item disposed, shape and counts right
    coverage.py --self-test                        # proves each check can fail

Exit codes: 0 pass, 1 a check failed, 2 bad usage or unreadable file.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

DISPOSITIONS = ("decision", "human", "ai", "polish", "left-out", "context")
LEDGER_LINE = re.compile(r"^(S\d{3,})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*disposition:\s*(.*)$")
SECTIONS = [
    ("decisions", re.compile(r"^## Decisions\b", re.I)),
    ("part1", re.compile(r"^## Part 1\b.*\((\d+) items?\)", re.I)),
    ("part2", re.compile(r"^## Part 2\b.*\((\d+) items?\)", re.I)),
    ("polish", re.compile(r"^## Fix as we go\b", re.I)),
    ("left", re.compile(r"^## Deliberately left out\b", re.I)),
]


def extract(source: Path) -> list[tuple[str, str]]:
    """Return (section path, text) for every bullet, numbered item and table body row."""
    items: list[tuple[str, str]] = []
    heads: list[str] = []
    sub = ""  # a bold line on its own acts as a sub-heading in many write-ups
    in_code = False
    for raw in source.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line.strip():
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            heads = heads[: level - 1] + [m.group(2).strip()]
            sub = ""
            continue
        bold_head = re.match(r"^\*\*(.+?)\*\*\s*$", line.strip())
        if bold_head:
            sub = bold_head.group(1)
            continue
        parts = (heads[1:] if len(heads) > 1 else heads) + ([sub] if sub else [])
        path = " › ".join(parts) or "(top)"
        if line.lstrip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                continue
            if any(c.lower() in {"#", "where", "what happens now", "expected", "where it appears"} for c in cells):
                continue  # header row
            items.append((path, " · ".join(c for c in cells if c)))
            continue
        bm = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)", line)
        if bm:
            items.append((path, bm.group(1).strip()))
    return items


def write_ledger(items: list[tuple[str, str]], out) -> None:
    out.write("# Coverage ledger\n\n")
    out.write("One line per item in the source. Fill each `disposition:` with one of "
              + ", ".join(DISPOSITIONS) + ", or `merged:Snnn` for an item folded into another.\n\n")
    for i, (path, text) in enumerate(items, 1):
        short = re.sub(r"\s+", " ", text)[:140].replace("|", "/")
        out.write(f"S{i:03d} | {path} | {short} | disposition: \n")


def read_ledger(path: Path) -> list[tuple[str, str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = LEDGER_LINE.match(line)
        if m:
            rows.append((m.group(1), m.group(4).strip()))
    return rows


def check(ledger: Path, triage: Path) -> list[str]:
    errors: list[str] = []
    rows = read_ledger(ledger)
    if not rows:
        return [f"{ledger}: no ledger lines found (expected `S001 | section | text | disposition: ...`)"]
    ids = {r[0] for r in rows}
    for sid, disp in rows:
        if not disp:
            errors.append(f"{sid}: no disposition")
            continue
        if disp.startswith("merged:"):
            target = disp.split(":", 1)[1].strip()
            if target not in ids:
                errors.append(f"{sid}: merged into {target}, which is not in the ledger")
            elif target == sid:
                errors.append(f"{sid}: merged into itself")
            continue
        if disp not in DISPOSITIONS:
            errors.append(f"{sid}: disposition '{disp}' is not one of {', '.join(DISPOSITIONS)} or merged:Snnn")

    lines = triage.read_text(encoding="utf-8").splitlines()
    found: dict[str, tuple[int, int | None]] = {}
    for n, line in enumerate(lines):
        for key, rx in SECTIONS:
            m = rx.match(line)
            if m and key not in found:
                found[key] = (n, int(m.group(1)) if m.groups() else None)
    order = [k for k, _ in SECTIONS]
    for key in order:
        if key not in found:
            errors.append(f"triage: missing section '{key}' (expected heading matching {dict(SECTIONS)[key].pattern})")
    present = [k for k in order if k in found]
    if [found[k][0] for k in present] != sorted(found[k][0] for k in present):
        errors.append("triage: sections are out of order (Decisions, Part 1, Part 2, Fix as we go, Deliberately left out)")

    def bullets_between(start: int, end: int) -> int:
        return sum(1 for l in lines[start + 1:end] if re.match(r"^- \S", l))

    for key, nxt in (("part1", "part2"), ("part2", "polish")):
        if key in found and nxt in found and found[key][1] is not None:
            actual = bullets_between(found[key][0], found[nxt][0])
            if actual != found[key][1]:
                errors.append(f"triage: {key} heading says {found[key][1]} items but has {actual} bullets")

    if "left" in found:
        tail = lines[found["left"][0] + 1:]
        for l in tail:
            if re.match(r"^- \S", l) and not re.search(r"[:.;]\s+\S", l):
                errors.append(f"triage: left-out bullet has no reason: {l[:80]}")

    used = {d for _, d in rows}
    if "left-out" in used and "left" not in found:
        errors.append("ledger marks items left-out but the triage has no 'Deliberately left out' section")
    return errors


SAMPLE_SOURCE = """# Feedback on the new mock

## Bugs to fix first

| # | Where | What happens now | Expected |
| --- | --- | --- | --- |
| 1 | Home | Clicking Save opens the wrong page | Opens the right page |
| 2 | Settings | Weekdays don't match 2026 | Real weekdays |

## Jo's feedback: Home

- **Greeting.** Remove the date suffix.
- **Buttons.** Make them all bordered.

## Additional issues (not raised in the walkthrough)

- **Two names.** The rail says Inbox and the page says Questions.
"""

SAMPLE_TRIAGE = """# Jo's feedback on the mock, sorted

## Decisions for you

1. **Autonomy.** Jo wants every reply approved.

## Part 1: what Jo raised (2 items)

### Home

- Save opens the wrong page; fix the link.
- Remove the date suffix from the greeting.

## Part 2: what the AI likely added, still worth doing (1 item)

- One name per thing: Inbox or Questions.

## Fix as we go in production

Button borders (Jo).

## Deliberately left out

- Demo weekdays: the mock's calendar is fixed; fix in one pass before sharing.
"""


def self_test() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as d:
        src, led, tri = Path(d, "s.md"), Path(d, "l.md"), Path(d, "t.md")
        src.write_text(SAMPLE_SOURCE)
        items = extract(src)
        if len(items) != 5:
            print(f"FAIL extract: expected 5 items, got {len(items)}: {items}")
            failures += 1
        with led.open("w") as f:
            write_ledger(items, f)
        tri.write_text(SAMPLE_TRIAGE)
        # 1. an empty ledger must fail
        if not any("no disposition" in e for e in check(led, tri)):
            print("FAIL: undisposed items were not reported"); failures += 1
        # 2. a fully disposed ledger and a well-formed triage must pass
        filled = led.read_text().replace("Clicking Save opens the wrong page · Opens the right page | disposition: ",
                                         "Clicking Save opens the wrong page · Opens the right page | disposition: human")
        disp = ["human", "left-out", "human", "polish", "ai"]
        out, k = [], 0
        for line in led.read_text().splitlines():
            if LEDGER_LINE.match(line):
                line = re.sub(r"disposition:\s*$", f"disposition: {disp[k]}", line); k += 1
            out.append(line)
        led.write_text("\n".join(out) + "\n")
        errs = check(led, tri)
        if errs:
            print("FAIL: a correct triage was rejected:", errs); failures += 1
        # 3. a wrong count must fail
        tri.write_text(SAMPLE_TRIAGE.replace("(2 items)", "(3 items)"))
        if not any("heading says 3" in e for e in check(led, tri)):
            print("FAIL: a wrong Part count was not caught"); failures += 1
        # 4. a missing section must fail
        tri.write_text(SAMPLE_TRIAGE.replace("## Fix as we go in production", "## Polish"))
        if not any("missing section 'polish'" in e for e in check(led, tri)):
            print("FAIL: a missing section was not caught"); failures += 1
        # 5. a left-out bullet without a reason must fail
        tri.write_text(SAMPLE_TRIAGE.replace("- Demo weekdays: the mock's calendar is fixed; fix in one pass before sharing.", "- Demo weekdays"))
        if not any("no reason" in e for e in check(led, tri)):
            print("FAIL: a reasonless left-out bullet was not caught"); failures += 1
        # 6. a dangling merge must fail
        led.write_text(led.read_text().replace("disposition: ai", "disposition: merged:S999"))
        tri.write_text(SAMPLE_TRIAGE)
        if not any("S999" in e for e in check(led, tri)):
            print("FAIL: a merge into a missing item was not caught"); failures += 1
    print("self-test: " + ("PASS (6 checks)" if not failures else f"FAIL ({failures})"))
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract", help="number every candidate item in the source")
    e.add_argument("source", type=Path)
    e.add_argument("-o", "--out", type=Path)
    c = sub.add_parser("check", help="check coverage, sections and counts")
    c.add_argument("ledger", type=Path)
    c.add_argument("triage", type=Path)
    a = p.parse_args(argv)
    try:
        if a.cmd == "extract":
            items = extract(a.source)
            if a.out:
                with a.out.open("w", encoding="utf-8") as f:
                    write_ledger(items, f)
                print(f"{len(items)} items written to {a.out}")
            else:
                write_ledger(items, sys.stdout)
            return 0
        errs = check(a.ledger, a.triage)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rows = read_ledger(a.ledger)
    counts = {d: sum(1 for _, x in rows if x == d) for d in DISPOSITIONS}
    counts["merged"] = sum(1 for _, x in rows if x.startswith("merged:"))
    print("ledger: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + f" (of {len(rows)})")
    if errs:
        for e in errs:
            print("FAIL " + e)
        print(f"result: FAIL ({len(errs)})")
        return 1
    print("result: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
