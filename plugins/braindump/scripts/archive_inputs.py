#!/usr/bin/env python3
"""archive_inputs.py: keep every user input, image and decision out of the compaction's reach.

A compaction summary paraphrases. This script does not: it reads the Claude Code session
transcript and writes, beside it and outside any repository, a verbatim archive of

  - every user input (typed, queued mid-turn, slash commands, interrupts), with pasted images
    decoded into images/;
  - every decision: AskUserQuestion answers (with the user's notes), clarify / decision-panel /
    feedback-panel runs and what they concluded, Lookout questionnaire answers, and the decision
    or review pages those runs wrote;
  - every candidate pushback: a turn where the assistant objected to, questioned or declined what
    the user asked, with the user input that resolved it.

Each record gets a stable anchor (u0042, d003, p007). The compaction summary cites anchors instead
of reproducing originals, and a later session opens the archive when exact wording, an image or a
decision's options matter. That is the "conditional lookup": the summary stays short, the originals
stay one grep away.

Modes
-----
  --hook precompact     PreCompact hook. Reads the hook JSON on stdin, updates the archive, prints
                        the instruction block Claude Code merges into the compaction prompt (kept
                        under the harness's 10,000-character cap per hook). Always exits 0.
  --hook sessionstart   SessionStart hook (matcher "compact"). Prints a short pointer to the archive
                        so it survives even when a summary drops the reference. Always exits 0.
  --transcript PATH     Manual / eval use. Build the archive for one transcript; --until-uuid stops
                        at a row (a compact_boundary) to reproduce what the hook would have seen.

Stdlib only. The archive lives at $BRAINDUMP_ARCHIVE_DIR or ~/.claude/braindump/archive/, keyed by
project and session, with 0700 directories and 0600 files: it holds the user's words verbatim.
"""
import argparse
import base64
import json
import os
import pathlib
import re
import sys
import time

VERSION = 1
HOOK_CHAR_CAP = 9000          # Claude Code cuts each PreCompact hook's stdout at 10,000 characters
GIST = 96                     # characters of an input shown in an index line
MARKER = "braindump input archive v1"

DECISION_SKILL_RE = re.compile(r"(?:^|[:/])(clarify|decision-panel|feedback-panel)(?::|$)")
QUESTIONNAIRE_RE = re.compile(r"questionnaire_answers|get_questionnaire_answers")
ARTIFACT_RE = re.compile(r"[\w~./\-]*docs/(?:decisions|reviews)/[\w./\-]+")
LANE_OUT_RE = re.compile(r"/tmp/so-(?:opus|neon|grok|wonder)\.md")
SLASH_RE = re.compile(r"<command-name>\s*(/?[^<\s]+)\s*</command-name>", re.S)
ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
WRAPPER_RE = re.compile(
    r"<(system-reminder|user-prompt-submit-hook|local-command-caveat|local-command-stdout|"
    r"command-message|command-name|command-args|command-contents)>.*?</\1>", re.S)
# Pushback: the assistant objecting to, questioning or declining the request. A keyword net, so the
# records are candidates for the summariser and the reader to judge, never a count to report.
PUSHBACK_RE = re.compile(
    r"(push(?:ing)? back|I disagree|I'?d (?:recommend|advise|argue|suggest) against|"
    r"I (?:don'?t|do not) recommend|I won'?t (?!guess|know|be\b|have\b|need\b|bother)|I'?m not going to|I (?:can'?t|cannot) (?:do|help with) that|"
    r"rather than what you asked|instead of what you asked|that would (?:break|undo|lose|overwrite|delete|wipe)|"
    r"before I do that|are you sure|not a good idea|I'?d hold off|I'?d rather not|"
    r"(?:that|this) (?:isn'?t|is not) (?:right|correct|true|what)|you may be (?:mistaken|wrong)|"
    r"the request looks mistaken|looks mistaken|a better approach (?:exists|is|would be)|"
    r"I'?d question|I'?m declining|I have to decline|I need to flag|one concern)", re.I)

