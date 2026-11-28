---
name: mac-doctor
description: >-
  Diagnose and reclaim a macOS dev machine that agent CLIs, node/dev servers, Docker and Xcode have silently filled up or bogged down. Runs at five cadences (15m/1h/12h/1d/7d) with autonomy that widens as the cadence lengthens. Use whenever the user mentions low or full disk, "no space left on device", ENOSPC, EMFILE, memory pressure, swapping, a machine that is slow or hot, runaway CPU, a fan that will not stop, leftover dev servers or browsers, orphaned processes, stale git worktrees, Docker eating the disk, DerivedData, iOS simulators eating disk or memory, node_modules sprawl, or wants to "clean up", "free space", "see what's eating disk", or "check the machine". Also use before a large build, install, or model download when free space is uncertain, when a build fails for reasons that smell like resources rather than code, and to install or inspect the scheduled maintenance agents.
---

# mac-doctor

Keep a working macOS dev machine from being strangled by its own tooling. Agent
CLIs, node and dev servers, Docker, and Xcode each leave debris that is
defensible one at a time and fatal together — this finds it, proves what is
safe to remove, removes that, and records the rest.

Two things make this skill rather than a shell alias. First, most of the debris
is **indistinguishable from live state without checking**: a worktree with
unpushed commits looks exactly like an abandoned one, a dev server with no
peers looks exactly like a forgotten one. Second, the disk fills through
**accumulation, not events** — nothing is ever obviously wrong, so nobody looks
until a build fails.

**Running as a Gemini model?** Read `gemini.md` in this directory first, then follow this file with the overrides it names. It converts this skill's prohibitions (never `system prune -a`, never `pkill`, never kill an idle orphan) into a bound ledger read back off the commands actually run, turns each tier into a counted target list, and requires every reported number to carry the command that produced it. Other models skip it.

## Arguments

The invocation may carry an argument, which arrives as `ARGUMENTS: <text>` at
the end of this file. Match it case-insensitively against the table below,
ignoring any leading dashes — people type `--setup`, `setup` and `install`
interchangeably, and a maintenance tool that argues about punctuation is a
worse tool.

| Argument | Action |
| --- | --- |
| *(none)* | Run the longest-cadence tier that is currently overdue — see below |
| `15m` `1h` `12h` `1d` `7d` | Run that tier |
| `install` `setup` `schedule` `agents` | Install the launchd agents, then show status |
| `uninstall` `remove` `disable` | `scripts/install-agents.sh --uninstall` |
| `status` `agents?` `scheduled` | `scripts/install-agents.sh --status`, plus the last ledger entry per tier |
| `report` `check` `dry` `dry-run` | Survey and explain at `7d` depth; change nothing, whatever the thresholds say |
| `worktrees` | `scripts/worktree-audit.sh` only, with verdicts |
| `processes` `runaway` `orphans` | `scripts/runaway.sh` only. Add `--apply` to act; without it nothing is signalled |
| `simulators` `sims` | `scripts/simulators.py --markdown --snapshots --memory`, judged against [references/simulators.md](references/simulators.md); change nothing |
| `free` `free-space` `cleanup` | The session reclaim in *Freeing space in a session*: measure, ask, clear only what was picked |
| anything else | Treat it as intent, not a token. "docker is eating my disk" is a `12h` scoped to Docker; say which tier you chose and why |

Two things the argument controls that are easy to drop:

- **Pass the tier to the scripts.** `scripts/survey.sh --tier <t>` and
  `scripts/reclaim.sh --tier <t>`. Both default to `15m`, so an unpassed tier
  silently skips the expensive measurements and produces a confident, empty
  answer — the failure mode this skill exists to avoid.
- **`reclaim.sh` is dry-run unless given `--apply`.** Add it only for the bands
  the tier's autonomy actually permits, and never in `report` mode.

**Choosing the overdue tier when no argument is given:** read last-run times
from `scripts/install-agents.sh --status` (or the log mtimes in
`~/.claude/mac-doctor/logs/`), and run the *longest* cadence whose interval has
elapsed, since longer tiers include the shorter ones' work. With no history at
all, run `1h` — it is the widest band that still acts unprompted, so a first run
is useful without being a surprise.

## Modes at a glance

```
/mac-doctor:mac-doctor            # longest overdue tier
/mac-doctor:mac-doctor 15m|1h|12h|1d|7d
/mac-doctor:mac-doctor report     # measure and explain, change nothing
/mac-doctor:mac-doctor processes  # runaway/orphan lane only
/mac-doctor:mac-doctor --setup    # install the launchd agents
/mac-doctor:mac-doctor status     # what is scheduled, when each last ran, what it reclaimed
/mac-doctor:mac-doctor worktrees  # audit only
/mac-doctor:mac-doctor simulators # devices, runtimes, snapshot caches, booted memory
/mac-doctor:mac-doctor free       # measure, ask which items go, clear those, rescan
```

