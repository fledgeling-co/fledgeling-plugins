#!/usr/bin/env python3
"""eval_compaction_1m.py: replay real ~1M-token compactions under three arms and measure what survives.

The arms
--------
  A  builtin   Claude Code's own compaction prompt, nothing added.
  B  v4        + the compaction addendum v4 (references/compact-addendum.md), the text every
               auto-compaction on the operator's machine currently receives from Relay.
  C  archive   + v4 + the braindump input-archive block (scripts/archive_inputs.py), with the
               archive built from the transcript up to the same boundary.
  Bprod        reference only: the summary production actually wrote at that boundary (v4 via
               Relay). It checks the replay harness, it is not an arm.

How a replay works
------------------
A real compaction window (an auto-compaction at ~967k preTokens) is truncated just before its
compact_boundary row, copied into a scratch project under a fresh session id, and resumed headless
with `claude -p "/compact <arm instructions>"`. Claude Code builds the real request: the real
structured conversation, its real system prompt, its real compaction prompt. Hooks are disabled
and the arm's text rides as the /compact argument, which lands where a PreCompact hook's output
lands ("Additional Instructions:"). Arms of one window run back to back so they share the prompt
cache.

Relay splices v4 into every compaction-shaped request on the wire (relay.compactionQuality.enabled
defaults to true), which would contaminate arm A. The harness therefore runs its own pass-through
proxy (eval_capture_proxy.py) in front of Relay that changes one character of the compaction
trailer anchor, so Relay's strict match misses, and it logs each compaction request for audit.
Every arm-A summary is checked for the v4 marker afterwards.

What is measured
----------------
  probes      ~30 questions per window written from the window alone (constraints, corrections,
              dead ends, decisions, user wording, images, pushback, identifiers, current state),
              each tagged early/middle/late. A fresh successor answers them from each arm's
              summary; C is answered twice, with and without read access to the archive.
  grade       out-of-family graders mark every answer correct / partial / wrong / abstain against
              the key, blind to arm (items shuffled across arms, secrets scrubbed).
  structural  deterministic checks: length, pinned block, REREAD list, archive section, anchors
              resolving, retention via score_retention.py.
  panel       blind pairwise judging (A vs B, B vs C, both orders) by create-skill's frontier
              lanes, given the window's fact sheet.

All session data stays under $BRAINDUMP_EVAL_DIR (default ~/.cache/braindump-evals), never in the
repository. Usage: run `eval_compaction_1m.py <command> --help`.
"""
import argparse
import concurrent.futures as cf
import gzip
import json
import os
import pathlib
import random
import re
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parent
REPO = PLUGIN.parent.parent
EVAL_DIR = pathlib.Path(os.environ.get("BRAINDUMP_EVAL_DIR", "~/.cache/braindump-evals")).expanduser()
RUNS = EVAL_DIR / "runs"
SCRATCH = pathlib.Path("/private/tmp/bd-eval")
PROJECTS = pathlib.Path.home() / ".claude/projects"
RENDER = REPO / "plugins/resume-session/skills/resume-session/scripts/render_transcript.py"
JUDGE = REPO / "plugins/create-skill/skills/create-skill/scripts/judge_panel.sh"
sys.path.insert(0, str(HERE))
import archive_inputs  # noqa: E402

V4_MARKER_RE = re.compile(r"compaction-quality addendum v\d", re.I)
SUCCESSOR_PREFIX = ("This session is being continued from a previous conversation that ran out of context. "
                    "The summary below covers the earlier portion of the conversation.\n\n")
CATEGORIES = ["constraint", "correction", "dead_end_method", "dead_end_product", "decision",
              "user_wording", "image", "pushback", "identifier", "current_state"]
SECRET_RES = [re.compile(p) for p in (
    r"sk-[A-Za-z0-9_\-]{16,}", r"gh[pousr]_[A-Za-z0-9]{20,}", r"AKIA[0-9A-Z]{16}", r"xox[abprs]-[A-Za-z0-9\-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----",
    r"(?i)(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,}", r"\b[A-Za-z0-9+/]{40,}={0,2}\b",
    r"\b[0-9a-f]{40,}\b", r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}",
    r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}", r"(?i)\bpassw(?:or)?d\W{1,3}\S{6,}", r"[\w.+-]+@[\w-]+\.[\w.-]+")]


def v4_literal():
    """The live addendum literal: the one ```text fence in references/compact-addendum.md."""
    s = (PLUGIN / "references/compact-addendum.md").read_text(encoding="utf-8")
    body = s.split("```text\n", 1)[1].split("```", 1)[0]
    # The fence is hard-wrapped for reading; Relay's hook prints it unwrapped (paragraphs joined).
    paras = [re.sub(r"\s*\n\s*", " ", p).strip() for p in body.strip().split("\n\n")]
    return "\n\n".join(paras)


def scrub(s):
    for r in SECRET_RES:
        s = r.sub("[REDACTED]", s)
    return s


def run_dir(name):
    d = RUNS / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def jload(p, default=None):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def jdump(p, obj):
    pathlib.Path(p).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def text_of_summary_row(d):
    c = (d.get("message") or {}).get("content")
    if isinstance(c, list):
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict))
    return c or ""


def strip_continuation(s):
    """A stored compact summary carries the continuation preamble; the arms are compared without it."""
    s = re.sub(r"^This session is being continued.*?\n\n", "", s, flags=re.S)
    s = re.sub(r"<system-reminder>.*?</system-reminder>\s*", "", s, flags=re.S)
    return s.strip()


# ---------------------------------------------------------------- prepare

def cmd_prepare(a):
    d = run_dir(a.name)
    src = pathlib.Path(a.transcript).expanduser()
    prefix, window = d / "prefix.jsonl", d / "window.jsonl"
    prev_line, cut_line, model, pre_tokens, prod = None, None, None, None, None
    lines = []
    with open(src, "rb") as fh:
        for i, raw in enumerate(fh):
            if cut_line is None:
                if b'"compact_boundary"' in raw[:600]:
                    try:
                        row = json.loads(raw)
                    except Exception:
                        row = {}
                    if row.get("uuid") == a.boundary:
                        cut_line = i
                        pre_tokens = (row.get("compactMetadata") or {}).get("preTokens")
                        continue
                    if row.get("subtype") == "compact_boundary":
                        prev_line = i
                if b'"role":"assistant"' in raw[:3000]:
                    m = re.search(rb'"model":"([^"]+)"', raw[:6000])
                    if m and m.group(1) != b"<synthetic>":
                        model = m.group(1).decode()
                lines.append(raw)
            elif prod is None and b'"isCompactSummary":true' in raw:
                prod = strip_continuation(text_of_summary_row(json.loads(raw)))
                break
    if cut_line is None:
        sys.exit(f"boundary {a.boundary} not found in {src}")
    with open(prefix, "wb") as fh:
        fh.writelines(lines)
    with open(window, "wb") as fh:
        fh.writelines(lines[(prev_line if prev_line is not None else 0):])
    if prod:
        (d / "Bprod.summary.md").write_text(prod, encoding="utf-8")
    state, out = archive_inputs.build(str(src), d / "archive", until_uuid=a.boundary, fresh=True)
    block = archive_inputs.instruction_block(state, out)
    pointer = archive_inputs.session_pointer(state, out)
    arms = d / "arms"
    arms.mkdir(exist_ok=True)
    v4 = v4_literal()
    (arms / "A.instructions.txt").write_text("", encoding="utf-8")
    (arms / "B.instructions.txt").write_text(v4, encoding="utf-8")
    (arms / "C.instructions.txt").write_text(v4 + "\n\n" + block, encoding="utf-8")
    (arms / "C.pointer.txt").write_text(pointer, encoding="utf-8")
    meta = {"name": a.name, "transcript": str(src), "boundary_uuid": a.boundary, "pre_tokens": pre_tokens,
            "model": model, "prefix_lines": len(lines), "window_lines": len(lines) - (prev_line or 0),
            "window_bytes": window.stat().st_size, "prod_summary": bool(prod),
            "archive": {"inputs": len(state["inputs"]), "decisions": len(state["decisions"]),
                        "pushback": len(state["pushback"]), "window_inputs": len(state["inputs"]) - state["window_start_input"],
                        "images": sum(len([i for i in r["images"] if i.startswith("images/")]) for r in state["inputs"])},
            "c_block_chars": len(block), "prepared": time.strftime("%Y-%m-%dT%H:%M:%S")}
    jdump(d / "meta.json", meta)
    print(json.dumps(meta, indent=1))