INTERESTING_ASSISTANT = ('"type":"text"', '"AskUserQuestion"', '"Skill"', "questionnaire", "docs/decisions",
                         "docs/reviews", '"Write"')


# ---------------------------------------------------------------- small helpers

def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _gist(s, n=GIST):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


CROSS_RE = re.compile(r'<cross-session-message[^>]*?from-name="([^"]*)"[^>]*>(.*?)(?:</cross-session-message>|$)', re.S)


def _input_gist(r, n=GIST):
    """One line for an index: another session's message names its sender, not its envelope."""
    if r["kind"] == "from-session":
        m = CROSS_RE.search(r["text"])
        if m:
            return _gist(f"from session '{m.group(1)}': {m.group(2)}", n)
    return _gist(r["text"], n)


def _strip(s):
    return WRAPPER_RE.sub(" ", s or "").strip()


def _text_blocks(content):
    if isinstance(content, str):
        return [content]
    out = []
    if isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                out.append(b.get("text") or "")
    return out


def _tool_result_text(block):
    c = block.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return ""


def archive_dir_for(transcript, session_id=None):
    """~/.claude/braindump/archive/<project-dir-name>/<session-id>[/subagents/<agent>]."""
    root = pathlib.Path(os.environ.get("BRAINDUMP_ARCHIVE_DIR") or (pathlib.Path.home() / ".claude/braindump/archive"))
    t = pathlib.Path(transcript)
    if t.parent.name == "subagents":            # <project>/<session>/subagents/agent-x.jsonl
        project, sess = t.parent.parent.parent.name, t.parent.parent.name
        return root / project / sess / "subagents" / t.stem
    return root / t.parent.name / (session_id or t.stem)


def _mkdir(p):
    p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p, 0o700)
    except OSError:
        pass


def _write(p, data, binary=False):
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as fh:
        fh.write(data)
    os.replace(tmp, p)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


# ---------------------------------------------------------------- the model

def empty_state(transcript):
    return {"version": VERSION, "transcript": str(transcript), "offset": 0, "size": 0,
            "inputs": [], "decisions": [], "pushback": [], "boundaries": 0,
            "window_start_input": 0, "window_start_decision": 0, "window_start_pushback": 0,
            "pending_asks": {}, "open_decision": None, "turn": None, "updated": None}


