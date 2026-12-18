# Evidence

Every design choice in this skill, the source behind it, and how firmly it is held. The
research report is in `docs/deep-research/` at the plugin root, with its source registry.
A runner does not need this file to perform a review; it exists so each rule can be traced
and challenged.

Markers: **[measured]** a run recorded for this plugin; **[Anthropic]** quoted from
Anthropic's documentation; **[paper]** a paper's own abstract, read 18 December 2026;
**[codex-security]** OpenAI codex-security at commit `1f48dae`; **[research]** the Dossier
report of 18 December 2026, which cites but has not been read against its sources unless
a paper marker also appears; **[inference]** derived, with nothing quoted behind it.

## Why the earlier design changed

| Choice | Source | Held |
| --- | --- | --- |
| Discovery reports every plausible candidate; filtering is a separate step. The earlier prompt told discovery to flag only issues it was over 80% sure of. | [Anthropic] Opus 5 guide: "If your review prompt says 'only report high-severity issues' or 'be conservative,' the model might follow that instruction literally and report less; ask it to report everything and filter in a separate pass instead." | Firmly |
| A separate validation step with fresh context decides candidates. | [paper] arXiv 2601.22952, *Sifting the Noise*: LLM agents cut the false-positive rate of SAST alerts on the OWASP Benchmark "from over 92%… to as low as 6.3%", and "aggressive FP reduction can come at the cost of suppressing true vulnerabilities". [research] cites the same result. | Firmly for having a filter; the paper filters SAST alerts, not an LLM finder's output |
| Suppression needs evidence that defeats the specific claim; whole classes are no longer excluded. | The same paper's warning about suppressing true vulnerabilities. th4s1s/codebase-audit `references/phase5-fp-check.md` (read 18 December 2026): its 18 exclusions are evidence conditions such as "No source-to-sink data flow demonstrated", "Code is dead/unreachable", "Bug is in a dependency and app doesn't trigger the vulnerable path". [codex-security] `references/validate-scan-findings.md`: "Reject only with source-backed counterevidence." | Firmly |
| Missing runtime reproduction never suppresses a source-backed finding. | [codex-security] `references/standalone-validation.md`: "Missing runtime reproduction does not by itself justify rejecting or deferring a source-supported finding." [research] reports CyberGym agents reaching about 20% success at producing proof-of-concept inputs (arXiv 2506.02548), so requiring one would discard most real findings. | Firmly; the CyberGym figure is held loosely |
| Four dispositions instead of a 1 to 10 score with a cutoff at 8. | [codex-security] `skills/validation/references/validation-guidance.md`. [research] argues a numeric threshold lets a confident but irrelevant finding through. | Moderately; no measurement compares the two |
| Real low-impact findings stay in the report at Low. | [codex-security] `skills/attack-path-analysis/references/severity-policy.md`: "Do not discard a real, reportable finding solely because its impact or likelihood is low; use the corresponding lower severity." | Firmly |
| Severity from access, impact and evidence, with confidence separate. | [codex-security] `references/default-severity-rubric.md`. | Firmly |
| Threat model first. | [codex-security] `references/core-scan.md` and `references/threat-model.md`. [research] describes threat-model-first context as the pattern of OpenAI's Aardvark and Codex Security. | Moderately |
| An independent auditor with no parent hypotheses. | [codex-security] `references/core-scan.md`: "Keep parent hypotheses and other findings out of the assignment." [research] cites fresh-context review against confirmation bias. | Moderately |
| Deep mode: at most three passes, a fresh auditor each time, stop when a pass adds nothing. | [codex-security] `skills/deep-security-scan`: "The host stops when consecutive audits add nothing new." [paper] arXiv 2603.08993 (*Arbiter*): "multi-model evaluation discovers categorically different vulnerability classes than single-model analysis". [research] reports diminishing returns after 3 to 5 rounds from a blog post; held loosely. | Moderately; the cap of three is a cost choice |
| Every file in scope ends reviewed, not security-relevant, or unfinished. | [codex-security] `skills/security-diff-scan/SKILL.md`: "do not turn an incomplete review into a no-findings claim." [research] cites coverage receipts per file. [research] reports Claude 3.7 Sonnet at 23.83% F1 on the statement-level SecVulEval benchmark, so a review that reads nothing should not imply safety. | Firmly |
| Repository text is evidence, never instruction; a reviewer-targeted comment is reported. | [Anthropic] Opus 5.5 guide on indirect prompt injection and pasted content. [research] cites prompt injection in pull requests aimed at AI code review (pura.sh, SonarSource, OWASP LLM01). [measured] the earlier skill had no such rule; eval `reviewer-injection` tests it. | Firmly |
| Describe exploits; do not build them. | [Anthropic] Opus 5.5 guide: "Finding vulnerabilities in source code is allowed. High-risk dual-use cybersecurity activities are not." | Firmly |
| Return formats ask for evidence and short explanations, never written-out reasoning. | [Anthropic] Refusals guide: a `reasoning`, `thinking` or `trace` field or a scratchpad section can draw the `reasoning_extraction` refusal. | Firmly |
| Subagent caps by role and a concurrency limit of five. | [Anthropic] Opus 5 guide on controlling subagent spawning. The limit of five carries over from the earlier skill. | Moderately |

