# Evidence — where these numbers come from, and where they disagree

Every rule in this skill that carries a number is either **measured on this machine**, **derived
from a published standard**, or **taken from research read at source**. This file records which,
so a later maintainer changing `4.5` in `scripts/design-lint.py` knows whether they are adjusting
a taste value or breaking a standards floor. It also records where the evidence contradicts
itself, because a skill that silently resolves a conflict has decided something on the reader's
behalf without saying so.

The research corpus is committed under `docs/deep-research/` — four independent backends
(OpenAI gpt-5.6-terra, Google deep-research, Perplexity sonar-deep-research, xAI grok-4.3),
**161 citations across the four**, run 18 Aug 2026. Fabrication check: **0 fabricated citations
of 161 checked.** OpenAI 48/48 resolved; gemini 63 checked, 0 fabricated, 9 bot-walled;
xai 13 checked, 1 bot-walled; perplexity reported 16 "404s" which are a **markdown artifact** —
its evidence table appends the footnote marker inside the href (`…/million/[14`), and every one
of those URLs resolves when the marker is stripped. Two load-bearing sources were then opened
by hand and confirmed at source; both are quoted below.

---

## 1. The contrast gate

**WCAG 2.x is the gate, and it is a standard rather than a preference.** 4.5:1 for normal text,
3:1 for large text (≥24px, or ≥18.66px bold) and non-text, inclusive with no rounding —
4.499:1 fails. All four backends agree, citing
[W3C Understanding 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum). This is
the one check in `design-lint.py` that fails at `critical`.

**Why contrast, of everything, earned the hard gate.** WebAIM's 2026 Million report — one million
home pages, read at source 18 Aug 2026 — found **low-contrast text on 83.9% of them, up from
79.1% the year before, and the most commonly detected accessibility issue by a wide margin**;
56.1 detected errors per page; **95.9% of pages with detected WCAG 2 failures**, an uptick that
undoes several years of gains. Those are only the *automatically detectable* failures, so the real
rate is higher. A skill that produces web surfaces and does not compute contrast is reproducing
the single most common defect on the web.

**APCA is deliberately not used.** It is perceptually better — polarity-sensitive, asymmetric,
and a better predictor of real readability, especially in dark mode — and it is not a standard.
gemini reports it was **removed from the WCAG 3.0 working draft in mid-2023** for lack of Working
Group consensus; openai reports the March 2026 WCAG 3 Working Draft still records its contrast
algorithm as **"yet to be determined"**, with APCA not named as adopted. Both conclude the same
thing and so does perplexity: WCAG 2.x is the deterministic gate, APCA is an advisory lens at
most. Gating on APCA would gate on a non-standard.

**Contrast is tri-state, and this is the finding that changed the design.** Three backends
independently describe the same failure mode. axe-core's own rule documentation accounts for
background *opacity* but names foreground opacity, CSS gradients, pseudo-element backgrounds,
borders-as-backgrounds, overlapping elements and off-viewport elements as difficult, and does
**not** report text over a `background-image`, text obscured by another element, or images of
text. To hold its zero-false-positive line it classifies those as **"Needs Review" / incomplete**
rather than as violations. gemini states the operational consequence bluntly: *an agent
programmed to halt only on definitive `violations` will silently ship inaccessible gradients and
translucent overlays, because the linter categorises those failures as warnings.* perplexity
arrives at the same three-state model from the other direction (violation / no violation /
measurement unavailable), and notes axe treats a 1:1 result as incomplete for exactly this
reason. So `design-lint.py` emits `contrast-unmeasurable` rather than skipping — **an unmeasured
pair and a passing pair otherwise serialise identically**, which is this skill's own epistemics
rule (`visual-verification.md` Phase 0 rule 4) arriving from outside.

**The pixel-median fallback ships with the gate, not instead of it.** WCAG's own sufficient
technique **G18** asks for a measurement at the letter/background boundary where the background
varies, and WebAIM's guidance is to test the region where contrast is *lowest* — a worst-case
sample, not a token comparison. That is why `accessibility-audit.md` checklist 1 carries the
median/95th-percentile pixel probe as a named technique rather than as a gesture: it resolves an
unmeasurable, and it adjudicates a *reported* failure that the cascade produced. A fabricated
failure costs as much as a fabricated pass.

### `<CONFLICTING_EVIDENCE>` What proportion of accessibility defects automation misses

Four numbers, three methodologies, no shared corpus. They are not reconcilable and the report
that says so is the one to follow.

