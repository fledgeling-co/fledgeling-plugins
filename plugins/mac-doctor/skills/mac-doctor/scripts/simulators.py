#!/usr/bin/env python3
"""Measure iOS, iPadOS and watchOS simulators. Read-only: signals nothing,
deletes nothing, boots nothing.

  simulators.py --json [--snapshots] [--memory]       fragment for survey.sh
  simulators.py --markdown [--snapshots] [--memory]   section for a proposal or a session report

Sizes come from simctl's own figures: `dataPathSize` per device and `sizeBytes`
per runtime image. Asking the tool takes about 0.3 s; a du of
~/Library/Developer/CoreSimulator walked 171 GB on the reference machine on
29 Nov 2026, and the runtime images (44.6 GB there) live under
/Library/Developer/CoreSimulator, outside the home folder, where a du of ~
never looks.

--snapshots also sizes each device's wallpaper snapshot cache
(SnapshotCache.cachedb under PRBPosterExtensionDataStore), which means walking
a directory tree per device. It is the slow part, so survey.sh only asks for it
on the 12h tier and longer, behind a time bound.

Booted devices get their process count and cumulative CPU from one ps pass
over the tree under each device's launchd_sim. --memory adds each one's memory
from `footprint`, about 3.5 s per booted device. Summed RSS is not used: it
counts the shared frameworks once per process, and read 27.6 GB for a device
whose footprint was 10.8 GB on the reference machine. Booted devices are
reported and never acted on, at any tier: a simulator carries no owner tag, so
nothing on the machine can say whether an agent is mid-run on it.
"""
import json
import os
import re
import subprocess
import sys
import time

DEVICES_DIR = os.path.expanduser("~/Library/Developer/CoreSimulator/Devices")
POSTER_STORE = os.path.join("data", "Library", "Application Support", "PRBPosterExtensionDataStore")
DAY = 86400


def simctl(*args):
    out = subprocess.run(["xcrun", "simctl"] + list(args) + ["-j"],
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "simctl exited %d" % out.returncode)
    return json.loads(out.stdout)


def runtime_label(identifier):
    # com.apple.CoreSimulator.SimRuntime.iOS-27-1 -> iOS 27.1
    tail = identifier.rsplit(".", 1)[-1]
    m = re.match(r"([A-Za-z]+)-(\d+)-(\d+)$", tail)
    return "%s %s.%s" % m.groups() if m else tail


def parse_ts(value):
    # simctl writes 2026-11-28T09:12:44Z; "never" when a device has not booted
    if not value or value == "never":
        return None
    try:
        return time.mktime(time.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except ValueError:
        return None


def cpu_seconds(t):
    # ps TIME: [[dd-]hh:]mm:ss.cc
    days = 0
    if "-" in t:
        d, t = t.split("-", 1)
        days = int(d)
    parts = [float(p) for p in t.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    return days * DAY + parts[0] * 3600 + parts[1] * 60 + parts[2]


def footprint_bytes(pids):
    """Combined physical footprint of a process set, shared pages counted once."""
    args = ["footprint", "--noCategories", "-f", "bytes"]
    for p in pids:
        args += ["-p", str(p)]
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = re.findall(r"(?:Summary )?Footprint:\s*(\d+)\s*B", out)
    return int(found[-1]) if found else None


def host_memory():
    """Free-memory percentage and swap in use, the two numbers sim-guard gates boots on."""
    mem = {"free_pct": None, "swap_used_mb": None}
    try:
        out = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"free percentage:\s*(\d+)%", out)
        mem["free_pct"] = int(m.group(1)) if m else None
        out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"used = ([\d.]+)M", out)
        mem["swap_used_mb"] = int(float(m.group(1))) if m else None
    except (OSError, subprocess.TimeoutExpired):
        pass
    return mem


def booted_processes(with_memory):
    """Map device UDID -> {processes, cpu_seconds[, footprint_bytes]} for every booted device."""
    out = subprocess.run(["ps", "-Ao", "pid=,ppid=,rss=,time=,command="],
                         capture_output=True, text=True).stdout
    rows, children, roots = {}, {}, {}
    for line in out.splitlines():
        f = line.split(None, 4)
        if len(f) < 5:
            continue
        pid, ppid, t, cmd = int(f[0]), int(f[1]), f[3], f[4]
        rows[pid] = cpu_seconds(t)
        children.setdefault(ppid, []).append(pid)
        if re.match(r"(\S*/)?launchd_sim\b", cmd):
            m = re.search(r"/Devices/([0-9A-F-]{36})/", cmd)
            if m:
                roots[m.group(1)] = pid
    result = {}
    for udid, root in roots.items():
        seen, stack = set(), [root]
        while stack:
            p = stack.pop()
            if p in seen or p not in rows:
                continue
            seen.add(p)
            stack.extend(children.get(p, []))
        result[udid] = {
            "processes": len(seen),
            "cpu_seconds": int(sum(rows[p] for p in seen)),
            "footprint_bytes": footprint_bytes(sorted(seen)) if with_memory else None,
        }
    return result


