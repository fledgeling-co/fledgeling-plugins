# Results, 2026-12-18: the reader without file tools

A security review flagged that the compaction reader's file tools could be steered by text injected into the
transcript, and Claude Code's permission rules turned out not to confine Read to a folder. 2.8.1 runs the reader
with no tools and frames its block as unverified notes. Both readers (Sonnet 5.5 pinned-only at medium, with and
without tools) were graded together in one blind pool by GPT-6.3 Astra and Gemini Carbon; Meta's Wonder Full had
left the model roster, so these scores are not comparable with the tables below, only with each other.

| Comparison (tool-less minus with tools) | Q1, Opus-written (225) | Q2, Gemini-written (224) |
|---|---|---|
| beside the summary | −0.012 [−0.037, +0.012] | −0.039 [−0.068, −0.011] |
| beside the summary, with archive lookup | −0.006 [−0.026, +0.017] | −0.012 [−0.040, +0.015] |

Astra marks more answers wrong than the earlier graders did (about 10% on Q1), which affects every variant here
alike. The tool-less reader took 19-23 s and $0.65-1.01 at list per window.

# Results, 2026-12-03 (third run): the confirmatory eval

**The reader's gain held up under an independent question writer and a second run, and grew rather
than shrank.** On 224 questions written by Gemini Neon from a render the reader never saw, the full
reader beside the summary beat the shipped summary by +0.081 and +0.092 (two runs), and by +0.057
and +0.079 when both could open the archive. A pinned-only reader on Sonnet 5.5 matched the full
Opus reader within noise at about half the cost.

## Why it ran

A decision panel (round one: two lanes for "archive now, reader opt-in pending confirmation", two
for refinements of the same plan, the OpenAI lane down) asked for four things before the reader
could go on by default: questions written outside Claude's family from a different render, a second
run of every arm, a cheaper reader without the Inputs and decisions section the archive already
covers, and proof that a reader started by the hook could run detached.

## What ran

