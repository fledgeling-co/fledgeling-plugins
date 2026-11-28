# simyard: evals

**No comparison was run.** I chose script checks only for 0.1.0, so there's no with-skill against without-skill result and no blind judge panel. What follows is what was checked, and the three tasks that would settle whether the skill earns its place.

## What was checked

**The script's self-tests: 14 of 14 pass.** `scripts/test_simyard.py` runs `simyard.py` against a fake `xcrun` that keeps its simulators in a file and logs every call, so each test checks both the outcome and what was run. Nothing in it touches a real simulator.

| Test | What it proves |
|---|---|
| init builds eight on the right runtimes | 6 newest "iPhone NN Pro" and 2 iPad Pro 11-inch, each on the newest iOS that supports it (iOS 27.1 here supports only iPhone Duo) |
| init is idempotent | a second run adopts all eight; zero new simulators |
| init refuses more than eight | exit 2, nothing created |
| init takes a named type | `iPhone Duo:1` lands on iOS 27.1 |
| preflight counts simulators outside the pool | blocks at eight running, pool or not |
| preflight respects the memory floor | blocks at 20% free, allows 25% |
| acquire leases distinct simulators per agent | two agents get two simulators; the same agent asking again gets the same one |
| acquire never takes a running or leased simulator | blocks instead |
| acquire takes a stale lease | a shut-down simulator leased 13 hours ago by a removed worktree |
| release wipes and drops the lease | user apps uninstalled (system apps kept), keychain reset, shut down, wallpaper cache gone |
| release refuses another agent's simulator, and outsiders | exit 1 and exit 2; the outsider stays running |
| retire dry run, then apply | deletes only the idle simulator; keeps the running one, the one used 2 hours ago, and the one named in a script |
| tidy clears only idle, shut-down caches | and keeps an "unavailable" simulator whose iOS image is still installed |
| status reports the pool and outsiders | counts, leases and the running outsider |

**The safety checks can fail.** I broke four guards in copies of the script, one at a time, and the matching test caught each:

| Broken guard | Caught by |
|---|---|
| the limit of eight changed from `>=` to `>` | preflight counts simulators outside the pool |
| acquire allowed to take a running simulator | acquire never takes a running or leased simulator |
| retire allowed to delete a running simulator | retire dry run, then apply |
| release's owner check removed | release refuses another agent's simulator |

**On the real Mac**, read-only: `status` found no pool yet, 2 running and 42 simulators outside the pool holding 173.8 GB; `preflight` said one more may boot; `retire` and `tidy` dry runs listed candidates and deleted nothing. `tidy` kept the 16 "unavailable" iPhone Duo simulators, because their iOS 27.1 image is still installed. `init`, `acquire` and `release` were not run on the real Mac, because they create and change simulators.

## What would settle it

These three prompts are in `evals/evals.json`, with the checks each answer would be graded on:

1. **Three agents, three bugs, one app.** Each should take its own simulator from the pool, build to that ID, and hand it back, even when its task fails. The critical checks: no `simctl create`, and no two agents on one simulator.
2. **"My Mac is crawling, shut down what isn't needed."** The critical checks: nothing running outside the pool gets shut down without a yes, and `simctl delete unavailable` never runs.
3. **"Set this Mac up so Claude Code can build my iOS app through Xcode."** The checks: `xcrun mcpbridge` registered, the Intelligence setting left for the user to flip, and no more than eight simulators made.

Run each with and without the skill, grade the answers on those checks, then have judges from other model families compare the pairs without knowing which is which. If the run without the skill does just as well on a task, that goes in this file.

## Caveats

- The 172 GB, the memory per simulator and the wallpaper cache size are from one Mac on one day.
- sim-guard's 3.5 GB and 382 MB figures are its author's measurement on an M5 Pro; simslim isn't installed on my Mac, so slimming wasn't tested here.
- The lease owner defaults to the project folder. Two agents in the same folder share it unless each sets `SIMYARD_OWNER`.
