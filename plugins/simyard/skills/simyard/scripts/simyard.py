#!/usr/bin/env python3
"""simyard: a shared pool of at most 8 iOS simulators for every agent on this Mac.

  simyard.py init [--spec iphone:6,ipad:2] [--runtime ID]   create the pool, write the pool file
  simyard.py status [--json] [--memory]                      pool, leases, booted devices, everything else
  simyard.py preflight                                       exit 1 when booting one more would break a limit
  simyard.py acquire [--kind iphone|ipad|NAME] [--owner L]   lease and boot a pool device; prints ACQUIRED <udid>
  simyard.py release UDID [--keep-apps] [--force]            wipe user apps and keychain, shut down, drop the lease
  simyard.py retire [--apply] [--code DIR ...]               delete shut-down devices outside the pool (dry run by default)
  simyard.py tidy [--apply]                                  delete unavailable devices, clear wallpaper snapshot caches

The design is sim-guard's (github.com/annayal-consumerxai/sim-guard, MIT): a fixed
pool that agents borrow instead of creating a simulator per task, a preflight that
refuses to boot past a limit, and a release that wipes and shuts down. simyard
raises the limit from 2 to 8, makes 8 the size of the pool as well as the number
running at once, adds leases so two agents never share a device, and adds the
disk rules from the disk-space guide: wallpaper snapshot caches, retiring devices
outside the pool, and never touching a booted device.

Settings (environment):
  SIMYARD_HOME          pool file and leases (default ~/.config/simyard)
  SIMYARD_CAP           pool size and booted limit (default 8)
  SIMYARD_MIN_FREE_PCT  refuse to boot under this % of free memory (default 25)
  SIMYARD_LEASE_HOURS   a lease on a shut-down device older than this is stale (default 12)
  SIMYARD_OWNER         lease owner label (default: the git top level, else the cwd)
  SIMSLIM_EXCEPT        simslim categories kept on (default store,web)

Nothing here deletes, erases or shuts down a device that is booted and outside
the pool, and nothing deletes without --apply.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser(os.environ.get("SIMYARD_HOME", "~/.config/simyard"))
POOL_FILE = os.path.join(HOME, "pool.json")
LEASES = os.path.join(HOME, "leases")
CAP = int(os.environ.get("SIMYARD_CAP", "8"))
MIN_FREE = int(os.environ.get("SIMYARD_MIN_FREE_PCT", "25"))
LEASE_HOURS = float(os.environ.get("SIMYARD_LEASE_HOURS", "12"))
EXCEPT = os.environ.get("SIMSLIM_EXCEPT", "store,web")
XCRUN = os.environ.get("SIMYARD_XCRUN", "xcrun")
SIMSLIM = os.environ.get("SIMYARD_SIMSLIM") or shutil.which("simslim")
MEMORY_CMD = os.environ.get("SIMYARD_MEMORY_CMD", "memory_pressure -Q").split()
DEVICES_DIR = os.path.expanduser(os.environ.get(
    "SIMYARD_DEVICES_DIR", "~/Library/Developer/CoreSimulator/Devices"))
POSTER_STORE = os.path.join("data", "Library", "Application Support", "PRBPosterExtensionDataStore")
DAY = 86400
DEFAULT_SPEC = "iphone:6,ipad:2"


# ---- plumbing ---------------------------------------------------------------

def run(args, timeout=120, check=True):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError("%s: %s" % (" ".join(args[:4]), (p.stderr or p.stdout).strip()[:300]))
    return p


def simctl(*args, timeout=120, check=True):
    return run([XCRUN, "simctl"] + list(args), timeout=timeout, check=check)


def simctl_json(*args):
    return json.loads(simctl(*(list(args) + ["-j"])).stdout)


def say(msg):
    print(msg, flush=True)


def die(msg, code=1):
    print(msg, file=sys.stderr, flush=True)
    sys.exit(code)


def parse_ts(value):
    if not value or value == "never":
        return None
    try:
        return time.mktime(time.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except ValueError:
        return None


def devices():
    """Every device simctl knows, flattened, with its runtime identifier attached."""
    out = []
    for rt, devs in simctl_json("list", "devices")["devices"].items():
        for d in devs:
            d = dict(d)
            d["runtime"] = rt
            out.append(d)
    return out


def idle_days(d, now=None):
    last = parse_ts(d.get("lastUsedAt"))
    return None if last is None else ((now or time.time()) - last) / DAY


def host_free_pct():
    try:
        out = run(MEMORY_CMD, timeout=15, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"free percentage:\s*(\d+)%", out)
    return int(m.group(1)) if m else None


def owner_label():
    if os.environ.get("SIMYARD_OWNER"):
        return os.environ["SIMYARD_OWNER"]
    try:
        top = run(["git", "rev-parse", "--show-toplevel"], timeout=10, check=False).stdout.strip()
    except OSError:
        top = ""
    return top or os.getcwd()


def load_pool():
    try:
        with open(POOL_FILE) as f:
            return json.load(f)["devices"]
    except (OSError, ValueError, KeyError):
        return []


def save_pool(pool):
    os.makedirs(HOME, exist_ok=True)
    tmp = POOL_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"cap": CAP, "devices": pool}, f, indent=2)
    os.replace(tmp, POOL_FILE)


def lease_of(udid):
    try:
        with open(os.path.join(LEASES, udid, "lease.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def take_lease(udid, owner):
    """mkdir is atomic, so two agents racing for one device cannot both win."""
    os.makedirs(LEASES, exist_ok=True)
    path = os.path.join(LEASES, udid)
    try:
        os.mkdir(path)
    except FileExistsError:
        return False
    with open(os.path.join(path, "lease.json"), "w") as f:
        json.dump({"owner": owner, "since": time.time(), "pid": os.getppid()}, f)
    return True


def drop_lease(udid):
    shutil.rmtree(os.path.join(LEASES, udid), ignore_errors=True)


def lease_is_stale(lease, state):
    """Only a shut-down device's lease can go stale. A booted one is in use, whoever holds it."""
    if lease is None or state != "Shutdown":
        return False
    age_h = (time.time() - lease.get("since", 0)) / 3600
    gone = lease.get("owner", "").startswith("/") and not os.path.exists(lease["owner"])
    return age_h >= LEASE_HOURS or gone