class Archiver:
    def __init__(self, transcript, out, state=None):
        self.transcript = pathlib.Path(transcript)
        self.out = pathlib.Path(out)
        self.s = state or empty_state(transcript)

    # anchors
    def _next(self, kind):
        lst = {"u": self.s["inputs"], "d": self.s["decisions"], "p": self.s["pushback"]}[kind]
        return f"{kind}{len(lst) + 1:04d}" if kind == "u" else f"{kind}{len(lst) + 1:03d}"

    def _add_input(self, row, kind, text, images=None, queued_key=None):
        # A message typed mid-turn is stored as a queue-operation and often delivered again later as
        # a plain user row. Record it once, at the moment it was typed.
        norm = re.sub(r"\s+", " ", text).strip()
        if kind != "queued" and norm:
            for rec in reversed(self.s["inputs"][-60:]):
                if rec["kind"] == "queued" and not rec.get("delivered") and rec.get("norm") == norm:
                    rec["delivered"] = row.get("timestamp")
                    self._on_user_turn(rec["id"])
                    return rec["id"]
        uid = self._next("u")
        rec = {"id": uid, "ts": row.get("timestamp"), "uuid": row.get("uuid"), "kind": kind,
               "text": text, "norm": norm, "images": []}
        for i, (media, data) in enumerate(images or [], 1):
            ext = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}.get(media, "bin")
            name = f"{uid}-{i}.{ext}"
            try:
                _mkdir(self.out / "images")
                _write(self.out / "images" / name, base64.b64decode(data), binary=True)
                rec["images"].append(f"images/{name}")
            except Exception as e:  # a bad image must never cost the text
                rec["images"].append(f"(image {i} not decoded: {type(e).__name__})")
        self.s["inputs"].append(rec)
        if kind != "queued":
            self._on_user_turn(uid)
        return uid

    def _on_user_turn(self, uid):
        for p in reversed(self.s["pushback"][-5:]):
            if not p.get("resolved_by"):
                p["resolved_by"] = uid
        od = self.s.get("open_decision")
        if od is not None:
            self.s["open_decision"] = None
        self.s["turn"] = {"after": uid, "pushback_done": False, "texts": 0}

    def _decision(self, row, kind, **kw):
        did = self._next("d")
        after = self.s["inputs"][-1]["id"] if self.s["inputs"] else None
        rec = {"id": did, "ts": row.get("timestamp"), "kind": kind, "after_input": after,
               "outcome_head": "", "outcome_tail": "", "artifacts": [], "linked": []}
        rec.update(kw)
        self.s["decisions"].append(rec)
        return rec

    def _find_decision(self, did):
        for d in reversed(self.s["decisions"]):
            if d["id"] == did:
                return d
        return None

    # row handlers
    def feed(self, row):
        t = row.get("type")
        if t == "system" and row.get("subtype") == "compact_boundary":
            self.s["boundaries"] += 1
            self.s["window_start_input"] = len(self.s["inputs"])
            self.s["window_start_decision"] = len(self.s["decisions"])
            self.s["window_start_pushback"] = len(self.s["pushback"])
            self.s["open_decision"] = None
            self.s["turn"] = None
            return
        if t == "queue-operation" and row.get("operation") == "enqueue":
            q = row.get("content")
            q = q if isinstance(q, str) else "\n".join(_text_blocks(q))
            qs = q.strip()
            if not qs or qs.startswith("<task-notification"):
                return
            kind = "from-session" if qs.startswith("<cross-session-message") else "queued"
            self._add_input(row, kind, qs)
            return
        if t == "user":
            self._user(row)
        elif t == "assistant":
            self._assistant(row)

    def _user(self, row):
        if row.get("isMeta") or row.get("isCompactSummary"):
            return
        content = (row.get("message") or {}).get("content")
        if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    self._tool_result(row, b)
            return
        texts = _text_blocks(content)
        raw = "\n".join(texts)
        images = []
        if isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "image":
                    src = b.get("source") or {}
                    if src.get("type") == "base64" and src.get("data"):
                        images.append((src.get("media_type", "image/png"), src["data"]))
        lead = raw.lstrip()
        if lead.startswith(("<task-notification", "<local-command-stdout", "<local-command-caveat")) and not images:
            return
        m = SLASH_RE.search(raw)
        if m and lead.startswith(("<command-name", "<command-message")):
            cmd = m.group(1).strip()
            cmd = cmd if cmd.startswith("/") else "/" + cmd
            am = ARGS_RE.search(raw)
            args = (am.group(1) if am else "").strip()
            uid = self._add_input(row, "slash", (cmd + (" " + args if args else "")).strip())
            if DECISION_SKILL_RE.search(cmd.lstrip("/")):
                rec = self._decision(row, "skill", skill=cmd.lstrip("/"), args=args, after_input=uid)
                self.s["open_decision"] = rec["id"]
            return
        text = _strip(raw)
        if lead.startswith("[Request interrupted"):
            self._add_input(row, "interrupt", text[:200])
            return
        if lead.startswith("<cross-session-message"):
            self._add_input(row, "from-session", raw.strip())
            return
        if not text and not images:
            return
        self._add_input(row, "typed", text, images)

    def _assistant(self, row):
        content = (row.get("message") or {}).get("content") or []
        if not isinstance(content, list):
            return
        od = self._find_decision(self.s["open_decision"]) if self.s.get("open_decision") else None
        for b in content:
            if not isinstance(b, dict):
                continue
            bt = b.get("type")
            if bt == "text":
                txt = b.get("text") or ""
                turn = self.s.get("turn")
                if turn is not None:
                    turn["texts"] = turn.get("texts", 0) + 1
                # Only the first three text blocks of a turn: an objection comes first, and later
                # narration in a long agentic turn matches the same cues for unrelated reasons.
                if turn and not turn.get("pushback_done") and turn["texts"] <= 3:
                    m = PUSHBACK_RE.search(txt)
                    if m:
                        a, z = max(0, m.start() - 350), min(len(txt), m.end() + 350)
                        self.s["pushback"].append({
                            "id": self._next("p"), "ts": row.get("timestamp"), "after_input": turn["after"],
                            "cue": m.group(0), "excerpt": ("…" if a else "") + txt[a:z].strip() + ("…" if z < len(txt) else ""),
                            "resolved_by": None})
                        turn["pushback_done"] = True
                if od is not None:
                    if not od["outcome_head"]:
                        od["outcome_head"] = txt.strip()[:600]
                    od["outcome_tail"] = (od["outcome_tail"] + "\n" + txt.strip())[-1500:]
            elif bt == "tool_use":
                name = b.get("name") or ""
                inp = b.get("input") or {}
                if name == "AskUserQuestion":
                    rec = self._decision(row, "ask", questions=inp.get("questions") or [], answer=None,
                                         in_decision=od["id"] if od else None)
                    self.s["pending_asks"][b.get("id")] = rec["id"]
                    if od is not None:
                        od["linked"].append(rec["id"])
                elif name == "Skill" and DECISION_SKILL_RE.search(str(inp.get("skill", ""))):
                    rec = self._decision(row, "skill", skill=str(inp.get("skill")), args=str(inp.get("args") or "")[:2000])
                    self.s["open_decision"] = rec["id"]
                    od = rec
                elif QUESTIONNAIRE_RE.search(name):
                    rec = self._decision(row, "questionnaire", tool=name, request=json.dumps(inp)[:400], answer=None,
                                         in_decision=od["id"] if od else None)
                    self.s["pending_asks"][b.get("id")] = rec["id"]
                    if od is not None:
                        od["linked"].append(rec["id"])
                if od is not None:
                    blob = json.dumps(inp)[:20000]
                    for art in set(ARTIFACT_RE.findall(blob)) | set(LANE_OUT_RE.findall(blob)):
                        if art not in od["artifacts"] and len(od["artifacts"]) < 12:
                            od["artifacts"].append(art)

    def _tool_result(self, row, block):
        did = self.s["pending_asks"].pop(block.get("tool_use_id"), None)
        if not did:
            return
        rec = self._find_decision(did)
        if rec is None:
            return
        txt = _tool_result_text(block).strip()
        tur = row.get("toolUseResult")
        if isinstance(tur, dict):
            if tur.get("answers"):
                rec["answers"] = tur.get("answers")
            for k in ("annotations", "notes"):
                if tur.get(k):
                    rec[k] = tur.get(k)
        rec["answer"] = txt[:4000]
        rec["declined"] = bool(block.get("is_error"))
        # an answered question is user input: let a pending pushback resolve on it
        self._on_user_turn_from_answer(did)

    def _on_user_turn_from_answer(self, did):
        for p in reversed(self.s["pushback"][-3:]):
            if not p.get("resolved_by"):
                p["resolved_by"] = did

    # ------------------------------------------------------------ reading
    def run(self, until_uuid=None):
        size = self.transcript.stat().st_size
        if size < self.s.get("offset", 0):          # file was rewritten: rebuild
            self.s = empty_state(self.transcript)
        with open(self.transcript, "rb") as fh:
            fh.seek(self.s.get("offset", 0))
            pos = self.s.get("offset", 0)
            for raw in fh:
                if not raw.endswith(b"\n"):
                    break                              # a row still being written; next run reads it
                pos += len(raw)
                if until_uuid and until_uuid.encode() in raw:
                    try:
                        if json.loads(raw).get("uuid") == until_uuid:
                            break
                    except Exception:
                        pass
                if not self._wanted(raw):
                    continue
                try:
                    row = json.loads(raw)
                except Exception:
                    continue
                self.feed(row)
            self.s["offset"] = pos
        self.s["size"] = size
        self.s["updated"] = _now()

    @staticmethod
    def _wanted(raw):
        head = raw[:400]
        if (b'"type":"user"' in raw[:2000] or b'"role":"user"' in raw[:3000] or b'"queue-operation"' in head
                or b'"compact_boundary"' in head):
            return True
        if b'"type":"assistant"' in raw[:2000] or b'"role":"assistant"' in raw[:3000]:
            s = raw[:60000].decode("utf-8", "replace")
            return any(k in s for k in INTERESTING_ASSISTANT)
        return False