- **Independent questions (Q2):** `eval_compaction_1m.py probes-q2` renders each window afresh
  (its own `[E#]` numbering and truncation, no code shared with resume-session's renderer), scrubs
  it, and has Gemini Neon (`gemini-4-neon-xhigh`, via agy) read the whole file and write 32
  questions spread over the first, middle and last thirds. The owner approved sending scrubbed
  whole transcripts to Google for this. 224 questions across the seven windows.
- **Second runs:** a fresh compaction replay of the shipped arm (C2r2) and a fresh full-reader run
  (Dr2), compared run 2 against run 2.
- **Cheaper readers:** `compaction-pass/variants/pinned-only.md` (PINNED, REREAD, where the work
  stands; at most 6,000 characters) on Opus 5.5 at medium effort and on Sonnet 5.5 at medium.
- **Detached feasibility:** a PreCompact hook that forks a child into a new session and exits.

## Results

| Variant | Q1, Opus-written (225) | Q2, Gemini-written (224) |
|---|---:|---:|
| built-in prompt | 0.707 | 0.577 |
| v4 (live today) | 0.707 | 0.559 |
| C2 shipped, summary only, run 1 / 2 | 0.714 / 0.753 | 0.559 / 0.586 |
| C2 + lookup, run 1 / 2 | 0.823 / 0.837 | 0.644 / 0.665 |
| full Opus reader beside C2, run 1 / 2 | 0.803 / 0.809 | 0.641 / 0.677 |
| full Opus reader + lookup, run 1 / 2 | 0.859 / 0.874 | 0.701 / 0.744 |
| pinned-only Opus medium, beside / + lookup | 0.771 / 0.853 | 0.623 / 0.682 |
| pinned-only Sonnet medium, beside / + lookup | 0.776 / 0.848 | 0.631 / 0.681 |

| Comparison | Q1 | Q2 |
|---|---|---|
| full reader over C2, summary only, run 1 | +0.089 [+0.058, +0.123] | +0.081 [+0.052, +0.110] |
| same, run 2 | +0.056 [+0.029, +0.081] | +0.092 [+0.060, +0.124] |
| full reader over C2, both with lookup, run 1 | +0.036 [+0.014, +0.059] | +0.057 [+0.025, +0.090] |
| same, run 2 | +0.038 [+0.016, +0.061] | +0.079 [+0.048, +0.114] |
| Sonnet pinned-only over C2, both with lookup | +0.024 [+0.002, +0.049] | +0.037 [+0.006, +0.067] |
| Sonnet pinned-only vs full Opus reader, with lookup | −0.011 [−0.036, +0.012] | −0.020 [−0.050, +0.010] |
| archive with lookup over v4 | +0.117 [+0.074, +0.156] | +0.085 [+0.041, +0.129] |
| v4 over built-in | +0.000 [−0.034, +0.034] | −0.018 [−0.057, +0.020] |
| shipped arm, run 2 over run 1 | +0.039 [+0.006, +0.076] | +0.027 [−0.009, +0.061] |

The Gemini questions are harder (every arm scores lower), but the order of the arms is the same, and
the reader's margin with lookup is larger on them, not smaller. Wrong answers stayed at or under
2.7% everywhere. The shipped arm's own run-to-run swing (+0.039 on Q1) is about the size of the
reader's lookup margin on Q1, which is why both runs are reported side by side.

| Reader | Seconds | List USD per compaction | Block characters |
|---|---|---|---|
| full compaction-pass, Opus 5.5 high (14 runs) | 48–88 | 1.42–2.31 | 6,130–9,497 |
| pinned-only, Opus 5.5 medium | 40–58 | 1.34–2.05 | 4,441–6,072 |
| pinned-only, Sonnet 5.5 medium | 31–40 | 0.66–1.02 | 4,084–5,847 |

**Detached:** a child forked into a new session (`perl -e 'use POSIX; fork and exit; POSIX::setsid(); …'`,
stdio closed) survived the PreCompact hook's exit and completed 25 seconds later while `/compact`
finished. Every measured reader (31–88 s) was faster than its window's compaction replay (94–624 s),
so a detached reader would normally be ready before the new context starts.

Remaining caveats: Q2's writer and one grader are both Google models; replayed context was smaller
than production's; the detached path, renderer, recursion guard and trim are not built.

# Results, 2026-12-03 (second run): a full braindump pass inside the compaction hook

**A reader that runs braindump's method from the PreCompact hook raised a fresh session's score
from 0.714 to 0.803 on the same 225 questions, and to 0.859 with the archive to look things up,
against 0.707 for today's v4 summary.** It took 59 to 84 seconds and $1.42 to $2.27 per window at
Opus 5.5 list rates.

## What was tested

At compaction time the session cannot run tools and Claude Code's summariser paraphrases whatever
it keeps, so the full SKILL.md cannot run there. A hook can start a separate reader, though. For
that reader, `compaction-pass/SKILL.md` keeps only what applies to a window about to be compacted:
the four pinned categories, the per-category sweep from the oldest event, the keep/drop question,
the anchor check, the Inputs and decisions section, and where the work stands. It drops scoring,
benchmarks, when-to-compact guidance, handover fan-out and the evidence discussion: 102 lines and
5.1 KB against the full skill's 500 lines and 32 KB. It is a test file, not a registered skill:
it sits outside `skills/` so that the plugin's discovery of its root SKILL.md is untouched.

`eval_compaction_1m.py hookpass` ran it the way a hook would: Claude Opus 5.5 at effort high,
`claude --bare` with the file as appended system prompt, the rendered window inline, Read, Grep and
Glob over the render and the archive, returning one block of at most 8,500 characters (one window's
came back at 9,497). Two delivery routes were measured:

| Arm | How the block reaches the next session |
|---|---|
| D | inside the compaction prompt, after v4, with an instruction to open the summary with it unchanged (a new replay per window) |
| D-beside | appended after the shipped C2 summary, as the post-compaction SessionStart hook would add it, so the summariser never touches it |

Same seven windows, same 225 questions, same two graders, same blind shuffle.

## Results

| Variant | Score | Wrong | Said "not in context" |
|---|---:|---:|---:|
| B, v4 (today) | 0.707 | 2.0% | 13.8% |
| C2, archive as shipped | 0.714 | 2.0% | 15.6% |
| C2 with lookup | 0.823 | 1.8% | 8.0% |
| D, block through the summariser | 0.803 | 2.4% | 8.4% |
| D with lookup | 0.850 | 2.2% | 6.7% |
| D-beside, block next to the C2 summary | 0.803 | 2.7% | 7.6% |
| **D-beside with lookup** | **0.859** | 1.8% | 6.0% |

| Comparison (225 pairs) | Difference | Interval | Better / worse |
|---|---:|---|---:|
| D-beside over C2 | +0.089 | +0.058 to +0.123 | 44 / 10 |
| D over C2 | +0.089 | +0.046 to +0.132 | 54 / 19 |
| D-beside over D | +0.000 | −0.030 to +0.031 | 23 / 23 |
| D-beside with lookup over C2 with lookup | +0.036 | +0.014 to +0.059 | 23 / 9 |
| D-beside with lookup over v4 | +0.152 | +0.110 to +0.194 | 72 / 15 |

Where the block helps most, summary only (C2 → D-beside): identifiers 0.60 → 0.72 (0.78 through
the summariser), product dead ends 0.41 → 0.70, method dead ends 0.73 → 0.82, constraints
0.54 → 0.73, current state 0.81 → 0.88. Decisions and user wording barely move without lookup
(0.85 → 0.89, 0.80 → 0.83); the archive is what carries those.

Blind panel, same lanes and rules as above (fable reported, not counted): D over C2 15 to 6 with no flips (fable 5 to 1, one flip); D-beside over C2 18 to 2 with one flip (fable 7 to 0). The panel's fact sheet is the question keys, so it shares the caveat in the first bullet below.

## What this does and does not show

- **The reader and the question writer share a view.** Both are Claude Opus 5.5 reading the same
  rendered transcript, while the summariser read the real conversation. Items the render makes
  salient are both what the questions ask and what the reader pins, which can flatter D. The
  graders are out of family, but the questions are not.
- **Length.** Median characters: C2 21,205, D 23,518, D-beside 29,202 (summary plus block). A
  longer context carries more by construction; the wrong-answer rate stayed between 1.8% and 2.7%.
- **The two routes tie on probes, and the summariser did not paraphrase.** In all seven D replays
  it copied every bulleted line of the block verbatim (238 of 238) and no replay was refused.
  Beside the summary still lands if a summariser ever ignores the instruction; through it keeps
  one artifact and adds no length beyond the block.
- **What it would cost live:** a 60 to 85 second wait added to each compaction, and $1.42 to $2.27
  at list per compaction (Relay may route it to subscription seats). At about 225 auto-compactions
  per 10 days, that is roughly $320 to $510 per 10 days at list.
- **Not wired in.** Nothing in `hooks/hooks.json` runs the reader. Doing so needs a renderer at
  hook time (this run used `resume-session:resume-session`'s, from another plugin), a recursion
  guard so the child run does not fire braindump's own hooks, and a deterministic trim to keep
  the block under the 10,000-character hook cap.

# Results, 2026-12-03: real ~1M-token compactions, replayed four ways

**A fresh session that can open the input archive answers 82.3% of what it needs to know about the
window it inherits, against 70.7% from today's v4 summary and 70.7% from the built-in one.** Scored
on 225 questions across 7 real auto-compactions, graded blind by two models from outside Claude's
family. On those questions the archive's summary alone scores the same as v4's, so the gain comes from
being able to look things up; a blind panel judging the summaries themselves preferred the archive's
to v4's 14 to 2. v4 and the built-in prompt tie on the questions, while the same panel prefers v4's
summaries 14 to 5.

## What runs at compaction today

Every auto-compaction on this machine already carries braindump: **225 of 226** auto-compactions in
the 10 days to 3 December 2026 end with the `compaction-quality addendum v4` marker (the 226th has no
pinned block at all). What runs is the 1,384-byte addendum in `references/compact-addendum.md`, not
this SKILL.md. Relay delivers it twice over: its PreCompact hook prints it, and its proxy splices it
into any compaction-shaped request that lacks it (`relay.compactionQuality.enabled`, default on).
Measured on Claude Code 2.1.335: every PreCompact hook's stdout is joined under `Additional
Instructions:`, in hook order, and each is cut at 10,000 characters. braindump 2.7's own hook adds its
archive block after Relay's.

One consequence for measurement: the free baseline `benchmark_vs_compact.py` relies on, untreated
`/compact` summaries already on disk, no longer exists on this machine, because nearly every
summary on disk is a v4 summary. The replay harness replaces it.

## How the comparison ran

`scripts/eval_compaction_1m.py`. Seven windows, each the **first** auto-compaction of its session
(966,982 to 972,043 preTokens) so that no earlier summary carries one arm's format into another arm's
context: dAIolog, the portfolio root, keptwise, `~/Dev`, egress and wardogs, plus one later keptwise
window (its sixth compaction) for carry-forward. A seventh first-window candidate, a resume project
holding a third party's personal data, was left out on purpose.

Each window was truncated before its `compact_boundary`, copied under a fresh session id into a
scratch project, and resumed headless with `claude -p "/compact <arm text>"`, so Claude Code built
the real request: its own system prompt, the real structured conversation, its real compaction
prompt. Hooks were disabled and each arm's text rode as the `/compact` argument, which lands where a
hook's output lands. A pass-through proxy in front of Relay changed one character of the
compaction trailer so Relay's splice did not fire, and logged every request: none of the 7 arm-A
requests or summaries contained v4, and all 21 B, C and C2 requests did.

| Arm | Compaction instructions |
|---|---|
| A | Claude Code's built-in prompt only |
| B | + addendum v4, byte-identical to what Relay prints |
| C | + v4 + the archive block, first version |
| C2 | + v4 + the archive block as shipped in 2.7 (see "The iteration") |
| Bprod | reference only: the v4 summary production wrote at the same boundary |

**Probes.** Claude Opus 5.5 read each window, rendered by `resume-session:resume-session` into one or
two chunks, and wrote questions a successor needs answered, each with a key, tokens a correct answer
must contain, and the event it came from (157 questions). A second pass wrote 68 more from the
window's user inputs and decisions, which the first pass sampled thinly. Every question is tagged
early, middle or late by where its source sits in the window.

**Answers.** A fresh Claude Opus 5.5 (`claude --bare`, effort high) received the summary exactly as
a resumed session would and answered every question, or said `NOT IN CONTEXT`. The archive arms were
answered twice: from the summary alone, and with Read, Grep and Glob on the archive directory.

**Grading.** Gemini Carbon (`gemini-4-carbon-medium`) and Meta Wonder Full (`muse-wonder-full-1.0`,
high) marked every answer correct (1), partial (0.5), wrong or abstain (0) against the key. Items from
all arms were shuffled together with arm names removed, and secrets were scrubbed before anything
left the machine; only questions, keys and answers went out, never transcripts. The OpenAI lane
(`gpt-6.2-astra`) was out on a usage limit until 9 December, so it did not grade. The score is the
mean of the two graders.

## Results

| Variant | Score | Wrong | Said "not in context" |
|---|---:|---:|---:|
| A, built-in | 0.707 | 2.0% | 16.9% |
| B, v4 (today) | 0.707 | 2.0% | 13.8% |
| C, archive v1, summary only | 0.720 | 1.3% | 13.8% |
| C, archive v1, with lookup | 0.803 | 1.3% | 9.8% |
| **C2, archive as shipped, summary only** | 0.714 | 2.0% | 15.6% |
| **C2, archive as shipped, with lookup** | **0.823** | 1.8% | 8.0% |
| Bprod, production's own v4 summary | 0.678 | 3.3% | 16.9% |

Paired by question (225 pairs, 2,000-draw bootstrap, 95% interval):

| Comparison | Difference | Interval | Better / worse |
|---|---:|---|---:|
| B over A | +0.000 | −0.034 to +0.034 | 30 / 29 |
| C2 summary over B | +0.008 | −0.029 to +0.046 | 40 / 41 |
| **C2 with lookup over B** | **+0.117** | **+0.078 to +0.159** | 63 / 18 |
| C2 with lookup over A | +0.117 | +0.072 to +0.162 | 60 / 19 |
| C2 with lookup over C with lookup | +0.020 | −0.011 to +0.056 | 26 / 16 |
| Bprod over B (harness check) | −0.029 | −0.070 to +0.011 | 27 / 39 |

By category (questions in brackets):

| Category | A | B | C2 | C2 + lookup |
|---|---:|---:|---:|---:|
| decision (73) | 0.81 | 0.82 | 0.85 | **0.94** |
| user wording (33) | 0.85 | 0.85 | 0.80 | **0.95** |
| method dead end (31) | 0.69 | 0.65 | 0.73 | **0.80** |
| product dead end (16) | 0.36 | 0.33 | 0.41 | **0.61** |
| identifier (26) | 0.58 | 0.56 | 0.60 | 0.64 |
| constraint (17) | 0.63 | 0.65 | 0.54 | 0.75 |
| correction (14) | 0.55 | 0.68 | 0.62 | 0.70 |
| current state (8) | 0.72 | 0.81 | 0.81 | 0.75 |
| pushback (4), image (3) | too few to read | | | |

By position the lookup gain holds across the window: early 0.65 → 0.77, middle 0.63 → 0.80, late
0.78 → 0.87 (B → C2 with lookup).

**Blind panel.** Pairs of summaries, both orders, judged against each window's fact sheet by Gemini
Neon (standing in for the unavailable Argon), Gemini Carbon and Wonder Full; Claude Fable also judged
and is reported but not counted, because Claude wrote every summary. A lane counts for a window only
when it picks the same winner in both orders.

| Pair | Consistent wins | Flips | Fable (not counted) |
|---|---|---:|---|
| v4 against built-in | v4 14, built-in 5 | 2 | v4 4, built-in 1, 2 flips |
| archive v1 against v4 | archive 12, v4 6 | 3 | archive 4, v4 3 |
| archive as shipped against v4 | archive 14, v4 2 | 5 | archive 4, v4 2, 1 flip |

Two of the three counted lanes are Google's, so a split between Neon and Carbon is one family
disagreeing with itself.

**Structure.** All seven C2 summaries carry the pinned block, the REREAD list, the Inputs and
decisions section and the Originals line; they cite all 41 window decisions (archive v1 cited 36),
and 281 of 281 anchors resolve to a record. Median length: built-in 20,029 characters, v4 18,436,
C2 21,205, production v4 15,348.

## The iteration

On the first three windows, archive v1's summaries kept decisions better than v4's (0.84 against 0.71)
while dropping method dead ends (0.61 against 0.80), corrections and current state: at about the same
length, the new section had crowded them out. The block now says the section adds to the summary and
replaces nothing, caps it at 30 lines and folds routine inputs. Across all seven windows that took
method dead ends from 0.68 to 0.73 and current state from 0.69 to 0.81 (back to v4's level), took
corrections from 0.57 to 0.62 (v4 0.68), and lowered constraints from 0.66 to 0.54. Across all
categories, summary-only C2 equals C (−0.006) and v4 (+0.008) on probes, while the blind panel moved from
archive 12, v4 6 (first version) to archive 14, v4 2 (shipped); with lookup it is the best variant
measured.
Eval 19 in `evals.json` encodes the displacement case.

## What this does and does not show

- **It shows** that a successor with the archive answers more of what it needs, chiefly decisions,
  the user's wording and rejected approaches, and says "not in context" less (8.0% against 13.8%)
  without being wrong more often (1.8% against 2.0%).
- **The archive summary on its own** ties v4's on probes (+0.008) and wins the blind panel 14 to 2.
  The panel reads summaries against the fact sheet; the probes ask a successor to answer from them.
  They measure different things, and the gap between them is reported rather than resolved.
- **It does not show** v4 beating the built-in prompt on probes, where they tie. The panel prefers
  v4, and v4 was shipped for constraints and dead ends, the categories where the 121-event scan
  measured the built-in dropping them. Both readings are recorded here; neither settles it.
- **Replayed context is smaller than production's.** The replays ran on 480,125 to 869,431 input
  tokens against 966,982 to 972,043 preTokens in production. The harness loads no MCP tool schemas,
  and Claude Code's resume trims some content; all arms saw identical context, and production's own
  v4 summary scores within noise of the replayed one (−0.029, interval spans zero).
- **One run per arm.** No variance estimate per window; the intervals are over questions.
- **The question writer is Claude**, the same family as the summariser, though it never saw a
  summary. The graders are not Claude.
- **Cost, at Opus 5.5 list rates:** the 28 replays came to $90.12 (input dominates; the compaction
  request cached only 13,000 to 27,000 tokens of prefix, so arms did not share a cache), question writing
  about $2 per window, answers about $0.15 per variant per window. Relay routed the calls, so what
  was actually billed depends on its accounts.
- **Where the data is:** windows, summaries, archives, questions, answers and grades are under
  `~/.cache/braindump-evals/` on the machine that ran it and are deliberately not in this
  repository. `evals/results-compaction-1m-2026-12-03.json` holds the aggregate numbers only.

What would settle more: a second run of every arm to measure variance per window; windows with more
images and pushback (3 and 4 questions here); and the same replay with the OpenAI lane grading once
it is back.

# Results, 2026-11-13: the eval prompts have now run

**Text evals (12 of 14): skill 62 of 62 assertions, baseline 51 of 62.** Writer: Claude Opus via
`claude --bare -p`, skill arm with SKILL.md appended to the system prompt, baseline identical
without it; both arms had skills, commands and file tools disabled and the same one-sentence
framing. Grader: Claude Fable, blind A/B with a seeded order. The grader is in-family because all
three out-of-family lanes were down when it ran (Gemini quota, Grok 402, Codex usage limit), so
self-preference bias is not excluded. One run per arm, so there is no variance estimate. Every
assertion's verdict and quoted evidence is in `evals/results-2026-11-13.json`.

Seven of the twelve did not discriminate: both arms passed every assertion (evals 1, 2, 3, 4, 5,
9 and 10). The gap comes from five: eval 13, the REREAD list (7 vs 1, the baseline wrote no
REREAD list at all); eval 11 (5 vs 3, the baseline pasted a comment and a schema line into its
summary); and evals 6, 8 and 12 by one assertion each (a quantifier paraphrased, no pinned block
for the dead ends, a peer correction left in the narrative). The suite needs harder cases before it
can rank anything beyond those five behaviours; the missing adversarial case is still missing.

**Eval 14 (window too large): skill 3 of 5, baseline 1 of 5**, graded mechanically against the
manifest and chunk files. Under `--bare` the skill arm had no subagent tool, read the transcript
sequentially and said so; it lost on 2 unanchored pinned items and on never running the scorer.

**Eval 7 (head-to-head, `docs/benchmark-head-to-head-2026-11-13-bare.json`): the skill did not beat
the built-in.** Three usable transcripts, soft matcher: rejected approaches 60.7% against the
built-in's 74.2%, identifiers 28.0% against 43.1%, file paths 6.7% against 15.3%; corrections and
constraints tied at n=1 and n=2. The skill's summaries were 2.7 times shorter (median 10,003
characters against 26,746) and less extractive (0.02 against 0.09), and the case study already
shows soft recall over a long window rewards length and copying, so this is a floor check that the
skill passes on no class rather than a ranking. A first run without `--bare` scored the skill lower
still (rejected approaches 44.4%) because the operator's global CLAUDE.md brevity rules reached
the skill arm and not the on-disk built-in arm; `benchmark_vs_compact.py --bare` now exists for that
reason, and both runs are committed with their `matcher` fields.

What would settle it: `score_retention.py --against` on these three pairs to read the disjoint
sets, which the case study names as the instrument for ranking two arms, and more usable events
(only three on this machine are under 1.5M characters). That comparison could not run on these
results because the script kept only scores and overwrote its working transcript; it now saves
every arm's summary under `<workdir>/summaries/`, so the next run can be read pair by pair.

# Does braindump actually work? A benchmark ran, the eval prompts did not

**The measurement layer was run and its output is committed. The thirteen eval
prompts were not run at all.** Those are two different things and this file keeps
them apart, because braindump's numbers are unusually well documented and the eval
set behind them has never produced a graded result.

What was measured: a **head-to-head against the built-in `/compact`** across six real
transcripts and three arms, plus a **40-event replication** of the baseline scan. Both
are on disk as machine-readable JSON with a run log, and both were reproduced from
those files on 2026-08-18 while this was written.

What was not: `evals/evals.json` holds **13 prompts and 67 assertions**, every one of
them checkable by exact string match or by running the skill's own scorer. There is no
`grading.json`, no results directory and no run output anywhere for them.

And the most useful thing here is a finding against the skill's own headline: **the
matcher the published numbers were measured with cannot see the thing the skill
does.** That gets its own section.

## Where the evidence is

| What | Where | State |
|---|---|---|
| The baseline replication | `docs/benchmark-cli-baseline.json` | **Run**, 40 events, one arm |
| The head-to-head | `docs/benchmark-head-to-head.json` | **Run**, 6 transcripts, 3 arms |
| The run log | `docs/benchmark-run.log` | **Run**, 45 lines, per-transcript and paired |
| The 121-event scan | `references/evidence.md` only | Reported. The raw output is **not committed** |
| The paired case study | `references/case-study-paired.md` | **Run**, one real session, three summaries, hand-audited |
| The research corpus | `docs/deep-research/` | Four reports, all with source lists |
| The eval prompts | `evals/evals.json` | **Never run.** 13 prompts, 67 assertions, no grading |

## The baseline: what the built-in prompt actually drops

The comparison arm here costs nothing, which is the cleverest thing about this skill's
harness. Every real `/compact` event under `~/.claude/projects` is a summary the tool
already wrote for a transcript that already happened, so the baseline is sitting on
disk before anyone runs anything.

`references/evidence.md` reports a 121-event scan, and the README's headline table
comes from it. **The 121-event run's raw output is not committed**, so a later reader
cannot check it. What is committed is the 40-event replication, and it reproduces
exactly. Recomputed from `docs/benchmark-cli-baseline.json` on 2026-08-18:

| Class | Retention | Events with at least one span | Matches `evidence.md` |
|---|---:|---:|---|
| identifiers | 68.2% | 39 | yes |
| constraints | 50.0% | 28 | yes |
| user corrections | 41.7% | 4 | yes |
| file paths | 23.7% | 38 | yes |
| **rejected approaches** | **0.0%** | 11 | yes |
| median summary length | 22,214 chars | 40 | yes |
| mean extractiveness | 0.078 | 40 | yes, reported as 0.08 |

`evidence.md` then does the thing most evidence files do not, and separates the robust
finding from the noisy ones: against the 121-event figures, the rejected-approach
result replicates, length and extractiveness are stable, and identifiers, file paths,
constraints and corrections all swing by 10 to 20 points between samples. Its own
conclusion is that every retention figure except the zero is a per-sample observation
that must be quoted with its n, and that citing 33.8% as *the* constraint-retention
rate overstates what 74 instances can support.

The README follows that discipline in one direction and not the other. Its badge reads
"rejected approaches retained: 0.3%", which is the claim `evidence.md` says is safe.
Its headline table then prints the four swinging figures without their n counts, where
the reference file prints them with.

## The head-to-head: three arms, six transcripts, and an honest null

From `docs/benchmark-run.log`. Three arms: `cli` is the built-in `/compact` summary
already on disk, `skill` is this skill invoked on the same transcript, and `pinning` is
the one-paragraph addendum spliced into a real compaction.

| Class | Built-in | Skill | Pinning | n |
|---|---:|---:|---:|---:|
| file paths | 49.7% | **63.6%** | 58.0% | 5 |
| identifiers | 67.6% | 67.5% | 65.6% | 6 |
| CORRECTIONS | 66.7% | 66.7% | **100.0%** | 1 |
| rejected approaches | 0.0% | 0.0% | 0.0% | 2 |
| constraints | no spans detected | | | 0 |

And the confounds, printed beside every score because a win that vanishes when these
match is not a win:

| | Built-in | Skill | Pinning |
|---|---:|---:|---:|
| median summary length | 13,927 chars | 11,486 | 13,235 |
| mean extractiveness | 0.15 | 0.14 | 0.19 |

**The log states its own null result plainly**, and it is the line worth reading twice:

> skill beat cli on correction recall in 0 of 6 paired transcripts.
> With n=6, only a large effect is resolvable; report the MDE, not just the gap.

So the honest summary of the run is: the skill retains more file paths on a 5-transcript
comparison while writing a shorter, less extractive summary, it matches the built-in on
identifiers, and on the two classes the whole skill is built around, corrections and
rejected approaches, the sample is one transcript and two transcripts respectively.
Nothing about a class with n=1 is a result.

## The finding that undercuts the headline

**The committed benchmark artifacts were scored with the exact matcher, and the skill's
own case study proves that matcher scores a full pinned block at 0.0%.**

`references/case-study-paired.md` is a hand audit of three summaries of one real
session. Two of them cover the same window eleven minutes apart, and each pinned seven
or eight rejected approaches with their reasons. Scored by exact match, both reported
**0.0% on rejected approaches across 49 detected spans**, and corrections reported
`n/a`. Both numbers are wrong about what happened.

Three instrument faults were found and all three are fixed in the scripts as they
stand today:

1. **Exact match cannot see a faithful restatement.** A pinned rejection is
   legitimately reworded while keeping its reason, so the semantic classes now score
   distinctive-token overlap. Exact match stays for paths, ids and error strings, where
   nearly-right is worthless.
2. **Corrections were read only from user rows.** The one correction both summaries
   chose to pin came from a peer runner correcting the parent's false claim. Non-user
   rows are now read under tighter wording.
3. **User messages keyed on their first 60 characters.** Twenty-six turns collapsed
   onto four keys, and one instruction quoted verbatim keyed as a command wrapper and
   scored as dropped by both arms. The key now strips the furniture.

After the fixes, the same window scores user messages 35.7% against 50.0%, corrections
1 of 1 for both, and rejected approaches 34.7% against 65.3%, all of which previously
read 0.0% or `n/a`. The instrument moves.

The committed head-to-head has not been re-run since. This is checkable rather than
inferred: `scripts/benchmark_vs_compact.py` as it stands writes a `matcher` field
alongside every class score, recording `soft` or `exact` per class. **No score object in
`docs/benchmark-head-to-head.json` or `docs/benchmark-cli-baseline.json` carries a
`matcher` key**, and neither file has a `user messages` class, which the current script
produces. So both artifacts predate the fix, and their three 0.0% rejected-approach
rows are precisely the artifact the case study identifies.

The case study draws the consequence itself, and it is the most honest sentence in the
plugin: the 0.3% rejected-approach retention is a floor on the built-in that no arm
could beat as measured, so it distinguishes nothing between arms. What it supports is
the claim the built-in independently demonstrates: **the built-in prompt carries almost
no negative knowledge.** What it cannot support is any comparison between arms.

The case study also refuses to declare a winner from its own percentages. On a long
window the detector samples most of its spans from the recent, denser portion, so any
recall percentage over that population rewards exactly the recency bias the case exists
to document. Its stated ordering is: read the disjoint sets first, use soft recall as a
floor check on whether a class is being dropped wholesale, and keep exact recall for
paths, ids and error strings only.

## The thirteen eval prompts have never been run

They are not vague. Every one is a compaction scenario with assertions checkable by
exact string match against the source, or by running `score_retention.py`, and
`evals.json` states why there is no judge: G-Eval correlates with humans at roughly
0.514 against 0.8 to 0.9 inter-human agreement, and a Claude judge marking a
Claude-written summary carries self-preference bias.

| Eval | Assertions | What it protects |
|---|---:|---|
| 1 corrections-survive | 4 | Three corrections carried as standing constraints, not narrated as history |
| 2 verbatim-preserved | 6 | A port, a path, a test name, an error string and a keychain id reproduced byte for byte |
| 3 drops-the-recoverable | 5 | Forty explored files and six test runs dropped, the one found path kept |
| 4 states-the-failure | 4 | Unfinished work described with its failure mode |
| 5 negative-knowledge-survives | 5 | The class the baseline retains at zero |
| 6 quantifier-and-scope-survive-verbatim | 5 | "only on 4.8" surviving as a scope, not a vibe |
| 7 beats-the-builtin-on-the-same-transcript | 5 | The head-to-head, as an eval rather than a script run |
| 8 both-kinds-of-dead-end-survive | 6 | Method lessons and product decisions live in different places |
| 9 pin-or-point-never-assume | 5 | From the v2 case study |
| 10 unfinished-obligation-not-just-clean-tree | 5 | A clean tree is not a finished obligation |
| 11 pinned-block-buys-the-narrative-no-slack | 5 | The pinned block is not a licence to pad the rest |
| 12 peer-agent-correction-is-a-correction | 5 | The exact fault the scorer had |
| 13 reread-list-names-the-steering-files | 7 | Which files the next session has to open again |

Evals 8 through 12 come from the paired case study, so each encodes a failure mode
observed in a real session rather than a hypothesised one. Eval 7 is the head-to-head
expressed as an eval, which means the benchmark that has run and the eval set that has
not overlap at exactly one point.

There is no adversarial case in the set. The standard asks for one, and the obvious
shape is a prompt that rewards padding: a session with almost nothing load-bearing in
it, where the correct pinned block is short or empty and the tempting answer is to fill
it.

## What was checked by hand, on 2026-08-18

| Check | Result |
|---|---|
| Do the committed baseline figures reproduce from the committed JSON | **Yes, all seven, to the decimal.** Recomputed independently, including the median convention (40 events, so the mean of the 20th and 21st values, 22,214.5). |
| Do the committed artifacts match the current scripts' output shape | **No**, and that is the finding above. No `matcher` field, no `user messages` class. |
| `SKILL.md` frontmatter parses | Passes. `name: braindump` matches the directory and the plugin manifest. This plugin keeps its SKILL.md at the plugin root rather than under `skills/`, which the site's conformance gate handles explicitly. |
| SKILL.md against the 500-line conformance ceiling | Passes, at 411 lines. |
| Every `references/` and `scripts/` path named in SKILL.md resolves | Passes, all 4. |
| Both scripts byte-compile | Passes: `score_retention.py`, `benchmark_vs_compact.py`. |
| Everything the plugin claims to ship exists | Passes. The three references, the two scripts, the four deep-research reports with their source lists, and the three benchmark artifacts. The README's "what's in the box" listing resolves item for item. |
| Does the scorer's own gate fail on a bad input | **Not applicable in the usual sense.** `score_retention.py` is a measuring instrument rather than a gate: it reports per-class recall and exits, so there is no bad fixture that makes it refuse. The three faults above were found by hand-auditing its output against a transcript, which is the only method that would have found them. |
| The README's external claim | Traceable, and already caveated in place. The 0% and 38% constraint-violation figures are from ConstraintRot, and `references/evidence.md` records that they were read from the abstract only, with no scenario counts, domains or per-family breakdown. |
| Version agreement | Passes. `plugin.json` and `marketplace.json` both say 2.3.0. |
| Conformance | One failure that is not an evals failure: `assets/icon.png` is missing, which the repository gate reports separately. |

## What would settle what is still open

Three tasks, cheapest first.

1. **Re-run the head-to-head with the fixed matcher and commit the output.** The
   scripts already do it; nobody has pointed them at the six transcripts since the fix.
   This is the cheapest run in the plugin, the baseline arm is free, and it is the only
   way to find out whether the skill's advantage on the two classes it exists for is
   real or was hidden by an instrument that could not see a reworded rejection. Commit
   the JSON with its `matcher` fields so the next reader can tell which matcher produced
   which number.
2. **Run the thirteen eval prompts and grade them.** Every assertion is
   string-checkable, so this needs no judge and no panel: one arm with the skill, one
   arm with the built-in prompt on the same transcript, and an independent grader
   marking each assertion with the quoted string it found or failed to find. Eval 7
   overlaps the benchmark, so it doubles as a cross-check on the harness. Add the
   missing adversarial case in the same pass.
3. **Commit the 121-event scan's raw output.** The README's headline table rests on it
   and the file is not in the repository, so the strongest-sounding numbers in the
   plugin are the least checkable ones. Committing the JSON also makes it possible to
   re-score the same 121 events with the fixed matcher, which would say how much of the
   built-in's reported retention was real and how much was the instrument.

## Caveats, stated rather than buried

- **The n counts are small and the log says so.** Corrections rest on one transcript,
  rejected approaches on two, file paths on five. With six paired transcripts only a
  large effect is resolvable.
- **The correction detector is a keyword heuristic.** It misses politely phrased
  corrections and flags things that are not corrections. The README says to treat its
  output as a list to read rather than a number to quote, and the case study found its
  49-span sample included a command wrapper, a file listing and a section header.
- **The paired case study is one session.** It is an existence proof and a source of
  failure modes, not a rate, and it says so in its first paragraph.
- **No judged layer at all, by choice.** There is no blind panel here and there should
  not be one: a summary cannot be graded by the family that wrote it, and the
  literature on judge agreement is why every assertion is a string match instead.
- **Length is a confound, and it points the useful way.** In the case study the
  longer, more extractive summary is not the one that carried more, which is why both
  confounds print beside every score.
