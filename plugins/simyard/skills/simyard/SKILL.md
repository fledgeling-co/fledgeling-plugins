---
name: simyard
description: >-
  Keep every agent on a Mac to one shared pool of at most 8 iOS simulators: lease a device before building or testing (through the simyard MCP server's queue when it is available, which grants time-boxed turns and tells you when it is yours), pass its UDID everywhere, release it when the task ends, and never boot, create or clone a simulator outside the pool. Use whenever work on an iPhone or iPad app will build to, boot, install on, run on, tap through, record or screenshot a simulator — xcodebuild, xcrun simctl, the Xcode MCP server (xcrun mcpbridge), XcodeBuildMCP, RocketSim, Maestro or UI tests — and when several agents test iOS apps in parallel, when simulators are eating disk or memory, when a Mac running iOS work is hot or slow, or when setting up a Mac or a project so coding agents can use Xcode and the simulator. Not for physical devices, and not for whole-disk cleanup beyond simulators (use mac-doctor:mac-doctor).
---

# simyard

A shared pool of at most 8 simulators for every agent on this Mac. An agent
leases a device, builds and tests on it, and releases it; nobody creates a
simulator for a task, and nobody touches a device someone else is using.

The reason is measured. On the reference Mac on 29 Nov 2026, agents had left
42 simulators holding 172 GB of device data, and 5 booted devices used 8.6 to
11.3 GB of memory each. sim-guard measured a stock device idling at about
3.5 GB and 130 processes on an M5 Pro. The count drives both numbers, so the
pool caps the count: 8 devices on the Mac, and so at most 8 running at once.

The pool, the preflight and the wipe-on-release come from sim-guard
(<https://github.com/annayal-consumerxai/sim-guard>, MIT), with its limit raised
from 2 to 8 and leases added so two agents never share a device. The disk rules
come from a disk-space guide for iOS developers, and the Xcode access steps from
Apple's documentation. `references/evidence.md` traces each rule to its source.

## Use the queue when it is there

The simyard MCP server (<https://github.com/fledgeling-co/simyard-mcp>) runs the same
pool as a queue, and when its tools are available, get your simulator from it rather
than from the script. It is the better path once several agents test at once: it
holds a line for up to 32 waiting agents, grants each turn for the minutes asked for,
tells a waiting agent the moment its turn comes, and hands a device on when a turn
runs out. Through an MCP router its tools appear as `simyard__request_simulator` and
so on; registered directly, as `request_simulator`. It shares the pool file and the
leases with the script, so the two never hand out the same device.

1. **Ask for the time you need.** `request_simulator(agent, minutes, device)`, with a
   stable `agent` name (your worktree or session) and an honest estimate: 20 minutes
   for a build and a test run, longer for a UI walkthrough. One simulator per agent;
   asking again returns the request you already have.
2. **If you are queued, check in before the TTL.** Call `wait_for_simulator(request_id)`,
   which holds the call open up to 45 s and returns as soon as it is your turn, and
   call it again while the answer is still `queued`. A request that is not checked
   in on before its `expires_at` is dropped. `cancel_request` if you stop needing it.
3. **Extend before your time runs out.** `extend_lease(lease_id, minutes)` before
   `lease_expires_at`. When the time is up and another agent is waiting, your turn
   ends: the simulator is wiped and handed on, and your next call says
   `turn_over`. Stop using that UDID when it does.
4. **Release as soon as you are done for now.** `release_simulator(lease_id)` wipes
   and hands it on. Don't hold a simulator while you read code or wait on review;
   ask again when you next need one.

`queue_status` shows every device, its holder and time left, and the whole queue.
`init_pool` makes the pool if it is missing. Use the script below for everything
the server does not do (`retire`, `tidy`, `status --memory`), and for leasing when
the server is not available.

## The script

`scripts/simyard.py`, in this skill's directory. Every command prints what it
did; `status --json` is the machine-readable view.

| Command | What it does |
| --- | --- |
| `init [--spec iphone:6,ipad:2]` | Creates the pool (8 devices at most) and writes `~/.config/simyard/pool.json`. Adopts existing pool devices, so running it again changes nothing. |
| `status [--json] [--memory]` | Pool devices with state and lease, booted devices outside the pool, and how much sits outside it. `--memory` adds each booted device's footprint (about 3.5 s per device). |
| `preflight` | Exit 1 when 8 devices are booted (pool or not) or free memory is under 25%. |
| `acquire [--kind iphone\|ipad\|<type>]` | Leases a shut-down pool device, boots it, prints `ACQUIRED <udid> <name>`. The same owner asking again gets the same device back. |
| `release <udid> [--keep-apps]` | Uninstalls user apps, resets the keychain, shuts the device down, clears its wallpaper snapshot cache, drops the lease. |
| `retire [--code DIR] [--apply]` | Lists shut-down devices outside the pool, unused for a day and not named by anything that boots a simulator in the code folders (launch scripts, build and CI config, schemes, `package.json`, `scripts/` folders, `AGENTS.md`/`CLAUDE.md`/`GEMINI.md`); deletes them only with `--apply`. Uses ripgrep when installed. |
| `tidy [--apply]` | Lists devices whose runtime is gone and wallpaper caches on shut-down devices unused for a day; clears them only with `--apply`. |

Settings are environment variables: `SIMYARD_CAP` (8), `SIMYARD_MIN_FREE_PCT`
(25), `SIMYARD_LEASE_HOURS` (12), `SIMYARD_OWNER` (default: the git top level,
else the working directory), `SIMSLIM_EXCEPT` (`store,web`).

## First time on a Mac

1. Run `simyard.py status`. If it says there is no pool, run `simyard.py init`.
   The default pool is 6 of the newest "iPhone NN Pro" and 2 of the newest
   "iPad Pro 11-inch", each on the newest installed runtime that supports it.
   A project that needs another type names it, keeping the total at 8 or fewer:
   `init --spec "iphone:5,ipad:2,iPhone Duo:1"`.
2. If `simslim` is installed, `init` slims each device with
   `simslim on <udid> --except store,web --preserve-boot-state`, which keeps
   StoreKit, push and universal links working. If it is not, `init` says so and
   names the install (`brew install mobai-app/tap/simslim`). Installing a
   third-party tap is the user's call; mention it once and carry on without it.
3. Run `simyard.py retire --code <each code folder>` and show the user the list.
   The pool is meant to be the only simulators on the Mac, so the rest go, but
   deleting a device destroys its apps and data. Run `--apply` only after the
   user says yes, and only for what they agreed to.
4. Offer the project block in `references/xcode-agents.md` (*The block for a
   project*) for each iOS project's `AGENTS.md` or `CLAUDE.md`, so every agent
   in that repo follows the pool.

## Every task that touches a simulator

With the MCP server, steps 1 and 2 are `request_simulator` and `wait_for_simulator`,
and step 5 is `release_simulator`; the rest holds as written.

1. **Preflight.** `simyard.py preflight` before building to or booting anything.
   On exit 1, boot nothing: reuse the device you already hold, wait, or ask the
   user. A ninth simulator is what this skill exists to prevent.
2. **Acquire, and use that UDID everywhere.** `simyard.py acquire` (add
   `--kind ipad` for iPad work). Pass the printed UDID to every tool:
   - `xcodebuild … -destination 'id=<udid>' -derivedDataPath DerivedData.noindex`
   - `xcrun simctl install <udid> <App.app>`, then `xcrun simctl launch <udid> <bundle id>`
   - the Xcode MCP server's run destination, XcodeBuildMCP's simulator argument
   - `rocketsim <command> --udid <udid>` (RocketSim picks the single booted
     simulator on its own and needs `--udid` once several are booted)

   Never `xcrun simctl create`, clone, or boot a device outside the pool for a
   task: each one costs 2 to 12 GB of disk that nobody comes back for.
3. **One agent per device.** The lease enforces it: `acquire` never hands out a
   booted or leased device, and `release` refuses a device another owner holds.
   Agents sharing one checkout share an owner label, so give each its own with
   `SIMYARD_OWNER=<agent name>`.
4. **Build into the project.** `-derivedDataPath DerivedData.noindex`, with
   `DerivedData.noindex/` in `.gitignore`. Xcode's shared DerivedData names a
   folder per checkout path, so each worktree builds its own copy and nothing
   removes it: 342 folders on the reference Mac, 261 for one project. The
   `.noindex` suffix keeps Spotlight out.
5. **Release when the task ends**, including when it fails: `simyard.py release
   <udid>`. Pass `--keep-apps` only when the user wants to keep using the app.
   Release rather than erase a pool device: erasing can drop a simslim profile
   (sim-guard), and it throws away the roughly 1.6 GB of Siri, language and
   search assets that download again within minutes of the next boot.

## Driving the app

Use RocketSim for reading the screen and acting on it: tapping, typing,
swiping, accessibility snapshots, screenshots and video. RocketSim ships its own
version-matched skill, `rocketsim`, inside the app; when it is not available,
RocketSim's `rocketsim-setup` bridge finds it. Follow that skill for the
commands rather than guessing them, and pass `--udid`. RocketSim does not build,
install or launch apps from source, so those steps stay with `xcodebuild`,
`simctl` or the Xcode MCP server.

## Xcode for agents

`references/xcode-agents.md` covers both directions from Apple's documentation:
giving an external agent such as Claude Code or Codex access to Xcode through
`xcrun mcpbridge`, and configuring the agents that run inside Xcode, including
allowing `simyard.py` as a command and installing this skill for them. Read it
when an agent cannot reach Xcode, or when setting up a Mac or a project.

## Orchestrators

A conductor running several iOS lanes runs `simyard.py status` between waves,
starts at most as many simulator lanes as `preflight` allows, and holds the next
wave while it exits 1. Each lane acquires and releases its own device; the
conductor never hands one device to two lanes. That gives the "watch memory and
free simulators" behaviour without an always-on monitor.

## Never

- **Touch a booted device outside the pool, or one another owner holds.** A
  simulator carries no owner tag (sim-guard), so a device that looks forgotten
  cannot be told apart from one a UI test is driving. `status` prints the
  shutdown command for the user; run it only on their say-so.
- **Run `xcrun simctl delete unavailable`.** "Unavailable" can be temporary: on
  29 Nov 2026 an installed iOS 27.1 image was re-registered and unmounted, its
  16 devices read "runtime profile not found", and the blanket command would
  have destroyed all 16. `tidy` deletes only devices with no image for their
  runtime, by UDID.
- **Delete anything without `--apply`, or apply `retire` without the user's
  yes.** Both commands rescan right before deleting, because agents keep booting
  devices while you talk.
- **Strip a device's `data/private/var/MobileAsset`.** It downloads again.

For disk beyond simulators (caches, worktrees, Docker, transcripts) route to
`mac-doctor:mac-doctor`, which reads the same measurements across the whole Mac.

## Reporting

Report the UDID and name you acquired, what release did, and for `retire` or
`tidy` the count and gigabytes with the list. A clean acquire-build-release run
is three lines.
