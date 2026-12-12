# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Writing skill instructions and runner briefs

Write plugin skill referrals as exact `plugin:skill` identifiers in instructions,
prose and generated prompts: `ship-feature:ship-feature`, `shipyard:triage`,
`test-campaign:test-campaign`. Resolve them against the marketplace and skill
directories, then check the receiving runtime exposes them. A reference existing
in this repository does not prove it is installed or loaded in a runner. Inspect
the actual tool result; an unknown skill is a failed dependency, not a completed
phase. Discover a supported replacement or report the missing dependency.

Keep plugin install names, filesystem paths and frontmatter `name` values in
their own formats. Built-in, project and personal skills may legitimately have
bare runtime names; use the name the runtime advertises. Do not invent a
marketplace prefix. Historical changelogs, research and eval outputs preserve
the names that were used at the time.

The owner's preferred workflow is Opus 5 for intake, triage and planning,
Gemini 3.8 for implementation after the plan, and GPT-6 for orchestration.
Respect an explicit task-specific model choice first. These are role preferences,
not API selectors or universal capability rankings: discover supported runtime
selectors and verify the actual route, especially through Relay. An older model's
benchmark or Gemini adapter does not establish a newer model's limitations.

Each handoff names its task, input artifact paths, scope, writable paths,
available tools/skills, required outputs, acceptance evidence and stopping
condition. Parallelize independent work with distinct ownership; serialize
dependent phases and shared writes. Follow concrete project acceptance gates
once, and repeat only after a relevant change, failure or unresolved finding.
Remove generic repeated self-check instructions from Opus briefs without removing
tests, visual judgments, independent acceptance or evidence the user requested.

