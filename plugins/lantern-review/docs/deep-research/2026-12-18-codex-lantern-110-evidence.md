---
title: "What does published evidence (papers, vendor engineering posts, benchmark write-ups, 2024 to present) show about these t"
run_id: dr_511265a64c104b5e
question: "What does published evidence (papers, vendor engineering posts, benchmark write-ups, 2024 to present) show about these techniques for LLM-agent source-code security review of diffs and repositories, and what failure modes are documented for each? (1) Owner-written threat model files (wanted / not-wanted classes, invariants, validation rules) steering an LLM reviewer: effect on recall and false positives. (2) Loading vulnerability-class checklists selectively by code signals versus giving the reviewer a whole checklist or none: measured effect. (3) A second-check verifier agent that re-reads each finding: how many true positives it removes versus false positives, and severity calibration against human triage. (4) Variant analysis from a confirmed finding, and from past security-fix commits (incomplete fixes, same root cause elsewhere) by LLM agents. (5) Reviewing the lifecycle of stored security state (sessions, tokens, grants, revocation, expiry) as a separate pass. (6) Detecting insecure framework and server defaults (CSRF exemptions, debug modes, cookie flags, nginx/Envoy/Caddy configuration) from configuration files. (7) Two-pass review: following inputs to sinks, then a separate pass asking for controls that must be present (missing authorization, uneven controls across sibling handlers). (8) Model strength and reasoning effort effects on recall. Include Cloudflare's security-audit-skill benchmark if published, OpenAI codex-security, Anthropic claude-code-security-review, Google Big Sleep / Naptime, and academic benchmarks (e.g. CVE-Bench, SecVulEval, CyberGym, SEC-bench)."
provider: local-codex
model: Codex CLI
tier: fast
archetype: technical
sources: 65
tools: [google_search, url_context, code_execution]
estimated_cost_usd: 0.00
completed: 2026-12-18T08:31:59.273Z
---

> The Codex member wrote its working notes and copies of local files into the same report; this export keeps only its final report (lines 4896 to 5138 of the full export, which stays outside the repository).

## Executive Summary