# ---------------------------------------------------------------- rendering

def _decision_line(d):
    if d["kind"] == "ask":
        qs = d.get("questions") or []
        q = qs[0].get("question", "") if qs and isinstance(qs[0], dict) else ""
        extra = f" (+{len(qs) - 1} more)" if len(qs) > 1 else ""
        ans = d.get("answer") or ("declined" if d.get("declined") else "unanswered")
        if isinstance(d.get("answers"), dict) and d["answers"]:
            ans_s = "; ".join(str(v) for v in d["answers"].values())
        else:
            m = re.findall(r'"((?:[^"\\]|\\.){1,2000})"="((?:[^"\\]|\\.){1,400})"', ans)
            ans_s = "; ".join(a for _, a in m) if m else ans
        return f"asked: {_gist(q, 70)}{extra} → {_gist(ans_s, 60)}"
    if d["kind"] == "skill":
        return f"{d.get('skill')}: {_gist(d.get('args') or d.get('outcome_head') or '', 90)}"
    return f"questionnaire answers → {_gist(d.get('answer') or 'unanswered', 80)}"


def render(state, out):
    out = pathlib.Path(out)
    _mkdir(out)
    ins, decs, pbs = state["inputs"], state["decisions"], state["pushback"]
    n_img = sum(len([i for i in r["images"] if i.startswith("images/")]) for r in ins)

    # inputs.md: verbatim
    L = [f"# User inputs, verbatim\n", f"{len(ins)} inputs, {n_img} images. Source: `{state['transcript']}`. "
         f"Kinds: typed, queued (typed mid-turn), slash, interrupt, from-session (another session's message, not the user).\n"]
    for r in ins:
        L.append(f"\n## {r['id']} · {r.get('ts') or ''} · {r['kind']}\n")
        if r.get("delivered"):
            L.append(f"_delivered {r['delivered']}_\n")
        L.append("\n" + (r["text"] or "(no text)") + "\n")
        for im in r["images"]:
            L.append(f"\n![{r['id']}]({im})\n" if im.startswith("images/") else f"\n{im}\n")
    _write(out / "inputs.md", "".join(L))

    # decisions.md
    L = ["# Decisions\n", f"{len(decs)} records: questions asked and answered, clarify / decision-panel / feedback-panel "
         "runs with their outcome text, and questionnaire answers.\n"]
    for d in decs:
        L.append(f"\n## {d['id']} · {d.get('ts') or ''} · {d['kind']}" + (f" · {d.get('skill')}" if d.get("skill") else "")
                 + (f" · after {d['after_input']}" if d.get("after_input") else "") + "\n")
        if d["kind"] == "ask":
            for q in d.get("questions") or []:
                if not isinstance(q, dict):
                    continue
                L.append(f"\n**{q.get('header', '')}** {q.get('question', '')}\n")
                for o in q.get("options") or []:
                    if isinstance(o, dict):
                        L.append(f"- {o.get('label', '')}: {o.get('description', '')}\n")
            L.append(f"\nAnswer{' (declined)' if d.get('declined') else ''}: {d.get('answer') or 'none recorded'}\n")
            for k in ("answers", "annotations", "notes"):
                if d.get(k):
                    L.append(f"\n{k}: `{json.dumps(d[k], ensure_ascii=False)[:2000]}`\n")
        elif d["kind"] == "skill":
            if d.get("args"):
                L.append(f"\nArgs: {d['args']}\n")
            if d.get("linked"):
                L.append(f"\nQuestions asked during the run: {', '.join(d['linked'])}\n")
            if d.get("artifacts"):
                L.append("\nArtifacts: " + ", ".join(f"`{a}`" for a in d["artifacts"]) + "\n")
            if d.get("outcome_head"):
                L.append(f"\nFirst words after the run:\n\n> " + d["outcome_head"].replace("\n", "\n> ") + "\n")
            if d.get("outcome_tail") and d["outcome_tail"].strip() != d.get("outcome_head", "").strip():
                L.append(f"\nLast words before the next user input:\n\n> " + d["outcome_tail"].strip().replace("\n", "\n> ") + "\n")
        else:
            L.append(f"\nRequest: `{d.get('request', '')}`\n\nAnswer: {d.get('answer') or 'none recorded'}\n")
    _write(out / "decisions.md", "".join(L))

    # pushback.md
    L = ["# Pushback candidates\n", f"{len(pbs)} turns where the assistant's reply matched an objection cue. "
         "A keyword net: read each one before relying on it.\n"]
    for p in pbs:
        L.append(f"\n## {p['id']} · {p.get('ts') or ''} · after {p['after_input']}"
                 + (f" · resolved by {p['resolved_by']}" if p.get("resolved_by") else " · unresolved") + "\n")
        L.append(f"\nCue: “{p['cue']}”\n\n> " + p["excerpt"].replace("\n", "\n> ") + "\n")
    _write(out / "pushback.md", "".join(L))

    # INDEX.md: the page a later session opens first
    L = [f"# Session archive ({MARKER})\n\n",
         f"Transcript: `{state['transcript']}`  \nUpdated: {state.get('updated')}  \n",
         f"{len(ins)} user inputs ({n_img} images) in [inputs.md](inputs.md), {len(decs)} decisions in "
         f"[decisions.md](decisions.md), {len(pbs)} pushback candidates in [pushback.md](pushback.md). "
         f"Compactions so far: {state['boundaries']}.\n\n",
         "Find an anchor with `grep -n '^## u0042' inputs.md` (or d003 in decisions.md, p007 in pushback.md).\n\n",
         "## Decisions\n\n"]
    L += [f"- {d['id']} · {_decision_line(d)}\n" for d in decs] or ["- none\n"]
    L.append("\n## Pushback\n\n")
    L += [f"- {p['id']} · after {p['after_input']} · {_gist(p['excerpt'], 90)}\n" for p in pbs] or ["- none\n"]
    L.append("\n## Inputs\n\n")
    for r in ins:
        im = len([i for i in r["images"] if i.startswith("images/")])
        L.append(f"- {r['id']} · {r['kind']} · {_input_gist(r)}" + (f" [{im} image{'s' * (im > 1)}]" if im else "") + "\n")
    _write(out / "INDEX.md", "".join(L))
    _write(out / "state.json", json.dumps(state, ensure_ascii=False))