def snapshot_dirs(udid):
    store = os.path.join(DEVICES_DIR, udid, POSTER_STORE)
    found = []
    if os.path.isdir(store):
        for dirpath, dirnames, _ in os.walk(store):
            if os.path.basename(dirpath) == "SnapshotCache.cachedb":
                found.append(dirpath)
                dirnames[:] = []
    return found


def dir_kb(path):
    total = 0
    for sub, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(sub, name)).st_blocks * 512
            except OSError:
                pass
    return total // 1024


def held_open(path, bound=30):
    """True when anything under path is open, or when lsof could not finish: unknown counts as held."""
    try:
        lsof = shutil.which("lsof") or "/usr/sbin/lsof"
        p = subprocess.run([lsof, "-nP", "+D", path], capture_output=True, text=True, timeout=bound)
    except subprocess.TimeoutExpired:
        return True
    except OSError:
        return True
    return bool(p.stdout.strip())


def gb(kb):
    return "%.1f GB" % (kb / 1e6)


# ---- device types and runtimes ---------------------------------------------

KIND_PATTERNS = {
    # The newest "iPhone NN Pro" and "iPad Pro 11-inch": the mainstream sizes a
    # layout is most often checked on. A project that needs another device names
    # it in the spec, e.g. "iPhone Duo:1".
    "iphone": re.compile(r"^iPhone \d+ Pro$"),
    # The base model: "iPad Pro 11-inch (M5)", not its "(16GB)" or "(1TB)" variants,
    # which share a minimum runtime and would otherwise win the sort by name.
    "ipad": re.compile(r"^iPad Pro 11-inch( \(M\d+\))?$"),
}