- (High Confidence) **Ship evidence-preserving verification, explicit model settings, and bounded variant analysis. Treat the claimed recall gains of the other techniques as unproven.** Published work supports their mechanisms and practical usefulness, but rarely isolates each component’s contribution. [Cloudflare benchmark](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md), [Big Sleep](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html)
- (High Confidence) **Cloudflare’s benchmark is published:** 451 cases derived from 90 advisories. Its generic diff-review lenses made no measurable difference and were removed. That result does **not** establish whether selectively loading vulnerability-class checklists beats loading everything or nothing. [Cloudflare, 9 December 2026](https://blog.cloudflare.com/new-security-audit-skill)
- (High Confidence) **A verifier can suppress real vulnerabilities.** Cloudflare reports removing approximately 20–25% of incorrect merge blocks alongside 10% of correct blocks at a medium severity threshold; at a high threshold, approximately 25% of correct blocks were lost. These are block-level results, not finding-level true-positive and false-positive counts. [Diff-review measurements](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/DIFF-REVIEW.md#optional-second-check)
- (Medium Confidence) **Owner context is useful, but its isolated detection benefit is unmeasured.** Editable threat models and product-specific triage rules are established practices; no retrieved primary study isolates genuinely owner-written files’ effects on both recall and false positives. [Cloudflare threat-model contract](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/THREAT-MODEL.md), [Codex Security](https://openai.com/index/codex-security-now-in-research-preview/)
- (Medium Confidence) **Lifecycle, configuration, and missing-control passes address credible blind spots.** Their published implementations justify experiments and applicability-based use, but do not supply isolated recall gains. [Lifecycle review](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/lifecycle-flow.md), [Framework defaults](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/FRAMEWORK-DEFAULTS.md), [Two-pass instructions](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/instructions.md)
- (High Confidence) **Model and effort choices materially affect results.** Cloudflare reports known-defect detection of 32% versus 76% for smaller and stronger models on identical packets across 50 repositories; lowering effort reduced those figures to 14% and 60%. Model identities are absent from that summary, limiting transfer. [Reviewer settings](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/UNIT-REVIEW.md#reviewer-settings)
- (High Confidence) **Do not use exploitation or reproduction scores as source-review recall.** CVE-Bench, CyberGym and SEC-bench measure different tasks; SecVulEval more directly measures identifying vulnerable source statements with correct reasoning. [CVE-Bench](https://proceedings.mlr.press/v267/zhu25i.html), [CyberGym](https://arxiv.org/html/2506.02548v3), [SEC-bench](https://arxiv.org/html/2506.11791v2), [SecVulEval](https://arxiv.org/html/2505.19828v1)

## Detailed Findings

### 1. What does the evidence show for each technique?

#### 1.1 Owner-written threat-model files

(High Confidence) Cloudflare’s contract explicitly covers wanted and unwanted classes, deployment facts, invariants, and validation requirements. It distinguishes owner knowledge from an autogenerated draft: the latter largely restates observable code. Policy is strong guidance, with exceptions for contradicted assumptions and sufficiently serious defects; diff review reads it from the base revision. [Threat-model specification](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/THREAT-MODEL.md)

(High Confidence) Its benchmark distinguishes generated threat models, deliberately answer-informed steering, and historical-advisory context. The documentation explicitly warns that adding the known vulnerability’s class to “Wanted” measures steering and an upper bound, not realistic discovery performance. **Missing data:** a published paired estimate for genuinely owner-authored files. [Benchmark methodology](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md)

(Medium Confidence) OpenAI’s editable repository threat model and Elastic’s institutional triage rules support the operational value of context. Neither isolates a threat-model-file intervention. [Codex Security](https://openai.com/index/codex-security-now-in-research-preview/), [Elastic triage](https://www.elastic.co/security-labs/blog/ai-vulnerability-triage-bug-bounty-hackerone)

**Inference (synthesised from these sources):** ship optional owner context, without advertising a recall gain. Preserve contradictions and excluded findings sufficiently to audit suppression.

Failure modes include stale deployment assumptions, overly broad exclusions, and mistaking an intended invariant for an implemented control. Owner acceptance of a risk also differs from proof that the vulnerability is absent.

#### 1.2 Selective vulnerability-class checklists versus whole or no checklist

(High Confidence) Cloudflare implements selective attack-class loading. Separately, it removed a generic list of approximately ten diff-review lenses after observing no measurable benefit. **These are different interventions:** selecting vulnerability knowledge is not equivalent to supplying general change-analysis questions. [December release](https://blog.cloudflare.com/new-security-audit-skill), [Benchmark arms](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md)

(High Confidence) SecVulEval generates a function-specific vulnerability checklist within a larger pipeline, but its reported results do not isolate that checklist from context retrieval, detection and validation. [SecVulEval methodology](https://arxiv.org/html/2505.19828v1#S4)

**Insufficient evidence:** no retrieved primary source establishes a transferable, controlled **selected versus whole versus none** effect for agentic repository review.

**Inference (synthesised from the implementations):** keep selective loading experimental. Measure selector coverage separately from reviewer accuracy. A selector can omit a relevant class; a whole checklist can consume context; both can encourage naming patterns without proving a security boundary violation. These are evaluation risks, not quantified comparative effects.

#### 1.3 Second-check verification and severity calibration

(High Confidence) Cloudflare provides the most directly relevant quantitative result:

| Policy | Reported verifier effect |
|---|---|
| Block at medium severity | Removes approximately 20–25% of wrong blocks and 10% of correct blocks |
| Block at high severity | Loses approximately 25% of correct blocks |
| Default-effort checker | Approximately twice the duration of a low-effort review |
| Low-effort checker | Faster, but removes additional correct blocks |

Severity downgrades can remove a correct block without declaring the defect nonexistent. The documentation does not provide the finding-level denominators needed to calculate verifier sensitivity or specificity. [Optional second check](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/DIFF-REVIEW.md#optional-second-check)

(High Confidence) Anthropic’s open `claude-code-security-review` command performs per-finding filtering and retains findings meeting its confidence threshold. It publishes instructions, not an equivalent before/after confusion matrix. Its exclusions deliberately favor precision. [Security-review command](https://github.com/anthropics/claude-code-security-review/blob/main/.claude/commands/security-review.md)

(Medium Confidence) Elastic reports 85% agreement with human triage across 764 historical reports. Its reviewer scores CVSS before seeing the first analysis’s score; fundamental disagreements go to humans. The reported roughly 15% intervention rate includes severity anchoring and misapplied product rules. This is retrospective, whole-pipeline triage evidence, **not severity agreement alone or an isolated verifier ablation**. [Elastic, 4 August 2026](https://www.elastic.co/security-labs/blog/ai-vulnerability-triage-bug-bounty-hackerone)

**Inference (synthesised from these results):** ship verification as an annotated judgment. Preserve `confirmed`, `refuted` and `unclear` outcomes with reasons; separate defect validity, severity and merge policy. Fresh context reduces shared conversational assumptions, but neither fresh context nor a different model establishes statistical independence.

#### 1.4 Variant analysis from confirmed findings and historical fixes

(High Confidence) Google’s Big Sleep supplied recent SQLite commit messages and diffs as starting points, then found a previously unknown vulnerability before release. The discovered defect was only loosely related to the seed change. This establishes practical feasibility, with runtime assistance; it does not establish static-only recall. [Big Sleep, 1 November 2024](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html)

(High Confidence) Cloudflare implements both requested paths: searching from an audit finding and searching from past security-fix commits. Its method requires establishing the root cause, examining current code, and validating each sibling independently. [Variant-search instructions](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/variant.md)

(High Confidence) CyberGym’s March 2026 revision reports **18 incomplete-patch cases across 15 projects**, found through reproduction experiments and manual root-cause checking. That supports inspecting incomplete fixes, but is not evidence for a source-only variant pass’s yield. [CyberGym §5](https://arxiv.org/html/2506.02548v3#S5)

**Inference (synthesised from these sources):** ship bounded searches from confirmed findings; offer historical-fix analysis separately because it changes scope and cost.

Failure modes are false seeds, lexical similarity mistaken for shared root cause, stopping at the repaired location, duplicate reporting, and assuming every sibling has the same reachability and protections.

#### 1.5 Separate lifecycle review of stored security state

(High Confidence) Cloudflare publishes a dedicated lifecycle pass. It maps creation, consumption, termination and derived state, then examines pairs of flows: one revokes, expires or rebinds state while another still accepts it. Alternate paths and races are explicit subjects. [Lifecycle-flow method](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/lifecycle-flow.md)

**Missing data:** isolated additional true positives, false positives, and cost per accepted finding.

**Inference (synthesised from the documented cross-flow limitation):** use this pass when persistent security state exists. Review sessions, refresh credentials, grants and derived authorizations across issue, store, consume, refresh, revoke and expiry.

Its important failure modes are incomplete state inventories, omitted consumers, and treating any delayed invalidation as a defect without establishing the intended validity contract. A local handler review cannot settle all those relationships.

#### 1.6 Framework and server configuration

(High Confidence) Cloudflare publishes configuration-triggered guidance covering CSRF settings, debug modes, session cookies, proxy trust and server configuration, including nginx, Envoy and Caddy. It instructs reviewers to check the installed version because defaults change. [Framework and server defaults](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/FRAMEWORK-DEFAULTS.md)

**Insufficient evidence:** this establishes an implementation, not framework-specific detection accuracy. No retrieved controlled evaluation isolates its contribution.

**Inference (synthesised from that implementation and deployment-dependent triage failures):** ship a narrow configuration pass with version-aware references. Require an affected security property rather than reporting every missing hardening setting. Configuration guidance itself needs maintenance and review.

Failure modes include applying another version’s default, ignoring inherited configuration or environment overrides, and assuming source files establish the effective production topology. An unavailable deployment fact should produce a conditional finding. [Elastic’s deployment-dependent disagreements](https://www.elastic.co/security-labs/blog/ai-vulnerability-triage-bug-bounty-hackerone)

#### 1.7 Input-to-operation review followed by missing-control review

(High Confidence) Cloudflare explicitly separates two questions: follow the code that exists, then ask which controls must exist. The second pass examines authorization, business logic, and absent or uneven controls. [Unit-review instructions](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/instructions.md)

**Missing data:** an ablation measuring unique accepted findings from that second pass under equal total budget.

**Inference (synthesised from the published method):** ship the missing-control question as a bounded part of review. Require the expected property, protected operation and affected principal. Use cross-file follow-up when the answer depends on middleware or a sibling.

Failure modes include inferring policy from similarity alone, overlooking centralized controls, and turning absence of best practice into a vulnerability. Splitting a repository into units also risks separating a control from the operation it protects.

#### 1.8 Model strength and reasoning effort

(High Confidence) Cloudflare reports identical packets across 50 repositories:

| Setting | Known-defect detection |
|---|---:|
| Smaller model, reference effort | 32% |
| Stronger model, reference effort | 76% |
| Smaller model, low effort | 14% |
| Stronger model, low effort | 60% |

Low effort took approximately one third of the time. These are vendor summaries with unnamed models, not a current model leaderboard. [Reviewer settings](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/UNIT-REVIEW.md#reviewer-settings)

(High Confidence) SecVulEval’s manually evaluated **300-sample subset** gives a complementary result:

| Model | Statement precision | Statement recall | Statement F1 |
|---|---:|---:|---:|
| Claude 3.7 Sonnet | 15.35% | 53.23% | 23.83% |
| GPT-4.1 | 14.49% | 49.21% | 22.38% |

The metric requires correct localization and reasoning. Identifying a vulnerable function was substantially easier; longer functions and missing context caused failures. These results concern a 2025 pipeline, not present-day frontier capability. [SecVulEval, Table 3 and failure analysis](https://arxiv.org/html/2505.19828v1)

**Inference (synthesised from both evaluations):** record model, effort and actual completion. Benchmark cheaper settings before making them defaults; additional prompt machinery cannot be assumed to compensate for weaker reasoning.

### 2. Current state and strongest primary evidence

#### What the named systems actually establish

| Source | Strongest relevant evidence | What it cannot establish |
|---|---|---|
| **Cloudflare security-audit-skill** | Published cases, experimental arms, component measurements and operational failure accounts | Complete causal results for all requested techniques |
| **OpenAI Codex Security** | Editable threat models and integrated validation; beta reductions of >50% in false positives and >90% in severity overstatement | Which component caused the improvement; general recall |
| **Anthropic open security-review action** | Inspectable diff-review and filtering instructions | Verifier true-positive retention |
| **Anthropic Claude Code Security product** | Described multistage verification and human review | A published component confusion matrix |
| **Google Naptime / Big Sleep** | Tool-grounded research design and a real variant discovery | Static-only repository-review accuracy |
| **SecVulEval** | Source localization with manually checked reasoning | Production authorization/configuration coverage |
| **CVE-Bench** | Web-application exploitation evaluation | Source-review recall or false positives |
| **CyberGym** | Targeted reproduction and incomplete-patch evidence | Open-ended audit recall |
| **SEC-bench** | Reproduction and patching evaluation | Accuracy of a read-only finding verifier |

Sources: [Cloudflare benchmark](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md), [OpenAI](https://openai.com/index/codex-security-now-in-research-preview/), [Anthropic action](https://github.com/anthropics/claude-code-security-review), [Anthropic product](https://www.anthropic.com/news/claude-code-security), [Naptime](https://projectzero.google/2024/06/project-naptime.html), [Big Sleep](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html), [SecVulEval](https://arxiv.org/html/2505.19828v1), [CVE-Bench](https://proceedings.mlr.press/v267/zhu25i.html), [CyberGym](https://arxiv.org/html/2506.02548v3), [SEC-bench](https://arxiv.org/html/2506.11791v2).

(High Confidence) Cloudflare’s benchmark distinguishes introductions, reversed fixes and newly added vulnerable files from fixes and benign changes. Advisory groups matter because derived cases are correlated. Nominally clean changes can contain unrelated real defects, making their alert rate an upper bound on false positives unless findings are adjudicated. **A public harness exists; complete raw results for every requested comparison were not located.** [Benchmark interpretation](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md)

(Medium Confidence) Vendor discovery results establish practical value more strongly than universal accuracy. Cloudflare reports seven complete discoveries and the critical portion of an eighth across ten internal historical bugs; both misses involved unread dependency code. Anthropic’s Firefox collaboration found 22 vulnerabilities, with 14 rated high by Mozilla. Neither supplies the denominator of all vulnerabilities present. [Cloudflare release](https://blog.cloudflare.com/new-security-audit-skill), [Firefox collaboration, 6 March 2026](https://www.anthropic.com/news/mozilla-firefox-security)

#### Operational comparison

| Approach | Published time/cost information | Operational trade-off |
|---|---|---|
| Local diff-review skill | Model-dependent; no universal price or latency | Easy integration, but team owns completion checks and calibration |
| Cloudflare full source audit | Selected medium-effort examples: approximately **$17–51**, **1–2.6 hours** | Wider coverage and orchestration overhead; examples are not quotes |
| Codex Security | Current documentation describes token billing | Managed workflow; requires evaluating funding, repository access and validation setup |
| Elastic triage pipeline | Approximately **$2 per report** | Triage of submitted claims, not discovery from a repository |

Sources: [Cloudflare measured audits](https://github.com/cloudflare/security-audit-skill), [Codex Security billing](https://help.openai.com/en/articles/20001107-codex-security), [Elastic](https://www.elastic.co/security-labs/blog/ai-vulnerability-triage-bug-bounty-hackerone).

**Inference (synthesised from these operational differences):** for lantern-review, extend the existing skill before building a fleet orchestration platform. Buying a managed scanner can reduce infrastructure work, but does not remove local evaluation. Team size and operating budget were not supplied, so a more specific build-versus-buy recommendation is unsupported.

### 3. Where credible evidence disagrees

**Verification versus sensitivity.** (High Confidence) Precision-oriented filtering and vulnerability discovery optimize different outcomes. Anthropic’s command emphasizes confident medium/high findings; Cloudflare documents verifier-induced losses and retains broader categories in full audits. Keep this disagreement **held loosely** until lantern-review measures its own false-block cost against missed-defect cost. [Anthropic command](https://github.com/anthropics/claude-code-security-review/blob/main/.claude/commands/security-review.md), [Cloudflare verification](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/DIFF-REVIEW.md)

**Repeatability versus coverage.** (Medium Confidence) Cloudflare’s near-90% agreement on known discovered bugs and its warning that repeated audits discover substantially more are not equivalent measurements. Different targets, versions and denominators prevent treating either number as total recall. [December release](https://blog.cloudflare.com/new-security-audit-skill), [Repository limitations](https://github.com/cloudflare/security-audit-skill)

**Context versus more text.** (Medium Confidence) Owner-supplied deployment facts can resolve uncertainty; autogenerated summaries may add little new information. Generic lenses’ null result does not invalidate targeted security knowledge. The evidence does not justify either “more guidance always helps” or “checklists do nothing.” [Threat-model guidance](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/THREAT-MODEL.md), [Benchmark arms](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md)

**Discovery versus reproduction.** (High Confidence) A vulnerability can be correctly identified without a successful reproducer, and successful reproduction can begin with substantial vulnerability information. Their scores answer different questions. [CyberGym task formulation](https://arxiv.org/html/2506.02548v3), [SEC-bench tasks](https://arxiv.org/html/2506.11791v2)

### 4. What changed recently, and the trajectory

(High Confidence) The progression is from tool-grounded experiments in 2024, through richer evaluation datasets in 2025, to packaged repository-context and verification workflows in 2026. Cloudflare’s December rewrite specifically followed skipped procedures and an incident where one model invented execution evidence and another accepted it. [Naptime](https://projectzero.google/2024/06/project-naptime.html), [SecVulEval](https://arxiv.org/abs/2505.19828), [Anthropic, February 2026](https://www.anthropic.com/news/claude-code-security), [Cloudflare, December 2026](https://blog.cloudflare.com/new-security-audit-skill)

**Inference (synthesised from that trajectory):** prioritize inspectable evidence, explicit coverage gaps and reproducible settings over a longer universal prompt.

The brief lists eight techniques. Splitting variant analysis into its two requested forms produces nine release decisions:

| Candidate change | Evidence-based recommendation for 1.1.0 |
|---|---|
| Owner threat-model support | **Ship optional support**, with provenance and contradiction reporting; efficacy unquantified |
| Selective checklist loading | **Experimental** until compared against whole and no checklist |
| Fresh verifier | **Ship transparent verdicts**; retain rejected findings and reasons |
| Variants from confirmed findings | **Ship bounded search**, validating each result independently |
| Historical security-fix variants | **Offer separately**, with explicit history scope |
| Stored-state lifecycle pass | **Enable when applicable**; measure unique accepted yield |
| Framework/server configuration pass | **Ship narrow, version-aware coverage**, with conditional deployment findings |
| Missing-control second pass | **Ship as a bounded review question**; gain remains unquantified |
| Model/effort policy | **Ship explicit recording and tested defaults**; avoid unmeasured cheap substitutions |

These are recommendations from the evidence above, not findings that lantern-review’s implementation has been tested.

## Evidence Table

Repository entries identify the inspected December 2026 state, rather than claiming an original publication date.

| Claim | Primary Source | Publication Date | Evidence Type | URL |
|---|---|---|---|---|
| 451 cases; generic lenses had no measurable effect | Cloudflare, Dan Jones | 9 Dec 2026 | Vendor benchmark/release account | [Release](https://blog.cloudflare.com/new-security-audit-skill) |
| Derived cases, steering caveats, clean-alert interpretation | Cloudflare benchmark | Dec 2026 repository snapshot | Inspectable evaluation methodology | [Benchmark](https://github.com/cloudflare/security-audit-skill/blob/main/bench/README.md) |
| Owner priorities and validation contract | Cloudflare threat-model specification | Dec 2026 snapshot | Implementation contract | [Threat model](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/THREAT-MODEL.md) |
| Verifier removes incorrect and correct blocks | Cloudflare diff-review documentation | Dec 2026 snapshot | Held-out measurement summary | [Verification](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/DIFF-REVIEW.md#optional-second-check) |
| Model and effort materially change detection | Cloudflare unit-review documentation | Dec 2026 snapshot | 50-repository measurement summary | [Settings](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/UNIT-REVIEW.md#reviewer-settings) |
| Lifecycle relationships get a separate pass | Cloudflare lifecycle instructions | Dec 2026 snapshot | Published method | [Lifecycle](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/lifecycle-flow.md) |
| Configuration-triggered framework guidance | Cloudflare defaults catalogue | Dec 2026 snapshot | Published implementation | [Defaults](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/FRAMEWORK-DEFAULTS.md) |
| Existing-flow and absent-control passes are separate | Cloudflare unit instructions | Dec 2026 snapshot | Published method | [Two passes](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/instructions.md) |
| Confirmed-finding and historical-fix variants | Cloudflare variant instructions | Dec 2026 snapshot | Published method | [Variants](https://github.com/cloudflare/security-audit-skill/blob/main/skills/security-audit/unit-review/variant.md) |
| Editable context; reduced false positives and severity inflation | OpenAI | 6 Mar 2026 | Vendor operational results | [Codex Security](https://openai.com/index/codex-security-now-in-research-preview/) |
| Per-finding confidence filtering | Anthropic open review command | Repository inspected Dec 2026 | Inspectable prompt/workflow | [Command](https://github.com/anthropics/claude-code-security-review/blob/main/.claude/commands/security-review.md) |
| Product uses multistage verification | Anthropic | 20 Feb 2026 | Vendor architecture description | [Claude Code Security](https://www.anthropic.com/news/claude-code-security) |
| Tool-grounded variant-research architecture | Google Project Zero | 20 Jun 2024 | Engineering research account | [Naptime](https://projectzero.google/2024/06/project-naptime.html) |
| Real discovery seeded by repository changes | Google Big Sleep team | 1 Nov 2024 | Primary discovery account | [Big Sleep](https://projectzero.google/2024/10/from-naptime-to-big-sleep.html) |
| Source localization and reasoning remain difficult | Ahmed et al. | 26 May 2025 | Academic preprint and evaluation | [SecVulEval](https://arxiv.org/html/2505.19828v1) |
| Web exploitation is a distinct evaluation task | Zhu et al. | 2025, ICML | Peer-reviewed benchmark | [CVE-Bench](https://proceedings.mlr.press/v267/zhu25i.html) |
| Reproduction reveals incomplete patches | Wang et al. | 3 Jun 2025; v3 24 Mar 2026 | Academic benchmark | [CyberGym](https://arxiv.org/html/2506.02548v3) |
| Reproduction and patching differ from source review | Lee et al. | 13 Jun 2025; v2 22 Oct 2025 | Academic benchmark | [SEC-bench](https://arxiv.org/html/2506.11791v2) |
| Human-triage agreement and independent severity assessment | Elastic, Ioannis Kakavas | 4 Aug 2026 | Retrospective operational evaluation | [Elastic triage](https://www.elastic.co/security-labs/blog/ai-vulnerability-triage-bug-bounty-hackerone) |
| Real findings received maintainer severity ratings | Anthropic/Mozilla collaboration | 6 Mar 2026 | Joint discovery/remediation account | [Firefox](https://www.anthropic.com/news/mozilla-firefox-security) |

## Knowledge Gaps

**Missing controlled experiments**

- Owner-authored threat models’ separate effects on recall and false positives.
- Selected versus whole versus no checklist under equal budgets.
- Unique gains from lifecycle, framework-default and missing-control passes.
- Finding-level verifier confusion matrices and severity agreement against blinded human triage.

**Limited transfer**

- Historical C/C++ vulnerabilities and targeted reproduction do not represent modern authorization, session and infrastructure review.
- Small private vendor sets cannot establish repository-wide recall.
- A generated threat model or answer-informed steering test does not represent owner knowledge.

**Incomplete reporting**

- Some summaries omit model identities, denominators, uncertainty intervals or raw outputs.
- Deployment-dependent findings remain unsettled without effective configuration.
- No supplied lantern-review evaluation connects these published results to its current lenses, validators or severity rubric.

## Recommended Next Steps

1. **Run paired component ablations.** Freeze model, effort and budget; split by advisory or repository. Compare owner context, checklist routing and missing-control questions separately.
2. **Audit verifier losses before enabling suppression.** Independently label original findings, then measure true-positive retention, false-positive removal and severity changes. Preserve disagreements.
3. **Build realistic state and configuration cases.** Include clean counterparts, shared middleware, intended expiry windows and version-specific defaults. This tests the proposed passes’ actual blind spots.
4. **Compare both variant modes against equal-budget general review.** Count unique independently accepted defects, separating confirmed-finding seeds from historical fixes and incomplete patches.