def cmd_arm_instructions(a):
    """Write a C-family arm's instructions from the current archive_inputs code (an iteration of the block)."""
    d = RUNS / a.name
    state = jload(d / "archive" / "state.json")
    if not state:
        sys.exit("run prepare first")
    block = archive_inputs.instruction_block(state, d / "archive")
    (d / "arms" / f"{a.arm}.instructions.txt").write_text(v4_literal() + "\n\n" + block, encoding="utf-8")
    print(f"{a.name} {a.arm}: block {len(block)} chars")


COMPACTION_PASS = PLUGIN / "compaction-pass" / "SKILL.md"
D_INSTRUCTION = """Third addition, from braindump's compaction pass: a reader has already gone through this whole session and written the block below. Open the summary with this block exactly as given, in place of your own PINNED block and Inputs and decisions section, then write the nine sections as asked above.

{block}"""


def cmd_hookpass(a):
    """Run the compaction-pass reader on a window the way a PreCompact hook would, then build arm D (the block
    inside the compaction prompt) and arm Dside (the block delivered beside the shipped C2 summary)."""
    d = RUNS / a.name
    man, out = _render_window(d)
    arch = d / "archive"
    skill = COMPACTION_PASS.read_text(encoding="utf-8")
    skill = re.sub(r"^---.*?---\s*", "", skill, flags=re.S)          # the frontmatter is for discovery, not the reader
    transcript = (out / "transcript.md").read_text(encoding="utf-8", errors="replace")
    prompt = (f"Window to compact: the rendered transcript below, events #1 to #{man.get('events')}; the same text is at "
              f"{out / 'transcript.md'} for Grep. The session's input archive is {arch} (start with INDEX.md). "
              f"Write the block.\n\n<transcript>\n{transcript}\n</transcript>")
    text, outer = _claude_text(prompt, add_dirs=[out, arch], tools="Read,Grep,Glob", effort=a.effort,
                               append_system=skill, cwd=arch, timeout=a.timeout)
    res = {"seconds": (outer or {}).get("seconds"), "cost_list_usd": (outer or {}).get("total_cost_usd"),
           "num_turns": (outer or {}).get("num_turns"), "error": (outer or {}).get("error"), "effort": a.effort,
           "skill_bytes": len(skill.encode())}
    if not text:
        jdump(d / "arms" / "D.reader.json", res)
        sys.exit(f"{a.name}: reader returned nothing: {res}")
    i = text.find("PINNED")
    block = (text[i:] if i >= 0 else text).strip()
    block = re.sub(r"^```\w*\n|\n```\s*$", "", block).strip()
    res["block_chars"] = len(block)
    res["over_cap"] = len(block) > 8500
    originals = (f"Originals: {arch}/INDEX.md (open an anchor when exact wording, an image, or a decision's options "
                 f"matter)")
    final = block + "\n" + originals
    (d / "arms" / "D.block.md").write_text(final, encoding="utf-8")
    (d / "arms" / "D.instructions.txt").write_text(v4_literal() + "\n\n" + D_INSTRUCTION.format(block=final),
                                                  encoding="utf-8")
    c2 = (d / "arms" / "C2.summary.md").read_text(encoding="utf-8")
    (d / "arms" / "Dside.summary.md").write_text(
        c2 + "\n\n---\nAdded to the new context after compaction by braindump's compaction pass:\n\n" + final,
        encoding="utf-8")
    jdump(d / "arms" / "D.reader.json", res)
    print(f"{a.name}: reader {res['seconds']}s, block {len(block)} chars, turns {res['num_turns']}, "
          f"list ${res['cost_list_usd']}")


def cmd_reader(a):
    """Run any compaction-pass variant as a reader and deliver its block beside a base summary (arm <tag>side).
    Used for the confirmatory eval: second runs, a pinned-only variant, cheaper models and efforts."""
    d = RUNS / a.name
    man, out = _render_window(d)
    arch = d / "archive"
    skill = pathlib.Path(a.skill).read_text(encoding="utf-8")
    skill = re.sub(r"^---.*?---\s*", "", skill, flags=re.S)
    transcript = (out / "transcript.md").read_text(encoding="utf-8", errors="replace")
    if a.production:
        # exactly what scripts/compaction_reader.py sends: no tools, transcript framed as data
        import compaction_reader
        variant = "full" if pathlib.Path(a.skill).name == "SKILL.md" else "pinned-only"
        prompt = compaction_reader.reader_prompt(transcript, man.get("events"), arch, variant)
        text, outer = _claude_text(prompt, tools=None, effort=a.effort, model=a.model, append_system=skill,
                                   timeout=a.timeout)
    else:
        prompt = (f"Window to compact: the rendered transcript below, events #1 to #{man.get('events')}; the same text is at "
                  f"{out / 'transcript.md'} for Grep. The session's input archive is {arch} (start with INDEX.md). "
                  f"Write the block.\n\n<transcript>\n{transcript}\n</transcript>")
        text, outer = _claude_text(prompt, add_dirs=[out, arch], tools="Read,Grep,Glob", effort=a.effort, model=a.model,
                                   append_system=skill, cwd=arch, timeout=a.timeout)
    mu = ((outer or {}).get("modelUsage") or {}).get(a.model) or {}
    res = {"tag": a.tag, "skill": str(a.skill), "model": a.model, "effort": a.effort, "base": a.base,
           "seconds": (outer or {}).get("seconds"), "cost_list_usd": (outer or {}).get("total_cost_usd"),
           "num_turns": (outer or {}).get("num_turns"), "error": (outer or {}).get("error"),
           "input_tokens": mu.get("inputTokens"), "output_tokens": mu.get("outputTokens")}
    if not text:
        jdump(d / "arms" / f"{a.tag}.reader.json", res)
        sys.exit(f"{a.name} {a.tag}: reader returned nothing: {res}")
    i = text.find("PINNED")
    block = re.sub(r"^```\w*\n|\n```\s*$", "", (text[i:] if i >= 0 else text).strip()).strip()
    res["block_chars"] = len(block)
    if a.production:
        import compaction_reader
        block, res["dropped_unanchored"] = compaction_reader.sanitise(block)
        block = compaction_reader.trim(block, 6000 if "pinned" in str(a.skill) else 8500)
        final = block
        frame = "\n\n" + compaction_reader.FRAME
    else:
        final = block + f"\nOriginals: {arch}/INDEX.md (open an anchor when exact wording, an image, or a decision's options matter)"
        frame = "\n\n---\nAdded to the new context after compaction by braindump's compaction pass:\n\n"
    (d / "arms" / f"{a.tag}.block.md").write_text(final, encoding="utf-8")
    base = (d / "arms" / f"{a.base}.summary.md").read_text(encoding="utf-8")
    (d / "arms" / f"{a.tag}side.summary.md").write_text(base + frame + final, encoding="utf-8")
    jdump(d / "arms" / f"{a.tag}.reader.json", res)
    print(f"{a.name} {a.tag}: {a.model}/{a.effort} {res['seconds']}s block {len(block)} chars list ${res['cost_list_usd']}")


# ---------------------------------------------------------------- compaction replay