def resolve_type(kind, types):
    pat = KIND_PATTERNS.get(kind.lower())
    if pat:
        matches = [t for t in types if pat.search(t["name"])]
    else:
        matches = [t for t in types if kind in (t["name"], t["identifier"])]
    if not matches:
        raise RuntimeError("no device type matches %r; see `xcrun simctl list devicetypes`" % kind)
    matches.sort(key=lambda t: (t.get("minRuntimeVersion", 0), t["name"]))
    return matches[-1]


def resolve_runtime(type_id, runtimes, wanted=None):
    """The newest available iOS runtime that supports the device type. The newest
    runtime overall can be a special one: on the reference Mac iOS 27.1 supported
    only iPhone Duo."""
    ok = []
    for r in runtimes:
        if not r.get("isAvailable") or r.get("platform") != "iOS":
            continue
        if wanted and r["identifier"] != wanted:
            continue
        if any(t.get("identifier") == type_id for t in r.get("supportedDeviceTypes", [])):
            ok.append(r)
    if not ok:
        raise RuntimeError("no installed iOS runtime supports %s" % type_id)
    ok.sort(key=lambda r: [int(x) for x in re.findall(r"\d+", r.get("version", "0"))])
    return ok[-1]


def parse_spec(spec):
    out = []
    for part in spec.split(","):
        if not part.strip():
            continue
        kind, _, n = part.rpartition(":")
        if not kind or not n.strip().isdigit():
            raise ValueError("bad spec entry %r; use kind:count, e.g. iphone:6" % part)
        out.append((kind.strip(), int(n)))
    return out


def label_for(kind, dtype):
    if kind.lower() == "iphone":
        return "iPhone"
    if kind.lower() == "ipad":
        return "iPad"
    return dtype["name"]


# ---- commands ---------------------------------------------------------------

def cmd_init(a):
    try:
        spec = parse_spec(a.spec)
    except ValueError as e:
        die(str(e), 2)
    total = sum(n for _, n in spec)
    if total > CAP:
        die("the spec asks for %d devices; the pool holds at most %d (SIMYARD_CAP)" % (total, CAP), 2)

    types = simctl_json("list", "devicetypes")["devicetypes"]
    runtimes = simctl_json("list", "runtimes")["runtimes"]
    existing = {d["name"]: d for d in devices() if d.get("isAvailable")}
    old = {p["udid"]: p for p in load_pool()}
    pool = []
    for kind, n in spec:
        dtype = resolve_type(kind, types)
        rt = resolve_runtime(dtype["identifier"], runtimes, a.runtime)
        for i in range(1, n + 1):
            name = "Simyard %s %d" % (label_for(kind, dtype), i)
            d = existing.get(name)
            if d and d.get("deviceTypeIdentifier") == dtype["identifier"]:
                udid, made = d["udid"], False
            else:
                udid, made = simctl("create", name, dtype["identifier"], rt["identifier"]).stdout.strip(), True
            entry = {"udid": udid, "name": name, "kind": kind.lower(), "type": dtype["name"],
                     "runtime": rt["identifier"], "slim": old.get(udid, {}).get("slim", False)}
            if SIMSLIM and not entry["slim"]:
                p = run([SIMSLIM, "on", udid, "--except", EXCEPT, "--preserve-boot-state"], timeout=600, check=False)
                entry["slim"] = p.returncode == 0
            pool.append(entry)
            say("%s %s  %s  (%s, %s)" % ("created" if made else "adopted", udid, name, dtype["name"], rt["name"]))
    save_pool(pool)
    say("pool of %d written to %s" % (len(pool), POOL_FILE))
    if not SIMSLIM:
        say("simslim is not installed, so the pool runs stock devices. sim-guard measured a stock device idling "
            "at about 3.5 GB and 130 processes against 382 MB and 57 slimmed. To slim them: "
            "brew install mobai-app/tap/simslim, then run init again.")
    outside = [d for d in devices() if d["udid"] not in {p["udid"] for p in pool}]
    if outside:
        say("%d devices sit outside the pool; `simyard.py retire` lists the ones that can go." % len(outside))