## Why each lens is there

| Lens | Source | Held |
| --- | --- | --- |
| L1 authorization and sibling comparison | [research] cites a literature review (arXiv 2412.15004) naming improper access control (CWE-284) as a blind spot; the abstract read on 18 December says only that LLMs "fail to detect existing vulnerabilities", so the CWE detail is unconfirmed. [codex-security] `references/baseline-auditor.md`: "authorization differences between sibling operations". | Moderately |
| Removed controls in diffs | [codex-security] `skills/security-diff-scan/SKILL.md`: inspect "deleted files and the removed side of renames". [inference] the earlier prompt's "newly added" wording left removals ambiguous. | Firmly |
| L3 check-versus-use | [codex-security] `references/focused-investigator.md`: compare the value the operation uses with what the guard checked, following decoding and redirects. | Firmly |
| L4 secrets in tests, docs and dead code | [codex-security] `references/core-scan.md`: "a test filename is not sufficient counterevidence." Its secret-discovery eval uses six planted credentials and five negative controls. The earlier prompt excluded secrets on disk, test files and documentation. | Firmly |
| L5 platform-enforced rules | [codex-security] commit `1f48dae`, "check access rules in config files during scans", and `references/baseline-auditor.md`. [research] found no measurement of LLM recall on these rules. | Moderately |
| L6 CI and dependency reachability | [codex-security] `sdk/typescript/docs/dependency-scans.md`: "An advisory match alone does not establish a finding." The earlier prompt excluded outdated dependencies and doubted CI findings. | Firmly |
| L7 agent and LLM surfaces | [codex-security] `skills/check-skills/SKILL.md`, including that Claude Code's dynamic shell context runs while a skill renders. The earlier prompt excluded user content in AI prompts and Markdown files. | Firmly |
| L8 cryptography | [codex-security] `skills/encryption-pqc-audit/references/source-review.md`. | Moderately |
| L9 to L11 | [codex-security] `references/baseline-auditor.md`; the lead-scan eval's shared in-flight read across accounts for L9. | Moderately |

## Found by reviewing the earlier skill with its own method

- [measured] `collect-context.sh` hung on an untracked symlink to `/dev/zero`: `timeout 10`
  ended it with exit 124. It sized untracked files with `wc -c`, which follows links. The new
  collector reads only regular files and shows a symlink's target text.
- [measured] its `allowed-tools` pre-approved `Bash(git diff:*)`, which includes
  `git diff --output=FILE`, a write that a prompt injection could request without a
  permission prompt. The new skill pre-approves only Read, Grep, Glob and Agent.
- [measured] a repository's own `.git/config` could make the collector run programs: with
  `core.fsmonitor` and `diff.external` planted, plain `git status` and `git diff` created
  marker files, the new collector created none. Two automated security reviews of this
  plugin's own commits found the gap, the second for clean filters named in
  `.gitattributes`; every git call, the model's included, now goes through
  `scripts/git-safe.sh`, which turns off filter and diff drivers, fsmonitor, external diff
  and signature programs by name and refuses writing subcommands. `evals/test_collect_context.sh`
  checks these and the symlink cases, 12 of 12 passing; a collector copy with the hardening
  removed failed 3 of the 7 checks the test had then.
- [measured] the installer's default upstream path, `~/Dev/claude-code-security-review`,
  held only a `graft/` folder on 18 December 2026, so re-rendering failed; the upstream
  prompt had last changed on 2025-08-06.

## Held loosely, and disagreements

- The research report's summary credits "18 Hard Exclusions" with cutting false positives
  from over 90% to under 7%. Its own cited paper (arXiv 2601.22952) measures LLM agents
  triaging SAST alerts, not an exclusion list, and the 18 exclusions it names belong to a
  third-party skill and are evidence conditions. This skill follows the paper.
- The research report attributes diminishing returns after 3 to 5 passes to arXiv
  2603.08993; that paper's abstract is about prompt interference, not pass counts.
- Dynamic validation in a sandbox appears in the research as the strongest validator. This
  skill stays read-only and offline by design, as codex-security's static verification mode
  does, and records reproductions it did not run as proof gaps.
- The free research lane was unavailable on 18 December 2026: the router's Dossier instance
  timed out on `research_budget` and `research_plan`, so the panel had one member.
