# Changelog

## 1.4.0 - 2026-12-20

From Vercel's Security Review Deep Scans documentation and the parts of deepsec 1.3.0 hadn't used; `NOTICE` and `references/evidence.md` list the sources.

- **History in repository mode.** The collector writes `removed-controls.txt`: commits from the last 12 months whose removed lines look like a control (an auth, org or tenant check, a signature or token check, CSRF, a rate limit, a sanitiser) in files still present, with no line text. The reviewer reads each hunk; a control nothing replaced is a candidate citing the commit, and one that moved goes to the validator as ruled out.
- **Ingress families.** The threat model lists each family (HTTP, RPC, queue, cron, webhook, CLI, agent tool) with its exposure and the helper it should call. Coverage counts each family, and a public or entry-point family with no reviewed file is unfinished work.
- **Blind spots and shipped code.** The collector names a language with at least 50 files, a fifth of the scope and under 1% lens matches. Vendored, built and minified files get a credential search and are no longer treated as generated.
- **Deferral.** A candidate whose only trigger runs through code outside the repository is deferred, not graded; "Holds if" stays for flaws triggered from code in the repository. This flipped a repository-mode pair against 1.3.0 from 0 to 4 to 3 to 1, and turned 1.2.0's 4 to 0 win on env-switches into a 2 to 2 split.
- **Smaller changes.** Earlier findings are matched by file and operation, not line; webhook signatures must be checked before parsing; IAM wildcards in both Action and Resource; whole headers or bodies in durable logs; Airflow templates and Celery's pickle serializer.
- **Evals.** A new repository-mode case (`repo-history`); both versions passed 4 of 4 and cited the removing commit. The judge bundles now include git history for repository-mode cases. The collector suite has 29 checks, all passing.

## 1.3.0 - 2026-12-20

Adds what Vercel's deepsec (Apache-2.0), the Grok agent SDK's security reviewer template and xAI's grok-build had that lantern-review didn't; `NOTICE` lists the adapted files and `references/evidence.md` the ideas.

- **Hotspots.** `references/hotspots.md` holds 23 precise patterns (a secret with a literal fallback, an environment string used as an on-off switch, `Bearer ${process.env.X}`, a schema that keeps unknown fields, a request body spread into a write, MongoDB operators from JSON, an argument list handed to `git`, a host allowlist written as a pattern). The collector writes each hit to `hotspots.txt` as `path:line`, marked `(changed)` when the change touched the line, and never copies the line.
- **Lenses.** L1 gains switches for development, tests and flags, mass assignment and field allowlists, unawaited checks and the sibling-convention check; L2 query operators, argument injection and other query languages; L3 pattern allowlists, credentialed URL paths and symlink writes; L4 literal fallbacks, Secret manifests and rotating a leaked credential where it was issued; L6 Terraform module pins; L7 approval read from model-visible text; L9 atomic one-time values; L11 decrypted values, traces and error bodies.
- **Frameworks.** Fifteen more sections, selected from package manifests: NestJS, Fastify, Hono, tRPC, GraphQL servers, Socket.IO, Remix and React Router, SvelteKit, Astro, Django REST framework, Go routers, Rust web servers, Symfony, WordPress and AWS Lambda, plus two Next.js bullets on Server Components. A fact-check confirmed 48 of 70 bullets and corrected 10.
- **Procedure.** Large diffs are read file by file from `diffs/`; each validator's return is matched to the ids it was sent, with one re-ask or one fresh validator after a safety filter; an earlier lantern-review report can be re-checked, with each finding fixed, still present or undecided; a security test weakened beside its control counts as a weakened control; new entry points are checked against the helper the threat model names; Grok's background subagents and `explore` type are covered.
- **Security fix.** A file name with newlines could add lines to the collector's hint files, including `surfaces.txt` and `sections.txt` since 1.1.0. Paths are now escaped; `evals/test_collect_context.sh` has 27 checks, all passing.
- **Rules from the eval round.** No investigators at 15 files or fewer; a committed env file proves a value only where the runtime loads it, and grading drops a level when it doesn't; the absence of a global guard comes from `main.ts`; regression tests are checked against the current code; server-set values make no follow-up; tRPC batching alone is a hardening note; no CVE from recall; finding blocks carry their id; generated files are checked against their generator's pattern.
- **Evals.** Six new seeded cases: 1.2.0 and 1.3.0 both passed 22 of 22. The original suite passes 35 of 36 after one rule, level with 1.1.0. The blind panel preferred 1.3.0 on the large diff, 1.2.0 on two pairs and split three; after three rounds of rules 1.2.0 still won those two. `evals/EVALS.md` has the tables.
- **Gemini.** `gemini.md` covers nine quota rows and eighteen bounds.