def gather():
    devs = devices()
    pool = load_pool()
    by_udid = {d["udid"]: d for d in devs}
    pool_ids = {p["udid"] for p in pool}
    booted = [d for d in devs if d.get("state") == "Booted"]
    return devs, pool, by_udid, pool_ids, booted


def cmd_status(a):
    devs, pool, by_udid, pool_ids, booted = gather()
    free = host_free_pct()
    memory = booted_memory(booted) if a.memory else {}
    rows = []
    for p in pool:
        d = by_udid.get(p["udid"])
        lease = lease_of(p["udid"])
        rows.append({
            "udid": p["udid"], "name": p["name"], "kind": p["kind"], "slim": p.get("slim", False),
            "state": d.get("state") if d else "missing",
            "lease": lease, "stale": lease_is_stale(lease, d.get("state") if d else None),
            "memory_bytes": memory.get(p["udid"]),
        })
    outside = [d for d in devs if d["udid"] not in pool_ids]
    outside_booted = [d for d in outside if d.get("state") == "Booted"]
    report = {
        "cap": CAP, "booted": len(booted), "memory_free_pct": free, "memory_floor_pct": MIN_FREE,
        "pool_file": POOL_FILE, "pool": rows,
        "outside": {"count": len(outside),
                    "data_bytes": sum(int(d.get("dataPathSize", 0) or 0) for d in outside),
                    "booted": [{"udid": d["udid"], "name": d["name"], "memory_bytes": memory.get(d["udid"])}
                               for d in outside_booted]},
    }
    if a.json:
        json.dump(report, sys.stdout, indent=2)
        print()
        return
    say("Booted: %d of %d allowed. Memory free: %s (floor %d%%)." % (
        len(booted), CAP, "%d%%" % free if free is not None else "not read", MIN_FREE))
    if not pool:
        say("No pool yet. Run: simyard.py init")
    for r in rows:
        held = ""
        if r["lease"]:
            age = (time.time() - r["lease"].get("since", 0)) / 3600
            held = "leased by %s for %.1f h%s" % (r["lease"].get("owner"), age, ", stale" if r["stale"] else "")
        mem = "  %.1f GB" % (r["memory_bytes"] / 1e9) if r["memory_bytes"] else ""
        say("  %-22s %-9s %s%s%s  %s" % (r["name"], r["state"], "slim " if r["slim"] else "", held, mem, r["udid"]))
    if outside:
        say("Outside the pool: %d devices, %.1f GB of device data. `simyard.py retire` lists the ones that can go."
            % (len(outside), report["outside"]["data_bytes"] / 1e9))
    for d in outside_booted:
        mem = " (%.1f GB)" % (memory[d["udid"]] / 1e9) if memory.get(d["udid"]) else ""
        say("  booted outside the pool: %s%s %s. A simulator has no owner tag, so ask the user before "
            "`xcrun simctl shutdown %s`." % (d["name"], mem, d["udid"], d["udid"]))
    if len(booted) > CAP:
        say("OVER THE LIMIT by %d." % (len(booted) - CAP))


def blocked_reason(booted_count):
    if booted_count >= CAP:
        return "%d simulators are booted and the limit is %d. Reuse a device you hold, wait, or ask the user " \
               "about the ones booted outside the pool." % (booted_count, CAP)
    free = host_free_pct()
    if free is not None and free < MIN_FREE:
        return "only %d%% of memory is free (floor %d%%). Close something before booting a simulator." % (free, MIN_FREE)
    return None


def cmd_preflight(a):
    _, _, _, _, booted = gather()
    why = blocked_reason(len(booted))
    if why:
        say("BLOCKED: " + why)
        sys.exit(1)
    say("OK: %d of %d booted; one more may boot." % (len(booted), CAP))


