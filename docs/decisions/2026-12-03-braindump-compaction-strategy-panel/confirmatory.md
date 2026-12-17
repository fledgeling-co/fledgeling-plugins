# Confirmatory eval, 2026-12-03 (run after round one, as round one asked)

What changed from the first eval:
- A second question set: 224 questions written OUT OF FAMILY by Gemini Neon (gemini-4-neon-xhigh) from an
  independent render of each window (different numbering and truncation, no shared code with the reader's render),
  32 per window. Graded blind by Gemini Carbon and Meta Wonder Full, as before.
- A second run of the shipped arm (C2r2: a fresh compaction replay) and of the full reader (Dr2), so every reader
  comparison exists twice, run 1 against run 1 and run 2 against run 2.
- Two cheaper reader variants with the Inputs-and-decisions section removed ("pinned-only": PINNED, REREAD, where
  the work stands): Opus 5.5 at medium effort, and Sonnet 5.5 at medium effort.
- A feasibility test of a detached reader.

## Scores (mean of correct 1 / partial 0.5; two graders)

| Variant | Q1: Opus-written (225) | Q2: Gemini-written (224) |
|---|---:|---:|
| built-in prompt only | 0.707 | 0.577 |
| v4 addendum (live today) | 0.707 | 0.559 |
| archive, shipped (C2), summary only, run 1 / run 2 | 0.714 / 0.753 | 0.559 / 0.586 |
| C2 with archive lookup, run 1 / run 2 | 0.823 / 0.837 | 0.644 / 0.665 |
| full Opus reader beside C2, run 1 / run 2 | 0.803 / 0.809 | 0.641 / 0.677 |
| full Opus reader beside C2 + lookup, run 1 / run 2 | 0.859 / 0.874 | 0.701 / 0.744 |
| pinned-only, Opus medium, beside C2 / + lookup | 0.771 / 0.853 | 0.623 / 0.682 |
| pinned-only, Sonnet medium, beside C2 / + lookup | 0.776 / 0.848 | 0.631 / 0.681 |

Wrong-answer rates stayed at or under 2.7% for every variant on both sets.

## Paired differences (95% bootstrap interval; questions better / worse)

| Comparison | Q1 | Q2 (out of family) |
|---|---|---|
| archive + lookup over v4 | +0.117 [+0.074, +0.156] 63/18 | +0.085 [+0.041, +0.129] 54/23 |
| v4 over built-in | +0.000 [−0.034, +0.034] | −0.018 [−0.057, +0.020] |
| full reader over C2, summary only, run 1 | +0.089 [+0.058, +0.123] 44/10 | +0.081 [+0.052, +0.110] 40/6 |
| full reader over C2, summary only, run 2 | +0.056 [+0.029, +0.081] 27/5 | +0.092 [+0.060, +0.124] 42/5 |
| full reader over C2, both + lookup, run 1 | +0.036 [+0.014, +0.059] 23/9 | +0.057 [+0.025, +0.090] 30/9 |
| full reader over C2, both + lookup, run 2 | +0.038 [+0.016, +0.061] 16/2 | +0.079 [+0.048, +0.114] 30/6 |
| Sonnet pinned-only over C2, both + lookup | +0.024 [+0.002, +0.049] 18/9 | +0.037 [+0.006, +0.067] 24/11 |
| Sonnet pinned-only vs full Opus reader, both + lookup | −0.011 [−0.036, +0.012] 13/16 | −0.020 [−0.050, +0.010] 12/21 |
| shipped arm run-to-run (C2 run 2 over run 1), summary only | +0.039 [+0.006, +0.076] | +0.027 [−0.009, +0.061] |

## Cost and time per compaction (7 windows; list rates: Opus 5.5 $4 in / $20 out per MTok, Sonnet 5.5 $2 / $10)

| Reader | Seconds | List USD | Block chars | At ~225 compactions / 10 days |
|---|---|---|---|---|
| full compaction-pass, Opus 5.5 high (2 runs) | 48–88 | 1.42–2.31 | 6,130–9,497 | ~$320–520 |
| pinned-only, Opus 5.5 medium | 40–58 | 1.34–2.05 | 4,441–6,072 | ~$300–460 |
| pinned-only, Sonnet 5.5 medium | 31–40 | 0.66–1.02 | 4,084–5,847 | ~$150–230 |

Compaction replays themselves took 94–624 s. Relay may route the reader to subscription seats; billed cost unknown.

## Detached reader feasibility (measured on Claude Code 2.1.335)
A PreCompact hook that forks a child into a new session (perl POSIX::setsid, stdio closed) and exits at once: the
child survived the hook's exit and completed 25 s later while /compact finished. A plain `( cmd & )` without a new
session was not tested successfully (the first attempt was a broken test). So the reader can overlap the compaction;
in every measured window the reader (31–88 s) was faster than the compaction (94–624 s), and SessionStart(compact)
would collect the block, failing open to the C2 summary if it is not ready.

## Remaining caveats
- Q2's writer (Gemini Neon) and one grader (Gemini Carbon) are both Google models.
- Replayed context was 480–870k tokens against ~967k in production.
- Not yet built: vendored renderer (the eval used resume-session's), recursion guard for the child run, deterministic
  trim under the 10,000-character cap, the SessionStart join with a bounded wait.
