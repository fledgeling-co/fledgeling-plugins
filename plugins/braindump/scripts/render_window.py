#!/usr/bin/env python3
"""render_window.py: render the Claude Code window about to be compacted, as braindump's reader reads it.

A port of the Claude-JSONL path of resume-session's render_transcript.py (detail level "normal"), kept
self-contained because a plugin cannot import another plugin's scripts. The compaction-pass eval measured
the reader on resume-session's rendering, so this port must produce the same event text; `--parity` checks
that against a transcript.md written by resume-session and exits non-zero on any difference.

The window is everything since the last compact_boundary row, including the previous compaction summary,
up to a byte offset (the transcript keeps growing once Claude Code writes the new summary). Secret-shaped
substrings are masked, as resume-session masks them.

  render_window.py --transcript <session.jsonl> [--until-offset N] [--out window.md]
  render_window.py --window-jsonl <window.jsonl> --parity <resume-session transcript.md>
"""
import argparse
import datetime
import json
import pathlib
import re
import sys

CHARS_PER_TOKEN = 3.6
# resume-session's "normal" level: tool-call chars, tool-result head, tool-result tail
CALL_CAP, RES_HEAD, RES_TAIL = 1500, 1200, 400
USER_TEXT_CAP = 20000
ASSISTANT_TEXT_CAP = 30000

INJECTED_PREFIXES = (
    "<system-reminder>", "# AGENTS.md instructions", "<environment_context>", "<user_instructions>",
    "<recommended_plugins>", "<external_", "<permissions", "<INSTRUCTIONS>", "<local-command",
    "<command-name>", "Caveat: The messages below", "<task-notification>", "Base directory for this skill:",
)

SECRET_PATTERNS = [
    re.compile(r"\b(sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,})"),
    re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})"),
    re.compile(r"\b(xox[abprs]-[A-Za-z0-9\-]{10,})"),
    re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
    re.compile(r"\b(AIza[0-9A-Za-z_\-]{30,})"),
    re.compile(r"(?i)(?:bearer\s+)([A-Za-z0-9._\-]{24,})"),
    re.compile(r"(?i)(?:api[_-]?key|secret|token|password|passwd)[\"']?\s*[:=]\s*[\"']?([^\s\"'&,;]{12,})"),
    re.compile(r"://[^/\s:@]+:([^@\s/]{3,})@"),
]


def redact(text):
    if not text:
        return text
    for pat in SECRET_PATTERNS:
        text = pat.sub(lambda m: m.group(0).replace(m.group(1), m.group(1)[:4] + "…[redacted]"), text)
    return text


def is_injected(text):
    t = (text or "").lstrip()
    return any(t.startswith(p) for p in INJECTED_PREFIXES)


