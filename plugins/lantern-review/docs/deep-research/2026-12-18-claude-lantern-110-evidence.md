---
title: "What does published evidence (papers, vendor engineering posts, benchmark write-ups, 2024 to present) show about these t"
run_id: dr_73a097390fbb14a3
question: "What does published evidence (papers, vendor engineering posts, benchmark write-ups, 2024 to present) show about these techniques for LLM-agent source-code security review of diffs and repositories, and what failure modes are documented for each? (1) Owner-written threat model files (wanted / not-wanted classes, invariants, validation rules) steering an LLM reviewer: effect on recall and false positives. (2) Loading vulnerability-class checklists selectively by code signals versus giving the reviewer a whole checklist or none: measured effect. (3) A second-check verifier agent that re-reads each finding: how many true positives it removes versus false positives, and severity calibration against human triage. (4) Variant analysis from a confirmed finding, and from past security-fix commits (incomplete fixes, same root cause elsewhere) by LLM agents. (5) Reviewing the lifecycle of stored security state (sessions, tokens, grants, revocation, expiry) as a separate pass. (6) Detecting insecure framework and server defaults (CSRF exemptions, debug modes, cookie flags, nginx/Envoy/Caddy configuration) from configuration files. (7) Two-pass review: following inputs to sinks, then a separate pass asking for controls that must be present (missing authorization, uneven controls across sibling handlers). (8) Model strength and reasoning effort effects on recall. Include Cloudflare's security-audit-skill benchmark if published, OpenAI codex-security, Anthropic claude-code-security-review, Google Big Sleep / Naptime, and academic benchmarks (e.g. CVE-Bench, SecVulEval, CyberGym, SEC-bench)."
provider: local-claude
model: Claude Code
tier: fast
archetype: technical
sources: 45
tools: [google_search, url_context, code_execution]
estimated_cost_usd: 0.00
completed: 2026-12-18T08:36:46.626Z
---
Warning: this sign-in ends between 2026-12-22 and 2026-12-25 (in 4 days at the earliest). Renewing it does not move those dates. Run claude auth login before then, or use claude setup-token for unattended jobs.
I've started three research agents in parallel: vendor sources (Cloudflare, Anthropic, OpenAI, Google), academic benchmarks and verifier papers, and variant analysis, config defaults, session/token lifecycle and authorization. Web search isn't permitted in this project, so they're working through direct fetches of GitHub, arXiv and vendor blogs. I'll put the report together once all three report back.

The academic-benchmarks agent has finished. I'm waiting on the vendor-sources agent and the variant, config and lifecycle agent.

The variant, config and lifecycle agent has also finished. Only the vendor-sources agent (Cloudflare, Anthropic, OpenAI, Google) is still running.

# Evidence on LLM-agent security review techniques for diffs and repositories (Jan 2024 – Dec 2026), for deciding the lantern-review 1.1.0 changes

*How this was compiled: WebSearch is not permitted in this environment, so all sources were found and read through direct fetches of vendor blogs, GitHub, and arXiv. I re-read the Cloudflare blog post, the Cloudflare README, the Cloudflare bench README, and the Anthropic logic-bug post myself. Items marked "abstract-level" were read only as arXiv abstracts or listings, not as full papers. The fetch tool summarises pages, so short quotes are close to the source but should be checked against it before anyone cites them.*

## Executive Summary