def boot(entry):
    udid = entry["udid"]
    if entry.get("slim") and SIMSLIM:
        run([SIMSLIM, "boot", udid], timeout=300)
        if run([SIMSLIM, "verify", udid, "--except", EXCEPT], timeout=120, check=False).returncode != 0:
            say("slim profile drifted; re-applying")
            run([SIMSLIM, "on", udid, "--except", EXCEPT], timeout=600)
    else:
        simctl("boot", udid, timeout=300, check=False)
    simctl("bootstatus", udid, timeout=600)


def cmd_acquire(a):
    pool = load_pool()
    if not pool:
        die("No pool yet. Run: simyard.py init", 1)
    owner = a.owner or owner_label()
    devs, _, by_udid, _, booted = gather()
    kind = (a.kind or pool[0]["kind"]).lower()
    mine = [p for p in pool if p["kind"] == kind or p["type"].lower() == kind]
    if not mine:
        die("the pool has no %r device; kinds here: %s" % (kind, ", ".join(sorted({p["kind"] for p in pool}))), 1)

    # The same owner asking again gets the device it already holds.
    for p in mine:
        lease = lease_of(p["udid"])
        if lease and lease.get("owner") == owner:
            if by_udid.get(p["udid"], {}).get("state") != "Booted":
                why = blocked_reason(len(booted))
                if why:
                    say("BLOCKED: " + why)
                    sys.exit(1)
                boot(p)
            say("ACQUIRED %s  %s (already yours)" % (p["udid"], p["name"]))
            return hints(p["udid"])

    why = blocked_reason(len(booted))
    if why:
        say("BLOCKED: " + why)
        sys.exit(1)
    for p in mine:
        d = by_udid.get(p["udid"])
        if not d or d.get("state") != "Shutdown":
            continue                      # booted means someone is on it, lease or not
        lease = lease_of(p["udid"])
        if lease:
            if not lease_is_stale(lease, d["state"]):
                continue
            say("taking a stale lease from %s" % lease.get("owner"))
            drop_lease(p["udid"])
        if not take_lease(p["udid"], owner):
            continue                      # another agent won the race
        try:
            boot(p)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            drop_lease(p["udid"])
            die("boot failed for %s: %s" % (p["udid"], e), 1)
        say("ACQUIRED %s  %s" % (p["udid"], p["name"]))
        return hints(p["udid"])
    say("BLOCKED: every %s device in the pool is booted or leased. Reuse the one you hold, or wait." % kind)
    sys.exit(1)


def hints(udid):
    say("  xcodebuild ... -destination 'id=%s' -derivedDataPath DerivedData.noindex" % udid)
    say("  rocketsim <command> --udid %s" % udid)
    say("  simyard.py release %s   when the task ends" % udid)


def user_apps(udid):
    p = simctl("listapps", udid, check=False)
    if p.returncode != 0:
        return []
    conv = subprocess.run(["plutil", "-convert", "json", "-o", "-", "-"], input=p.stdout,
                          capture_output=True, text=True)
    try:
        apps = json.loads(conv.stdout or "{}")
    except ValueError:
        return []
    return sorted(b for b, info in apps.items() if info.get("ApplicationType") == "User")


def open_paths(root, bound=60):
    """Every open file under root, from one lsof walk, or None when lsof could not
    finish. lsof scans every process's open files on each call (about 2 s here),
    so one call per device instead of one per cache folder took a 15-minute tidy
    of 18 devices down to seconds."""
    lsof = shutil.which("lsof") or "/usr/sbin/lsof"
    try:
        p = subprocess.run([lsof, "-nP", "+D", root], capture_output=True, text=True, timeout=bound)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if p.returncode not in (0, 1):
        return None
    # lsof reports resolved paths (/private/var/...), so callers compare realpaths.
    return [os.path.realpath(line.split(None, 8)[-1]) for line in p.stdout.splitlines()[1:] if line.strip()]