# ---------------------------------------------------------------- the two hook payloads

INSTRUCTION = """Second addition, from braindump: every user message, pasted image and decision in this session is archived verbatim at
{dir}
INDEX.md there lists them by anchor: u = user input, d = decision, p = pushback.

This adds to the summary; it replaces nothing in it. Keep the PINNED block and all nine sections as asked above, including every rejected approach with its reason, every correction, and the exact current state, at the length they would have had without this addition.

After the PINNED block, add a section titled "Inputs and decisions" of at most 30 lines, with one line for each of these:
- every decision the user made or approved: answers to questions you asked, and outcomes of clarify, decision-panel or feedback-panel runs, naming the option chosen and any note the user attached;
- every time you pushed back on a user request, and how the user resolved it;
- every other user input whose exact wording or attached image still governs the work. Leave out inputs a later one superseded, and fold routine ones ("continue", "go ahead") into the line they belong to.
End each line with its anchor in square brackets, for example [d003] or [u0042]; related items may share a line and its anchors, as in [d004, d005]. When an input has no anchor in the list below, end its line with a short exact phrase from it in quotes, so a text search finds it. Restate in fresh words; the archive keeps the originals, so do not reproduce long messages or describe images in detail.

In section 6, give each user message as a one-line gist ending in its anchor, still keeping security-relevant instructions verbatim.

Close the "Inputs and decisions" section with this line exactly:
Originals: {dir}/INDEX.md (open an anchor when exact wording, an image, or a decision's options matter)

Anchors ({n_in} inputs, {n_img} images, {n_dec} decisions, {n_pb} pushback), in anchor order; kinds: t typed, q typed mid-turn, s slash command, f another session's message:
"""