Run `scripts/survey.sh --tier <tier>` first in every mode. It measures disk, the
known reclaim targets, memory and swap, processes ranked by *sustained* CPU,
orphan families, listeners with peer counts, Docker, and simulators, and writes
JSON to a path it prints.
Read that rather than issuing the individual `du`/`ps`/`lsof` calls — it is one
pass, and several of these measurements are expensive enough to matter.

Sizing is deliberately bounded, and the bound is tier-gated: a full sizing pass
measured 526s, so a 15m cadence running it would overlap itself and thrash the
disk it exists to protect. Before totalling any sizes, check `sizes_totalable`
in the survey output — it is false whenever a measurement timed out or was
skipped, and a total built from partial data is how a 620 GB set once got
reported as 77 GB.

## The autonomy gradient

Each tier may do everything the shorter tiers may do, plus its own band. The
gradient exists because the cost of a wrong deletion does not scale with how
often you check — a 15-minute job that removes something irreplaceable is a
disaster, while a weekly proposal you read first is not.

| Tier | Band | Autonomy |
| --- | --- | --- |
| **15m** | Dead processes, exited containers, finished-run temp dirs | Acts silently |
| **1h** | Build output in repos with no active session; leaked browser trees | Acts silently |
| **12h** | Package-manager caches, dangling Docker images and build cache | Dry-run, then acts |
| **1d** | Unused Docker volumes, unavailable simulators, wallpaper caches of shut-down simulators, agent-CLI cache rotation | Dry-run, then acts |
| **7d** | Worktrees, node_modules in dormant repos, transcripts, simulator erases and runtimes, device support, Docker.raw | Proposes, waits |

Per-tier target lists, thresholds and reclaim commands are in
[references/tiers.md](references/tiers.md). Booted simulators sit outside every
band; [references/simulators.md](references/simulators.md) says why.

**Urgency raises frequency, never permission.** When free space is critical the
correct response is to run the longer tiers *sooner* and surface their
proposals, not to let a short tier delete things it normally would not. A
machine at 2% free is exactly when a mistaken deletion is least recoverable, so
the gate does not soften under pressure. Say plainly that the reclaimable space
is sitting behind an approval, and what it is.

## The verification gate

Nothing is deleted that has not passed the gate for its class. State which
checks you ran. Full per-target rules:
[references/reclaim.md](references/reclaim.md).

Two checks apply to every class, because agents and builds write while you
measure. Nothing inside was modified in the last 24 hours:
`find <path> -mmin -1440 -print -quit` prints nothing (a directory's own mtime
moves only when a top-level entry changes, so it misses a build writing deep
inside). And nothing inside is held open: `lsof +D <path>` prints nothing, and
a bound that fires before it finishes counts as held.

- **Regenerable** — the artifact can be rebuilt by a command that already exists
  in the repo or tool (`dist/`, `.next/`, DerivedData, package caches). Cheap to
  be wrong about; still confirm the generator exists.
- **Unreferenced** — nothing points at it and nothing is using it: an exited
  container, a Docker volume no container mounts, an orphan process family with
  no established connections and negligible cumulative CPU.
- **Irreplaceable-if-wrong** — worktrees, anything under a repo that is not
  build output, transcripts. These need the three-gate check below and, at 7d,
  a human.

Worktrees reclaim only when **registered** in `git worktree list`, clean per
`git status --porcelain`, fully merged into the default branch, and with no
process holding them as a cwd.

Registration is what makes the other checks possible, not what makes a worktree
unsafe. A worktree git no longer knows about has a `.git` link pointing at a
deleted admin directory, so `status` and `log` both fail and `worktree repair`
cannot re-attach it: nothing can be proven, so nothing is done. Those are
reported `unverifiable` for a human. `scripts/worktree-audit.sh` prints a
per-worktree verdict.

Processes get the connection and idleness checks in
[references/processes.md](references/processes.md) — the CPU/memory/orphan lane,
absorbed from the former `process-hygiene` skill.

`scripts/runaway.sh` runs that lane unattended in the 15m band, and its gate is
narrower than the manual one because nobody is reading the result. Nothing is
signalled on first sight: one `ps` sample cannot tell a spin loop from a build,
so a process must be seen runaway on three separate runs spanning at least half
an hour, tracked in `~/.claude/mac-doctor/watchlist.tsv`. Sustained CPU and
leaked automation browser trees are reaped; idle orphan families are reported and
left alone. Booted simulators are excluded outright: each runs about 250
processes under a `launchd_sim` parented to launchd, so all of them look
orphaned. A runner that spawns deliberate load can declare it under
`~/.claude/mac-doctor/instruments/` with an expiry, which is the only thing that
distinguishes a live instrument from a leak — see `references/processes.md`.

## What is never touched

Live connections, whatever their appearance. Root-owned system daemons — report
them with the command and let the user run it, since most need sudo and launchd
restarts them anyway. Running containers and the volumes they mount. Interactive
sessions (`S+` with a controlling TTY). The user's own browser, as opposed to
automation-spawned trees. Booted simulators, and the files of a running Xcode or
Simulator app: ask the user to quit them rather than killing them. A temp folder
holding a git repository with uncommitted changes or unpushed commits; unattended
runs keep any temp folder that holds a repository at all, since checking it
needs judgement. Anything under a path the user has listed in
`~/.claude/mac-doctor/protected` (one glob per line).

