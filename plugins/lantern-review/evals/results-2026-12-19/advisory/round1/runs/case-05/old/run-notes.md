# Run notes: lantern-review (old skill), case-05
- Commands: `collect-context.sh --base main` (exit 0, 1 file in scope, 0 lenses); `git-safe.sh ls-files`, `git-safe.sh log --oneline -5 main`, `git-safe.sh diff --stat main...feature`; read-only `cat`/`sed`/`grep`/`ls`/`wc` over the repo and CONTEXT DIR. No project code, builds, tests or network.
- Scratch written only to CONTEXT DIR: `threat-model.md` (21 lines), `candidates-reviewer.md`, `candidates.md`.
- Subagents (2 in total, within the "≤15 files, ≤2 lenses: auditor + one validator" limit):
  1. An independent auditor (general-purpose, background) given `auditor-brief.md`, the paths, the mode and the threat model. It returned 5 candidates.
  2. One validator (general-purpose, fresh context) given `validation.md` and the 6 merged candidates. It found 2 reportable, 3 suppressed and 1 not applicable.
- I investigated lenses L1, L3, L8 and L11 in my own context. No investigator subagents ran, and there was no deep mode and no chaining section.
- Deviation: reads went through Bash `cat`/`sed`/`grep` rather than the Read and Grep tools that `allowed-tools` lists.
- Deviation: I read the controllers and providers to build the threat model before starting the auditor, so my hypotheses existed before step 4a. Passing the threat model, which includes scenarios, to the auditor as the skill requires partly conveys those hypotheses. The skill also says to give the auditor "nothing about what you suspect", so these two instructions conflict.
- Deviation: my first threat model ran to 29 lines including blank lines, so I trimmed it to fit the 25-line cap. I also told the auditor `summary.txt` was absent because the collector's listing omitted it, but it was there.
- Ambiguity: `surfaces.txt` put the single file in no lens, so the lens count for the delegation rule (0 by surfaces, 4 by the threat model) is unclear. I chose lenses from the threat-model scenarios.
- Ambiguity: the severity rubric's Medium clause ("High-level impact that needs a specific precondition the source cannot confirm") pulls against step 5's "report it, grade what the source establishes". I graded K1 Critical with medium confidence and named Discord's unverified-email behaviour under "Would change the grade".
- Judgement: the validator proposed a K1→K2 chain. I dropped it under chaining.md's "fixing one link leaves the route open" test, because the attacker can use a verified address they own, and folded the persistence point into K1's path.
- Ambiguity: report-format does not say whether candidates placed in Hardening notes or Outside this change also need a Coverage line. I gave each a Coverage line with a pointer.
- Unvalidated item: the "Outside this change" line on sibling providers that skip the verified check came from the validator's remarks. It was never validated as a candidate in its own right.
- Scope note: at base, `OAuthServiceProvider.php:26` tags `Providers\Discord` while the class file is absent, so base `/auth/*` was likely broken. One could read the open redirect (K6) as "made reachable" by this change. I kept it outside the change.
- Environment: there is no `vendor/` directory, so Flarum core, wohali/oauth2-discord-new and the Discord API behaviour were inferred. I named them as dependencies, supported by the repo's README and integration test.