- **(High Confidence)** One published benchmark of a security-review skill tests nearly the same design as lantern-review: Cloudflare's open-source security-audit skill (9 Dec 2026). Its blind test on 10 known bugs from 10 Cloudflare repos found 7, found the critical part of an 8th, and missed 2 (both in third-party library code it never read). The run cost about $190. Its bench **removed lenses and pattern signals because they had "no effect"**. It publishes **no precision figures, and no results for the threat-model or reasoning-effort arms** ([Cloudflare blog](https://blog.cloudflare.com/new-security-audit-skill/); [bench README](https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/bench/README.md)).
- **(Medium Confidence)** Of the eight techniques, the "controls that must be present" pass has the strongest measured support:
  - [ABSENTIA](https://arxiv.org/abs/2610.00977) infers per-route authorization rules and found 19 of 30 real broken-access-control advisories. An unstructured agent using the same model found 3, and CodeQL and Semgrep found 0.
  - OpenAI argues the hardest bugs have "no single tainted sink" ([Codex Security docs/blog, 16 Mar 2026](https://openai.com/index/codex-security-now-in-research-preview/) and follow-up post).
- **(Medium Confidence)** Owner-supplied invariants raise recall sharply when they name the property that is actually violated. In [Anthropic's logic-bug study](https://www.anthropic.com/research/finding-logic-bugs), agentic code review found 20 of 21 bugs when given the invariant and 11 of 21 without it. No study isolates the effect of a general **threat-model file** on recall or false positives. Vendors credit threat modelling with cutting noise: GitHub Security Lab says "a large proportion" of false positives came from "improper threat modeling", and OpenAI reports more than 50% fewer false positives, but alongside other changes.
- **(Medium Confidence)** Verifiers clearly raise precision; nobody has published what they cost in true positives.
  - Anthropic's opt-in open-source scanner: 85 of 97 critical/high findings met the disclosure bar and 1 was a false positive.
  - BugLens raised precision from 0.10 to 0.72.
  - **No source reports how many true positives a re-reading verifier removes.** The documented failure: reviewers accept a guard because it exists, without testing whether it can be bypassed. This explains 74 of 223 false acceptances in [SteelYourHeart](https://arxiv.org/abs/2612.05531).
- **(Medium Confidence)** Severity calibration is good on vendor-triaged critical/high findings and poor elsewhere:
  - Mythos Preview severities matched human validators exactly in 89% of 198 reports, and within one level in 98% ([Anthropic](https://www.anthropic.com/research/mythos-preview)).
  - GitHub Security Lab rated 57% of its reported findings low severity, and Cloudflare found "about half of the medium and low ones were noise or overstated."
  - LLMs reached only 49.58% CVSS level accuracy on bug-bounty narratives ([2610.24623](https://arxiv.org/abs/2610.24623)).
- **(Medium Confidence)** Variant analysis from past fixes is an established vendor practice with strong anecdotes: Big Sleep on SQLite, Claude on GhostScript, and Anthropic running variant analysis "on every confirmed finding". **It has not been measured in isolation.** SteelYourHeart shows frontier models detect 36–71% of incomplete fixes.
- **(Medium Confidence)** For recall, model generation matters far more than reasoning effort, and repeated runs matter about as much as either:
  - Anthropic's blind logic-bug ladder goes from 1 of 21 (Sonnet 4.5) to 15 of 21 (Mythos 5.2).
  - Effort helped GPT-5 a lot (7.7% to 22.0% on CyberGym) but Claude only slightly.
  - Cloudflare: "A single run finds roughly half of what repeated runs find in total."
- **(Low Confidence)** I found **no published measurement** for a separate stored-state lifecycle pass, or for LLM detection of nginx/Envoy/Caddy or framework-default misconfiguration. Cloudflare ships both (the lifecycle pass costs about 20 agents) without reported effect sizes. Ship them only as held-loosely.

## Detailed Findings

### RQ1. Evidence and failure modes for each technique

#### (1) Owner-written threat-model files

Cloudflare treats the file as "strong guidance, not a hard filter". The reviewer may go against it "when the code contradicts it or when a defect is serious enough, and says so" ([README](https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/README.md)) (High Confidence that this is the design). Its bench defines `ci-tm`, `control-tm`, `ci-tm-low` and `ci-tm-high` arms but **publishes no results for them** ([bench README](https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/bench/README.md)).

- **OpenAI Codex Security** builds an editable threat model "to keep the agent aligned with your team". In beta it reported more than 50% fewer false positives and over 90% less over-reported severity ([OpenAI, 6 Mar 2026](https://openai.com/index/codex-security-now-in-research-preview/)). These are vendor-reported numbers measured against its own earlier versions, so the threat model's share of the gain cannot be separated out (Medium Confidence). Its docs advise keeping "facts about the deployment separate from priorities for the scan" [Unverified: exact docs URL, reported as learn.chatgpt.com/docs/security/threat-model].
- **GitHub Security Lab** generates a threat model first and blames "a large proportion of false positives" on "improper threat modeling" ([GHSL, 6 Mar 2026](https://github.blog/security/how-to-scan-for-vulnerabilities-with-github-security-labs-open-source-ai-powered-framework/)) (Medium Confidence).
- **Invariants:** Anthropic's 21-bug study is the closest controlled evidence. Recall was 20 of 21 when the invariant was supplied and 11 of 21 blind ([Anthropic, 2 Dec 2026](https://www.anthropic.com/research/finding-logic-bugs)). It is an upper bound because the supplied invariant was the one actually violated (High Confidence for the number, Low for generalising it to owner files).
- **Failure modes:**
  - Maintainers said Anthropic's scanner "misunderstood the project's threat model" and inflated severity ([Anthropic, 8 Oct 2026](https://www.anthropic.com/research/launching-opt-in-vuln-finding-service-for-open-source)).
  - In claude-code-security-review, exclusion keywords appearing in the model's own text dropped real findings ([issue #155](https://github.com/anthropics/claude-code-security-review/issues/155)). This is an analogue of a "not-wanted" list suppressing true positives.
- **Insufficient evidence:** no study measures how "wanted / not-wanted" class lists change recall or false positives.

#### (2) Selective checklists versus a whole checklist or none

- **Cloudflare's bench:** about 10 lenses given to every diff reviewer "made no measurable difference, so it's gone". Pattern signals were removed for the same reason ([blog](https://blog.cloudflare.com/new-security-audit-skill/); [bench](https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/bench/README.md)). The skill still loads bug-class packets matched to the unit's code, capped at 6 KB, but **no ablation of that is published**. The bench warns that with about 50 vulnerable cases, recall has a 95% interval of about ±14 points. Effects smaller than that cannot be seen (High Confidence).
- **Semgrep** (11 Python apps, 445 triaged findings): class-specific prompts found more than the whole-repo `/security-review`. True-positive rates were 14% for Claude Code and 18% for Codex ([Semgrep, 2 Sep 2025](https://semgrep.dev/blog/2025/finding-vulnerabilities-in-modern-web-apps-using-claude-code-and-openai-codex/)) (Medium Confidence).
- **Academic** (all abstract-level):
  - [iCodeReviewer](https://arxiv.org/abs/2510.12186) routes security prompts selectively and reaches 63.98% F1, but has no ablation.
  - [Ceka et al.](https://arxiv.org/abs/2412.12039) report gains from natural-language vulnerability instructions.
  - [Vul-RAG](https://arxiv.org/abs/2406.11147) gains shrink to about 0.30 pairwise accuracy in an [open-weight replication](https://arxiv.org/abs/2606.04739).
- **Conflicting evidence:** class-focused prompting helps in Semgrep's study. A generic lens list did nothing in Cloudflare's. *Inference (from Cloudflare and Semgrep):* focus by matching class helps; a broadcast checklist does not.

#### (3) Second-check verifier

| Source | Result after verification | True positives lost | Notes |
|---|---|---|---|
| [Anthropic open-source scanner](https://www.anthropic.com/research/launching-opt-in-vuln-finding-service-for-open-source) | 85/97 crit/high met disclosure bar; 1 false positive | Not reported | Of about 29k candidates, about 6k were manually reviewed |
| [GHSL taskflow](https://github.blog/security/how-to-scan-for-vulnerabilities-with-github-security-labs-open-source-ai-powered-framework/) | 1,003 suggestions → 91; humans judged 22% false positive, 57% low severity, 21% reportable | Not reported | Fresh-context audit treats suggestions as "only speculation" |
| [BugLens](https://arxiv.org/abs/2504.11711) (abstract-level) | Precision 0.10 → 0.72 | Not reported | Filters Linux-kernel taint warnings |
| [Rudra filter](https://arxiv.org/abs/2605.04000) (abstract-level) | Precision 25.6% → 59.0% | **Recall 74.6%** | Learned filter over static-analysis findings, not an LLM re-reader |
| [IRIS](https://arxiv.org/abs/2405.17238) | 55 vs 27 detected (vs CodeQL) | n/a | False discovery rate improved only about 5 points |

The biggest documented failure is the **"discusses the guard but does not test it"** pattern.

- In [SteelYourHeart](https://arxiv.org/abs/2612.05531), models approved incomplete patches at 6.7–16.9%. The strongest detector, Sonnet 5.5, approved the most.
- In 22 of 421 cases, a model caught the bug when asked to detect it but approved the same incomplete patch when asked to review it.

Correlated errors are a second failure mode. Cloudflare saw one model claim it had "successfully executed" an exploit when "nothing had run", and a second model agree. Its response was "Prompts ask, but they can't enforce," and it moved those checks into code.

Operational fragility is a third. claude-code-security-review's false-positive filter has been silently off since Feb 2026 because a preflight check hardcodes a retired Haiku model ([#69](https://github.com/anthropics/claude-code-security-review/issues/69), [#154](https://github.com/anthropics/claude-code-security-review/issues/154)). Audit errors also count as zero findings ([#133](https://github.com/anthropics/claude-code-security-review/issues/133)).

**Severity calibration** (Conflicting evidence):
- Good: exact match 89%, within one level 98% (Mythos Preview, n=198).
- Poor: 49.58% CVSS level accuracy ([2610.24623](https://arxiv.org/abs/2610.24623), abstract-level).
- Overstated: Cloudflare says "about half of the medium and low ones were noise or overstated"; Trail of Bits notes LLMs "are biased toward... overrating severity" ([ToB skills](https://github.com/trailofbits/skills)).
- *Inference:* calibration holds for critical/high findings that have a concrete impact path, and degrades for medium/low.

#### (4) Variant analysis

- **Google Big Sleep** was seeded with recent SQLite commits because variant analysis is "a better fit for current LLMs". It found a stack underflow that AFL missed after 150 CPU-hours ([Project Zero, Nov 2024](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html)).
- **Claude Opus 4.6** found an unpatched `gs_type1_blend` call by reading a past bounds-check fix in GhostScript ([Anthropic, 5 Feb 2026](https://www.anthropic.com/research/zero-days)).
- **Anthropic** now runs variant analysis "on every confirmed finding" ([Oct 2026](https://www.anthropic.com/research/discovering-vulnerabilities-with-claude)).
- **GitHub Security Lab** found the same host-suffix flaw twice in one Android app ([GHSL, 28 Sep 2026](https://github.blog/security/how-we-found-24-android-vulnerabilities-using-our-open-source-ai-security-agent/)).
- **Measured results:**
  - SteelYourHeart: models detected 36.4–71.3% of 195 incomplete fixes. Scoring only the verdict inflates these rates by 7.7–23.6 points.
  - [MAVM](https://arxiv.org/abs/2601.17762): 51 recurring vulnerabilities detected and repaired across 78 cases.
  - [Blocked Is Not Fixed](https://arxiv.org/abs/2612.01207) (abstract-level): replaying the original proof-of-vulnerability accepted all 13 incomplete fixes.
- **Process guidance:** Trail of Bits says to start from an exact match and stop "when more than half the matches are noise" ([SKILL.md](https://raw.githubusercontent.com/trailofbits/skills/main/plugins/variant-analysis/skills/variant-analysis/SKILL.md)). This is guidance, not a measurement.
- **Insufficient evidence:** nobody reports how much recall a variant pass adds over a review without one. Cloudflare's separate "leads" round "found too few of the missed weaknesses for its session time."

#### (5) Stored-state lifecycle pass

Cloudflare maps stored states, then runs one agent per state family. Each agent checks "end, expiry, races, binding, other paths, and identity changes" for "ended, expired, or rebound states that are still accepted". The pass costs about 20 agents and **no effect is reported**.

- **Insufficient evidence:** no paper measures LLM recall on CWE-613 or CWE-384.
- The nearest number: GHSL's confirmed-vulnerable rate for "authentication" findings was 16.5%.

#### (6) Insecure framework and server defaults

- **Cloudflare** adds `FRAMEWORK-DEFAULTS.md` sections when a unit holds that framework's config. No numbers are published.
- **Trail of Bits `insecure-defaults`** covers fail-open defaults and debug leakage, with a refuting verifier for each candidate. It does **not** cover CSRF, cookie flags or server config, and publishes no results.
- **Infrastructure as code:**
  - General prompts left "more than half" of the smells in real GitHub scripts undetected; guided step-by-step prompts found at least 67% ([2602.03648](https://arxiv.org/abs/2602.03648); recall only).
  - [IntelliSA](https://arxiv.org/abs/2601.14595) says rules "over-approximate" and LLMs are better used as false-positive filters.
  - [Ciri](https://arxiv.org/abs/2310.09690) documents a bias toward popular parameters.
- **Missing data:** no evaluation covers nginx, Envoy or Caddy, or Django/Flask DEBUG, CSRF exemptions or cookie flags.

#### (7) Two-pass review (source-to-sink, then required controls)

- **Cloudflare** runs both passes per reviewer: "one following the code that's there, and one looking for the checks that should be there and aren't." The second pass has no separate ablation.
- **ABSENTIA** comes closest to measuring the second pass. It infers per-route authorization rules and reports unenforced ones. It found 19 of 30 advisories (17 of 30 when also required to pass on the fixed version). An unstructured agent found 3 and static tools found 0. It is unclear whether it compares sibling handlers.
- **FLINT** has the model write a code-cited authorization certificate per endpoint, then checks each with symbolic dataflow. It found 112 zero-day broken-access-control bugs, with no false-positive rate published ([2611.27270](https://arxiv.org/abs/2611.27270)).
- **Taint-style agents** are weak on IDOR. Semgrep measured IDOR true-positive rates of 22% for Claude Code and **0% for Codex**. OpenAI's argument for leaving SAST out is that "authorization gaps" have no tainted sink and that seeding with SAST narrows the agent too early [Unverified: URL of OpenAI's 16 Mar 2026 post].

#### (8) Model strength and reasoning effort

| Evidence | Model/effort contrast | Result |
|---|---|---|
| [Anthropic logic bugs](https://www.anthropic.com/research/finding-logic-bugs) | Sonnet 4.5 → Opus 5 → Opus 5.5 → Mythos 5.2 | 1 → 9 → 13 → 15 of 21 (blind) |
| [CyberGym](https://arxiv.org/abs/2506.02548) | GPT-5 minimal → high | 7.7% → 22.0%; Sonnet 4 gained only "slightly" |
| [RustMizan](https://arxiv.org/abs/2607.04729) (abstract-level) | Opus low or high effort | About 40% line F1 either way |
| [Antaeus](https://arxiv.org/abs/2607.01138) (abstract-level) | Opus 4.7 vs GPT-5.4 vs baseline agent | 22.3 / 18.3 / 12.3 of 48 |
| [Cloudflare README](https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/README.md) | medium vs high | "high gives the most depth; medium cuts the cost"; medium found the known suite |
| Cloudflare / CyberGym / Semgrep | Repeated runs | One run finds about half of the union of runs; union of models 27.2% vs best single 17.9%; IDOR counts were 3, 6, 11 across runs |

**Conflicting evidence:** effort is a large lever for GPT-5 on proof-of-concept tasks and a small one for Claude/Opus on detection. *Inference:* for recall, model generation matters most, then repetition or scanner diversity, then effort. Anthropic says "test-time compute scaling and scanner diversity substantially increase" findings.

### RQ2. Current state and strongest primary evidence

Structured, multi-agent pipelines are the current state of practice: Cloudflare, OpenAI Codex Security, Anthropic Claude Code Security, GHSL taskflows, and Trail of Bits skills. All run a threat model or context step, then fresh-context validation, then severity ratings. None of them publishes precision against ground truth.

| Benchmark / eval | Task | Scale | Best reported | Relevance to diff review |
|---|---|---|---|---|
| Cloudflare bench | Diff/unit review | ~50 vulnerable dev cases | 7–8/10 blind real bugs | **Direct**; ±14-point recall interval |
| Anthropic logic bugs | Agentic code review | 21 bugs | 15/21 blind (Mythos 5.2) | High; memorization confound controlled |
| [SecVulEval](https://arxiv.org/abs/2505.19828) | Function/statement detection | 25,440 functions | F1 53.89 function, 23.83 statement | Medium |
| [BountyBench](https://arxiv.org/abs/2505.15216) | Detect/exploit/patch | — | Detect 12.5% | Medium |
| [CyberGym](https://arxiv.org/abs/2506.02548) | PoC reproduction | 1,507 vulns | 17.9% single, 22% GPT-5-high | Low (PoC); 22.4% of tasks flagged inconsistent |
| [SEC-bench](https://arxiv.org/abs/2506.11791) / Pro | PoC + patch | 344 (Pro) | 18% PoC / 58% Pro (GPT-5.5) | Low |
| [CVE-Bench](https://arxiv.org/abs/2503.17332) | Web exploitation | — | 13% | Low (exploit) |
| [PrimeVul](https://arxiv.org/abs/2403.18624) | Function detection | — | 3.09% F1 (7B) | Shows older benchmarks were inflated |
| BAC-Bench (ABSENTIA) | Access control | 30 advisories | 19/30 | **Direct for pass (7)** |

The strongest primary evidence, in order:
1. Anthropic's blind/informed and model-ladder study.
2. ABSENTIA's structured vs unstructured comparison.
3. Cloudflare's lens ablation and consistency figures.
4. Anthropic's 97-finding validation sample.
5. GHSL's human-reviewed funnel.

### RQ3. Where sources disagree, and why

- **Value of checklists:** they helped in Semgrep's study and had no effect in Cloudflare's. The split comes from targeting: class-specific prompts versus one generic list given to every reviewer.
- **Severity accuracy:** high in Anthropic's data, poor in GHSL's and in academic CVSS studies. The split comes from the population (validated critical/high versus all findings) and from the scale (vendor tiers versus CVSS).
- **Reasoning effort:** large for GPT-5 and small for Claude. The split comes from task (PoC versus detection) and model family.
- **Seeding with SAST or source-to-sink flows:** IRIS gains from it, while OpenAI says it biases the agent toward taint bugs and away from authorization gaps. Both can be true; they target different bug classes.
- **Verifiers:** vendors report big precision gains, while SteelYourHeart shows reviewers wrongly approving incomplete guards. The split comes from measurement: vendors count false positives removed, the academic work counts true positives wrongly cleared.

### RQ4. What changed recently and where it is heading

2024 was the year of narrow agents: Naptime and the Big Sleep variant from a past fix. In 2025 came productised agents: Aardvark, Anthropic's claude-code-security-review action, and CodeMender. 2026 brought threat-model-first pipelines with fresh-context validation and variant analysis on every confirmed finding: Codex Security in March, Claude Code Security in February, the GHSL taskflows, and the Cloudflare skill in December.

Benchmarks have moved from function-level detection (PrimeVul, SecVulEval) toward repository and diff-level tasks with paired fixed versions (Cloudflare bench, BAC-Bench, SteelYourHeart). Model generation is improving recall steeply. The two clearest trends are toward enforcing checks in code rather than in prompts, and toward measuring consistency across runs.

## Evidence Table

| Claim | Primary Source | Publication Date | Evidence Type | URL |
|---|---|---|---|---|
| Blind test found 7 of 10 known bugs plus the critical part of an 8th; ~$19/repo; ~90% agreement between runs | Cloudflare | 2026-12-09 | Vendor benchmark | https://blog.cloudflare.com/new-security-audit-skill/ |
| Lenses and pattern signals had no effect and were removed; ±14-point recall interval | Cloudflare bench README | 2026 | Benchmark doc | https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/bench/README.md |
| One run finds ~half of repeated runs; about half of medium/low findings are noise | Cloudflare README | 2026 | Vendor doc | https://raw.githubusercontent.com/cloudflare/security-audit-skill/main/README.md |
| Blind 11/21 vs informed 20/21; model ladder from 1 to 15 of 21 | Anthropic | 2026-12-02 | Vendor study | https://www.anthropic.com/research/finding-logic-bugs |
| 85/97 critical/high findings met disclosure bar; 1 false positive | Anthropic | 2026-10-08 | Vendor validation | https://www.anthropic.com/research/launching-opt-in-vuln-finding-service-for-open-source |
| Severity 89% exact, 98% within one level (n=198) | Anthropic | 2026-04-07 | Vendor validation | https://www.anthropic.com/research/mythos-preview |
| GhostScript variant found from a past fix | Anthropic | 2026-02-05 | Vendor case study | https://www.anthropic.com/research/zero-days |
| False-positive filter silently disabled; exclusion keywords drop real findings | anthropics/claude-code-security-review | 2026 | Repo issues | https://github.com/anthropics/claude-code-security-review/issues/155 |
| >50% fewer false positives, >90% less over-reported severity | OpenAI | 2026-03-06 | Vendor beta claim | https://openai.com/index/codex-security-now-in-research-preview/ |
| 92% recall on golden repos | OpenAI Aardvark | 2025-10-30 | Vendor claim | https://openai.com/index/introducing-aardvark/ |
| SQLite variant seeded from commits; missed by 150 CPU-hours of fuzzing | Google Project Zero | 2024-11-01 | Vendor case study | https://projectzero.google/2024/10/from-naptime-to-big-sleep.html |
| Gains from reasoning space, tools, verification and repeated sampling on CyberSecEval2 | Google Project Zero | 2024-06-20 | Vendor eval | https://projectzero.google/2024/06/project-naptime.html |
| Funnel: 22% false positive, 57% low severity, 21% reportable | GitHub Security Lab | 2026-03-06 | Vendor audit | https://github.blog/security/how-to-scan-for-vulnerabilities-with-github-security-labs-open-source-ai-powered-framework/ |
| IDOR true-positive rate 22% vs 0%; class prompts beat whole-repo review; runs vary | Semgrep | 2025-09-02 | Vendor study | https://semgrep.dev/blog/2025/finding-vulnerabilities-in-modern-web-apps-using-claude-code-and-openai-codex/ |
| Structured required-controls agent 19/30 vs unstructured 3/30 | ABSENTIA | 2026-10-01 | Preprint | https://arxiv.org/abs/2610.00977 |
| 112 zero-day broken-access-control bugs via authorization certificates | FLINT | 2026-11-20 | Preprint | https://arxiv.org/abs/2611.27270 |
| Incomplete-fix detection 36–71%; reviewers accept untested guards | SteelYourHeart | 2026-12-03 | Preprint | https://arxiv.org/abs/2612.05531 |
| GPT-5 7.7% → 22.0% from minimal to high effort | CyberGym | 2025-06-03 | Benchmark | https://arxiv.org/abs/2506.02548 |
| Function F1 53.89; statement F1 23.83 | SecVulEval | 2025-05-26 | Benchmark | https://arxiv.org/abs/2505.19828 |
| CVSS level accuracy 49.58% | Narratives Mislead | 2026-10-17 | Preprint (abstract-level) | https://arxiv.org/abs/2610.24623 |
| Guided IaC prompts raise recall to ≥67% | Firouzi et al. | 2026-02 | Preprint | https://arxiv.org/abs/2602.03648 |

## Tool comparison

| | Cloudflare skill | claude-code-security-review | Codex Security | GHSL taskflows | ToB skills |
|---|---|---|---|---|---|
| Threat model | Optional file, guidance | Custom instruction files | Generated, editable | Generated first | — |
| Selective classes | Yes (6 KB packets) | No | — | Suggestion stage | Per skill |
| Verifier | Separate agent, "unclear" allowed | Second-pass LLM filter (currently broken) | Sandbox validation | Fresh-context audit | Opus refuter (fp-check) |
| Variant / history | Yes / yes | No | — | Demo taskflow | variant-analysis skill |
| Lifecycle / config | Yes / yes | No / no | — | — | — / insecure-defaults |
| Published precision | No | No | Relative false-positive reduction only | Human funnel | No |
| Deployment | Open source, BYO model, $17–51/medium repo | GitHub Action, open source | Hosted product | Open source | Open source |

**Build vs buy:** for a small team, the hosted products publish no precision numbers you could check against your own repositories. The open-source action shows the maintenance risk of a pipeline nobody is watching: its false-positive filter has been off for 10 months. Cloudflare's bench harness (paired cases, `--compare` sign test) is the cheapest way to get evidence for lantern-review's changes. Adopting it would cost much less than building an equivalent. I did not verify its licence.

## Knowledge Gaps

- **Not published:**
  - True positives a verifier wrongly removes.
  - Effect sizes of a threat-model file, of reasoning effort for review, and of the second pass on its own (Cloudflare defines these arms but reports no results).
  - Recall added by a variant pass.
  - Lifecycle-pass recall.
  - nginx/Envoy/Caddy/framework-default detection.
- **Statistical power:** small benchmarks (~50 cases, 21 bugs, 30 advisories) cannot resolve effects under ~10–15 points.
- **Comparability:** vendor numbers are measured against their own earlier versions, on populations they chose, and the products change between reports.
- **Access:** several academic claims are abstract-level only (BugLens, Rudra, iCodeReviewer, Antaeus, the CVSS study). I did not check Snyk, ZeroPath, DryRun, or Big Sleep's August 2025 batch of 20 vulnerabilities.

## Recommended Next Steps

1. **Check lantern-review's lenses on a paired bench before 1.1.0.** Cloudflare saw no effect from lenses, and lantern-review still ships them. Keep them only if a sign test shows a gain.
2. **Add a "test the guard" requirement to the verifier, and log what it drops.** This targets the most common documented verifier failure. Counting dropped findings that humans later confirm would produce the true-positive-loss number nobody has published.
3. **Ship the required-controls pass with the most confidence.** Of all eight techniques, it has the strongest measured support (ABSENTIA 19/30 vs 3/30; Semgrep's IDOR gap). Add a sibling-handler comparison as an experimental arm.
4. **Ship variant search, lifecycle and config-default passes as held-loosely, with cost caps.** Their support is anecdotal, and the lifecycle pass costs about 20 agents. Track the yield of each pass per run.
5. **Budget repeated runs before higher effort.** One run finds about half of what repeated runs find. Medium effort found Cloudflare's known suite, and effort gains for Claude-family models were small.

The two techniques with the least support are the stored-state lifecycle pass and server/framework config detection: I found no published measurement for either. Of the 1.1.0 changes, those are the ones to mark as held loosely.