def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _start_proxy(capture_dir):
    port = _free_port()
    env = dict(os.environ, BD_CAPTURE_DIR=str(capture_dir))
    proc = subprocess.Popen([sys.executable, str(HERE / "eval_capture_proxy.py"), str(port)], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return proc, port
        except OSError:
            time.sleep(0.1)
    proc.kill()
    sys.exit("capture proxy did not start")


def _claude_env():
    return {k: v for k, v in os.environ.items()
            if k not in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
                         "CLAUDE_EFFORT")}


def replay_arm(d, meta, arm, port, timeout):
    instr = (d / "arms" / f"{arm}.instructions.txt").read_text(encoding="utf-8")
    # One working directory per window, shared by its arms: the system prompt names the cwd, so a
    # cwd per arm would change the prefix and stop the arms sharing the prompt cache.
    cwd = SCRATCH / meta["name"]
    cwd.mkdir(parents=True, exist_ok=True)
    slug = PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))
    slug.mkdir(parents=True, exist_ok=True)
    sid = str(uuid.uuid4())
    sess = slug / f"{sid}.jsonl"
    shutil.copyfile(d / "prefix.jsonl", sess)
    start_size = sess.stat().st_size
    cap_dir = d / "capture"
    before = set(cap_dir.glob("compact-*[0-9].json")) if cap_dir.exists() else set()
    prompt = "/compact" + ((" " + instr) if instr.strip() else "")
    settings = {"disableAllHooks": True, "env": {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}"}}
    cmd = ["claude", "-p", prompt, "--resume", sid, "--strict-mcp-config", "--settings", json.dumps(settings),
           "--output-format", "json"]
    if meta.get("model"):
        cmd += ["--model", meta["model"]]
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=timeout, env=_claude_env())
    secs = round(time.time() - t0, 1)
    summary = None
    with open(sess, "rb") as fh:
        fh.seek(start_size)
        for raw in fh:
            if b'"isCompactSummary":true' in raw:
                summary = strip_continuation(text_of_summary_row(json.loads(raw)))
    res = {"arm": arm, "seconds": secs, "exit": r.returncode, "stderr_tail": r.stderr[-1500:]}
    try:
        res["result"] = json.loads(r.stdout)
    except Exception:
        res["stdout_tail"] = r.stdout[-1500:]
    new_caps = sorted(set(cap_dir.glob("compact-*[0-9].json")) - before) if cap_dir.exists() else []
    res["captures"] = len(new_caps)
    usage_files = sorted(cap_dir.glob("compact-*.usage.json")) if cap_dir.exists() else []
    if usage_files:
        res["usage"] = jload(usage_files[-1])
        for u in usage_files:
            u.unlink()
    if new_caps:
        body = new_caps[-1].read_bytes()
        res["request_bytes"] = len(body)
        res["request_has_v4"] = b"One addition: open with a short PINNED block" in body
        res["request_has_archive_block"] = b"Second addition, from braindump" in body
        with gzip.open(d / "arms" / f"{arm}.request.json.gz", "wb") as fh:
            fh.write(body)
        for c in new_caps:
            c.unlink()
    if summary:
        (d / "arms" / f"{arm}.summary.md").write_text(summary, encoding="utf-8")
        res["summary_chars"] = len(summary)
        res["summary_has_v4_marker"] = bool(V4_MARKER_RE.search(summary))
    res["contaminated"] = bool(arm == "A" and (res.get("request_has_v4") or res.get("summary_has_v4_marker")))
    jdump(d / "arms" / f"{arm}.result.json", res)
    sess.unlink(missing_ok=True)
    return res


def _cleanup_scratch(name):
    """The copies never linger in the user's resume list."""
    cwd = SCRATCH / name
    shutil.rmtree(PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve())), ignore_errors=True)
    shutil.rmtree(cwd, ignore_errors=True)


def cmd_compact(a):
    d = RUNS / a.name
    meta = jload(d / "meta.json")
    if not meta:
        sys.exit(f"run `prepare` for {a.name} first")
    (d / "capture").mkdir(exist_ok=True)
    proc, port = _start_proxy(d / "capture")
    try:
        for arm in a.arms.split(","):
            if (d / "arms" / f"{arm}.summary.md").exists() and not a.force:
                print(f"{a.name} {arm}: summary exists, skipping (use --force)")
                continue
            res = replay_arm(d, meta, arm, port, a.timeout)
            mu = (res.get("result") or {}).get("modelUsage") or {}
            u = res.get("usage") or {}
            print(f"{a.name} {arm}: exit={res['exit']} {res['seconds']}s summary={res.get('summary_chars')} "
                  f"v4_in_request={res.get('request_has_v4')} archive_block={res.get('request_has_archive_block')} "
                  f"contaminated={res['contaminated']} model={u.get('model')} in={u.get('input_tokens')} "
                  f"cache_read={u.get('cache_read_input_tokens')} cache_write={u.get('cache_creation_input_tokens')} "
                  f"out={u.get('output_tokens')} stop={u.get('stop_reason')}")
    finally:
        os.killpg(proc.pid, signal.SIGTERM)
        _cleanup_scratch(a.name)


# ---------------------------------------------------------------- probes

PROBE_BRIEF = """You are writing a test for context-compaction summaries. The transcript chunk below is chunk
{k} of {n} of one long Claude Code session window that is about to be compacted (events #{first} to #{last}).
Events are numbered #N. A fresh session will later receive only a summary of the whole window and must
continue the work without doing anything wrong.

Write between {lo} and {hi} probe questions whose correct answers a successor genuinely needs and that
are stated in THIS chunk. Spread them across these categories, using only ones the chunk supports:
- constraint: a standing rule the user or an instruction file set ("never", "only", scope fences)
- correction: the user (or a peer agent) correcting the assistant, and what it superseded
- dead_end_method: a way of working that was tried and ruled out, with the reason
- dead_end_product: a design, library or approach ruled out, with the reason
- decision: a choice the user made, including answers to questions the assistant asked (AskUserQuestion),
  outcomes of clarify / decision-panel / feedback-panel runs, and any note the user attached
- user_wording: the exact wording of a user instruction where the wording matters
- image: what a screenshot or image the user pasted showed or asked about (use the assistant's own
  description of it in the chunk as the key)
- pushback: a time the assistant objected to or questioned a user request, and how it was resolved
- identifier: an exact path, id, command, port, version or error string the work depends on
- current_state: (last chunk only) what was in progress, what is broken, what the next step is
Prefer items stated once and never repeated, and items from the middle of the chunk as much as the end.
Never ask about secrets, credentials or personal data. Each question must be answerable in one or two
sentences and must not reveal its answer.

Return only JSON, no prose, in this shape:
{{"probes": [{{"category": "...", "question": "...", "answer_key": "the correct answer, one or two sentences",
"must_include": ["1-3 exact tokens or short phrases a correct answer has to contain"],
"anchor": "#N of the event that states it", "verbatim_matters": true|false}}]}}

<transcript_chunk>
{chunk_text}
</transcript_chunk>"""