def format_timestamp(ts_val):
    if isinstance(ts_val, (int, float)) and ts_val > 10000000000:
        try:
            return datetime.datetime.fromtimestamp(ts_val / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
    elif isinstance(ts_val, str) and ts_val:
        try:
            return datetime.datetime.fromisoformat(ts_val.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
    return "Unknown"


def clip(text, head, tail=0):
    if text is None:
        return ""
    if len(text) <= head + tail:
        return text
    if head <= 0 and tail <= 0:
        return f"[{len(text)} chars omitted]"
    mid = len(text) - head - tail
    return text[:head] + f"\n[... {mid} chars omitted ...]\n" + (text[-tail:] if tail else "")


# ---------------------------------------------------------------- the window

def window_lines(transcript, until_offset=None):
    """Lines of the current window: from the last compact_boundary row (inclusive) to until_offset."""
    lines, start = [], 0
    with open(transcript, "rb") as fh:
        pos = 0
        for raw in fh:
            if until_offset is not None and pos + len(raw) > until_offset:
                break
            pos += len(raw)
            if not raw.endswith(b"\n"):
                break
            if b'"compact_boundary"' in raw[:600]:
                try:
                    if json.loads(raw).get("subtype") == "compact_boundary":
                        start = len(lines)
                except Exception:
                    pass
            lines.append(raw.decode("utf-8", "replace"))
    return lines[start:]


def ev(role, text="", ts=None, **kw):
    d = {"role": role, "text": text or "", "ts": ts}
    d.update(kw)
    return d


def iter_claude(lines):
    plain_users = set()
    for line in lines:
        if '"user"' not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        c = (d.get("message") or {}).get("content") if d.get("type") == "user" else None
        if isinstance(c, str):
            plain_users.add(c.strip())
    for line in lines:
        try:
            d = json.loads(line)
        except Exception:
            continue
        t, ts = d.get("type"), d.get("timestamp")
        if t == "queue-operation" and d.get("operation") == "enqueue":
            q = d.get("content")
            if isinstance(q, str) and q.strip() and not is_injected(q) and q.strip() not in plain_users:
                yield ev("user", "(sent while the agent was mid-turn) " + q.strip(), ts)
            continue
        if t == "summary" and d.get("summary"):
            yield ev("compaction", d["summary"], ts)
            continue
        msg = d.get("message") if isinstance(d.get("message"), dict) else None
        if not msg:
            continue
        content = msg.get("content")
        if t == "user":
            if d.get("isCompactSummary") and isinstance(content, str):
                yield ev("compaction", content, ts)
                continue
            if isinstance(content, str):
                if not is_injected(content) and not d.get("isMeta"):
                    yield ev("user", content, ts)
                continue
            for item in content or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and item.get("text") and not is_injected(item["text"]):
                    yield ev("user", item["text"], ts)
                elif item.get("type") == "tool_result":
                    c = item.get("content")
                    if isinstance(c, list):
                        c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                    yield ev("tool_result", str(c or ""), ts, error=bool(item.get("is_error")))
        elif t == "assistant":
            for item in content or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and item.get("text"):
                    yield ev("assistant", item["text"], ts, model=msg.get("model"))
                elif item.get("type") == "tool_use":
                    yield ev("tool_call", json.dumps(item.get("input"), ensure_ascii=False), ts, tool=item.get("name"))


def render_event(n, e):
    ts = format_timestamp(e.get("ts")) if e.get("ts") else ""
    stamp = f" {ts}" if ts and ts != "Unknown" else ""
    role, text = e["role"], redact(e.get("text") or "")
    if role == "user":
        return f"### #{n}{stamp} USER\n\n{clip(text, USER_TEXT_CAP - 4000, 4000)}\n"
    if role == "assistant":
        return f"### #{n}{stamp} ASSISTANT\n\n{clip(text, ASSISTANT_TEXT_CAP - 5000, 5000)}\n"
    if role == "tool_call":
        return f"#### #{n}{stamp} tool call `{e.get('tool')}`\n```\n{clip(text, CALL_CAP)}\n```\n"
    if role == "tool_result":
        if e.get("error"):
            return f"#### #{n}{stamp} tool result (ERROR)\n```\n{clip(text, max(RES_HEAD, 800), max(RES_TAIL, 400))}\n```\n"
        return f"#### #{n}{stamp} tool result\n```\n{clip(text, RES_HEAD, RES_TAIL)}\n```\n"
    if role == "compaction":
        return f"### #{n}{stamp} COMPACTION SUMMARY (written by the session's own harness)\n\n{clip(text, 12000, 2000)}\n"
    return None


def render(lines, source=""):
    """Return (markdown, event_count, est_tokens)."""
    events = list(iter_claude(lines))
    meta = {"title": None, "cwd": None, "branch": None, "models": set()}
    for line in lines:
        if '"aiTitle"' in line or '"customTitle"' in line or '"cwd"' in line:
            try:
                d = json.loads(line)
            except Exception:
                continue
            meta["title"] = d.get("customTitle") or meta["title"] or d.get("aiTitle")
            meta["cwd"] = meta["cwd"] or d.get("cwd")
            meta["branch"] = meta["branch"] or d.get("gitBranch")
    for e in events:
        if e.get("model"):
            meta["models"].add(e["model"])
    body = [r for r in (render_event(n, e) for n, e in enumerate(events, 1)) if r is not None]
    est = sum(int(len(r) / CHARS_PER_TOKEN) + 1 for r in body)
    head = "\n".join([
        f"# Session transcript: {redact(meta['title'] or '')}", "",
        f"- CLI: claude  |  window being compacted",
        f"- Working directory: `{meta['cwd']}`  |  branch: `{meta['branch']}`",
        f"- Models: {', '.join(sorted(meta['models']))}",
        f"- Source: `{source}`",
        f"- Detail level: normal  |  events: {len(events)}  |  est. tokens: {est}", "",
        "Event numbers (`#N`) are stable anchors across the full transcript and every chunk.", ""])
    md = head + "\n".join(body)
    # The reader was measured on resume-session's transcript.md read back in text mode, which turns \r\n and
    # lone \r into \n; normalise the same way so the reader sees what was measured.
    return md.replace("\r\n", "\n").replace("\r", "\n"), len(events), est


def events_section(md):
    i = md.find("\n### #1 ")
    j = md.find("\n#### #1 ")
    k = min(x for x in (i, j) if x >= 0) if (i >= 0 or j >= 0) else -1
    return md[k + 1:] if k >= 0 else md


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcript", help="a Claude Code session .jsonl; renders its current window")
    ap.add_argument("--until-offset", type=int, help="stop at this byte offset")
    ap.add_argument("--window-jsonl", help="a .jsonl that already holds exactly the window")
    ap.add_argument("--out", help="write the markdown here instead of stdout")
    ap.add_argument("--parity", help="compare the event text against a resume-session transcript.md")
    a = ap.parse_args()
    if a.window_jsonl:
        lines = open(a.window_jsonl, encoding="utf-8", errors="replace").read().splitlines(keepends=True)
        src = a.window_jsonl
    elif a.transcript:
        lines, src = window_lines(a.transcript, a.until_offset), a.transcript
    else:
        ap.error("--transcript or --window-jsonl")
    md, n, est = render(lines, src)
    if a.parity:
        theirs = events_section(pathlib.Path(a.parity).read_text(encoding="utf-8"))
        ours = events_section(md)
        if theirs == ours:
            print(f"parity: identical event text ({n} events, {len(ours)} chars)")
            return 0
        for idx, (x, y) in enumerate(zip(theirs, ours)):
            if x != y:
                print(f"parity: FIRST DIFFERENCE at char {idx}:\n--- resume-session\n{theirs[idx-200:idx+200]}\n--- ours\n{ours[idx-200:idx+200]}")
                return 1
        print(f"parity: lengths differ ({len(theirs)} vs {len(ours)})")
        return 1
    if a.out:
        pathlib.Path(a.out).write_text(md, encoding="utf-8")
        print(f"{n} events, ~{est} tokens -> {a.out}")
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
