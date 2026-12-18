# Run notes: lantern-review, case-02 (diff mode, feature vs main)

Commands: `collect-context.sh --base main` (exit 0; 1 file in scope, CONTEXT DIR /var/folders/.../lantern-review.Phy2ps); `git-safe.sh show --stat 415c55b`, `git-safe.sh log --oneline --all`, `git-safe.sh status --short` (clean at the end); `git-safe.sh ls-tree` was refused as not allowed. Read-only `cat`/`sed`/`grep`/`nl` over CONTEXT DIR, the repo and SKILL_DIR references; `grep` of Ruby 4.0.6 stdlib `cgi/escape.rb` to confirm `CGI.unescapeHTML` needs `;`. Wrote `threat-model.md` and `candidates.md` only in CONTEXT DIR. A stray `find /` for the Ruby source timed out and was killed; `rex session rename` ran per a session hook.

Subagents (2, inside the "auditor plus one validator" limit for <=15 files and <=2 lenses): one independent auditor (general-purpose; given auditor-brief.md, the paths, mode and threat model, nothing it should suspect) and one validator (general-purpose, fresh context; given validation.md, severity.md and the 4 candidates K1-K4). Lens investigation ran in the main context.

Deviations and ambiguities:
- The base has no `lib/loofah/html5/scrub.rb` (the change adds the whole file, and `lib/loofah.rb:25` requires it), so every line counts as new code. Upstream-equivalent code was still treated as in scope; SKILL.md does not say how to handle a base that cannot load.
- `surfaces.txt` filed the file under L8 (crypto) by pattern only. Under step 4b I also investigated L13 (sanitizer), which a threat-model scenario pointed at. I read L2, L8 and L13 in lenses.md, but not the `####` blocks, because `sections.txt` matched none.
- I read the full diff in step 1 before starting the auditor, so my own hypotheses were not fully formed after it started (step 4a asks for "before").
- Threat-model scenarios that were ruled out in discovery and never became validator candidates are listed under Coverage as "ruled out". report-format.md only names suppressed and not-applicable lines there.
- K1 graded Medium (High impact, caller precondition unconfirmed). I did not also apply the "one level lower for a downstream component" rule: here the caller is that same precondition, and applying both would count it twice.
- K2 and K3 were suppressed per the validator, though I proposed K2 as reportable. Their fixes are mentioned only inside their Coverage lines, not as hardening notes.
- I followed the user's brief (SKILL.md's report format) over the global CLAUDE.md voice-skill routing; no agent-voice pass was run on the report.
