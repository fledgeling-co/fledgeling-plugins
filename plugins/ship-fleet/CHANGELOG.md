# Changelog

## 2.11.0 - 2026-12-12

Roster copy updated (owner directive, 12 December 2026): the daily lanes are `opus` and `neon` at high and `grok` at xhigh; Meta's Wonder lanes are removed. The frontier tier drops Gemini Argon and Meta Wonder Full and moves Astra to `gpt-6.3-astra` at high.

## 2.10.0 - 2026-11-24

- **Each item is verified as its runner lands**, not after the wave. The scheduling sketch starts a
  `shipyard:verify` agent the moment a build finishes, so a wave's verdicts arrive at the pace of
  each item rather than of its slowest member, and the finalize step receives verified items without
  parking them.
- **Lane health reaches the runners.** Preflight's recorded lane-availability lines are passed as
  `args.laneHealth` and appended to every runner and verifier brief, so a lane found down at
  preflight is not rediscovered by each agent through its own failed call.
- **The runner brief now does what `SKILL.md` said it should.** It names the four early stops an
  unattended Opus 5.5 runner should not take and when ending the run is right, and carries a time
  line: a budget from this repository's own runner durations at the same plan tier (a new `Ran`
  column in the ledger), or elapsed time alone until five runs exist. Verifiers get elapsed time
  and no budget, because the model verifies a little less under time pressure.
- **Runners stop before verify, explicitly.** The brief said "through acceptance-e2e green" and
  "ready-to-merge", which a literal reader could take as licence to run ship-feature's own verify
  phase; it now says to stop after phase 6 and report `ready-to-verify`, since the orchestrator
  starts the fresh verifier.
- Role text names Claude Opus by the roster's `opus` alias instead of "Opus 5".
- `gemini.md` refreshed by `geminify:geminify` Mode A: the runner brief's time line and turn-endings
  block, per-item verify and lane health; the lane receipt reads the roster; `verify_quotes.py` exits 0.

## 2.9.5

Preflight checks for an answering lane of the model roster's daily tier in place of a pinned `gpt-5.6-sol`; `scripts/roster.py show daily` lists the lanes.

## 2.9.3 - 2026-09-01

Closes the auditor findings on `gemini.md`: filled the exemplars the overrides only described, corrected counts and citations that disagreed with the target `SKILL.md`, and brought the file inside the 150-250 line bound. `verify_quotes.py` exits 0.

## 2.9.2 - 2026-09-01

Refreshes `gemini.md` against a `SKILL.md` that had changed since it was written. Written by the `geminify` Mode A procedure and gated by `verify_quotes.py`.

## 2.9.1 - 2026-08-30

Every skill name written in a prompt or a cross-reference now carries its full
`plugin:skill` form. A bare name is not resolvable by the Skill tool, so a runner told to
invoke one gets `Unknown skill` and carries on without it.

Measured across 51,763 session transcripts over 21 days: 53 of 77 Skill invocations failed,
a 68% failure rate. Bare names were 27 of those. Four more came from agents that knew a
prefix was needed and invented one (`plugin:`, or the marketplace name).

## 2.4.0 - 2026-08-21

Lane assignments move to `defer`. This skill no longer names a model or an effort of its own — it points at `lane_pick.py` for the model, the effort and the argv, and at `lane_run.sh` to run and wire-verify one in a step. A pinned lane restated in seven files is a policy nobody can change, and this one had already drifted.

- **The fleet-start lane check and the three review gates move to `gpt-5.6-sol` at `medium`.** The wire check that reads `reasoning effort:` out of the codex header moves with them, so a run at the wrong effort is still a lane failure rather than a silent pass.

## 2.3.1 - 2026-08-21

- Correction from the research panel's fourth member: a tool withheld from an agent's context produces no refusal event at all, because a denied tool's definition is removed from the request. Surfacing refusals is therefore a fix for a different failure, and the capability manifest is the only surface an absence can appear on.
- Added the one item in the sweep with a controlled effect size: putting the terminal reason on the logger cut diagnosis time 60.7%, 10.37 minutes against 25.72, across 20 programmers, at 1.4% overhead.

## 2.3.0 - 2026-08-21

- Runner failure now specifies a channel sweep rather than "read the report". The report is the channel closest to hand and routinely the one the cause is absent from: measured, the reason appeared 36 times in the event stream, in none of 56 run records, and in none of 285,950 log lines that were being read and quoted.
- Four channels enumerated in order, including the token counts: an output-to-input ratio far above 1 means the agent is reciting its artifact rather than saving it, 33.8:1 on failed runs against 1.1:1 on completed ones.
- A standing rule not to harden the output while the cause is unidentified. On the run this comes from, 41 commits went into output gates and 15 into prompts before one touched the tool list.
- And preflight: if a job must persist a file and no permitted tool can write one, fail before the model is invoked.

## 2.2.0 — 2026-08-20

### Changed

- **A *ready-to-verify* report is treated as a claim about a bundle.** An item whose evidence
  bundle is empty goes back to its runner rather than into the verify queue, because verify's
  first act would be to discover that at the cost of a whole fresh agent.
- **A new standing rule: a fleet multiplies whatever the evidence layer gets wrong.** One
  campaign's captures filed by filename is a bad page; twenty items' verdicts resting on the same
  shape is a Done column nobody can audit. Where the repo carries a campaign,
  `test-campaign`'s `capture-lineage.py <dir> --gate` runs once per repo rather than once per
  item, and its exit code gates the column.

## 2.1.0 - 2026-08-19

- The fleet ledger carries the oracle mix across the run rather than a pass count. A fleet is where a Done column is built, so it is where an unauditable one starts: forty items closed on `presence` ship forty items nobody can audit later, and that surfaces months afterwards when the branch context is gone.
- An item returned `Unverified — no oracle` re-queues to phase 6 for oracle construction instead of to gap-fix.
- Where the repository carries a `.warrant/`, `campaign.py export-warrant` runs once at the end of the fleet, which is what lets the accumulated evidence earn a tier rather than the warrant refusing one permanently. For auditing a Done column that already exists, `warrant:lot` is named as the instrument.

## 2.0.1 - 2026-08-15

- Runner recovery routes through the `workflow-resume` skill; end-of-run questions consolidate via `whats-left`; long unattended fleets arm `better-goal` at launch.

## 2.0.0 - 2026-08-15

Moved from diolog-plugins and rebuilt over ship-feature 2.0.

- Per-item cross-family verification between ready-to-merge and merge; runners stop before verify and before merge.
- A `Needs verification` survey class: an item in review with no verdict is a gap, not a done.
- One global agent budget replaces the two caps that multiplied into rate-limit storms.
- The team-files/practices source is read from the repo's own CLAUDE.md instead of a hardcoded URL.
- The sanctioned low-cost runner shape is published, so cheaper hand-rolled briefs stop stripping safeguards.

## 1.5.2 and earlier

See the diolog-plugins history; this plugin's lineage lived there as ship-fleet 1.x.