def clear_snapshots(udid):
    dirs = snapshot_dirs(udid)
    if not dirs:
        return 0
    held = open_paths(os.path.join(DEVICES_DIR, udid, POSTER_STORE))
    freed = 0
    for path in dirs:
        real = os.path.realpath(path)
        if held is None or any(h == real or h.startswith(real + os.sep) for h in held):
            say("kept %s: %s" % (path, "lsof could not finish" if held is None else "something holds it open"))
            continue
        freed += dir_kb(path)
        shutil.rmtree(path, ignore_errors=True)
    return freed


def cmd_release(a):
    pool = {p["udid"]: p for p in load_pool()}
    entry = pool.get(a.udid)
    if not entry:
        die("%s is not a pool device; simyard releases only its own" % a.udid, 2)
    owner = owner_label()
    lease = lease_of(a.udid)
    if lease and lease.get("owner") != owner and not a.force:
        die("%s is leased by %s, not %s. Releasing it would wipe another agent's run; "
            "pass --force only when that agent is gone." % (a.udid, lease.get("owner"), owner), 1)
    state = {d["udid"]: d.get("state") for d in devices()}.get(a.udid)
    if state == "Booted" and not a.keep_apps:
        for bid in user_apps(a.udid):
            simctl("uninstall", a.udid, bid, check=False)
            say("uninstalled %s" % bid)
        simctl("keychain", a.udid, "reset", check=False)
        say("keychain reset")
    if state == "Booted":
        if entry.get("slim") and SIMSLIM:
            run([SIMSLIM, "shutdown", a.udid], timeout=120, check=False)
        else:
            simctl("shutdown", a.udid, timeout=120, check=False)
    freed = clear_snapshots(a.udid)
    drop_lease(a.udid)
    say("RELEASED %s%s" % (a.udid, "; cleared %d KB of wallpaper snapshots" % freed if freed else ""))


# Files that boot a simulator by name, or tell an agent to: launch scripts, build and CI
# config, Xcode schemes and test plans, package.json scripts, scripts/ folders, and the
# instruction files agents follow. Docs, logs, evidence JSON and test fixtures mention
# device names all the time without depending on them; on the reference Mac, searching
# those kept 28 idle simulators that nothing boots.
CODE_FILES = ["*.sh", "*.bash", "*.zsh", "Makefile", "Fastfile", "Appfile", "*.xcscheme", "*.xctestplan",
              "*.xcconfig", "*.yml", "*.yaml", "package.json", "AGENTS.md", "CLAUDE.md", "GEMINI.md",
              "**/scripts/**"]
SKIP_DIRS = [".git", "node_modules", "DerivedData", "DerivedData.noindex", ".worktrees", "worktrees", ".build",
             "Pods", "SourcePackages", "dist", "build", ".next", ".turbo", "vendor", ".venv", "venv"]


def references_many(names, dirs, bound=600):
    """Map each device name to the first script, config or doc under the code folders that
    names it, from one grep pass for all names. A search per name over a large tree hit its
    timeout for every device, and a timeout has to count as named, so nothing could be
    retired. Returns None when the search could not finish: every name then counts as named."""
    import tempfile
    names = sorted(set(names))
    if not names or not dirs:
        return {}
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(names) + "\n")
        pattern_file = f.name
    found = {}
    try:
        rg = shutil.which("rg")
        if rg:
            # ripgrep covered ~/Dev and ~/DevEx in 10 s on the reference Mac, where grep
            # was still running at 10 minutes. --hidden so .github/workflows is searched.
            args = [rg, "--no-heading", "-H", "--hidden", "-F", "-f", pattern_file, "-g", "!.git/**"]
            args += sum((["-g", g] for g in CODE_FILES), [])
            args += sum((["-g", "!**/%s/**" % d] for d in SKIP_DIRS), [])
        else:
            args = ["grep", "-rIHF", "-f", pattern_file]
            args += ["--include=%s" % g for g in CODE_FILES] + ["--exclude-dir=%s" % d for d in SKIP_DIRS]
        for d in dirs:
            try:
                p = subprocess.run(args + ["--", d], capture_output=True, text=True, timeout=bound)
            except subprocess.TimeoutExpired:
                return None
            # 0 found, 1 nothing found; anything else is a search that did not finish
            # cleanly, and a partial search must not let a named device be deleted.
            if p.returncode not in (0, 1):
                return None
            # Whole matching lines, not -o matches: with -o, "Rex Duo" can be reported
            # where the line says "Rex Duo 2", and the longer name then reads as unused.
            for line in p.stdout.splitlines():
                path, sep, text = line.partition(":")
                if not sep:
                    continue
                for name in names:
                    if name not in found and name in text:
                        found[name] = path
    finally:
        os.unlink(pattern_file)
    return found