## 1.2.0 - 2026-12-19

Nine changes a three-family decision panel adopted after reviewing 1.1.0 against claude-code-security-review, codex-security and Cloudflare's security-audit-skill (record: `docs/decisions/2026-12-19-lantern-review-after-110.html` at the repository root). The panel kept 1.1.0's validation and grading, 2 to 1, and fixed discovery instead.

- **The auditor starts first.** It starts right after the collector, before the reviewer reads the change or writes a threat model, and assumes the least-privileged party when the repository has no threat model file. Every 1.1.0 eval run had started it late.
- **Nothing is ruled out before validation.** A suspicion the reviewer or auditor rules out goes to the validator as a candidate with its reason, and every candidate keeps an id (`C1`, `C2`) from discovery to the report.
- **Holds if.** A flaw established in the code whose reach depends on a dependency, runtime or service outside the repository is reported with a "Holds if" line, not demoted to a primitive.
- **Reading scope.** Reviews read only the repository, the skill, the CONTEXT DIR and files the user names; another project's installed dependencies are not evidence about this one.
- **L10 routing.** The collector sends regex match operators, unbounded body reads, queue and lock waits, and sanitiser and transport paths to lens L10.
- **Grade lowering.** Only a component downstream of the code (a library's caller, a consumer of its output) lowers a grade, not a gateway in front of it.
- **Credentials.** A report shows a credential's location, kind and a non-secret prefix only, not its first and last four characters.
- **Evals.** The advisory grader marks every secondary claim supported, contradicted or indeterminate; blind judges score actionability and support before choosing. A small diff now gets one validator per 8 candidates.
- **Results.** On the three pairs 1.1.0 still lost: MCP ruby-sdk went from 4 to 0 for 1.0.3 to a 2 to 2 split; loofah and the fixed fastify case stayed with 1.0.3. On loofah the grader confirmed 2 of 1.0.3's 5 extra claims and 3 of 1.2.0's 4. `evals/EVALS.md` has the tables.

## 1.1.0 - 2026-12-19

Adds what Cloudflare's security-audit-skill (MIT) does that lantern-review didn't; `NOTICE` lists the adapted files.

- **Owners' threat model.** The collector copies the repository's `THREAT-MODEL.md` (or `docs/threat-model.md` and the other usual paths) from the merge base, so a change cannot edit, delete or replace it to switch off its own review. Its Wanted, Not wanted and Validation entries steer the review, with two exceptions: the code contradicts the file, or a finding is Critical, or High with every step read. A request for a threat model drafts one, marking assumptions.
- **Breadth.** Four new lenses: L12 web protocol and identity (CSRF, request smuggling, JWT claims, OAuth), L13 browser code, L14 desktop, mobile and local IPC, L15 native memory safety. 39 deeper blocks across the lenses load only when their signals match files in scope and their lens matched (`sections.txt`). `framework-defaults.md` covers 23 frameworks and servers, selected by the configuration files present (`frameworks.txt`).
- **Method.** Questions by hunk in diff mode; a second pass that asks 13 questions about controls that must be present; five facts per candidate before a grade; a `primitive` disposition that feeds the chain check; a guard suppresses only after the validator names the input it tried against it; opt-in `variants`, `history` and `lifecycle` passes with caps (`deep` turns on all three).
- **Rules from the eval round.** Eight, each traced in `evals/EVALS.md`: no suppression on an untested guard; a documented design limit suppresses where a known-defect comment doesn't; a silently failing purge or revocation is a finding without an attacker input; an unread step caps confidence at medium; "Outside this change" lines carry no severity; an uncapped count of the attacker's own size-limited objects is a hardening note; wait for every subagent before the report; and `allowed-tools` is a pre-approval list, not a ban on running the skill's scripts.
- **git-safe.sh.** Refuses a `core.worktree` outside the repository and a `GIT_DIR` or `GIT_WORK_TREE` in the environment, allows no transport (`GIT_ALLOW_PROTOCOL=`), stops git after a deadline so an `include.path` FIFO can't hang it, keeps colour codes out of its output, and allows `ls-tree`. `evals/test_collect_context.sh` has 22 checks, all passing, each new one with a plain-git control.
- **Evals.** Twelve real-advisory cases from Cloudflare's benchmark (six vulnerable, six fixed). Both versions found all six advisories and restated none of the fixes. The blind panel preferred 1.0.3 on 7 of 12 pairs; after the rules above, a re-run of those seven went 4 to 3 for 1.1.0. The synthetic suite passes 35 of 36, level with 1.0.x.
- **Gemini.** `gemini.md` covers the renumbered steps, five dispositions, six quota rows and sixteen bounds.

## 1.0.3 - 2026-12-18

`scripts/git-safe.sh` turns off merge drivers. `git show --remerge-diff` re-runs a merge, and a merge driver named in `.git/info/attributes` ran during it (measured: plain git created the marker file). The wrapper now neutralises every `merge.<name>.driver` by name, sets `merge.default=text` and `log.diffMerges=first-parent` so a repository cannot make `-m` re-run merges, and refuses `--remerge-diff` and `--diff-merges`. Found by an automated security review of the 1.0.2 commit. `evals/test_collect_context.sh` has 13 checks, all passing.

## 1.0.2 - 2026-12-18

`scripts/git-safe.sh` checks every argument, including those after `--`, because `git grep -e -- --open-files-in-pager=…` reads that `--` as a pattern and the option after it as an option. It also refuses `--ignore-submodules`, `--recurse-submodules` and `--submodule`, so a caller cannot undo the submodule guard. Both found by an automated security review of the 1.0.1 commit. `evals/test_collect_context.sh` has 12 checks, all passing.

## 1.0.1 - 2026-12-18

`scripts/git-safe.sh` closes three gaps an automated security review found in 1.0.0. git accepts any unambiguous prefix of a long option, so `--outp=FILE` passed the exact-match refusals; options are now refused by prefix (`--ou`, `--op`, `--ext`, `--textc`, `--fil`, `--show-sig`), along with `-O` in any `git grep` short-option group and `%G` signature formats. Signature, credential, ssh and lazy-fetch programs are turned off (`gpg.ssh.program`, `gpg.x509.program`, `credential.helper`, `core.sshCommand`, `protocol.allow=never`, `GIT_NO_LAZY_FETCH`), every call runs with `--no-pager`, and `diff`, `log` and `show` always get `--no-ext-diff --no-textconv`. `diff` and `status` no longer descend into submodules, whose configuration the wrapper cannot vet. Per-driver overrides go through `GIT_CONFIG_COUNT` environment pairs, because a driver named with `=` split the old `-c` arguments and stayed active, and attributes are read from the empty tree. `evals/test_collect_context.sh` now has 11 checks, all passing.

## 1.0.0 - 2026-12-18

First release, replacing `local-security-review`, which rendered Anthropic's claude-code-security-review prompt unchanged into one skill for four CLIs.

- **Scope.** Diff mode reviews every changed file, including deleted files, the removed side of renames, untracked files, and changed CI, config and agent files. A removed control is a finding at the line where it was. Repository mode (`repo` and paths) and deep mode (up to three independent passes) are new.
- **Method.** A threat model of at most 25 lines, an independent auditor subagent with no parent hypotheses, eleven named lenses, a fresh-context validator giving each candidate one of four dispositions, a Critical-to-Informational severity rubric with confidence kept separate, a chaining pass, and a coverage section whose counts must add up to the collector's `FILES IN SCOPE`. Adapted from OpenAI codex-security (Apache-2.0); `NOTICE` lists the files.
- **Exclusions.** The 18 class exclusions are gone; a candidate is suppressed only with evidence that defeats it. The false-positive precedents that still hold are kept in `references/severity.md`.
- **Scripts.** `collect-context.sh` writes the change set, a lens map and the `SECURITY.md` chain to a directory outside the repository. It no longer hangs on an untracked symlink to `/dev/zero` (the old script did, timed out at 10 s). `git-safe.sh` runs every git call with the repository's own filter drivers, diff drivers, fsmonitor, external diff and signature programs turned off, and refuses writing subcommands. `show-base.sh` reads a file at the base. `evals/test_collect_context.sh` checks all of it: 8 of 8.
- **Report.** Findings lead with what the attacker does and gains, carry a numbered path with `path:line` steps, the fact that would change the grade, and a regression test that fails before the fix. Credentials show their first and last four characters.
- **Evals.** Nine seeded fixtures run against both versions: 32 of 33 checks each, and 25 to 1 deciding verdicts for this version from a blind panel of Fable 5.2, GPT-6.3 Astra and Grok 4.7 (Gemini 4 Carbon tied every pair). `evals/EVALS.md` has the tables and caveats.
- **Gemini.** `gemini.md` gives agy runs a quota ledger for the three categorical scopes and a bound ledger for eleven stated limits, read back off the report.