def instruction_block(state, out, cap=HOOK_CHAR_CAP):
    ins, decs, pbs = state["inputs"], state["decisions"], state["pushback"]
    n_img = sum(len([i for i in r["images"] if i.startswith("images/")]) for r in ins)
    head = INSTRUCTION.format(dir=str(out), n_in=len(ins), n_img=n_img, n_dec=len(decs), n_pb=len(pbs))
    ws_i, ws_d, ws_p = state["window_start_input"], state["window_start_decision"], state["window_start_pushback"]
    # Priority under the cap: this window's decisions, pushback and image-bearing inputs, then this
    # window's other inputs newest first, then earlier decisions. Lines are emitted in anchor order.
    pri = []
    for d in decs[ws_d:]:
        pri.append((0, d["id"], f"{d['id']} · {_decision_line(d)}"))
    for p in pbs[ws_p:]:
        pri.append((0, p["id"], f"{p['id']} · pushback after {p['after_input']} · {_gist(p['excerpt'], 80)}"))
    win_inputs = ins[ws_i:]
    for r in win_inputs:
        im = len([i for i in r["images"] if i.startswith("images/")])
        if im:
            pri.append((1, r["id"], f"{r['id']} · {_input_gist(r, 70)} [{im} image{'s' * (im > 1)}]"))
    for k, r in enumerate(reversed(win_inputs)):
        if not any(i.startswith("images/") for i in r["images"]) and r["kind"] != "interrupt":
            pri.append((2 + k / 10000, r["id"], f"{r['id']} · {r['kind'][0]} · {_input_gist(r, 70)}"))
    for d in reversed(decs[:ws_d]):
        pri.append((3, d["id"], f"{d['id']} · {_decision_line(d)}"))
    for k, r in enumerate(reversed(ins[:ws_i])):
        if r["kind"] != "interrupt":
            pri.append((4 + k / 10000, r["id"], f"{r['id']} · {r['kind'][0]} · {_input_gist(r, 70)}"))
    budget = cap - len(head) - 120
    chosen, used = [], 0
    for _, aid, line in sorted(pri, key=lambda x: x[0]):
        if used + len(line) + 1 > budget:
            continue
        chosen.append((aid, line))
        used += len(line) + 1
    order = {"d": 0, "p": 1, "u": 2}
    chosen.sort(key=lambda x: (order[x[0][0]], x[0]))
    omitted = len(pri) - len(chosen)
    tail = f"\n({omitted} more anchors are in INDEX.md; cite those by a quoted phrase.)" if omitted else ""
    return head + "\n".join(line for _, line in chosen) + tail