def retire_candidates(code_dirs):
    devs, _, _, pool_ids, _ = gather()
    go, keep, maybe = [], [], []
    for d in devs:
        if d["udid"] in pool_ids:
            continue
        idle = idle_days(d)
        if d.get("state") != "Shutdown":
            keep.append((d, "booted"))
        elif idle is not None and idle < 1:
            keep.append((d, "used %.0f h ago" % (idle * 24)))
        else:
            maybe.append(d)
    named = references_many([d["name"] for d in maybe], code_dirs) if code_dirs else {}
    for d in maybe:
        if named is None:
            keep.append((d, "the name search did not finish; treated as named"))
        elif d["name"] in named:
            keep.append((d, "named in %s; erase it or move the project to the pool first" % named[d["name"]]))
        else:
            go.append(d)
    return go, keep


def cmd_retire(a):
    go, keep = retire_candidates(a.code or [])
    total = sum(int(d.get("dataPathSize", 0) or 0) for d in go)
    say("%s %d devices outside the pool, %.1f GB:" % ("Deleting" if a.apply else "Would delete", len(go), total / 1e9))
    for d in go:
        say("  %.1f GB  %-34s last used %s  xcrun simctl delete %s" % (
            int(d.get("dataPathSize", 0) or 0) / 1e9, d["name"], (d.get("lastUsedAt") or "never")[:10], d["udid"]))
    for d, why in keep:
        say("  kept     %-34s %s" % (d["name"], why))
    if not a.apply:
        say("Dry run. Show this list to the user; run again with --apply only for a yes.")
        return
    # Rescan right before deleting: agents keep booting devices while we talk.
    again = {d["udid"] for d in retire_candidates(a.code or [])[0]}
    for d in go:
        if d["udid"] not in again:
            say("skipped %s: it no longer passes the gate" % d["name"])
            continue
        data = os.path.join(DEVICES_DIR, d["udid"], "data")
        if os.path.isdir(data) and held_open(data):
            say("skipped %s: something holds its files open" % d["name"])
            continue
        simctl("delete", d["udid"], check=False)
        say("deleted %s" % d["name"])


def installed_runtimes():
    """Runtime identifiers that have a disk image on this Mac, whatever simctl's matching says."""
    try:
        images = simctl_json("runtime", "list")
    except (RuntimeError, ValueError):
        return None
    return {v.get("runtimeIdentifier") for v in images.values() if v.get("runtimeIdentifier")}