| Figure | Source | What it actually measured | Found by |
|---|---|---|---|
| **57.38%** of all issues found automatically; for WCAG 1.4.3, **73,733 of 88,714** found automatically → **16.89% manual share** | [Deque's automated-coverage report](https://www.deque.com/automated-accessibility-coverage-report/), 13,000+ page-states, ~300,000 issues | issue *shares in Deque's own audit dataset* | openai (with the counts), perplexity, xai (as "57%") |
| axe-core **27%**, Pa11y **20%**, both together **35%** → a 65–80% false-negative rate | UK Department for Work and Pensions benchmark, via a11yflow / testparty | detection against a corpus of *known* issues | gemini |
| ~**57%** automatically, ~**80%** with Intelligent Guided Tests | axe-core maintainer, GitHub | tool capability statement | perplexity, xai |
| ">40% of real contrast defects in complex UIs" | xai's own inference | estimate; xai flags it `INSUFFICIENT_EVIDENCE` itself | xai |
| 9 tools over 121 pages: **every tool found issues the others missed**; 4% of tool-page runs failed outright | Pool, *Accessibility Metatesting*, ACM W4A 2023 (peer-reviewed) | complementarity, not recall | openai |

**Take openai's stance: there is no universal percentage, so name the classes instead.** Its
report says the defensible figure is the dataset-specific 16.89% manual share for 1.4.3, "not a
general law", and every backend converges on the same uncoverable classes: text over a gradient
or image where the lowest-contrast region is not sampled; a colour that changes in a state the
test never entered; effective contrast altered by alpha and stacking; and colours that depend on
user or platform settings the test environment does not reproduce. Those four classes are what
the lint's own "not checked" line names, and they are why it prints one.

## 2. The lint's substrate, and its severity model

**Parse over regex — unanimous, and only partly taken.** All four backends recommend an AST
(PostCSS/Stylelint for CSS, an HTML5 parser for markup) over text heuristics, and the reasons are
concrete: regex cannot distinguish a declaration from a comment, a Markdown fence, a string, a
custom syntax or a fixture; the HTML Standard specifies error recovery a string search cannot
reproduce. Two documented false-positive classes make the point on real tools rather than in
principle — stylelint's `no-descending-specificity` misfiring on nested selectors
([#8567](https://github.com/stylelint/stylelint/issues/8567)) and typescript-eslint's `no-shadow`
misfiring on static methods whose type parameters shadow the class's
([#2592](https://github.com/typescript-eslint/typescript-eslint/issues/2592)) — both of which are
*AST-aware rules* still getting it wrong, which is the honest ceiling.

**What was taken:** the markup half now runs through Python's stdlib `html.parser`, so `<img>`,
`<svg>`, `<div onclick>`, `<title>` and applied class names come from a real parse. **What was
not:** CSS, because there is no stdlib CSS parser and this script's constraint is zero
dependencies anywhere the skill is seeded, including a headless sandbox with no npm. The
mitigations are named in the file's own docstring rather than left implicit, and the checks that
would need the cascade or real specificity are **not written** — they are in the "deliberately NOT
checked" block instead, because a rule that cannot answer honestly is worse than an absent one.

**Path classification before checking, not more exact patterns.** openai:
*"a source-classification phase removes the dominant 'gate fires on its own documentation'
failure mode more reliably than adding ever-more-exact regex exclusions."* gemini names the same
failure as the "self-blocking loop" and the same remedy (`.stylelintignore`, `overrides`).
`design-lint.py` skips `docs/`, `references/`, `fixtures/`, `examples/`, `dist/`, `vendor/` and
all `.md` unless `--include-all` is passed — which the eval harness must pass for its own
fixtures, and that is assertion **A22**.

**Severity: a rule gates when it names a mechanism; it warns when it names a fashion.** This is
the organising principle the corpus produced, and it changed the gate. openai's tiering
(`BLOCKER` / `ERROR` / `WARNING` / `ADVISORY`) puts standards violations and runtime breakage at
the top and "typeface-family concentration, likely default aesthetic" at the bottom — explicitly
`ADVISORY` for "do not use Inter", with the reason: *"No direct evidence supports treating it as
an AI-authorship signal."* gemini's guidance is the same shape ("stylistic drift to `warning`,
structural failures to `error`, so the agent does not loop debugging its own read-only
documentation"), and perplexity recommends Biome's three tiers plus structured suppression.
So `pure-bw`, `gradient-stops`, `default-card`, `default-font`, `tailwind-indigo`,
`cream-token-name` and `decorative-emoji` **warn**; contrast, a removed focus ring,
`div onclick`, an unread token, a resting `opacity: 0`, a blocked resource and a missing title
**gate**. `untracked-caps` and `over-tight-tracking` stay gating on a different ground: they name
a legibility mechanism (counters collide; letters touch), which is typographic practice rather
than a claim about authorship.

**Suppression is not self-service.** perplexity is explicit that letting the agent add its own
suppression annotations risks a gate that gets trained to disable itself, and recommends
reserving suppression for human authors. This skill's compromise: a suppression is permitted, its
**reason is required** (a bare `lint-ok:` is ignored and reported), and both the script's
docstring and `unit-critique-gate.md` say a run that suppresses its way to zero has not passed.

## 3. "AI-generated" as a signature — the sharpest conflict in the corpus

`<CONFLICTING_EVIDENCE>` **Whether individual visual cues identify AI authorship to a human.**

- **gemini says yes and highly identifiable**: layout homogeneity, the ubiquitous three-column
  equal feature grid, generic split-hero sections, saturated purple/blue gradients, and
  *"repetitive typography pairings (e.g. Inter paired with Space Grotesk)"*. Its sources for the
  cue list are practitioner blogs (think.design, perfect-ui), not perceptual studies.
- **openai says the evidence does not support it**: *"there is insufficient direct perceptual
  evidence that any particular front-end cue reliably identifies AI-authored layouts to
  humans"*, and it files a `MISSING_DATA` for the controlled study that would settle it —
  blinded, preregistered, matched human/LLM briefs.
- **perplexity threads it**: the homogenisation is *measured*, the human-detection step is
  *inferred*, and it says so.

**Resolution taken, and it is a calibration rather than a pick.** The homogenisation is real and
measured; the authorship-detection claim is not. So the rules stay — including the named fonts,
because a face reached for by gravity rather than by reason is a *design* problem whatever a
stranger could infer from it — and the *tier* drops to advisory. What became mandatory instead is
the process, which is where the measured evidence actually is (§4). One small independent
corroboration worth recording: gemini names the Inter/Space Grotesk pairing unprompted, which is
the same pair `ai-slop-check.md` §5 names from this skill's own A/B. That is weak support for the
cue and no support at all for the detection claim.

**One number about usability, single-sourced, and bot-walled.** gemini reports an MDPI 2026 study
comparing human-designed, raw AI-generated and prompt-optimised AI-generated interfaces:
**63.10% task accuracy on the raw AI interfaces against 100% for both the human-designed and the
prompt-constrained AI ones**, and — the part that matters more — *pixel-level computational
visual metrics correlated only weakly with perceived usability*. The source
(mdpi.com/2079-9292/15/15/3458) returns 403 to an automated fetch, so it is plausible and
unconfirmed. It is not used as a threshold anywhere. It is recorded because it points the same
way as this skill's standing dependency on `ux-craft`: a visually dense, polished, unusable
surface is a real and measured outcome.

## 4. Anti-convergence, and the paper that anchors this skill's own doctrine

**"Design Theater" is the corpus's strongest single finding, and it was read at source.**
[arXiv:2607.22928](https://arxiv.org/abs/2607.22928) v2, accepted at AAAI/AIES — Imteyaz,
Imteyaz, Rajpal, Shaikh, Muller and Savage. **120 interfaces, five generative UI tools, 24 tasks**
spanning structural, styling and functional requirements. Confirmed verbatim at the abstract:

- **more than 25% of user-facing design rationales are not reflected in the generated
  interface, rising to 34% for functional requirements**;
- tools identified roughly **half** the UX principles embedded in the prompts (mean 0.54), and
  **four of the five implemented 6% or fewer functional principles**;
- cross-tool comparison shows **convergence in visual appearance and layout organisation, while
  colour choices varied more**.

Two of this skill's most distinctive rules are that paper's findings arriving from outside.
**"Your narration of what you fixed is not evidence"** (`unit-critique-gate.md` verdict pass) is
the Design Theater gap with a number on it. And the direction contract audited promise-by-promise
is a thinking-fidelity check by another name.

The third finding **sharpens** a rule rather than confirming it. `generate-variations.md` requires
each variation to commit to a different *primary* axis and warns that three shades of one colour
world is one variation. Design Theater measures that colour is precisely where generated designs
*already* diverge and layout is where they collapse — so varying colour buys the least, and the
structural axes (layout topology, structural decomposition, density, hierarchy) buy the most.
That ordering is now stated in the file.

**One correction to the record.** perplexity names the paper's three metrics as *Thinking Fidelity
Score*, *Principle Adherence Score* and *Design Homogeneity Index*. The abstract introduces
"three metrics" without naming them, so those names are **unconfirmed** — the findings above are
verbatim, the metric names are not, and this skill does not repeat them as the paper's own.

**Interventions, ranked by how well they are actually supported:**

| Intervention | Evidence | Status here |
|---|---|---|
| Critique-then-revise | Highest diversity among tested prompting methods in Ma et al. 2025 (4,000 GPT-4 design concepts, five topics), and the strongest lever in that study | Already the whole shape of `unit-critique-gate.md` |
| Explicit axis enumeration | Reasoned mechanism, not independently measured on front-end layouts | Mandatory (`generate-variations.md` Phase 3) |
| Verbalized Sampling — ask for a *distribution* with probabilities, then sample | ICML 2026: **1.6–2.1× diversity** over direct prompting; gemini adds "recovers up to 66.8% of the base model's latent diversity". Two backends, one lineage | Added to `frontend-aesthetic-direction.md` as the sourced form of the seven-candidate step |
| Forced material/family diversity | Sensible operationalisation, not benchmarked as an independent treatment | Mandatory (≥3 material families) |
| Temperature / top-p | Ma et al.: `t=1, top-p=1` was the most diverse *parameter* setting, but prompt structure mattered more. Everyone agrees temperature alone does not fix mode collapse | Not used; this skill has no sampling controls anyway |
| **Discard-your-top-pick** | openai: *"no corroborated direct evidence"*; "do not make it mandatory on the claim that it is empirically proven" | **Kept, and reframed.** It stays because it has a stated mechanism — the top-ranked candidate is what every run on this brief produces — and it is now presented as this skill's own house rule rather than as a finding |

**Held loosely, because it cuts against something this skill does.** aclanthology 2025
(findings-emnlp.836) reports that structured templates, role markers and formatting tokens
*constrain* an instruction-tuned model's output space and push it toward identical variants. The
direction contract is a structured template. The countervailing evidence is Google's own guidance
in `gemini.md` — that a categorical noun ships as one instance and an enumerated one ships whole —
and this skill's own measurement behind it. Both cannot be maximised: the contract's five blocks
are kept because the failure they prevent (an unaudited direction) is measured here, and the
diversity cost is noted rather than dismissed.

## 5. The capture engine, and why "verified" is rationed

Everything in SKILL.md's **Known limits** table and `visual-verification.md` Phase 0 is
**measured on this machine, 13 and 18 Aug 2026** — not sourced, not inferred. The corpus
corroborates the *class* of problem from three directions, which is why the table is framed as an
instrument's failure states rather than as a list of complaints:

- **The shorthand read is specified to be unreliable, not merely quirky.** CSSOM permits a
  shorthand serialisation to return an **empty string** when it cannot exactly represent all its
  longhands ([CSSOM-1](https://www.w3.org/TR/cssom-1/)). So "`getComputedStyle(el).background` is
  empty, therefore there is no background" is invalid *by specification*, on any engine. Read
  longhands.
- **`getComputedStyle(el, '::after')` is a supported API** per CSSOM and MDN — which makes
  Obscura's behaviour (ignoring the pseudo argument and returning the element's own style) a
  divergence from spec that answers confidently and wrongly. That is the worst shape a limitation
  can have, and it is why the table's framing is *"a capability whose absence returns a plausible
  value is worse than one that fails."*
- **Animation suppression is a documented default elsewhere too.** Playwright disables animations
  for screenshot assertions by default; finite animations are fast-forwarded and infinite ones
  cancelled. Chromium's headless mode has documented differences in screenshots, PDFs and
  GPU/WebGL. MDN notes `requestAnimationFrame` is paused in background tabs. None of that is
  Obscura, and all of it means the *general* practice — never conclude "motion is fine" from a
  default capture — is not a local workaround.
- **The three-state contract is the corpus's own recommendation.** openai's evidence schema
  requires `PASS | FAIL | UNAVAILABLE` plus engine, version, headless mode, viewport, DPR and
  states tested; perplexity requires "measurement not trustworthy" as a first-class outcome and
  Vitest's stable-screenshot detection as the model. `visual-verification.md`'s three-line report
  is the same contract in this skill's own vocabulary, and the "Not checked" line is the
  `UNAVAILABLE` channel.

## 6. CSP and the published-artifact surface

**The operative statement about the artifact platform is quoted, and one part of it is
technically imprecise.** Anthropic's own `shipyard:design` skill states the policy — "the iframe has no
network egress beyond its own origin, Google Fonts aside… `'unsafe-eval'` IS allowed" — and
`delivery-surfaces.md` quotes it because it is the authority on that platform's behaviour. But
`connect-src 'self'` governs **script-initiated** connections (`fetch`, XHR, WebSocket,
EventSource, Beacon), **not** `<script src>` loading, which `script-src` governs; fonts are
`font-src`; stylesheets are `style-src`. openai makes the distinction explicitly and warns
against exactly the inference the quote invites: *do not conclude a CDN script is allowed because
`connect-src` permits self.* The observable behaviour is unchanged — CDNs are blocked — so the
skill keeps the quote and adds the correction.

**`'unsafe-eval'` permits string-to-code execution and authorises nothing about origins.** Two
backends state this independently. It is the reason `make-a-prototype.md` now says the eval was
never the blocker and the load was — inlining Babel works because the script is *present* rather
than fetched.

`<CONFLICTING_EVIDENCE>` **Whether in-page transpilation should be allowed in a published
artifact at all.** openai says ban it outright (`CSP-004`: no `text/babel`, no Babel Standalone,
no eval-based loaders in published artifacts; transpile before publication). This skill says
pre-transpiling is preferred and inlining is a working fallback. Both are defensible: openai's
rule is right about the general case (a sandbox that forbids `unsafe-eval` breaks it, and most
do), and this skill's is right about *this* surface, where `'unsafe-eval'` is documented as
allowed. The disagreement is recorded rather than resolved, and the preference order in
`make-a-prototype.md` follows openai.

**The silent-failure signature, and its second-order failure.** All four backends describe the
first half: a blocked resource does not crash the page, it produces a console violation and a
degraded render — fallback typography, inert controls, an empty widget, a page that looks
plausible. gemini names the second half, which is the one worth carrying:

> Unless the verification script is instrumented to capture `Refused to load the script…` or
> `Refused to evaluate a string as JavaScript…`, the agent will assume the execution was clean.
> **The agent will then hallucinate that its core JavaScript logic is flawed, entering a loop of
> rewriting functional code**, rather than identifying the infrastructure-level block.

That is why `delivery-surfaces.md` treats reading the console as part of the check rather than as
debugging, and why "the console is part of the capture" is a rule in
`visual-verification.md` Phase 2 rather than advice.

## 7. This skill's own measurements

Everything below is `n=1` or `n=2` from a recorded run on this machine, and is dated at the point
of use in the file that carries it. It is the weakest evidence class here and the most specific:

- The **A/B pair** behind `ai-slop-check.md` Phase 1b (largest type 132px vs 76px, 19 vs 13
  distinct sizes, 1 vs 3 hue families, 1.8/3 vs 3.7/7 accent marks, 0 vs 3 external requests,
  0 of 12 vs 7 of 12 identical card rows). Aug 2026, one pair, one model. Directional, not a
  threshold — and now labelled as such in the file.
- The **Gemini calibration run** in `gemini.md` (`Egress Gemini`, 2026-08-17): every primary
  button at 3.65:1 while the artifact's own review claimed "100% pass rate on contrast"; 0
  `:focus-visible`, 0 `:active`, 0 `:disabled`, 12 `<div onclick>`; 45 raw hex against 11 tokens;
  4 images opened for 10 surfaces. That run is the single most direct argument for the contrast
  gate: the claim was fabricated and the arithmetic was available.
- The **multi-tenant incidents** in `data-driven-surfaces.md` and `accessibility-audit.md`
  (`#D72229` on `#2E2B2B` at 2.77:1 across 35 nodes; `#E65400` at 3.37/3.72:1 by role; a muted
  ramp at 2.98–4.41:1 with five of seven within 0.2 of passing; a `primaryOnDark` no rule read,
  leaving a 72px company name at 2.14:1).
- **The gate reproduces three of those four to two decimal places.** Verified 18 Aug 2026:
  `#D72229` on `#2E2B2B` → 2.773 (recorded 2.77); `#E65400` on white → 3.728 (recorded 3.72);
  `rgba(255,255,255,.44)` on `#181717` → 4.358 (recorded 4.36); `#767676` on white → 4.542
  (the WebAIM reference value). The fourth, `rgba(255,255,255,.34)` at a recorded 2.98:1,
  computes to **3.12** on `#181717` — the recorded figure does not name its ground, and the `.44`
  match to 2dp says the compositing is right, so the discrepancy is in the record rather than in
  the arithmetic. Left as-is and flagged here rather than quietly corrected.

## 8. Engine limits and render traps measured 21 Aug 2026

Three findings from one long-form build, all of which broke a layout while every source-level and
`matchMedia`-level check reported healthy. They are recorded here because each is the same class as
the ones already in this file: **a capability whose absence answers confidently.**

| Finding | How it presented | Where the rule lives |
|---|---|---|
| `ch` units inside `minmax()` do not resolve | `minmax(0,68ch) minmax(0,25ch)` collapsed both tracks to ~100px; the page set one word per line while the media query matched and the rule was present in source | SKILL.md § Known limits |
| `clip-path` is not applied | The `box-shadow: 0 0 0 100vmax` full-bleed idiom spread in every direction and painted over the last line of the section above | SKILL.md § Known limits |
| An unterminated `@media` block is silently dead | One dropped `}`; `matchMedia(...).matches` returned `true`, the rule was greppable, the node computed `display: block` | SKILL.md § 15, mechanic 7 |

**Tier: measured on this machine, n=1 build, Obscura 0.2.0.** Two of the three are engine-specific
and would behave correctly in a compliant engine; the third is a CSS authoring trap and is
engine-independent. The transferable rule in all three cases is the one § 15 already states — read
the computed value on the node, never the presence of the rule — which is why they were added as
evidence for an existing discipline rather than as new advice.

One motion finding from the same build, recorded against `gsap-motion.md`: an `opacity: 0` entrance
on the block carrying the page's conclusion left it as a void in every capture taken before the tween
resolved. **Tier: measured, n=1.** The rule derived from it (`gsap.from` so the authored markup is the
end state, and never animate the conclusion) is a restatement of the existing static-frame
requirement rather than a new constraint.

## 9. Variety sources, 2026-08-31

The lookalike complaint ("websites frequently look very similar to one another") is user-reported in this marketplace, not a measured rate. The files added to answer it borrow mechanism, not pixels, from three external skill repos read the same day:

- **garden-skills** (`web-design-engineer`, MIT) — 6-school direction advisor, 25 anchored style recipes, and the five-dial calibration (variance, motion, density, plus asset-dependence and brand-fidelity). We took the school grouping, the extra two dials, the "one recipe at a time" rule, and the named anchors. We did not copy recipe token tables or trade dress.
- **taste-skill 2.0** (`design-taste-frontend`, experimental) — premium-consumer beige+brass ban and its six rotations; eyebrow ration; zigzag cap; section-layout-repetition; "motion claimed, motion shown"; pin-at-top ScrollTrigger failure. Several of those already lived in `ai-slop-check.md`; the new work is the session lookalike gate and the palette-rotation table in `aesthetic-worlds.md`.
- **ai-design-skills** (`landing-page-design`) — conversion structure (one offer, one audience, one action). Not imported as a visual system: its font whitelist (Geist, Manrope, Poppins) and hyphen ban would have been a new house style, which is the failure mode this change exists to prevent.
- **`trawl:trawl`** — isolated parallel frames, baseline ban-list, boss-gate. `aesthetic-ideation.md` is a design-shaped brief for that skill, not a fork of it.

`current-moves.md` is a mixed evidence index as-at 2026-08-31: rows marked `measured` point to a standard or API, rows marked `repeated-shipped` point to public work, and rows marked `practitioner` are permissions rather than findings. A move that becomes the new default belongs on the AI-default list in `ai-slop-check.md` §9, not in that file. The ten recipe files carry source-repo snapshot links and are instantiation aids, not independent evidence.

---

## What this file is not

None of the above makes a passing gate a verification. Every check in `design-lint.py` was
written after someone met the defect it catches, so the set is structurally blind to the defect
nobody has met yet — and the sourcing above raises confidence in the *thresholds*, not in the
*coverage*. That is why the script prints its own "not checked" line, why the report shape in
`visual-verification.md` Phase 4 separates what a machine asserts from what you assert, and why
this skill's Known limits section exists at all.

## 10. Project diversity ledger

`references/diversity-ledger.md` and `scripts/diversity_ledger.py` are project-local machinery, not a taste claim. The ledger retains five recent entries, detects exact-axis collisions, and permits a recorded override when product truth wins. It never sends history outside the project, never deletes an existing file, and treats absent history as unavailable rather than as a pass.

## 11. Taste, demos and the Opus 5.5 default, 2026-11-15

Sources read for 1.5.0, each with what was taken. Tiers as elsewhere in this file: `vendor` is the model maker's own published guidance, `practitioner` is a named designer's documented method, and `video` is a practitioner walkthrough transcribed from YouTube captions.

- **Anthropic, "Prompting Claude Opus 5.5", Frontend design defaults** (`vendor`). Without direction the model "falls back on a few default styles"; a general "avoid a generic AI look" instruction "mostly swaps one default for another"; name specific patterns (cream or off-white background, italic accent words in headlines, numbered 01/02/03 labels, monospace labels, pill-shaped buttons) and extend the list from what the first result substituted. Taken into `ai-slop-check.md` §9 and SKILL.md §6. Its "Tools for complex visual inputs" section (crop, zoom and measure tools still add accuracy on the densest inputs) supports the existing crop-at-DPR-2–3 rule; nothing changed.
- **Stageshow, Benji Taylor** (`practitioner`, MIT; `github.com/benjitaylor/skills`, `benji.org/stageshow`, released 2026-10-31). The five failure modes, the seven-step plan-first workflow, sizes (720×340 hero, 400×300 card, 358 compact), 3–5 beats over 10–16 s, 3–7 real strings, the poster frame, contact-sheet filming with jump and fit checks, `REHEARSAL.md`, and the finding that examples outperform rules. Taken into `product-demo.md` and as the reason for Mobbin checkpoint M2. Not taken: the React kit and gold library, which the file defers to when the skill is installed.
- **unslop, Damir Sokolovsky** (`practitioner`, CC BY 4.0; `github.com/heydamir/unslop`). The heavy / polish / already-solid scope decision, the fixed nine-pass redline order, and the approval stop after the direction. Taken into `ai-slop-check.md` Phase 3 with attribution, as the licence requires. Not taken: its specific numeric house values (sidebar widths, radius bands, weights 400/500), which would be a new house style.
- **Impeccable, Paul Bakaus** (`practitioner`, Apache-2.0; `github.com/pbakaus/impeccable`). The steer verbs (bolder, quieter, distill, colorize) as bounded presets in `make-tweakable.md` § Dial mode, and reading a project-root `PRODUCT.md`. The four visitor modes were already here. Not taken: its remote direction catalog, which fetches from a third-party server on every new design.
- **taste-skill 2.5, Leon Lin** (`practitioner`, MIT; `github.com/Leonxlnx/taste-skill`). Its "dealt, not chosen" direction history confirms the existing diversity ledger; nothing new was imported.
- **Chase AI, "The NEW Fable 5.2 Design Workflow"** (`video`, YouTube `lAE78Iorby0`). The taste → tools → direction → dial sequence, the personal taste vault, three distinct takes then macro-or-micro, and the deep tweak bar (101 controls on one run). Taken into `taste-board.md`, `generate-variations.md` Phase 9 and `make-tweakable.md` § Dial mode. Its 101-control count is one run, not a target.
- **AI Labs, "Head Of Design At X's New Claude Skill"** (`video`, YouTube `of628n5754g`). Secondary account of Stageshow; used only to cross-check the primary sources above.
- **Higgsfield / OpenArt MCP mentions** (`video`). Recorded only as examples of aggregator image backends in `generate-images.md` Phase 3; no claim about their output quality is made.

The Mobbin checkpoint structure (M1–M5) is this skill's own design, not a sourced finding. Its budget figures (8–12 searches for a greenfield landing page) are a planning estimate from two calibration calls on 2026-11-15, one of which returned a hero section captured mid-load as a blank gradient — the reason `mobbin-trawl.md` tells you to discard a result that caught a loading state.

## 12. Trend refresh for 2026–27, 2026-11-22

Sources read for 1.6.0, swept for the window 22 Aug – 22 Nov 2026 plus published 2027 forecasts. The raw X and YouTube notes are kept in the plugin's `docs/deep-research/trend-sweep-2026-11-22/`. Tiers as in §11, plus `forecast` for a vendor trend report built on its own users' search or template data, `platform` for a browser, OS or standards body's own documentation, and `x` for a post on X. Four channels were used, and each has a limit that travels with what it contributed.

- **Dossier local run `dr_ef35314165067f10`** (2026-11-22, 22 sources across 14 domains, focused on warm and friendly product UI). Contributed the 2027 colour picture (WGSN and Coloro's Luminous Blue; paint brands' greens; IKEA's Wild Fig; Pantone not yet announced), the Kittl and Envato forecasts, and the first sameness complaints. Its own knowledge-gaps section says no peer-reviewed study in the window measures whether playful styling changes completion or trust in a productivity product. A second, broader Dossier run could not be started on 2026-11-22: every Dossier MCP call timed out, so the broader sweep below was run by hand with the same source classes.
- **X, via the Grok CLI's `x_keyword_search`, `x_semantic_search` and `x_thread_fetch`** (`x`; seven topic runs, engagement floor of 20 likes relaxed to 5 where thin). Post contents are as Grok reported them; Grok states it opened every post it listed. Contributed the soft-glass showcase parts (@x6sense, @MengTo, @ui_jaymez, @bozhou_ai, @benjitaylor, @DannPetty), the late-2026 substitute tells (@pizzaboy, @chxrles, @ui_jaymez), the post-Inter cluster claim (@hobdaydesign, disputed in replies) and the Instrument Serif fatigue (@pizzaboy, @linazfowler, @skywt2003; @cleondesigns dissents), type releases (Allo, Geist Serif, Paper Mono, Die Grotesk, Michelangelus), motion opinion (interruptible springs; bounce reads amateur; split on gooey effects), and the CSS features practitioners are shipping. These are practitioner opinions, several with modest engagement; none is a measurement.
- **YouTube transcripts via the yt-transcript MCP** (`video`; 17 videos with at least 10,000 views, published within about 95 days; captions only). The strongest single artefact is the AI-default inventory named independently by four channels: the pill badge → centred headline → grey subtitle → two buttons hero on a dark ground with a blurred glow (Griffin Wooldridge `XKDfs9xTzfw`, Jennie Lakenan `eqrWkPWr8d0`, Made By Chip `7ZUD9H431FE`, Kenny Gunderman `nDI43WVDxHo`); the dot-before-eyebrow; the uniform float-up entrance; and the stock dashboard and mobile compositions (Wooldridge). Lakenan's poll of 25 designers and her point that the tell list expires with each model release are the basis for the "list itself expires" paragraph in `ai-slop-check.md` §9. Also used: the Liquid Glass per-surface account (Design Lovers `FCqm6jN3XQw`), the "ask for the native component" prompting point (Bitrig `KyA2qjNRKkM`), the motion pause test (Sam Crawford `9wrxpM5P_Hs`), Baseline nuance (Kevin Powell `kKJvsLV1mkw`), and analogue finishing and dither-as-palette in motion work (Ben Marriott `ylXeuDp_8XM`). The Kittl video (`krH0Hdk2mEw`) restates Kittl's own report and counts once.
- **Primary and platform sources, read directly** (`platform`, `forecast`): web.dev's October 2026 roundup (scroll-driven animations Baseline with Firefox 159, 27 Oct 2026); MDN `sibling-index()` (Baseline newly available, Aug 2026); Chrome for Developers on view transitions (same-document Baseline with Firefox 144, Oct 2025); WebKit's Safari 27 notes (customizable `<select>`); cssdna, Oct 2026, for `corner-shape` (Chromium stable, Safari Technology Preview only); WebKit's Interop 2026 announcement (anchor positioning a focus area); m3.material.io (Compose Material 3 1.5.0 with Expressive APIs stable, 18 Nov 2026); MacRumors on the iOS 27 Liquid Glass retune; Vercel's Geist Serif post (30 Oct 2026, OFL); the Allo and Google Sans Flex repositories (both OFL, both with a roundness axis); Canva's 2027 report (Archive Era, Codebreaking, Slow Burn, Rebel by Design, Wonderstruck); Kittl's and Envato's 2027 reports; WE AND THE COLOR's 2027 list; Kite's 17 Nov 2026 roundup (WebGPU engine coverage); Forbes on Pantone's 1–3 Dec 2026 announcement.

One correction made during the sweep: an X post from Google Design on 20 Nov 2026 promoted Google Sans Flex, but the face was open-sourced in November 2025, so it is cited with that date.

What this sweep cannot show. No source here measures whether any listed move improves comprehension, conversion or trust; `forecast` rows predict what clients will request, and the forecasters sell templates for the trends they name. The AI-default parts are counted from practitioner observation of model output, not from a controlled sample of generations. Every claim about browser support is as at 2026-11-22 and moves with each release; recheck the status column before relying on a row.

The six Group F worlds and three recipe files in `aesthetic-worlds/` are this skill's synthesis of those sources into buildable directions. Their anchors (Letterform Archive, Hannah Höch, the Jamie Reid zine tradition, Sagmeister & Walsh, the Scarry and Sendak picture-book tradition, Material 3 Expressive, Susan Kare) are public reference points for the school, not sources of evidence that the world works.

## 13. The fallback engine, agent-browser, probed 2026-11-22

The user named Vercel's agent-browser as the fallback when Obscura cannot do a check, replacing the earlier rule that no second engine be used. Every capability claim about it in this skill comes from one probe on this machine on 22 Nov 2026: `agent-browser` 0.43.0 driving Chrome for Testing, a fixture served on a loopback port, one named session. Measured: CSS animation runs (`getAnimations().length` 1; `margin-left` 161 → 209px over 800ms); `set media light reduced-motion` makes the reduced-motion query true and the guarded animation compute to `none`; the default colour scheme reported dark before any `set media`; `pdf` applies `@media print` (print-only text present, screen-only text absent in the PDF); a Google Fonts face reports loaded; shorthand `padding` and `borderRadius` compute correctly; `ch` inside `minmax()` resolves; `checkValidity()` fails an empty required email and a malformed one; a real `press Escape` closes a native `<dialog>`; `eval --stdin` awaits an async function; `screenshot --full` at `set viewport 1280 800 2` writes 2560×6644px for a 3322px page; `record start --contact-sheet` writes a video and a contact sheet with `ffmpeg` present. Not measured: pseudo-element computed styles, `getBBox()`, native radio rendering and frame timing. `n=1` on one machine; re-probe after an agent-browser upgrade before relying on a row.

## 14. ai-design-skills re-read, snapshot 456d9e0, 2026-11-30

The user asked for `elayadesign/ai-design-skills` to be reviewed again. §9 imported conversion
structure from its July snapshot `1c1e97c`; since then it added named text styles, content-realism
and ship-requirement rules, a `figma-designer` skill, and a CI validator for SKILL.md frontmatter
(HEAD `456d9e0`, 2 Nov 2026). Taken, each as mechanism rather than values:

- **Nested radius** (`inner = outer − gap`, applied when the gap is under 32 and the result is
  over 2), from both of its skills. Now `hierarchy-rhythm-review.md` Lens 2 item 11 with
  `scripts/nested-radius-probe.js`. Tier: practitioner rule; the probe itself is **measured**: on
  30 Nov 2026 a five-case fixture (concentric, equal radii, gap ≥ 32, pill in pill, circle in
  circle) returned the one intended finding in Obscura 0.2.0 and in agent-browser 0.43.0, and
  Obscura read `borderTopLeftRadius` correctly as a longhand.
- **Gradient text checked at its weak end** ("check contrast at the lightest end of the
  gradient"). Testing that against `design-lint.py` found the gate silently skipping gradient
  text: `color: transparent` parsed to nothing and the rule was dropped without a finding, which
  contradicted the gate's own tri-state claim. The new `contrast-gradient-text` check samples 21
  points per segment, because red to green on black dips to 3.95:1 a quarter of the way along,
  below both stops. Tier: **measured** on four fixtures, recorded in the 1.7.0 changelog. The same
  test exposed a selector-parsing bug that hid a declared body ground in any one-line file; fixed
  in `rule_blocks`, with the eval scorecard unchanged at 23 of 25.
- **Named text-style roles, two-layer colour with role names and state suffixes, components
  binding only to the semantic layer, and every Type × State cell of a component present.** Now
  `design-system-author.md` Phases 2 and 6. Its 26 role names and their pixel values were not
  imported; the convention is the mechanism.
- **Headline breaks at meaningful points, a 400ms cap on a menu's stagger, one face per person
  and varied dates in sample data.** Now `typesetting.md`, `motion-design.md` and
  `ai-slop-check.md` §14.
- **Its mandated parts as evidence of a default.** The gradient-fade hero heading, the floating
  blurred nav, the word-by-word scroll-lit tagline and the four-font whitelist are required on
  every page it builds, so they are recorded in `ai-slop-check.md` §9 as parts to count, not
  adopted. Tier: one public skill's text, read directly; how many sites ship it is not measured.

Declined, with the reason:

- **Snap off-scale sizes to the step below.** It conflicts with SKILL.md §4, which treats a
  matched system's resolved values as data.
- **The font, icon and dark-background whitelists, no italics, no hyphens, no periods in a hero
  heading, no eyebrow by default, flat backgrounds only.** House style. Adopting them would swap
  one default for another, which is what §9 exists to prevent.
- **The `figma-designer` procedure.** It drives the Figma MCP's `use_figma`, which is not
  installed on this machine, so nothing here could be tested against it. Its tool-agnostic rules
  (bind values to tokens, reuse before creating, build section by section, name layers) are
  already in SKILL.md §4, §14 and §19.
- **Its frontmatter validator.** The rule it enforces, a description of at most 1,024 characters
  per the Agent Skills spec, was applied to this skill's own description (1,770 characters before,
  1,021 after). Claude Code's skill listing had been cutting the old one at 1,536 characters, mid
  word, dropping the trawl, lookalike and ux-craft pairing clauses. A repo-wide check is outside
  this skill.

## 15. Upstream audit of the other imported skills, 2026-11-30

Each skill design-craft imports from was re-read at its current HEAD and compared with the
snapshot or date of the original read. Every claimed import in §9 and §11 was found in the files
it names, quoted line by line. What changed upstream:

| Source | Read before | HEAD on 2026-11-30 | Design rules changed since |
|---|---|---|---|
| garden-skills `web-design-engineer` | `aaf9a82` (2026-07-12) | `f2d7ade` (2026-11-19) | none; two README image links |
| taste-skill | `ccbc156` (2026-08-24); 2.5 re-read 2026-11-15 | `952435f` (2026-11-27) | none since 2026-11-15; rebuilt as 2.5 on 5–7 Nov |
| unslop | 2026-11-15 | `620163e`, same commit | none |
| Impeccable | 2026-11-15 (`c3d6c4c`, v4.9.2) | `89dd7ea` (2026-11-28, v4.12.0) | the one-sided-bar ban now covers inset shadows and pseudo-elements |
| Stageshow (`benjitaylor/skills`) | 2026-11-15 | `299140f`, same commit | none |

The larger finding was rules present at the first read and never applied. Taken in 1.8.0, as
mechanism, each at practitioner tier unless marked:

- **garden-skills:** verify a named product fact before designing around it; a real logo is
  sourced or asked for, never drawn; dial conflicts resolve to the accessibility floors; split-header
  filler; a hero headline at about 2.5× body or more; record the URL and build mode with every
  capture; `ResizeObserver` on chart containers; three in-browser Babel traps; component APIs and
  persistent-state keys as protected in a redesign, with a rollback line; copy assets in rather
  than hotlinking.
- **taste-skill 2.5:** no slivers at the fold or an edge (96px and 24px are its numbers); stress
  headlines to their longest copy; one subject never carries the page; reserved fictional contact
  details; search a coined brand name; boxes nest two deep at most; four stills per motion piece;
  diagram versus fragment; and the `capture-detection` lint rule (its `checker-gaming` check).
- **unslop:** fixed-width icon boxes; measure the densest region last; one number format per screen.
- **Impeccable:** the broadened one-sided bar (SKILL.md §6 and the `default-card` lint rule); the
  skeleton test; hover motion that never moves its own hit target; capture in normal and reduced
  motion, with blank evidence settling nothing; secondary text derived from a coloured surface's hue;
  the RTL override and `translateX(-50%)` traps; OKLCH chroma reduced at a ramp's ends; four-way
  drift triage in `polish-pass.md`; WebGPU capability detection by adapter; `text-box: trim` placed
  on the text element.
- **Stageshow:** per-beat filming at 40–80ms, which our uniform 250ms sweep stated differently from
  the source; two more measured faults and the fault-versus-judgement split; satellites and phone
  framing; the unframed exception; restraint rules behind the word budget; the reset ladder and
  pace floors; drags, scroll and touch; no real headings inside a faux app; CSS scoped under the
  demo's root; leader-line geometry; a fresh reviewer without the plan; the fuller `REHEARSAL.md`.

**A correction, tier measured.** `current-moves.md` and `polish-pass.md` recommended `100dvh` as
the viewport-stable unit, citing taste-skill's August snapshot. MDN's `<length>` page says the
small-viewport units are "fixed, and therefore stable" and that dynamic units "can cause the
content to resize while a user is scrolling". taste-skill 2.5 itself moved to `svh`. Both files,
`design-lint.py` and ux-craft now recommend `100svh` after a `100vh` fallback line, with `dvh` kept
for an overlay that must match the visible area exactly; the lint no longer fails that fallback line.

**A record that was inaccurate.** §9 says garden-skills' recipe token tables were not copied. Hex
values, brand colours and font names were not, but `aesthetic-worlds/builder-tool.md` carries its
spacing ladder (4 / 8 / 12 / 16 / 24 / 40 / 64 / 96) and radius set (6 / 12 / 16) verbatim from
`linear.md`. The licence (MIT) allows it; the record now says so.

Declined, with the reason: Impeccable's total eyebrow ban, taste-skill's opaque fixed header, its
whitespace and section-height numbers, garden-skills' "avoid GSAP unless asked" and "browser QA
only on request" (both conflict with §14 and SKILL.md §19), unslop's ban on stat-card sparklines
(`data-viz.md` keeps them optional), Impeccable's 0–4 heuristic scoring, and every value table
(type, spacing, palette, easing), which SKILL.md §4 rules out.