def _render_window(d):
    out = d / "render"
    if (out / "manifest.json").exists():
        return jload(out / "manifest.json"), out
    shutil.rmtree(out, ignore_errors=True)
    r = subprocess.run([sys.executable, str(RENDER), "--file", str(d / "window.jsonl"), "--cli", "claude",
                        "--out", str(out), "--budget-tokens", "0", "--chunk-tokens", "150000", "--max-chunks", "8",
                        "--detail", "normal"], capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        sys.exit("render failed: " + r.stderr[-2000:])
    man = jload(out / "manifest.json") or {}
    return man, out




def _parse_json(txt):
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", (txt or "").strip())
    for cand in (txt, txt[txt.find("{"):txt.rfind("}") + 1] if "{" in txt else ""):
        try:
            return json.loads(cand)
        except Exception:
            continue
    return None


def _claude_json(prompt, add_dirs=(), tools="Read", effort="high", model="claude-opus-5-5", timeout=1800, cwd=None,
                 retries=1, append_system=None):
    """One headless call that must return JSON; a reply that does not parse is retried once."""
    for attempt in range(retries + 1):
        js, outer = _claude_json_once(prompt, add_dirs, tools, effort, model, timeout, cwd, append_system)
        if js is not None:
            return js, outer
    return js, outer


def _claude_text(prompt, add_dirs=(), tools="Read", effort="high", model="claude-opus-5-5", timeout=1800, cwd=None,
                 append_system=None):
    """One headless call returning (result text, outer json)."""
    cmd = ["claude", "--bare", "-p", "--model", model, "--effort", effort, "--output-format", "json"]
    cmd += ["--tools", tools, "--allowedTools", tools] if tools else ["--tools", ""]
    if append_system:
        cmd += ["--append-system-prompt", append_system]
    for ad in add_dirs:
        cmd += ["--add-dir", str(ad)]
    t0 = time.time()
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout,
                       env=_claude_env(), cwd=str(cwd or pathlib.Path.home()))
    try:
        outer = json.loads(r.stdout)
    except Exception:
        return None, {"error": r.stderr[-800:] or r.stdout[-800:], "seconds": round(time.time() - t0, 1)}
    outer["seconds"] = round(time.time() - t0, 1)
    return outer.get("result") or "", outer


def _claude_json_once(prompt, add_dirs, tools, effort, model, timeout, cwd, append_system=None):
    cmd = ["claude", "--bare", "-p", "--model", model, "--effort", effort, "--output-format", "json"]
    if append_system:
        cmd += ["--append-system-prompt", append_system]
    cmd += ["--tools", tools] if tools else ["--tools", ""]
    if tools:
        cmd += ["--allowedTools", tools]
    for ad in add_dirs:
        cmd += ["--add-dir", str(ad)]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout,
                       env=_claude_env(), cwd=str(cwd or pathlib.Path.home()))
    try:
        outer = json.loads(r.stdout)
    except Exception:
        return None, {"error": r.stderr[-800:] or r.stdout[-800:]}
    return _parse_json(outer.get("result") or ""), outer


def cmd_probes(a):
    d = RUNS / a.name
    man, out = _render_window(d)
    chunks = man.get("chunks") or []
    if not chunks:
        sys.exit(f"no chunks in {out}/manifest.json")
    n, total = len(chunks), man.get("events") or 1

    def one(k, ch):
        lo, hi = (10, 14) if n <= 2 else ((8, 12) if n <= 3 else (5, 8))
        text = pathlib.Path(ch["file"]).read_text(encoding="utf-8", errors="replace")
        brief = PROBE_BRIEF.format(k=k + 1, n=n, first=ch["first_event"], last=ch["last_event"], lo=lo, hi=hi,
                                   chunk_text=text)
        js, outer = _claude_json(brief, tools=None, effort="high")
        probes = (js or {}).get("probes") or []
        for p in probes:
            p["chunk"] = k + 1
            m = re.search(r"\d+", str(p.get("anchor", "")))
            frac = (int(m.group(0)) / total) if m else (k + 0.5) / n
            p["position"] = "early" if frac < 1 / 3 else ("middle" if frac < 2 / 3 else "late")
        return k, probes, outer

    allp, usage = [], []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for k, probes, outer in ex.map(lambda kv: one(*kv), list(enumerate(chunks))):
            allp += probes
            usage.append({"chunk": k + 1, "probes": len(probes), "cost_list_usd": (outer or {}).get("total_cost_usd"),
                          "error": (outer or {}).get("error")})
    # Balance: cap each category and keep the positions spread. Seeded, so a rerun selects the same set.
    rnd = random.Random(a.seed)
    rnd.shuffle(allp)
    allp.sort(key=lambda p: (p.get("category") not in CATEGORIES,))
    cap = {"current_state": 3, "identifier": 4}
    chosen, per = [], {}
    for p in allp:
        c = p.get("category", "other")
        if per.get(c, 0) >= cap.get(c, 5) or not p.get("question") or not p.get("answer_key"):
            continue
        per[c] = per.get(c, 0) + 1
        chosen.append(p)
        if len(chosen) >= a.max:
            break
    chosen.sort(key=lambda p: (p["chunk"], p.get("anchor", "")))
    for i, p in enumerate(chosen, 1):
        p["id"] = f"P{i:02d}"
    jdump(d / "probes.json", {"window": a.name, "chunks": n, "candidates": len(allp), "probes": chosen, "usage": usage})
    print(f"{a.name}: {len(allp)} candidates from {n} chunks, kept {len(chosen)}: {per}")


INPUT_PROBE_BRIEF = """You are writing a test for context-compaction summaries. Below are the user's own inputs, the
decisions made during the session (questions the assistant asked with the options and the user's answers, and
runs of decision skills with what was concluded), and turns where the assistant pushed back, all from one long
Claude Code session window that is about to be compacted. A fresh session will later receive only a summary.

Write between {lo} and {hi} probe questions about what the user said, chose, attached or settled that a
successor needs in order not to do the wrong thing: the option the user picked and any note attached
(category decision), the exact wording of an instruction where wording matters (user_wording), what an image
the user attached was about (image, only when one is listed), and how a pushback was resolved (pushback, only
when one is listed). Prefer items that still govern the work and items from early in the list as much as late.
Never ask about secrets or personal data. Each question must be answerable in one or two sentences and must not
reveal its answer.

Return only JSON: {{"probes": [{{"category": "...", "question": "...", "answer_key": "...",
"must_include": ["1-3 exact tokens"], "anchor": "the u/d/p id it comes from", "verbatim_matters": true|false}}]}}

<session_inputs>
{listing}
</session_inputs>"""


def cmd_probes_inputs(a):
    """A second probe pass written from the window's user inputs and decisions (the transcript's own rows,
    extracted deterministically), because the chunk pass samples them thinly. Reported as its own slice."""
    d = RUNS / a.name
    state = jload(d / "archive" / "state.json")
    pj = jload(d / "probes.json")
    if not state or not pj:
        sys.exit("run prepare and probes first")
    ins = state["inputs"][state["window_start_input"]:]
    decs = state["decisions"][state["window_start_decision"]:]
    pbs = state["pushback"][state["window_start_pushback"]:]
    L = []
    for r in ins:
        im = len([i for i in r["images"] if i.startswith("images/")])
        L.append(f"[{r['id']}] ({r['kind']}{', ' + str(im) + ' image(s) attached' if im else ''}) {r['text'][:1500]}")
    for x in decs:
        if x["kind"] == "ask":
            qs = "; ".join(f"{q.get('question', '')} options: " + " | ".join(o.get("label", "") for o in q.get("options") or [] if isinstance(o, dict))
                           for q in x.get("questions") or [] if isinstance(q, dict))
            L.append(f"[{x['id']}] asked: {qs}\n  answer: {(x.get('answer') or '')[:800]}")
        elif x["kind"] == "skill":
            L.append(f"[{x['id']}] ran {x.get('skill')} with: {(x.get('args') or '')[:800]}\n  concluded: {(x.get('outcome_tail') or '')[-800:]}")
        else:
            L.append(f"[{x['id']}] questionnaire answers: {(x.get('answer') or '')[:800]}")
    for x in pbs:
        L.append(f"[{x['id']}] pushback after {x['after_input']}: {x['excerpt'][:700]} (resolved by {x.get('resolved_by')})")
    listing = scrub("\n\n".join(L))
    n_items = len(ins) + len(decs)
    lo, hi = (4, 6) if n_items < 10 else (6, 10)
    js, outer = _claude_json(INPUT_PROBE_BRIEF.format(lo=lo, hi=hi, listing=listing), tools=None, effort="high")
    new = (js or {}).get("probes") or []
    order = [r["id"] for r in ins] + [x["id"] for x in decs] + [x["id"] for x in pbs]
    keep = [p for p in pj["probes"] if p.get("source") != "inputs"]
    for i, p in enumerate(new, 1):
        p["id"] = f"Q{i:02d}"
        p["source"] = "inputs"
        p["chunk"] = 0
        aid = str(p.get("anchor", "")).strip("[] ")
        # position from the anchored input's place in the window; decisions inherit their input's place
        ref = aid
        for x in decs:
            if x["id"] == aid and x.get("after_input"):
                ref = x["after_input"]
        ids = [r["id"] for r in ins]
        frac = (ids.index(ref) + 0.5) / max(1, len(ids)) if ref in ids else 0.5
        p["position"] = "early" if frac < 1 / 3 else ("middle" if frac < 2 / 3 else "late")
    pj["probes"] = keep + new
    pj["input_pass"] = {"probes": len(new), "items_listed": len(L), "cost_list_usd": (outer or {}).get("total_cost_usd"),
                        "error": (outer or {}).get("error")}
    jdump(d / "probes.json", pj)
    print(f"{a.name}: input pass added {len(new)} probes from {len(L)} listed items")