Use the current [Claude migration index](https://platform.claude.com/docs/en/about-claude/models/migration-guide),
[prompting guidance](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices)
and [Opus 5 guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5)
when changing model-specific instructions. Keep reusable detail bundled inside
the plugin so installed skills do not depend on this repository's root files.

## Panel models live in one file

`models/roster.json` defines which models the panel skills run and at what effort. Two tiers:
**frontier** (fable and carbon at medium; astra and wonder-full at high) for judging and
deciding (`create-skill`, `decision-panel`, `feedback-panel`, `improve-skill`, and `career-kit`
through decision-panel's runner), and **daily** (opus and neon at high; grok and wonder at xhigh) for
second opinions (`clarify`, `shipyard`, `ship-fleet`, `geminify`, `stocktake`). The `consumers`
map in the file is the authoritative list. `models/roster.py` resolves a lane to the model id its CLI accepts.

An installed plugin cannot read this repository's root, so each consumer carries a copy in its
skill's `scripts/` directory. After any change to `models/`:

```bash
python3 scripts/sync_model_roster.py           # write the copies
python3 scripts/sync_model_roster.py --check   # must exit 0 before a commit
```

Change a model, an effort or a tier in `models/roster.json` only. A model id or effort written
into a SKILL.md, a runner or a changelog as a current setting is a second definition, and it
will disagree with the roster on the next change. Skills say which tier they run and print the
live set with `scripts/roster.py show <tier>`; dated prose ("when this was written") is a
record and stays as written. To give another plugin the roster, add it under `consumers`.

Not on the roster, deliberately: lanes that do the work instead of judging it (shipyard's
executor lanes, `defer`'s cost ladder, `better-loop`'s tick, `flagship`'s worker proxy),
`warrant`'s version-pinned lanes, `create-mac-icon`'s image-reading judges, which call an API
with image input, and the eval harnesses inside `be-my-witness`, `create-luke-content` and
`mac-craft`. Several of those still pin older ids. `flagship` ships an unrelated
`scripts/roster.py`; the sync refuses to overwrite a `roster.py` that is not the model roster.

## Adding or renaming a plugin — four places, one commit

A plugin is not "added" when its directory exists. It is added when it is
installable and discoverable, and that takes four separate registrations. Land
all of them in the same commit as the plugin itself: a plugin present in
`plugins/` but absent from the README is invisible to everyone who did not build
it, and absent from `marketplace.json` it cannot be installed at all.

1. **`plugins/<name>/.claude-plugin/plugin.json`** — `name`, `description`,
   `version`, `author`. The `name` must match the directory and the marketplace
   entry exactly.
2. **`.claude-plugin/marketplace.json`** — append to `plugins` with
   `source: "./plugins/<name>"` and a `category`. Keep `name` and `version`
   identical to `plugin.json`; a mismatch installs the wrong thing or nothing.
3. **`plugins/<name>/README.md`** — what it does, how to invoke it, and what it
   refuses to do. This is the page the root README links to.
4. **The root `README.md` row**, in the `## The skills` section.

Cursor's catalog is generated, not a fifth hand-edit. `site/scripts/build-catalogue.mjs` writes `.cursor-plugin/marketplace.json` and each plugin's `.cursor-plugin/plugin.json` from the Claude manifests. Run the gate after adding a plugin and commit those files, or Cursor's indexer sees an empty marketplace.

### The root README row has a shape, and it breaks quietly

Copy an existing block exactly. Each entry is four parts in this order, and the
separator is load-bearing:

```markdown
<br clear="left" />

<a href="plugins/<name>/README.md"><img src="plugins/<name>/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [<name>](plugins/<name>/README.md)

One paragraph: what it does and what makes it different.
```

The icon is floated left at 110px, so **every entry needs its own
`<br clear="left" />` before it**. Omit it and the new icon floats up beside the
previous entry's paragraph — the row is present in the source, renders as an
overlapping mess, and reads to a human as "my plugin isn't in the README". That
failure has happened; it is why this section exists.

Two things to verify before committing, because both fail silently:

- `plugins/<name>/assets/icon-256.png` exists — the README shows a broken image
  otherwise, and nothing warns you.
- `git ls-files -s plugins/<name>/skills/*/scripts` shows mode `100755` for
  anything executable. A script committed 644 fails at runtime for everyone who
  installs it, though it works fine on the machine that wrote it.

The first of those now has a second net: `site/scripts/build-catalogue.mjs` runs
before every site build and **exits non-zero** on a missing icon, a missing
SKILL.md, or a version that disagrees between `plugin.json` and
`marketplace.json`. It does not run on a plain `git commit`, so the README check
above still matters — but a broken plugin can no longer reach production.

## Adding a plugin now also drafts an email

A `pre-push` hook in `.githooks/` watches `.claude-plugin/marketplace.json`. When
a push changes it, the hook runs `site/scripts/digest-draft.mjs`, which finds any
skill the catalogue has and the database does not, and writes its announcement
copy with `claude --model claude-sonnet-5 --effort high` through
`/create-luke-content:create-luke-content`. That copy goes out to subscribers at 10am Sydney time,
daily or weekly, from `site/app/api/cron/digest`.

Consequences worth knowing before you push:

- **Only genuinely new skills mail.** A version bump on an existing skill never
  does; the row already exists and the unique index on `skill` keeps it that way.
- **The push blocks for about a minute per new skill.** `SKIP_DIGEST=1 git push`
  or `git push --no-verify` skips it, and `pnpm digest:draft` in `site/` catches
  up later. Drafting never sends, so skipping costs nothing but time.
- **The hook needs installing once**: `git config core.hooksPath .githooks`.
- **A fresh database needs `pnpm digest:seed` first**, or every published skill
  looks new at once. The drafter refuses to run until it has been seeded.
- Auto-send is on after the first issue is approved. `pnpm digest:hold` turns it
  back off; `pnpm digest:approve` releases whatever is waiting.

## The site indexes this repo — there is no fifth registration

`site/` is a Next.js app deployed to **skills.fledgeling.app** (its own Vercel
project, Root Directory `site`). It builds its catalogue from
`.claude-plugin/marketplace.json` plus each plugin's `plugin.json`, `SKILL.md`,
`README.md` and icon, at build time. A new plugin that lands in the four places
above appears on the site automatically on the next deploy; nothing there needs
editing by hand.

Two things in `site/` are hand-maintained, and both degrade quietly rather than
breaking when a new plugin arrives:

- `site/scripts/build-catalogue.mjs` → `GROUP_OF`, which places each plugin on
  the browse axis. An unlisted plugin lands under "Uncategorised" and warns.
- `site/content/examples.ts`, the only content on the site not extracted from the
  repo: a representative sample output per skill, rendered with a visible
  "illustrative, not captured from a run" marker. A plugin with no entry simply
  renders no example. Do not add one whose claims are not traceable to that
  skill's own documentation.

### After every new or updated skill, run the gate

```bash
python3 scripts/check_skill_references.py  # source references, not runtime loading
node site/scripts/build-catalogue.mjs   # must exit 0
```

The four registrations above are not a checklist you can satisfy from memory, and
`should-compact` proved it: it landed with `plugin.json`, `marketplace.json`, a
SKILL.md and a full icon set, and no README. That is a **hard failure**, not a
warning, so from that commit until it was noticed `skills.fledgeling.app` could
not build at all and neither could `pnpm dev`. Nothing in the plugin looked
broken; the site was simply gone.

Check the exit code rather than the output. Piping the script through `grep` was
how the failure got read as a pass in the first place, because `$?` is then
grep's status and not the gate's.

What the gate cannot see, so check it yourself:

- **The root README row**, and its `<br clear="left" />` (the shape at the top of
  this file). Missing rows render as an overlapping mess, not as an error.
- **`GROUP_OF`** in `build-catalogue.mjs`, or the skill sits under
  "Uncategorised" with only a warning.
- **Ambiguous prose and external dependencies.** The reference checker catches
  explicit local referrals and retired identifiers. Review other prose and
  manifest descriptions too. External source resolution is optional via
  `--external-marketplace <repo>`; installation and successful loading still
  require evidence from the receiving runtime.

Icons follow the family: squircle silhouette from
`plugins/create-mac-icon/assets/squircle-path.txt`, one metaphor, restrained
palette, one warm accent. Sizes are 1024 (`icon.png`), 256 and 128. Keep the
source (`icon-src.svg` or the generator) beside them so the next size can be
re-rendered rather than re-invented.

### Branch before you commit

Check what branch you are on first. This repo's plugin work happens on
short-lived per-plugin branches, and landing a new plugin on top of an unrelated
one entangles two things that should merge separately.

## Eight plugins live in two marketplaces, and this one is canonical

`ship-feature`, `ship-fleet`, `design-craft`, `ux-craft`, `deck-craft`,
`mac-design-digest`, `generate-investor-portal` and `code-review` are registered
here **and** in `diolog-plugins`. Anyone with both marketplaces added sees
duplicate names, and a bare `/plugin install <name>` is then ambiguous, which is
why every install block here carries the `@fledgeling-plugins` suffix.

**The copy in this repo is the successor.** Each of these was rebuilt here against
the teardown of Claude Code's built-in `/design` skill, and each README credits its
predecessor by name. `mockup-fidelity` is the clearest case: the copy here is 474
lines where diolog's is 233, and four sibling skills routed to it by name and were
resolving to the older one until it was registered on 2026-08-18.

`code-review` joined that list on 2026-08-20. The copy here is the general
successor to diolog's 1.3.0 and to a project-specific fork of it: it keeps that
skill's sharding architecture, verifier fan-out, suppressions file, controls map,
severity taxonomy and six framework checklists, restores the `nestjs-checklist.md`
and the multi-tenancy section the fork had dropped, and replaces the hard-coded
project map with runtime repo discovery. Where the two disagreed the fork won, and
`references/evidence.md` says so with the reason.

**Its settings entry is deliberately not flipped.** `~/Dev/CLAUDE.md` still names
diolog's `code-review` as the CP-rules gate before push and `shipyard` routes to it
by bare name, so disabling that copy without changing the portfolio file would leave
a portfolio-level instruction lying. Same decision as the seven above, same reason.

Retiring the eight entries in `diolog-plugins` is the real fix and it is
deliberately not done here, because that is a different repository and because
`~/Dev/CLAUDE.md` still says those skills "stay installed" from diolog for
`shipyard`'s benefit. Doing one without the other leaves a portfolio-level
instruction file lying. Decided 2026-08-19: document canonical here, change
nothing over there.

Use `design-craft:design-craft` and `ux-craft:ux-craft` for skill referrals.
Qualification distinguishes plugin skills from personal or bundled skills; it
does not distinguish two installed copies of the same plugin from different
marketplaces. Select the intended marketplace when installing, and inspect the
resolved source/version when duplicate plugins are enabled.

## Portfolio manifest

This project is tracked in `~/Dev/ARMADA.md`, the portfolio manifest the `ship-armada:ship-armada` orchestrator plans from. After completing work here that changes the project's status, features, or the location of its key docs (specs, plans, mocks, ORCHESTRATOR.md), refresh this project's entry with `armada-sync:armada-sync`. If that skill isn't available, edit the entry directly — keep it under 20 lines, verify every path you write exists, and update its `updated:` stamp.
