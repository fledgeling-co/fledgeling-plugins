VERDICT: D
CONFIDENCE: medium

### Ranking
- D — the reader's gain is real but rests on one run with a same-family question writer, it is not built yet, and it carries a recurring spend only the owner can approve; opt-in gets it into use without committing either.
- B — the right destination if the confirmatory run holds: the block never passes through the summariser and does not compete for the PreCompact cap, and the panel preferred it 18-2.
- A — safe and free, but as an end state it gives up a +0.089 summary-only gain on something the owner calls important.
- C — ties B on probes but puts an 8,500-character block into the same capped channel as the archive block, with a weaker panel result (15-6).

### Why
The reader's gain is measured (D-beside over C2 +0.089, interval +0.058 to +0.123, EVALS.md:45), but the reader and question writer are both Opus 5.5 reading the same render, which "can flatter D" (EVALS.md:60-63), and there is one run per arm (EVALS.md:231). Against what already ships with lookup, the margin shrinks to +0.036 (EVALS.md:48), bought with a 60-85 s block and roughly $320-510 per 10 days at list (EVALS.md:70-72), which under the owner's rule is a cost to be asked about rather than defaulted on. Nothing runs the reader today: it needs a hook-time renderer, a recursion guard and a deterministic trim (EVALS.md:73-76), and the PreCompact hook's timeout is 120 s (hooks.json:10) against an 84 s observed worst case. Between routes, the block is capped at 8,500 characters but one came back at 9,497 (compaction-pass/SKILL.md:31, EVALS.md:21-22), and the archive block is already budgeted near 9,000 of a 10,000-character per-hook cap (input-archive.md:46), so route C is tight where B is not; the two tie on probes (EVALS.md:47). The files are silent on whether SessionStart `additionalContext` has its own size cap, and on how often a live successor actually opens the archive unprompted, which decides whether +0.089 or +0.036 is the relevant number.

### What would change my mind
I would flip to B-by-default if a second run with an out-of-family question writer keeps D-beside over C2 above about +0.05 summary-only and the owner approves the spend (or Relay is shown to route it to subscription seats, which EVALS.md:71 only says it "may"). I would flip to A if that run drops the gain inside noise.

### Risk if this is wrong
If the reader's gain is real, the owner runs about 225 compactions per 10 days at 0.714/0.823 instead of 0.803/0.859 until the confirmatory eval lands, losing mostly product dead ends, constraints and identifiers (EVALS.md:51-53). If opt-in is rarely switched on, the confirmatory eval may also never get prioritised.

### Better option (only if one exists)
Within D, build the opt-in reader detached rather than blocking: PreCompact starts it in the background and returns at once, and the SessionStart(compact) hook (or the first prompt after it) delivers the block beside the summary once it is ready, so the reader overlaps the summariser's own run instead of adding 60-85 s. This is untested; the files do not record how long the summariser takes at ~1M tokens, so whether the reader finishes in time is unknown (my own expectation that it mostly would is low-to-medium confidence).