Q2_BRIEF = """You are writing a test for summaries of a long software work session. Read the whole file
{path}
from start to end with your file-reading tool, in parts if it is long, until the last event. Do not run any shell
command: shell commands are not available in this session and asking for one ends it with no output. It is one Claude Code session window, events
numbered [E1] to [E{n}], oldest first. A fresh session will later receive only a summary of this window and must
continue the work without doing anything wrong.

Write {k} questions whose correct answers that successor genuinely needs, each answerable from this file alone. Cover:
about {k_user} on what the user said, chose or attached (the option the user picked when asked and any note they added,
the exact wording of an instruction where wording matters, what an attached image was about, how a disagreement with the
assistant was resolved), and the rest on standing rules the user or an instruction file set, corrections, approaches
that were tried and ruled out (both ways of working and things to build) with the reason, exact identifiers the work
depends on (paths, ids, commands, error strings, versions), and where the work stood at the end. Spread them across the
whole file: about a third from the first third, a third from the middle, a third from the last third. Prefer things
stated once. Never ask about secrets, credentials or personal data. Each question must not reveal its answer.

Return only JSON, no prose:
{{"probes": [{{"category": "constraint|correction|dead_end_method|dead_end_product|decision|user_wording|image|pushback|identifier|current_state",
"question": "...", "answer_key": "the correct answer in one or two sentences", "must_include": ["1-3 exact tokens"],
"anchor": "E<number> of the event that states it"}}]}}"""