def snapshot_kb(udid):
    """Allocated KB in the device's wallpaper snapshot cache: 0 when the device has
    none, None when the device folder could not be read. Absent is not zero."""
    device = os.path.join(DEVICES_DIR, udid)
    if not os.access(device, os.R_OK | os.X_OK):
        return None
    store = os.path.join(device, POSTER_STORE)
    if not os.path.isdir(store):
        return 0
    errors = []
    total = 0
    for dirpath, dirnames, filenames in os.walk(store, onerror=errors.append):
        if os.path.basename(dirpath) != "SnapshotCache.cachedb":
            continue
        for sub, _, files in os.walk(dirpath):
            for name in files:
                try:
                    total += os.lstat(os.path.join(sub, name)).st_blocks * 512
                except OSError:
                    pass
        dirnames[:] = []  # counted the whole cache; do not descend into it again
    return None if errors else total // 1024


def collect(with_snapshots, with_memory):
    now = time.time()
    devices_json = simctl("list", "devices")["devices"]
    type_names = {t["name"] for t in simctl("list", "devicetypes").get("devicetypes", [])}
    runtimes_json = simctl("runtime", "list")
    procs = booted_processes(with_memory)

    devices = []
    for rt_id, devs in devices_json.items():
        for d in devs:
            last = parse_ts(d.get("lastUsedAt"))
            dev = {
                "udid": d["udid"],
                "name": d["name"],
                "runtime": runtime_label(rt_id),
                "runtime_id": rt_id,
                "state": d.get("state", "Unknown"),
                "available": bool(d.get("isAvailable", False)),
                "last_used": (d.get("lastUsedAt") or "never")[:10],
                "idle_days": None if last is None else round((now - last) / DAY, 1),
                "data_bytes": int(d.get("dataPathSize", 0) or 0),
                # A device still carrying a device-type name ("iPhone 17 Pro Max")
                # is one Xcode made, not one a project named for itself.
                "stock_name": d["name"] in type_names,
            }
            if dev["state"] == "Booted":
                dev.update(procs.get(d["udid"], {"processes": None, "cpu_seconds": None, "footprint_bytes": None}))
            if with_snapshots:
                dev["snapshot_kb"] = snapshot_kb(d["udid"])
            devices.append(dev)
    devices.sort(key=lambda x: x["data_bytes"], reverse=True)

    # "Unavailable" is not "runtime gone": on 29 Nov 2026 the iOS 27.1 image here
    # stayed installed and Ready while it was re-registered and unmounted, and its
    # 16 devices read "runtime profile not found" meanwhile. Only a device whose
    # runtime has no image at all counts as gone.
    images = {r.get("runtimeIdentifier") for r in runtimes_json.values()}
    for dev in devices:
        dev["runtime_gone"] = (not dev["available"]) and dev["runtime_id"] not in images

    per_runtime = {}
    for dev in devices:
        per_runtime[dev["runtime_id"]] = per_runtime.get(dev["runtime_id"], 0) + 1
    runtimes = []
    for r in runtimes_json.values():
        rid = r.get("runtimeIdentifier", "")
        runtimes.append({
            "id": r.get("identifier"),
            "runtime": runtime_label(rid) if rid else r.get("version", "?"),
            "build": r.get("build"),
            "size_bytes": int(r.get("sizeBytes", 0) or 0),
            "devices": per_runtime.get(rid, 0),
            "deletable": bool(r.get("deletable", False)),
            "state": r.get("state"),
        })
    runtimes.sort(key=lambda x: x["size_bytes"], reverse=True)

    return {
        "available": True,
        "size_source": "simctl dataPathSize / runtime sizeBytes",
        "devices": len(devices),
        "booted": sum(d["state"] == "Booted" for d in devices),
        "unavailable": sum(not d["available"] for d in devices),
        "runtime_gone": sum(d["runtime_gone"] for d in devices),
        "data_bytes": sum(d["data_bytes"] for d in devices),
        "runtime_bytes": sum(r["size_bytes"] for r in runtimes),
        "host_memory": host_memory(),
        "snapshot_cache": snapshot_summary(devices, with_snapshots),
        "device_list": devices,
        "runtimes": runtimes,
    }


def snapshot_summary(devices, with_snapshots):
    if not with_snapshots:
        return {"status": os.environ.get("SNAPSHOT_STATUS", "not_attempted"), "total_kb": None}
    unread = sum(d.get("snapshot_kb") is None for d in devices)
    if devices and unread == len(devices):
        return {"status": "unreadable", "total_kb": None, "devices_unread": unread}
    return {
        # A partial total is reported with its gap, never as the whole.
        "status": "measured" if unread == 0 else "partial",
        "total_kb": sum(d["snapshot_kb"] for d in devices if d.get("snapshot_kb") is not None),
        "devices_unread": unread,
    }


def gb(b):
    return "%.1f GB" % (b / 1e9)