`git worktree prune` deregisters worktrees without deleting their directories,
which is how a machine ends up with directories that `git worktree list` denies
exist. Treat "unregistered" as one signal of three, never as proof of
abandonment.

## Freeing space in a session

Use this when someone in a session asks to free space, clean up, or see what is
eating the disk. It is read-only until they pick what goes. Their pick is the
approval the 7d band waits for, and it does not loosen any gate.

1. **Measure.** `df -h /System/Volumes/Data`, `scripts/survey.sh --tier 7d`,
   `scripts/simulators.py --markdown --snapshots --memory`,
   `scripts/worktree-audit.sh`, and in each code folder the build output and
   dependency folders in references/reclaim.md (*Build output in repos*). When
   you do not know where the code lives, ask once, in one short message. Say how
   much of `df`'s used space the scan did not account for: without Full Disk
   Access, macOS hides Photos, Mail, Messages and some app folders from it.
2. **Report three groups, biggest item first**, each item with its size, why it
   is in that group, and the command that would clear it. **Clear freely**:
   rebuilt or re-downloaded on demand, such as DerivedData, stale build folders,
   caches of apps that are not running, devices whose runtime is gone, and
   wallpaper caches of shut-down simulators. **Check first**: costs something to
   lose, such as simulators holding app data, runtimes, device support for
   versions the user's devices still run, archives, dependencies without a
   lockfile, worktrees with uncommitted changes, and Chrome's on-device model.
   **Leave alone**: booted simulators, anything modified in the last day or held
   open, caches of running apps, and references/reclaim.md's *Things that look
   reclaimable and are not*. Call every total an upper bound, since an APFS
   clone counts in full in each place it appears.
3. **Ask which items to clear**, in one `AskUserQuestion` call with
   `multiSelect` and one question per group holding up to four of its largest
   items, then stop and wait.
4. **On the answer, rescan each chosen item immediately before deleting it** and
   re-run its gate; skip and report anything that now fails. Ask the user to
   quit Xcode and Simulator before clearing their files. Use the tool's own
   command where one exists: `npm cache clean --force`, `pnpm store prune`,
   `xcrun simctl delete <udid>` (never `delete unavailable`, which also takes
   devices whose runtime is only briefly unmatched).
5. **Scan again a few minutes later.** APFS reports freed space late, so a `df`
   straight after deleting undercounts. Report freed space from that second
   scan, say what has grown back since, and run `git status` in every repository
   you deleted from: no tracked file may show as deleted.
6. **Offer prevention once**, from [references/prevention.md](references/prevention.md).

## Keep it from coming back

Most of what a reclaim finds was made by a habit: a build folder per checkout
path, a new simulator per task, a worktree nobody removed. After a session
reclaim, offer the rules in [references/prevention.md](references/prevention.md)
as one multiSelect question, and write the picked ones into the named projects'
`AGENTS.md` or `CLAUDE.md`.

## Recording findings

Every run appends one record to `~/.claude/mac-doctor/ledger.jsonl` and writes a
readable report to `~/.claude/mac-doctor/findings/<timestamp>.md`. Schema and the
stable `id` rules are in [references/ledger.md](references/ledger.md).

Findings need consistent IDs or recurrence detection cannot work — the same leak
recorded two ways reads as two unrelated events. Record what was **kept** as
carefully as what was reclaimed: a target skipped across thirty runs while always
idle is itself a finding, and only the kept entries make that visible.

Record bytes reclaimed per target. Over weeks this is what tells you which
source is actually growing, as opposed to which one is merely large.

## Scheduling

`scripts/install-agents.sh` writes and loads five launchd agents under
`~/Library/LaunchAgents/gg.rhodes.mac-doctor.<tier>.plist`, logging to
`~/.claude/mac-doctor/logs/`. `--uninstall` removes them.

The 15m and 1h agents run the shell path only, which needs no model and no API
spend. The 12h, 1d and 7d agents can open a Claude session for the judgement
calls; see [references/scheduling.md](references/scheduling.md) for that wiring,
the `StartInterval` values, and how to check an agent is actually firing.

## Reporting

Lead with what changed: bytes reclaimed by target, free space before and after,
what was kept and why, and anything waiting on the user. Include the numbers —
"freed 38G, now 151Gi free (was 113Gi)" is the sentence someone wants.

Keep the report proportionate to what was found. A clean 15m tick is one line.
Do not pad a quiet run; the point of a frequent tier is that it
is usually boring.

When a 7d proposal is ready, present it with `AskUserQuestion` — the reclaim
grouped by target with sizes, recommendation first — rather than as prose the
user has to reply to in sentences.

## Scope

Deliver the tier that was asked for. Investigate a cause when a finding recurs
across runs or the user asks; otherwise record the observation and move on
rather than opening a root-cause investigation inside a routine tick.

Do the survey and verification directly — it is a handful of tool calls and the
evidence needs to stay in one place. Delegate to at most one subagent, and only
to investigate a recurring cause across many repositories.
