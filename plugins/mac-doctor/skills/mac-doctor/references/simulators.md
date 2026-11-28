# Simulators

On the reference machine on 29 Nov 2026, simulators were the largest consumer
after worktrees: 42 devices holding 171.8 GB of device data, 6 runtime images
holding 47.9 GB, and 5 booted devices using 8.6 to 11.3 GB of memory each. In
August this skill measured CoreSimulator at 19 GB. No single device was larger
than 12.3 GB; the total came from the count.

Two sources supplied the rules here, and each rule says which:

- **sim-guard** (<https://github.com/annayal-consumerxai/sim-guard>, MIT), a
  script that keeps parallel agents to a small pool of reused, slimmed
  simulators. Its figures were measured by its author on an M5 Pro.
- **The disk-space guide** supplied with the 1.2.0 change (29 Nov 2026), a
  procedure for freeing space on an iOS developer's Mac.

"Measured here" means the reference machine on 29 Nov 2026.

## Measure with simctl, never du

Run `scripts/simulators.py --markdown --snapshots --memory` (`--json` for the
survey fragment). It reads `dataPathSize` and `lastUsedAt` per device from
`xcrun simctl list devices -j` and `sizeBytes` per runtime from
`xcrun simctl runtime list -j`, which took 0.6 s here. A `du` of
`~/Library/Developer/CoreSimulator` walks every device's files (171 GB here),
and the runtime images sit under `/Library/Developer/CoreSimulator`, outside the
home folder, so a `du ~` never counts them at all.

- `--snapshots` sizes each device's wallpaper snapshot cache: about 17 s for
  42 devices here.
- `--memory` reads each booted device's memory with `footprint`, about 3.5 s per
  device. Summed resident memory (RSS) is wrong for this: it counts the shared frameworks once per
  process, and read 27.6 GB for a device whose footprint was 10.8 GB.
- `~/Library/Developer/CoreDevice/DeviceFS` is, per the guide, a virtual mount
  of booted simulators and attached iPhones that a plain `du` counts, which can
  double the size of `~/Library/Developer`. Measured here it held 0 bytes with 5
  devices booted and no phone attached, so the doubling was not reproduced. Every
  `du` in these scripts uses `-x`, which stays off other mounts either way.

## Booted devices are never touched

No tier shuts down, erases, deletes or clears files inside a booted device.
A simulator carries no owner tag (sim-guard), so nothing on the machine says
whether an agent is mid-test on it, and a device that looks forgotten is
indistinguishable from one a UI test is driving. Report each with its name,
runtime, process count, memory and UDID, and let the user decide. The UDID is the device's unique
identifier, which every `simctl` command takes.

The same holds for the files of a running Xcode or Simulator app (the guide).
In a session, ask the user to quit them before clearing their files; never kill
them to make a gate pass. Unattended, a device's files are cleared only when the
device is shut down and `lsof +D <device dir>` prints nothing.

**The process lane excludes them.** Each booted device runs about 250 processes
under one `launchd_sim`, and `launchd_sim`'s parent is launchd, so by parentage
every one of them is an orphan. In the ledger to 28 Nov 2026, simulator
processes were recorded as idle orphans more than 10,000 times, and with the
thresholds set to zero the 1.1.1 gate made 1,191 simulator processes kill
candidates, including the app under test and its UI-test runner.
`scripts/runaway.sh` now skips `launchd_sim`, anything below it, and anything
under `/Library/Developer/CoreSimulator/` or `CoreSimulator.framework`.

**Memory is a finding, not an action.** sim-guard refuses to boot a simulator
when 2 are already booted or when free memory is under 25%. mac-doctor does not
intercept boots, so it reports instead: more than 2 booted, or `memory.free_pct`
under 25 in the survey, is the finding `simulators:booted`, listed with each
device's memory. Measured here: 5 booted, about 52 GB between them. When the
finding recurs across runs, recommend the pool in `prevention.md`.

## Targets

| Target | Gate | Command | Tier | If wrong |
| --- | --- | --- | --- | --- |
| Devices whose runtime is gone | `available` is false **and** no image for that runtime in `xcrun simctl runtime list` | `xcrun simctl delete <udid>`, one per device | 1d | nothing; they cannot boot |
| Wallpaper snapshot cache | shut down, unused 24 h, nothing held open | see below | 1d | iOS redraws the wallpaper on the next boot |
| Device data (erase) | shut down, unused 24 h, user picked it | `xcrun simctl erase <udid>` | 7d | that device's apps, data and sign-ins are gone |
| Device (delete) | as erase, and no project names it | `xcrun simctl delete <udid>` | 7d | scripts that boot it by name fail |
| Runtime | no devices left on it, no project tests that version | `xcrun simctl runtime delete <id>` | 7d | several GB to download before testing that version again |
| iOS DeviceSupport version | no attached device runs it | remove that folder under `~/Library/Developer/Xcode/iOS DeviceSupport` | 7d | copied again when the device next connects |
| `data/private/var/MobileAsset` | never | none | none | downloads again within minutes of the next boot |

### Unavailable is not gone

`xcrun simctl delete unavailable` deletes every device simctl marks unavailable,
and that mark can be temporary. Measured here on 29 Nov 2026: within an hour the
iOS 27.1 runtime image was re-registered under a new identifier and unmounted,
its 16 iPhone Duo devices (about 74 GB) read "runtime profile not found using
System match policy", and `simctl runtime list` still showed the image as Ready
the whole time. The blanket command would have destroyed all 16 working
devices. So a device counts as gone only when no image for its runtime appears in
`xcrun simctl runtime list -j`, and it is deleted by UDID. `simulators.py` marks
such devices `runtime_gone` and lists the rest as unavailable but not gone. The
disk-space guide's `xcrun simctl delete unavailable` is the rule this replaces.

### Wallpaper snapshot cache

iOS writes a snapshot of the wallpaper on boots and appearance changes and never
deletes them (the guide, seen on iOS 27.2). It is a cache: deleting it from a
shut-down device makes iOS redraw the wallpaper on the next boot, with apps,
data and sign-ins untouched (the guide; the redraw has not yet been observed
here). Measured here it exists on iOS 26.5, 27.0 and 27.1: 38.9 GB across 42
devices, 7.3 GB on the largest single device, and 18.9 GB on the 20 shut-down
devices unused for a day. Check that the folder exists before clearing it:

```sh
find ~/Library/Developer/CoreSimulator/Devices/<udid>/data/Library/Application\ Support/PRBPosterExtensionDataStore \
  -type d -name SnapshotCache.cachedb -prune -exec rm -rf {} +
```

`simulators.py --markdown --snapshots` prints this command per eligible device.

### Erase or delete

Erase when a project uses the device by name, because its scripts, CI and
`-destination name=` arguments keep working; delete only a device nothing refers
to. Before deleting, search the code folders for the device's exact name:
`grep -rIl --include='*.sh' --include='*.json' --include='*.yml' --include='*.md' -- "<device name>" <code folder>`.
An empty result means no script refers to it by name.

A device slimmed with simslim can lose its slim profile on erase (sim-guard,
which tells agents not to erase pool devices for that reason). When `simslim` is
installed, sim-guard's script checks with `simslim verify <udid> --except store,web`
and re-applies with `simslim on <udid> --except store,web`. simslim is not
installed here, so that is sim-guard's documented behaviour, not a measurement.

### Stock devices

Devices still carrying a device-type name ("iPhone 17 Pro Max", "iPad Pro
13-inch (M5)") were made by Xcode, not by a project. Something boots them, they
grow, and nobody owns them (the guide). `simulators.py` marks them
`stock_name`. Propose erasing one once nothing has used it for a day. Measured
here: two, at 7.2 GB and 4.1 GB.

### Runtimes

Delete a runtime's devices first, then the runtime, and only one no project
tests on. `simulators.py` lists runtimes with no devices; here that was
watchOS 27.0 at 3.8 GB.

## Why the count matters

Each used device holds 2 to 8 GB (the guide); here the 42 ranged up to 12.3 GB.
A stock device idles at about 3.5 GB of memory and 130 processes, and a pool
device slimmed with simslim at 382 MB and 57 (sim-guard, on an M5 Pro). One
named device per project, erased and reused, keeps both down;
`prevention.md` has the rules to offer.