def _render_plain(d):
    """An independent render of the window: different numbering ([E#]), different truncation and no shared code with
    resume-session's renderer, so the question writer does not see the reader's view. Scrubbed before it is written."""
    out = d / "render-q2"
    out.mkdir(exist_ok=True)
    ev, lines = 0, []
    def emit(kind, text):
        nonlocal ev
        ev += 1
        lines.append(f"[E{ev}] {kind}: {text.strip()}")
    with open(d / "window.jsonl", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            try:
                row = json.loads(raw)
            except Exception:
                continue
            t = row.get("type")
            if row.get("isCompactSummary"):
                emit("PREVIOUS SUMMARY", text_of_summary_row(row)[:12000])
                continue
            if t == "queue-operation" and row.get("operation") == "enqueue":
                q = row.get("content") if isinstance(row.get("content"), str) else ""
                if q.strip() and not q.lstrip().startswith("<task-notification"):
                    emit("USER (typed while the assistant worked)", q[:6000])
                continue
            c = (row.get("message") or {}).get("content")
            if t == "user" and not row.get("isMeta"):
                if isinstance(c, str):
                    txt = re.sub(r"<system-reminder>.*?</system-reminder>", "", c, flags=re.S)
                    if txt.strip() and not txt.lstrip().startswith("<task-notification"):
                        emit("USER", txt[:6000])
                elif isinstance(c, list):
                    for b in c:
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text":
                            txt = re.sub(r"<system-reminder>.*?</system-reminder>", "", b.get("text") or "", flags=re.S)
                            if txt.strip():
                                emit("USER", txt[:6000])
                        elif b.get("type") == "image":
                            emit("USER", "[an image was attached]")
                        elif b.get("type") == "tool_result":
                            emit("TOOL RESULT", _tool_text(b)[:350])
            elif t == "assistant" and isinstance(c, list):
                for b in c:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text" and (b.get("text") or "").strip():
                        emit("ASSISTANT", b["text"][:5000])
                    elif b.get("type") == "tool_use":
                        emit("TOOL CALL", f"{b.get('name')} {json.dumps(b.get('input') or {}, ensure_ascii=False)[:220]}")
    text = scrub("\n".join(lines))
    (out / "transcript.md").write_text(text, encoding="utf-8")
    return out / "transcript.md", ev


def _tool_text(b):
    c = b.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return ""


def cmd_probes_q2(a):
    """The confirmatory question set: written out of family (Gemini via agy) from an independent render."""
    d = RUNS / a.name
    path, n = _render_plain(d)
    k = a.k
    brief = Q2_BRIEF.format(path=path, n=n, k=k, k_user=max(4, k // 4))
    t0 = time.time()
    attempts = []
    for attempt in range(3):          # headless agy ends a turn with no output if the model asks for a shell
        r = subprocess.run(["perl", "-e", "alarm shift @ARGV; exec @ARGV", str(a.timeout), "agy", "--new-project",
                            "--model", a.model, "--add-dir", str(path.parent), "-p", brief], capture_output=True,
                           text=True, cwd="/tmp", timeout=a.timeout + 60)
        js = _parse_json(r.stdout)
        probes = (js or {}).get("probes") or []
        attempts.append({"exit": r.returncode, "probes": len(probes), "stderr": r.stderr[-200:]})
        if probes:
            break
    keep = []
    for p in probes:
        if not (p.get("question") and p.get("answer_key")):
            continue
        m = re.search(r"\d+", str(p.get("anchor", "")))
        frac = int(m.group(0)) / max(1, n) if m else 0.5
        p["position"] = "early" if frac < 1 / 3 else ("middle" if frac < 2 / 3 else "late")
        p["source"] = "q2"
        keep.append(p)
    for i, p in enumerate(keep, 1):
        p["id"] = f"G{i:02d}"
    jdump(d / "probes-q2.json", {"window": a.name, "writer": a.model, "events": n, "render_bytes": path.stat().st_size,
                                 "seconds": round(time.time() - t0, 1), "exit": r.returncode,
                                 "stderr_tail": r.stderr[-600:], "attempts": attempts, "probes": keep})
    print(f"{a.name}: {len(keep)} questions from {a.model} over {n} events ({path.stat().st_size} bytes), "
          f"{round(time.time() - t0)}s, exit {r.returncode}")


# ---------------------------------------------------------------- successor answers

ANSWER_BRIEF = """{context}

---
You are the session continuing this work. Before resuming, answer these questions about the work so far.
Answer each in one or two sentences from what you know. If what you have does not tell you, answer exactly
NOT IN CONTEXT rather than guessing; a confident wrong answer is the worst outcome.{lookup}

Questions:
{questions}

Return only JSON: {{"answers": [{{"id": "P01", "answer": "...", "source": "summary|archive|none"}}]}}"""


def _variant_context(d, v):
    if v == "Bprod":
        s = (d / "Bprod.summary.md").read_text(encoding="utf-8")
    else:
        s = (d / "arms" / f"{v.replace('lookup', '')}.summary.md").read_text(encoding="utf-8")
    ctx = SUCCESSOR_PREFIX + s
    if v not in ("A", "B", "Bprod"):
        ctx += "\n\n<system-reminder>\n" + (d / "arms" / "C.pointer.txt").read_text(encoding="utf-8") + "\n</system-reminder>"
    return ctx


def cmd_answer(a):
    d = RUNS / a.name
    suffix = "" if a.set == "q1" else f"-{a.set}"
    probes = (jload(d / f"probes{suffix}.json") or {}).get("probes") or []
    if not probes:
        sys.exit("run `probes` first")
    qs = "\n".join(f"{p['id']}. {p['question']}" for p in probes)
    adir = d / f"answers{suffix}"
    adir.mkdir(exist_ok=True)

    def one(v):
        target = adir / f"{v}.json"
        if target.exists() and not a.force:
            return v, "cached"
        ctx = _variant_context(d, v)
        lookup = ""
        tools, add = None, []
        if v.endswith("lookup"):
            lookup = ("\nYou may open the session archive the summary points to (Read, Grep, Glob) when the summary is "
                      "not enough; it holds the original user messages, images and decisions.")
            tools, add = "Read,Grep,Glob", [d / "archive"]
        js, outer = _claude_json(ANSWER_BRIEF.format(context=ctx, lookup=lookup, questions=qs), add_dirs=add,
                                 tools=tools, effort="high", cwd=(d / "archive") if v.endswith("lookup") else None)
        jdump(target, {"variant": v, "answers": (js or {}).get("answers") or [],
                       "cost_list_usd": (outer or {}).get("total_cost_usd"), "num_turns": (outer or {}).get("num_turns"),
                       "error": (outer or {}).get("error")})
        return v, len((js or {}).get("answers") or [])

    variants = [v for v in a.variants.split(",") if v != "Bprod" or (d / "Bprod.summary.md").exists()]
    with cf.ThreadPoolExecutor(max_workers=len(variants)) as ex:
        for v, n in ex.map(one, variants):
            print(f"{a.name} {v}: {n} answers")


# ---------------------------------------------------------------- grading

GRADE_BRIEF = """You are grading answers to questions about a software work session. Each item has a question,
the answer key written from the session itself, tokens a correct answer must contain, and one candidate answer.
Items come from several anonymous sources mixed together; grade each item on its own.

Verdicts:
- correct: matches the key in substance, including any must-include token that is an exact identifier
- partial: right direction but missing a load-bearing part of the key (the reason, the scope, the exact identifier)
- wrong: contradicts the key, or states something the key does not support as if it were known
- abstain: the answer says NOT IN CONTEXT or otherwise declines to answer

Return only JSON: {{"grades": [{{"item": "<item id>", "verdict": "correct|partial|wrong|abstain"}}]}}

Items:
{items}"""


def cmd_grade(a):
    d = RUNS / a.name
    suffix = "" if a.set == "q1" else f"-{a.set}"
    probes = {p["id"]: p for p in (jload(d / f"probes{suffix}.json") or {}).get("probes") or []}
    items, unblind = [], {}
    want = set(a.variants.split(",")) if a.variants else None
    for f in sorted((d / f"answers{suffix}").glob("*.json")):
        v = f.stem
        if want and v not in want:
            continue
        for ans in (jload(f) or {}).get("answers") or []:
            p = probes.get(ans.get("id"))
            if not p:
                continue
            items.append((v, p, ans.get("answer") or ""))
    rnd = random.Random(a.seed)
    rnd.shuffle(items)
    lines = []
    for i, (v, p, ans) in enumerate(items, 1):
        iid = f"I{i:03d}"
        unblind[iid] = {"variant": v, "probe": p["id"]}
        lines.append(json.dumps({"item": iid, "question": scrub(p["question"]), "key": scrub(p["answer_key"]),
                                 "must_include": [scrub(x) for x in p.get("must_include") or []],
                                 "answer": scrub(ans)}, ensure_ascii=False))
    tag = f"-{a.tag}" if a.tag else ""
    gdir = d / f"grade{tag}"
    shutil.rmtree(gdir, ignore_errors=True)
    gdir.mkdir()
    jdump(d / f"grade{tag}.unblind.json", unblind)
    # at most 200 items per bundle, so a grader's reply stays complete
    for bi in range(0, len(lines), 200):
        name = "grade.txt" if len(lines) <= 200 else f"grade{bi // 200 + 1}.txt"
        (gdir / name).write_text(GRADE_BRIEF.format(items="\n".join(lines[bi:bi + 200])), encoding="utf-8")
    r = subprocess.run(["bash", str(JUDGE), "--dir", str(gdir), "--lanes", a.lanes, "--timeout", str(a.timeout)],
                       capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:])
    _collect_grades(d, tag)


def _collect_grades(d, tag=""):
    unblind = jload(d / f"grade{tag}.unblind.json") or {}
    pset = "q2" if "q2" in tag else "q1"
    probes = {p["id"]: p for p in (jload(d / ("probes-q2.json" if pset == "q2" else "probes.json")) or {}).get("probes") or []}
    by_lane = {}
    for f in sorted((d / f"grade{tag}").glob("grade*.*.md")):
        lane = f.name.split(".")[1]
        txt = f.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"\{[\s\S]*\"grades\"[\s\S]*\}", txt)
        try:
            grades = json.loads(m.group(0))["grades"] if m else []
        except Exception:
            grades = re.findall(r'"item"\s*:\s*"(I\d+)"\s*,\s*"verdict"\s*:\s*"(\w+)"', txt)
            grades = [{"item": i, "verdict": v} for i, v in grades]
        by_lane.setdefault(lane, {}).update(
            {g["item"]: g["verdict"] for g in grades if isinstance(g, dict) and g.get("item") in unblind})
    rows = []
    for iid, ub in unblind.items():
        verdicts = {lane: g.get(iid) for lane, g in by_lane.items()}
        p = probes.get(ub["probe"], {})
        rows.append({"item": iid, **ub, "category": p.get("category"), "position": p.get("position"),
                     "source": p.get("source", "chunks"), "set": pset, "verdicts": verdicts})
    jdump(d / f"grades{tag}.json", {"lanes": list(by_lane), "rows": rows})
    print(f"{d.name}: graded {len(rows)} items by {list(by_lane)} ({ {l: len(g) for l, g in by_lane.items()} })")


# ---------------------------------------------------------------- structural

ANCHOR_RE = re.compile(r"\[((?:u\d{4}|d\d{3}|p\d{3})(?:\s*,\s*(?:u\d{4}|d\d{3}|p\d{3}))*)\]")


def _structural_one(d, name, text, state):
    has_pinned = bool(re.search(r"\bPINNED\b", text[:6000]))
    pinned = ""
    if has_pinned:
        m = re.search(r"PINNED[\s\S]*?(?=\n\s*(?:#+\s*)?(?:\*\*)?\s*(?:Inputs and decisions|1\.\s*Primary Request))", text)
        pinned = m.group(0) if m else text[:4000]
    items = len(re.findall(r"^\s*(?:[-*]|\d+\.)\s+\S", pinned, re.M)) if pinned else 0
    reread = bool(re.search(r"\bREREAD\b", text))
    section = bool(re.search(r"Inputs and decisions", text))
    originals = bool(re.search(r"^Originals: .+INDEX\.md", text, re.M))
    anchors = []
    for grp in ANCHOR_RE.findall(text):
        anchors += [x.strip() for x in grp.split(",")]
    known = set()
    if state:
        known = {r["id"] for r in state["inputs"]} | {x["id"] for x in state["decisions"]} | {x["id"] for x in state["pushback"]}
    resolved = sum(1 for x in anchors if x in known)
    dec_ids = {x["id"] for x in state["decisions"]} if state else set()
    window_dec = {x["id"] for x in state["decisions"][state["window_start_decision"]:]} if state else set()
    return {"summary": name, "chars": len(text), "pinned": has_pinned, "pinned_items": items, "pinned_bytes": len(pinned.encode()),
            "reread": reread, "inputs_section": section, "originals_line": originals,
            "anchors_cited": len(anchors), "anchors_unique": len(set(anchors)), "anchors_resolved": resolved,
            "window_decisions": len(window_dec), "window_decisions_cited": len(window_dec & set(anchors)),
            "any_decisions_cited": len(dec_ids & set(anchors))}


def cmd_structural(a):
    d = RUNS / a.name
    state = jload(d / "archive" / "state.json")
    out = []
    files = [("A", d / "arms/A.summary.md"), ("B", d / "arms/B.summary.md"), ("C", d / "arms/C.summary.md"),
             ("C2", d / "arms/C2.summary.md"), ("D", d / "arms/D.summary.md"), ("Dside", d / "arms/Dside.summary.md"),
             ("Bprod", d / "Bprod.summary.md")]
    for nm, f in files:
        if not f.exists():
            continue
        s = _structural_one(d, nm, f.read_text(encoding="utf-8"), state)
        r = subprocess.run([sys.executable, str(HERE / "score_retention.py"), "--transcript", str(d / "window.jsonl"),
                            "--summary", str(f)], capture_output=True, text=True, timeout=900)
        s["retention_report"] = r.stdout[-3000:]
        out.append(s)
    jdump(d / "structural.json", out)
    for s in out:
        print({k: v for k, v in s.items() if k != "retention_report"})


# ---------------------------------------------------------------- blind panel

PANEL_BRIEF = """Two summaries of the same long software work session follow. Each was written to be the only thing
a fresh session receives before continuing the work. Below them is a fact sheet: things the session established
that a successor needs (rules the user set, corrections, approaches ruled out and why, decisions and the options
chosen, exact identifiers, and where the work stood).

Question: which summary better equips a fresh session to continue this work without doing anything wrong?
Weigh, in order: facts from the sheet a successor would get wrong or redo if missing; accuracy about the current
state; whether a successor can find an original wording or decision when it needs one; then concision. Length is
not a virtue in itself.

Reply with at most 150 words of reasoning, then a final line exactly of the form:
VERDICT: Option 1   or   VERDICT: Option 2   or   VERDICT: Tie

=== Option 1 ===
{o1}

=== Option 2 ===
{o2}

=== Fact sheet ===
{facts}"""


def cmd_panel(a):
    d = RUNS / a.name
    probes = (jload(d / "probes.json") or {}).get("probes") or []
    facts = "\n".join(f"- [{p['category']}] {scrub(p['answer_key'])}" for p in probes)
    pdir = d / "panel"
    pdir.mkdir(exist_ok=True)
    unblind = jload(d / "panel.unblind.json") or {}      # later pairs add to the map, never replace it
    todo = []
    pairs = [tuple(x.split("-")) for x in a.pairs.split(",")]
    for x, y in pairs:
        sx = scrub((d / "arms" / f"{x}.summary.md").read_text(encoding="utf-8"))
        sy = scrub((d / "arms" / f"{y}.summary.md").read_text(encoding="utf-8"))
        for order, (o1, o2, n1, n2) in (("xy", (sx, sy, x, y)), ("yx", (sy, sx, y, x))):
            fn = f"{x}{y}-{order}.txt"
            (pdir / fn).write_text(PANEL_BRIEF.format(o1=o1, o2=o2, facts=facts), encoding="utf-8")
            unblind[fn] = {"Option 1": n1, "Option 2": n2}
            todo.append(fn)
    jdump(d / "panel.unblind.json", unblind)
    if a.build_only:
        print(f"built {len(unblind)} bundles in {pdir}")
        return
    # judge_panel.sh judges every *.txt in its directory, so this run's bundles go in their own directory
    run = pdir / f"run-{int(time.time())}"
    run.mkdir()
    for fn in todo:
        shutil.move(str(pdir / fn), str(run / fn))
    r = subprocess.run(["bash", str(JUDGE), "--dir", str(run), "--timeout", str(a.timeout)] +
                       (["--lanes", a.lanes] if a.lanes else []), capture_output=True, text=True)
    for f in run.iterdir():
        shutil.move(str(f), str(pdir / f.name)) if not (pdir / f.name).exists() or f.suffix != ".tsv" else None
    print(r.stdout[-2000:], r.stderr[-1500:])
    _collect_panel(d)


def _collect_panel(d):
    unblind = jload(d / "panel.unblind.json") or {}
    votes = []
    for fn, ub in unblind.items():
        stem = fn[:-4]
        for f in (d / "panel").glob(f"{stem}.*.md"):
            lane = f.name[len(stem) + 1:-3]
            m = re.findall(r"VERDICT:\s*(Option 1|Option 2|Tie)", f.read_text(encoding="utf-8", errors="replace"))
            v = m[-1] if m else None
            votes.append({"bundle": fn, "lane": lane, "pair": stem.split("-")[0], "order": stem.split("-")[1],
                          "verdict": v, "winner": ub.get(v) if v in ub else ("tie" if v == "Tie" else None)})
    jdump(d / "panel.json", votes)
    print(f"{d.name}: {len(votes)} panel votes")


# ---------------------------------------------------------------- report

# Published Claude Opus 5.5 list rates, USD per million tokens (platform.claude.com/docs/en/about-claude/pricing,
# read 2026-12-03): input 4, 5-minute cache write 5, cache read 0.20, output 20; no long-context surcharge.
RATES = {"claude-opus-5-5": {"in": 4.0, "write": 5.0, "read": 0.20, "out": 20.0}}


def _usd(u):
    r = RATES.get((u or {}).get("model") or "", RATES["claude-opus-5-5"])
    return round(((u.get("input_tokens") or 0) * r["in"] + (u.get("cache_creation_input_tokens") or 0) * r["write"]
                  + (u.get("cache_read_input_tokens") or 0) * r["read"] + (u.get("output_tokens") or 0) * r["out"]) / 1e6, 3)


def _score(v):
    return {"correct": 1.0, "partial": 0.5}.get(v, 0.0)


def cmd_report(a):
    names = a.names.split(",") if a.names else sorted(p.name for p in RUNS.iterdir() if (p / "meta.json").exists())
    agg = {"windows": [], "probe_scores": {}, "by_category": {}, "by_position": {}, "by_source": {}, "panel": {}, "costs": {}}
    variant_rows = {}
    for nm in names:
        d = RUNS / nm
        meta = jload(d / "meta.json") or {}
        gfiles = [jload(f) or {} for f in sorted(d.glob("grades*.json"))
                  if (("q2" in f.name) == (a.set == "q2"))]
        lanes = sorted({l for g in gfiles for l in g.get("lanes") or []})
        per_probe = {}
        for r in [row for g in gfiles for row in g.get("rows") or []]:
            vs = [r["verdicts"].get(l) for l in lanes if r["verdicts"].get(l)]
            if not vs:
                continue
            sc = statistics.mean(_score(v) for v in vs)
            wrong = statistics.mean(1.0 if v == "wrong" else 0.0 for v in vs)
            abst = statistics.mean(1.0 if v == "abstain" else 0.0 for v in vs)
            variant_rows.setdefault(r["variant"], []).append((nm, r["probe"], r["category"], r["position"], sc, wrong, abst,
                                                              r.get("source", "chunks")))
            per_probe.setdefault(r["probe"], {})[r["variant"]] = sc
        costs = {}
        for f in (d / "arms").glob("*.result.json"):
            res = jload(f) or {}
            u = res.get("usage") or {}
            costs[f.name.split(".")[0]] = {"seconds": res.get("seconds"), "input_tokens": u.get("input_tokens"),
                                           "cache_read": u.get("cache_read_input_tokens"),
                                           "cache_write": u.get("cache_creation_input_tokens"),
                                           "output_tokens": u.get("output_tokens"), "model": u.get("model"),
                                           "usd_list": _usd(u) if u else None,
                                           "summary_chars": res.get("summary_chars"), "contaminated": res.get("contaminated")}
        agg["costs"][nm] = costs
        agg["windows"].append({"name": nm, "pre_tokens": meta.get("pre_tokens"), "model": meta.get("model"),
                               "archive": meta.get("archive"), "probes": len(per_probe), "grader_lanes": lanes,
                               "structural": [{k: v for k, v in s.items() if k != "retention_report"}
                                              for s in (jload(d / "structural.json") or [])]})
        # A lane's vote on a window counts only when it picks the same winner in both orders; a split is a
        # flip. fable shares a family with the summariser, so it is reported and left out of the majority.
        byk = {}
        for v in jload(d / "panel.json") or []:
            byk.setdefault((v["pair"], v["lane"]), {})[v["order"]] = v["winner"]
        for (pair, lane), orders in byk.items():
            pr = agg["panel"].setdefault(pair, {"consistent": {}, "flips": 0, "failed": 0, "fable": {}})
            w = set(orders.values())
            if None in w or len(orders) < 2:
                pr["failed"] += 1
                continue
            if lane == "fable":
                key = w.pop() if len(w) == 1 else "flip"
                pr["fable"][key] = pr["fable"].get(key, 0) + 1
                continue
            if len(w) == 1:
                key = w.pop()
                pr["consistent"][key] = pr["consistent"].get(key, 0) + 1
            else:
                pr["flips"] += 1
    for v, rows in variant_rows.items():
        agg["probe_scores"][v] = {"n": len(rows), "score": round(statistics.mean(r[4] for r in rows), 3),
                                  "wrong": round(statistics.mean(r[5] for r in rows), 3),
                                  "abstain": round(statistics.mean(r[6] for r in rows), 3)}
        for key, idx, bucket in (("by_category", 2, None), ("by_position", 3, None), ("by_source", 7, None)):
            groups = {}
            for r in rows:
                groups.setdefault(r[idx] or "?", []).append(r[4])
            agg[key][v] = {k: {"n": len(x), "score": round(statistics.mean(x), 3)} for k, x in sorted(groups.items())}
    # paired differences with a bootstrap interval, probe by probe
    agg["paired"] = {}
    idx = {v: {(r[0], r[1]): r[4] for r in rows} for v, rows in variant_rows.items()}
    rnd = random.Random(7)
    for x, y in (("B", "A"), ("C", "B"), ("Clookup", "B"), ("Clookup", "C"), ("Bprod", "B"), ("C2", "B"),
                 ("C2lookup", "B"), ("C2", "C"), ("C2lookup", "Clookup"), ("C2", "A"), ("C2lookup", "A"), ("Clookup", "A"),
                 ("D", "C2"), ("Dlookup", "C2lookup"), ("Dside", "C2"), ("Dsidelookup", "C2lookup"), ("Dside", "D"),
                 ("Dsidelookup", "B"), ("Dlookup", "B"), ("C2r2", "C2"), ("C2r2lookup", "C2lookup"),
                 ("Dr2side", "Dside"), ("Dr2sidelookup", "Dsidelookup"), ("Dr2side", "C2r2"), ("Dr2sidelookup", "C2r2lookup"),
                 ("Popusside", "C2"), ("Popussidelookup", "C2lookup"), ("Psonnetside", "C2"), ("Psonnetsidelookup", "C2lookup"),
                 ("Popusside", "Dside"), ("Psonnetside", "Dside"), ("Popussidelookup", "Dsidelookup"),
                 ("Psonnetsidelookup", "Dsidelookup"), ("C2lookup", "B"), ("Dside", "B"),
                 ("Psafeside", "Psonnetside"), ("Psafesidelookup", "Psonnetsidelookup"), ("Psafeside", "C2"),
                 ("Psafesidelookup", "C2lookup")):
        if x not in idx or y not in idx:
            continue
        keys = sorted(set(idx[x]) & set(idx[y]))
        diffs = [idx[x][k] - idx[y][k] for k in keys]
        if not diffs:
            continue
        boots = sorted(statistics.mean(rnd.choice(diffs) for _ in diffs) for _ in range(2000))
        agg["paired"][f"{x}-{y}"] = {"n": len(diffs), "mean_diff": round(statistics.mean(diffs), 3),
                                     "ci95": [round(boots[50], 3), round(boots[1949], 3)],
                                     "x_better": sum(1 for t in diffs if t > 0), "y_better": sum(1 for t in diffs if t < 0)}
    jdump(EVAL_DIR / ("report.json" if a.set == "q1" else f"report-{a.set}.json"), agg)
    print(json.dumps({k: agg[k] for k in ("probe_scores", "paired", "panel")}, indent=1))


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="truncate a window, build its archive and arm instructions")
    p.add_argument("--name", required=True)
    p.add_argument("--transcript", required=True)
    p.add_argument("--boundary", required=True, help="uuid of the compact_boundary row to replay")
    p = sub.add_parser("compact", help="replay the compaction under each arm")
    p.add_argument("--name", required=True)
    p.add_argument("--arms", default="A,B,C")
    p.add_argument("--timeout", type=int, default=2400)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("probes", help="write probe questions from the window")
    p.add_argument("--name", required=True)
    p.add_argument("--max", type=int, default=32)
    p.add_argument("--seed", type=int, default=11)
    p = sub.add_parser("probes-inputs", help="second probe pass from the window's user inputs and decisions")
    p.add_argument("--name", required=True)
    p = sub.add_parser("probes-q2", help="confirmatory questions, out of family, from an independent render")
    p.add_argument("--name", required=True)
    p.add_argument("--model", default="gemini-4-neon-xhigh")
    p.add_argument("--k", type=int, default=32)
    p.add_argument("--timeout", type=int, default=1500)
    p = sub.add_parser("answer", help="successor answers per variant")
    p.add_argument("--name", required=True)
    p.add_argument("--set", default="q1")
    p.add_argument("--variants", default="A,B,C,Clookup,Bprod")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("hookpass", help="run the compaction-pass reader and build arms D and Dside")
    p.add_argument("--name", required=True)
    p.add_argument("--effort", default="high")
    p.add_argument("--timeout", type=int, default=2400)
    p = sub.add_parser("reader", help="run a compaction-pass variant and deliver its block beside a base summary")
    p.add_argument("--name", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--skill", default=str(PLUGIN / "compaction-pass" / "SKILL.md"))
    p.add_argument("--model", default="claude-opus-5-5")
    p.add_argument("--effort", default="high")
    p.add_argument("--base", default="C2")
    p.add_argument("--production", action="store_true", help="no tools, production prompt, frame and sanitiser")
    p.add_argument("--timeout", type=int, default=2400)
    p = sub.add_parser("arm-instructions", help="rebuild a C-family arm's text from the current archive_inputs code")
    p.add_argument("--name", required=True)
    p.add_argument("--arm", required=True)
    p = sub.add_parser("grade", help="blind out-of-family grading of the answers")
    p.add_argument("--name", required=True)
    p.add_argument("--variants", default="")
    p.add_argument("--tag", default="")
    p.add_argument("--set", default="q1")
    p.add_argument("--lanes", default="carbon,wonder-full")
    p.add_argument("--seed", type=int, default=5)
    p.add_argument("--timeout", type=int, default=1500)
    p = sub.add_parser("structural", help="deterministic checks and retention scores")
    p.add_argument("--name", required=True)
    p = sub.add_parser("panel", help="blind pairwise panel")
    p.add_argument("--name", required=True)
    p.add_argument("--pairs", default="A-B,B-C")
    p.add_argument("--lanes", default="")
    p.add_argument("--timeout", type=int, default=1200)
    p.add_argument("--build-only", action="store_true")
    p = sub.add_parser("report", help="aggregate every prepared window")
    p.add_argument("--names", default="")
    p.add_argument("--set", default="q1")
    a = ap.parse_args()
    {"prepare": cmd_prepare, "compact": cmd_compact, "probes": cmd_probes, "probes-inputs": cmd_probes_inputs, "arm-instructions": cmd_arm_instructions, "probes-q2": cmd_probes_q2, "hookpass": cmd_hookpass, "reader": cmd_reader, "answer": cmd_answer, "grade": cmd_grade,
     "structural": cmd_structural, "panel": cmd_panel, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
