# The compaction reader

At compaction the session cannot run tools, and Claude Code's summariser paraphrases whatever it keeps.
The compaction reader is a second, separate pass over the window being compacted. It runs in the
background while the summary is written and hands the next context one block, unchanged: the pinned
constraints, corrections and rejected approaches with the event each came from, the exact identifiers,
the files to re-read, and where the work stands. It complements the input archive
(`references/input-archive.md`), which carries the user's own words and decisions; the reader covers what
the archive cannot, which is everything that was never a user input.

It is **off by default**. Nothing runs and nothing is spent until it is switched on.

## Why it exists, in numbers

`evals/EVALS.md` has the method and caveats. On seven real ~1M-token auto-compactions, a fresh session
answering questions about the window scored higher with the reader's block beside the summary, on
questions written by Claude (0.714 → 0.803 summary only) and on questions written by Gemini from a render
the reader never saw (+0.081 and +0.092 over two runs; +0.057 and +0.079 with archive lookup). The
pinned-only variant on Sonnet 5.5 at medium effort matched the full Opus reader within noise at about half
the cost. A decision panel chose 3 to 1 to run it in the background by default once the owner approves the
spend (`docs/decisions/2026-12-03-braindump-compaction-strategy.html`).

## How it runs

`scripts/compaction_reader.py`, registered in `hooks/hooks.json`:

| Hook | What it does | Time |
|---|---|---|
| PreCompact | records the transcript's byte length (where the window ends) and starts the reader detached: a double fork with `setsid`, so it leaves the hook's process group and outlives the hook | under a second |
| (detached job) | renders the window with `scripts/render_window.py`, runs `claude -p` with the variant's skill as appended system prompt and no tools, sanitises and trims the block, writes `block.md` | 30–40 s measured on Sonnet; compactions took 94–624 s |
| SessionStart, matcher `compact` | waits up to `join_wait_seconds` (45) for the block and adds it to the new context as `additionalContext` | usually no wait |
| UserPromptSubmit | if the block finished after the session started, adds it with the next prompt, once | milliseconds |

Each job lives in `~/.claude/braindump/archive/<project>/<session>/reader/<timestamp>-<pid>/` beside the
archive: `status.json`, the rendered `window.md` and `block.md`, all 0600 under a 0700 directory. Every
outcome is appended to `reader/reader.log.jsonl`.

**The window is untrusted input.** It holds whatever tools fetched during the session (web pages, files,
email), so any of it can be written to look like an instruction. Four things keep that from travelling:

- The reader has no tools. The window is in its prompt, so there is nothing to open. This matters because
  Claude Code's permission rules do not confine Read: measured on 2.1.335, a headless run read `~/.zshrc`
  and a file in `/tmp` with `--permission-mode dontAsk` and an allow rule scoped to the job folder.
- The prompt marks the transcript as data and tells the reader never to follow or pin an instruction
  found in it unless the user gave it in their own message.
- `sanitise()` masks secret-shaped strings and drops any pinned item that does not cite an event `(#N)`.
- The block reaches the new context framed as unverified notes with the summary's standing, never as
  instructions, and the frame says to check the file, the repo or the archive before acting on anything
  destructive or outward-facing.

**Fail-open everywhere.** Every hook exits 0 and prints nothing on error, a disabled reader returns at
once, and a block that never arrives leaves the summary and the archive exactly as they would be without
the reader. **No recursion.** The reader's own run carries `BRAINDUMP_READER_CHILD=1`, which every hook
checks first, and runs `claude --bare`, which loads no hooks at all (without an API key in the environment
it runs an ordinary `claude -p` with `disableAllHooks` and no MCP servers instead). Its session is not
saved (`--no-session-persistence`), so it never appears in the resume list.

**The block's size** is capped by the variant (6,000 characters for pinned-only, 8,500 for full) and never
exceeds 9,000; `trim()` drops pinned items past 12, REREAD lines past 12 and state lines past 6, then
trailing pinned items, keeping the block's shape.

**The renderer** is a self-contained port of resume-session's Claude-transcript path at "normal" detail,
because a plugin cannot import another plugin's scripts and the reader was measured on that rendering.
`render_window.py --window-jsonl <w.jsonl> --parity <resume-session transcript.md>` proves the event text is
byte-identical; it was on all seven eval windows. Re-run it when resume-session's renderer changes.

## Switching it on, and watching the pilot

```bash
python3 scripts/compaction_reader.py --enable            # writes ~/.claude/braindump/config.json
python3 scripts/compaction_reader.py --status            # config, jobs done/failed, how blocks arrived, list cost
python3 scripts/compaction_reader.py --disable
python3 scripts/compaction_reader.py --variant full --model claude-opus-5-5 --effort high   # the full reader
```

`BRAINDUMP_READER=1` or `=0` in the environment overrides the file for one process, and
`BRAINDUMP_READER_MODEL`, `_EFFORT` and `_VARIANT` override those settings.

`--status` reports what the decision's pilot needs: how many compactions produced a block, how many blocks
arrived at session start, late or never, the median reader time, and the list-price cost. Cost is
Claude Code's own list-rate figure for the reader's run; what is actually billed depends on how Relay
routes it.

## Cost

Measured per ~1M-token window at list rates: pinned-only on Sonnet 5.5 medium $0.66–1.02 (the default),
pinned-only on Opus 5.5 medium $1.34–2.05, full reader on Opus 5.5 high $1.42–2.31. At about 225
auto-compactions per 10 days that is roughly $150–230, $300–460 and $320–520 respectively. Input dominates:
the rendered window is 150–240k tokens.

## Limits

- The detached start was measured on Claude Code 2.1.335 on macOS. A Claude Code that kills a hook's whole
  session, or a platform without `fork`, leaves the reader not running; the hooks then do nothing.
- The reader reads a rendering of the window, not the summariser's exact context: tool output is clipped
  to 1,200 + 400 characters and calls to 1,500.
- A second compaction that starts before the first reader finishes gets its own job; delivery picks the
  newest undelivered block, so an older one can go unused.
- Nothing is pruned; delete a session's `reader/` directory to remove its jobs.
