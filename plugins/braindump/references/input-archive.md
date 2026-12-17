# The input archive

A compaction summary paraphrases everything, including the things that should never be
paraphrased: what the user typed, the screenshot they pasted, the option they picked when asked, the
note they attached to it, and the times the assistant objected and how that was settled. The input
archive keeps those originals outside the context, verbatim, and gives each one an anchor. The
summary then carries a one-line restatement and the anchor, and a later session opens the original
only when the wording, the image or the options matter.

## What gets archived

`scripts/archive_inputs.py` reads the Claude Code session transcript (`~/.claude/projects/<project>/<session>.jsonl`)
and writes one directory per transcript under `~/.claude/braindump/archive/<project>/<session>/`
(or `$BRAINDUMP_ARCHIVE_DIR`). Directories are 0700 and files 0600, because the archive holds the
user's words verbatim. It is never written inside a repository.

| File | Holds | Anchor |
|---|---|---|
| `inputs.md` | every user input, verbatim: typed messages, messages typed mid-turn (Claude Code stores these as `queue-operation` rows and often delivers them again later; they are recorded once, at the time typed), slash commands with their arguments, interrupts, and messages from another session (labelled as such, never as the user) | `u0001` |
| `images/` | every image the user pasted, decoded from the transcript, named after the input it came with | `u0001-1.png` |
| `decisions.md` | every `AskUserQuestion` with its options, the answer and any note the user attached; every `clarify:clarify`, `decision-panel:decision-panel` and `feedback-panel:feedback-panel` run with its arguments, the questions asked during it, the decision or review pages it wrote, and the assistant's first and last words after it; Lookout questionnaire answers | `d001` |
| `pushback.md` | turns where the assistant's first replies matched an objection cue, with the input it answered and the input that resolved it | `p001` |
| `INDEX.md` | counts, and one line per anchor; the page a later session opens first | — |
| `state.json` | the machine-readable model and the read offset | — |

Harness furniture is excluded: tool results, task notifications, hook-injected system reminders,
compaction summaries and meta rows. Images an agent captured with a tool are tool output, not user
input, and are not archived.

**Pushback is a keyword net.** The cue list (`push back`, `I disagree`, `I'd recommend against`,
`I won't …`, `looks mistaken`, `are you sure`, and similar) is applied to the first three text
blocks after each user input only, because an objection comes first and later narration in a long
agentic turn matches the same cues for unrelated reasons. Measured on the first window it ran on,
one of two candidates was a real objection (declining to use a pasted password) and one was not
(`I won't guess`, since excluded). Treat `pushback.md` as candidates to read, never as a count.

## How it runs

**Automatically, before every compaction.** The plugin's `hooks/hooks.json` registers two hooks:

- `PreCompact` runs `archive_inputs.py --hook precompact`. It updates the archive incrementally (it
  stores a byte offset, so each run reads only rows appended since the last) and prints an
  instruction block that Claude Code merges into the compaction prompt under
  `Additional Instructions:`. Measured on Claude Code 2.1.335: every PreCompact hook's stdout is
  joined there, in hook order, so this block sits after Relay's v4 addendum when both are installed;
  and each hook's output is cut at 10,000 characters, so the block is budgeted to stay under 9,000.
  Measured cost: 0.29 s on a 115 MB transcript, 1.15 s on a 480 MB one.
- `SessionStart` with matcher `compact` runs `archive_inputs.py --hook sessionstart`, which adds a
  three-sentence pointer to the new context as `additionalContext`. The pointer survives even when a
  summary drops the archive reference.

Both hooks exit 0 on every path and print nothing on error (errors go to `errors.log` in the
archive), so a broken archive never blocks a compaction.

**By hand, when you run this skill in-session:**

```bash
python3 scripts/archive_inputs.py --transcript <session.jsonl> --print-instructions
```

The newest `.jsonl` in `~/.claude/projects/<cwd with every non-alphanumeric character replaced by ->/`
is the current session. Follow the printed block exactly as the compaction would.

**For a past compaction** (evals, or reconstructing what a summary should have cited):
`--until-uuid <compact_boundary uuid>` stops before that row and rebuilds from scratch.

## What the block asks the summariser for

First, that the addition replaces nothing: the PINNED block and all nine sections stay as asked,
including every rejected approach with its reason, every correction and the exact current state, at
the length they would have had without it. That sentence exists because the first version of the
block lacked it, and on the first three replayed windows the archive arm's summaries kept decisions
far better than v4's (0.84 against 0.71 on 35 decision probes) while dropping method dead ends
(0.61 against 0.80 on 14), corrections and current state: at equal length, the new section had
crowded them out, and the archive cannot give them back because they were never user inputs.

Then, after the PINNED block, a section titled **Inputs and decisions** of at most 30 lines, one line
for each:

1. every decision the user made or approved, naming the option chosen and any note attached;
2. every time the assistant pushed back, and how the user resolved it;
3. every other user input whose exact wording or attached image still governs the work, leaving out
   inputs a later one superseded and folding routine ones ("continue", "go ahead") into the line
   they belong to.

Each line ends with its anchor in square brackets (`[d003]`, `[u0042]`); related items may share a
line and its anchors (`[d004, d005]`). An input with no anchor in the block's list ends instead with
a short exact phrase from it in quotes, so a text search finds it.
Section 6 of the standard nine (All user messages) becomes one-line gists with anchors, still
keeping security-relevant instructions verbatim as the base prompt asks. The section closes with
`Originals: <archive>/INDEX.md (…)`, which doubles as a marker that the archive arm produced the
summary.

The block lists anchors under a priority, because the 10,000-character cap cannot hold every input
of a long session: this window's decisions and pushback first, then image-bearing inputs, then this
window's other inputs newest first, then earlier decisions, then earlier inputs. Whatever does not
fit is counted in a closing line and remains in `INDEX.md`.

Two things the block deliberately does not ask for. It does not ask the summariser to quote
assistant text or reproduce its reasoning: the archive keeps originals so the summary does not have
to, and Opus 5.5 declines requests to write its reasoning into the reply with the
`reasoning_extraction` refusal (the reason v4 of the addendum dropped its verbatim rule). And it
does not move decisions out of the PINNED block: a decision whose absence would cause wrong work is
still Tier 1 under the keep/drop rule. The Inputs and decisions section is the index; PINNED is the
must-not-get-wrong subset.

## When you are the session that inherits it

When the summary cites an anchor, or when the exact wording of an instruction, an image, or a
decision's options matter to the next action, open the archive before acting on the paraphrase:

```bash
grep -n '^## u0042' <archive>/inputs.md      # then read from that line
grep -n '^## d003' <archive>/decisions.md
```

A quoted phrase in place of an anchor is found with `grep -n -F '<phrase>' <archive>/inputs.md`.

## Limits

- The archive is per transcript file. A subagent's compaction archives under
  `<session>/subagents/<agent>/`; its "user" inputs are the parent's prompts.
- The decision record captures what the transcript shows. A clarify run that settled a fork without
  asking anyone records its arguments and the assistant's words after it; the verdict itself is
  whatever those words say.
- Nothing is pruned. The archive grows with the session; delete a session's directory to remove it.
- The anchors are only as useful as the summariser's citing. Whether it cites, and whether a
  successor with the archive answers better than one without, is what
  `scripts/eval_compaction_1m.py` measures (see `evals/EVALS.md`).