def session_pointer(state, out):
    ins, decs, pbs = state["inputs"], state["decisions"], state["pushback"]
    n_img = sum(len([i for i in r["images"] if i.startswith("images/")]) for r in ins)
    return (f"braindump: every user input ({len(ins)}, with {n_img} images), decision ({len(decs)}) and pushback "
            f"candidate ({len(pbs)}) from this session up to the last compaction is archived verbatim at {out} "
            f"(open INDEX.md first). When the summary cites an anchor such as [u0042] or [d003], or when the exact "
            f"wording of an instruction, an image, or a decision's options matters, read the archive before acting on "
            f"the summary's paraphrase.")


# ---------------------------------------------------------------- entry points

def load_state(out, transcript):
    p = pathlib.Path(out) / "state.json"
    if p.exists():
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
            if s.get("version") == VERSION and s.get("transcript") == str(transcript):
                return s
        except Exception:
            pass
    return None


def build(transcript, out=None, until_uuid=None, fresh=False, session_id=None):
    out = pathlib.Path(out) if out else archive_dir_for(transcript, session_id)
    _mkdir(out)
    state = None if (fresh or until_uuid) else load_state(out, transcript)
    a = Archiver(transcript, out, state)
    a.run(until_uuid=until_uuid)
    render(a.s, out)
    return a.s, out