def markdown(s):
    lines = ["## Simulators", ""]
    if not s.get("available"):
        lines.append("Not measured: %s" % s.get("reason", "simctl unavailable"))
        return "\n".join(lines)
    lines.append("%d devices holding %s of device data, %d booted, %d unavailable. "
                 "%d runtime images, %s, under /Library/Developer/CoreSimulator. "
                 "Sizes are simctl's own figures." % (
                     s["devices"], gb(s["data_bytes"]), s["booted"], s["unavailable"],
                     len(s["runtimes"]), gb(s["runtime_bytes"])))
    lines.append("")

    booted = [d for d in s["device_list"] if d["state"] == "Booted"]
    if booted:
        lines.append("**Booted, never touched by mac-doctor** (a simulator has no owner tag; "
                     "ask before shutting one down):")
        lines.append("")
        for d in booted:
            mem = "%s memory" % gb(d["footprint_bytes"]) if d.get("footprint_bytes") else "memory not measured"
            lines.append("- %s (%s), %s processes, %s, `%s`" % (
                d["name"], d["runtime"], d.get("processes") or "?", mem, d["udid"]))
        hm = s.get("host_memory", {})
        if hm.get("free_pct") is not None:
            lines.append("- host memory free %d%%, swap in use %s MB" % (hm["free_pct"], hm.get("swap_used_mb")))
        lines.append("")

    gone = [d for d in s["device_list"] if d.get("runtime_gone")]
    if gone:
        lines.append("**Runtime gone (clear freely):** %d devices, deleted one UDID at a time:" % len(gone))
        for d in gone:
            lines.append("- %s (%s): `xcrun simctl delete %s`" % (d["name"], d["runtime"], d["udid"]))
        lines.append("")
    unmatched = s["unavailable"] - len(gone)
    if unmatched:
        lines.append("**Unavailable but not gone (leave alone):** %d devices whose runtime image is installed "
                     "and not matched right now. They boot again once it matches; `xcrun simctl delete "
                     "unavailable` would destroy them." % unmatched)
        lines.append("")

    snap = s["snapshot_cache"]
    if snap["status"] in ("measured", "partial"):
        eligible = [d for d in s["device_list"]
                    if d["state"] == "Shutdown" and (d.get("snapshot_kb") or 0) >= 100 * 1024
                    and (d["idle_days"] is None or d["idle_days"] >= 1)]
        held = snap["total_kb"] - sum(d["snapshot_kb"] for d in eligible)
        lines.append("**Wallpaper snapshot cache:** %s across all devices; %s on %d shut-down devices "
                     "unused for a day or more (clear freely; the rest is on booted or recently used devices)." % (
                         gb(snap["total_kb"] * 1024), gb(sum(d["snapshot_kb"] for d in eligible) * 1024), len(eligible)))
        for d in sorted(eligible, key=lambda x: x["snapshot_kb"], reverse=True)[:10]:
            lines.append("- %s, %s (%s, last used %s): `find ~/Library/Developer/CoreSimulator/Devices/%s/%s "
                         "-type d -name SnapshotCache.cachedb -prune -exec rm -rf {} +`" % (
                             gb(d["snapshot_kb"] * 1024), d["name"], d["runtime"], d["last_used"],
                             d["udid"], POSTER_STORE.replace(" ", "\\ ")))
        if held:
            lines.append("- kept: %s on booted or recently used devices" % gb(held * 1024))
        if snap.get("devices_unread"):
            lines.append("- not measured: %d of %d device folders could not be read, so the total above is partial"
                         % (snap["devices_unread"], s["devices"]))
        lines.append("")
    else:
        detail = {"unreadable": "not measured; none of the %d device folders could be read" % s["devices"],
                  "timed_out": "not measured; the walk did not finish within its bound",
                  "not_attempted": "not measured on this tier"}.get(snap["status"], snap["status"])
        lines.append("**Wallpaper snapshot cache:** %s." % detail)
        lines.append("")

    idle = [d for d in s["device_list"] if d["state"] == "Shutdown" and d["data_bytes"] >= 1e9]
    if idle:
        lines.append("**Shut-down devices over 1 GB (check first; erasing wipes their apps and data):**")
        lines.append("")
        for d in idle[:12]:
            tag = "stock name" if d["stock_name"] else "named"
            lines.append("- %s, %s (%s, %s, last used %s): `xcrun simctl erase %s`" % (
                gb(d["data_bytes"]), d["name"], d["runtime"], tag, d["last_used"], d["udid"]))
        lines.append("")

    unused = [r for r in s["runtimes"] if r["devices"] == 0]
    if unused:
        lines.append("**Runtimes with no devices (check first; a project may still test on them):**")
        lines.append("")
        for r in unused:
            lines.append("- %s (%s), %s: `xcrun simctl runtime delete %s`" % (
                r["runtime"], r["build"], gb(r["size_bytes"]), r["id"]))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main():
    args = set(sys.argv[1:])
    try:
        s = collect("--snapshots" in args, "--memory" in args)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        s = {"available": False, "reason": str(e)[:200]}
    if "--markdown" in args:
        sys.stdout.write(markdown(s))
    else:
        json.dump(s, sys.stdout)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