def cmd_tidy(a):
    devs = devices()
    # "Unavailable" is not "runtime gone". On the reference Mac on 29 Nov 2026 the
    # iOS 27.1 image stayed installed and Ready while it was re-registered and
    # unmounted, and its 16 devices read "runtime profile not found" for that
    # time; `simctl delete unavailable` would have destroyed all 16. A device is
    # deleted only when no image for its runtime exists, and one UDID at a time.
    images = installed_runtimes()
    unavailable, unmatched = [], []
    for d in devs:
        if d.get("isAvailable", True):
            continue
        if images is None or d["runtime"] in images:
            unmatched.append(d)
        else:
            unavailable.append(d)
    caches = []
    for d in devs:
        idle = idle_days(d)
        if d.get("state") != "Shutdown" or (idle is not None and idle < 1):
            continue
        kb = sum(dir_kb(p) for p in snapshot_dirs(d["udid"]))
        if kb:
            caches.append((d, kb))
    say("%s %d devices whose runtime is gone:" % ("Deleting" if a.apply else "Would delete", len(unavailable)))
    for d in unavailable:
        say("  %-34s xcrun simctl delete %s" % (d["name"], d["udid"]))
    if unmatched:
        say("kept %d unavailable devices whose runtime image is %s: they boot again once it matches. "
            "Never run `xcrun simctl delete unavailable` for them." % (
                len(unmatched), "installed" if images is not None else "unknown (runtime list failed)"))
    say("%s wallpaper snapshot caches on %d shut-down devices unused for a day, %s:" % (
        "Clearing" if a.apply else "Would clear", len(caches), gb(sum(k for _, k in caches))))
    for d, kb in sorted(caches, key=lambda x: -x[1]):
        say("  %s  %s" % (gb(kb), d["name"]))
    if not a.apply:
        say("Dry run. Run again with --apply to clear them.")
        return
    images = installed_runtimes()
    for d in unavailable:
        if images is None or d["runtime"] in images:
            say("skipped %s: its runtime image is back" % d["name"])
            continue
        simctl("delete", d["udid"], check=False)
    current = {d["udid"]: d for d in devices()}
    for d, _ in caches:
        now = current.get(d["udid"])
        if not now or now.get("state") != "Shutdown":
            say("skipped %s: it booted since the scan" % d["name"])
            continue
        clear_snapshots(d["udid"])
    say("done")


# ---- memory, from the process tree under each launchd_sim -------------------

def booted_memory(booted):
    """Footprint per booted device. Summed RSS counts shared frameworks once per
    process and read 27.6 GB for a device whose footprint was 10.8 GB."""
    out = run(["ps", "-Ao", "pid=,ppid=,command="], check=False).stdout
    children, roots = {}, {}
    for line in out.splitlines():
        f = line.split(None, 2)
        if len(f) < 3:
            continue
        pid, ppid, cmd = int(f[0]), int(f[1]), f[2]
        children.setdefault(ppid, []).append(pid)
        if re.match(r"(\S*/)?launchd_sim\b", cmd):
            m = re.search(r"/Devices/([0-9A-F-]{36})/", cmd)
            if m:
                roots[m.group(1)] = pid
    wanted = {d["udid"] for d in booted}
    result = {}
    for udid, root in roots.items():
        if udid not in wanted:
            continue
        seen, stack = set(), [root]
        while stack:
            p = stack.pop()
            if p not in seen:
                seen.add(p)
                stack.extend(children.get(p, []))
        args = ["footprint", "--noCategories", "-f", "bytes"]
        for p in sorted(seen):
            args += ["-p", str(p)]
        try:
            fp = run(args, timeout=60, check=False).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        found = re.findall(r"(?:Summary )?Footprint:\s*(\d+)\s*B", fp)
        if found:
            result[udid] = int(found[-1])
    return result


def main():
    ap = argparse.ArgumentParser(prog="simyard.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--spec", default=DEFAULT_SPEC); p.add_argument("--runtime")
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true"); p.add_argument("--memory", action="store_true")
    sub.add_parser("preflight")
    p = sub.add_parser("acquire"); p.add_argument("--kind"); p.add_argument("--owner")
    p = sub.add_parser("release"); p.add_argument("udid"); p.add_argument("--keep-apps", action="store_true")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("retire"); p.add_argument("--apply", action="store_true"); p.add_argument("--code", action="append")
    p = sub.add_parser("tidy"); p.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    try:
        {"init": cmd_init, "status": cmd_status, "preflight": cmd_preflight, "acquire": cmd_acquire,
         "release": cmd_release, "retire": cmd_retire, "tidy": cmd_tidy}[a.cmd](a)
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as e:
        die("simyard: %s" % e, 1)


if __name__ == "__main__":
    main()
