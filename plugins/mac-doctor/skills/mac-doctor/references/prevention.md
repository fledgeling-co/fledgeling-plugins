# Keep it from coming back

Offer these once, at the end of a session reclaim, as one `AskUserQuestion`
(multiSelect, one option per rule). Write a rule into a project's `AGENTS.md`
or `CLAUDE.md` only for the projects and rules the user picks, because those
files steer every other agent working in that repo. The rules come from the
disk-space guide supplied on 29 Nov 2026 and from sim-guard
(<https://github.com/annayal-consumerxai/sim-guard>); `simulators.md` has the
measurements behind them.

## The rules

1. **One build folder per project, inside it and git-ignored.** Build with
   `xcodebuild … -derivedDataPath DerivedData.noindex` and add
   `DerivedData.noindex/` to `.gitignore`. The `.noindex` suffix keeps
   Spotlight from indexing it. Xcode's shared DerivedData names each folder
   after the checkout path, so every worktree gets its own copy that outlives the
   worktree: measured on 29 Nov 2026, 342 folders, 261 of them for one project.
   Inside the checkout, the build output goes when `git worktree remove` takes
   the worktree.
2. **One named simulator per project**, on the newest iOS runtime, reused
   across tasks, shut down after each one, and erased rather than replaced when
   a task needs it empty of apps and data. Clear its wallpaper snapshot cache while it is shut
   down (`simulators.md`).
3. **A pool and a cap when two or more agents test at once.** sim-guard's
   `sim-guard.sh preflight`, `acquire` and `release <udid>` keep agents to a
   pool of 2 reused devices: `preflight` exits 1 at 2 booted or under 25% free
   memory, and `release` uninstalls user apps, resets the keychain and shuts the
   device down. It needs simslim (`brew install mobai-app/tap/simslim`), and
   `release` wipes the user apps on that device, so never point it at a device
   the user drives by hand. Recommend it when `simulators:booted` recurs in the
   ledger.
4. **Delete what a task made when the task ends**: temporary simulators, build
   folders and worktrees. Remove a worktree with `git worktree remove` in the
   same turn its branch merges.
5. **A weekly check.** With the agents installed, the 7d tier is that check, and
   the ledger is the comparison with last week. Without them, offer
   `/mac-doctor:mac-doctor install`.

## The block to add

Replace `Lantern` with the project's name and the UDID (the simulator's unique
identifier, from `xcrun simctl list devices`) with its device's, then
add only the lines for the rules the user picked:

<example>
```markdown
## Disk and simulators

- Build with `xcodebuild … -derivedDataPath DerivedData.noindex`; the folder is git-ignored.
- Test on the simulator named `Lantern iPhone` (UDID 1F2E3D4C-0000-4000-8000-00000000A11E).
  Boot it, use it, shut it down when the task ends. Erase it for a clean state; never create
  another simulator for a task.
- When several agents test in parallel, get a device from `sim-guard.sh acquire` and
  return it with `sim-guard.sh release <udid>`; when `sim-guard.sh preflight` exits 1, wait.
- Delete any simulator, build folder or worktree you created when your task ends.
```
</example>