def _log_error(out, exc):
    try:
        _mkdir(out)
        with open(pathlib.Path(out) / "errors.log", "a", encoding="utf-8") as fh:
            fh.write(f"{_now()} {type(exc).__name__}: {exc}\n")
    except Exception:
        pass


def hook(mode):
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return 0
    transcript = payload.get("transcript_path")
    if not transcript or not os.path.exists(transcript):
        return 0
    out = archive_dir_for(transcript)   # keyed by the transcript file, so both hooks agree
    try:
        if mode == "precompact":
            state, out = build(transcript, out)
            sys.stdout.write(instruction_block(state, out))
        elif mode == "sessionstart":
            if payload.get("source") not in (None, "compact"):
                return 0
            state = load_state(out, transcript)
            if state is None:
                return 0
            sys.stdout.write(json.dumps({"hookSpecificOutput": {
                "hookEventName": "SessionStart", "additionalContext": session_pointer(state, out)}}))
    except Exception as e:  # never break a compaction
        _log_error(out, e)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hook", choices=["precompact", "sessionstart"])
    ap.add_argument("--transcript", help="a Claude Code session .jsonl")
    ap.add_argument("--out", help="archive directory (default: ~/.claude/braindump/archive/<project>/<session>)")
    ap.add_argument("--until-uuid", help="stop before the row with this uuid (reproduce a past compaction)")
    ap.add_argument("--fresh", action="store_true", help="ignore saved state and rebuild")
    ap.add_argument("--print-instructions", action="store_true", help="print the PreCompact instruction block")
    ap.add_argument("--print-pointer", action="store_true", help="print the post-compaction pointer")
    ap.add_argument("--json", action="store_true", help="print counts as JSON")
    a = ap.parse_args()
    if a.hook:
        return hook(a.hook)
    if not a.transcript:
        ap.error("--transcript is required outside hook mode")
    state, out = build(a.transcript, a.out, a.until_uuid, a.fresh)
    if a.print_instructions:
        print(instruction_block(state, out))
    elif a.print_pointer:
        print(session_pointer(state, out))
    else:
        n_img = sum(len([i for i in r["images"] if i.startswith("images/")]) for r in state["inputs"])
        counts = {"archive": str(out), "inputs": len(state["inputs"]), "images": n_img,
                  "decisions": len(state["decisions"]), "pushback": len(state["pushback"]),
                  "boundaries": state["boundaries"],
                  "window_inputs": len(state["inputs"]) - state["window_start_input"]}
        print(json.dumps(counts) if a.json else "\n".join(f"{k}: {v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
