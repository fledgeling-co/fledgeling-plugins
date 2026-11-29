#!/usr/bin/env python3
"""Self-test for simyard.py against a fake xcrun. Touches no real simulator.

  python3 test_simyard.py        # exit 0 when every case passes

The fake keeps its device list in a JSON file and logs every simctl call, so each
case can assert both the outcome and what was (or was not) run.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIMYARD = os.path.join(HERE, "simyard.py")

FAKE_XCRUN = r'''#!/usr/bin/env python3
import json, os, sys, uuid
S = os.environ["FAKE_STATE"]
st = json.load(open(S))
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + "\n")
def save():
    with open(S, "w") as f: json.dump(st, f)
def dev(u):
    for d in st["devices"]:
        if d["udid"] == u: return d
    sys.exit("no such device " + u)
assert a[0] == "simctl"
cmd = a[1]
if cmd == "list":
    what = a[2]
    if what == "devices":
        out = {}
        for d in st["devices"]:
            out.setdefault(d["runtime"], []).append({k: v for k, v in d.items() if k != "runtime"})
        print(json.dumps({"devices": out}))
    elif what == "devicetypes":
        print(json.dumps({"devicetypes": st["types"]}))
    elif what == "runtimes":
        print(json.dumps({"runtimes": st["runtimes"]}))
elif cmd == "runtime" and a[2] == "list":
    print(json.dumps({str(i): {"runtimeIdentifier": r, "state": "Ready"} for i, r in enumerate(st.get("images", []))}))
elif cmd == "create":
    u = str(uuid.uuid4()).upper()
    st["devices"].append({"udid": u, "name": a[2], "deviceTypeIdentifier": a[3], "runtime": a[4],
                          "state": "Shutdown", "isAvailable": True, "dataPathSize": 0})
    save(); print(u)
elif cmd == "boot":
    dev(a[2])["state"] = "Booted"; save()
elif cmd == "bootstatus":
    pass
elif cmd == "shutdown":
    dev(a[2])["state"] = "Shutdown"; save()
elif cmd == "delete":
    if a[2] == "unavailable":
        st["devices"] = [d for d in st["devices"] if d.get("isAvailable", True)]
    else:
        st["devices"] = [d for d in st["devices"] if d["udid"] != a[2]]
    save()
elif cmd == "listapps":
    apps = dev(a[2]).get("apps", {})
    print("{" + "".join('"%s" = {ApplicationType = %s;};' % (b, t) for b, t in apps.items()) + "}")
elif cmd == "uninstall":
    dev(a[2]).get("apps", {}).pop(a[3], None); save()
elif cmd == "keychain":
    pass
else:
    sys.exit("fake xcrun: unhandled " + cmd)
'''

T_IPHONE16 = {"name": "iPhone 16 Pro", "identifier": "T.iPhone-16-Pro", "productFamily": "iPhone", "minRuntimeVersion": 1}
T_IPHONE18 = {"name": "iPhone 18 Pro", "identifier": "T.iPhone-18-Pro", "productFamily": "iPhone", "minRuntimeVersion": 3}
T_DUO = {"name": "iPhone Duo", "identifier": "T.iPhone-Duo", "productFamily": "iPhone", "minRuntimeVersion": 4}
T_IPAD = {"name": "iPad Pro 11-inch (M5)", "identifier": "T.iPad-Pro-11-M5", "productFamily": "iPad", "minRuntimeVersion": 2}
RT27 = {"identifier": "R.iOS-27-0", "name": "iOS 27.0", "version": "27.0", "platform": "iOS", "isAvailable": True,
        "supportedDeviceTypes": [{"identifier": t["identifier"]} for t in (T_IPHONE16, T_IPHONE18, T_IPAD)]}
RT271 = {"identifier": "R.iOS-27-1", "name": "iOS 27.1", "version": "27.1", "platform": "iOS", "isAvailable": True,
         "supportedDeviceTypes": [{"identifier": T_DUO["identifier"]}]}
OLD = "2026-01-01T00:00:00Z"


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


def load(path):
    with open(path) as f:
        return json.load(f)


def now_iso(hours_ago=0):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - hours_ago * 3600))


class Simyard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="simyard-test-")
        self.state = os.path.join(self.tmp, "state.json")
        self.log = os.path.join(self.tmp, "calls.log")
        open(self.log, "w").close()
        self.xcrun = os.path.join(self.tmp, "xcrun")
        with open(self.xcrun, "w") as f:
            f.write(FAKE_XCRUN)
        os.chmod(self.xcrun, 0o755)
        self.mem = os.path.join(self.tmp, "memory")
        self.set_free(70)
        self.devdir = os.path.join(self.tmp, "Devices")
        self.write_state([])

    def set_free(self, pct):
        with open(self.mem, "w") as f:
            f.write("#!/bin/sh\necho 'System-wide memory free percentage: %d%%'\n" % pct)
        os.chmod(self.mem, 0o755)

    def write_state(self, devices):
        dump({"types": [T_IPHONE16, T_IPHONE18, T_DUO, T_IPAD], "runtimes": [RT271, RT27],
              "images": ["R.iOS-27-0", "R.iOS-27-1"], "devices": devices}, self.state)

    def devices(self):
        return load(self.state)["devices"]

    def calls(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def run_sy(self, *args, owner="/work/a"):
        env = dict(os.environ, SIMYARD_HOME=os.path.join(self.tmp, "home"), SIMYARD_XCRUN=self.xcrun,
                   SIMYARD_SIMSLIM="", SIMYARD_MEMORY_CMD=self.mem, SIMYARD_DEVICES_DIR=self.devdir,
                   SIMYARD_OWNER=owner, FAKE_STATE=self.state, FAKE_LOG=self.log, PATH="/usr/bin:/bin:/usr/sbin")
        return subprocess.run([sys.executable, SIMYARD] + list(args), capture_output=True, text=True, env=env)

    def outside(self, name, state="Shutdown", used=OLD, available=True, size=4e9):
        return {"udid": "OUT-" + name.replace(" ", "-").upper(), "name": name, "runtime": "R.iOS-27-0",
                "deviceTypeIdentifier": "T.iPhone-16-Pro", "state": state, "isAvailable": available,
                "lastUsedAt": used, "dataPathSize": size}

    def snapshot(self, udid, kb=8):
        p = os.path.join(self.devdir, udid, "data", "Library", "Application Support",
                         "PRBPosterExtensionDataStore", "61", "Extensions", "x", "scratch", "SnapshotCache.cachedb")
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, "snap.bin"), "wb") as f:
            f.write(b"\0" * kb * 1024)
        return p

    # ---- init -------------------------------------------------------------

    def test_init_builds_eight_on_the_right_runtimes(self):
        r = self.run_sy("init")
        self.assertEqual(r.returncode, 0, r.stderr)
        devs = self.devices()
        self.assertEqual(len(devs), 8)
        phones = [d for d in devs if d["name"].startswith("Simyard iPhone")]
        pads = [d for d in devs if d["name"].startswith("Simyard iPad")]
        self.assertEqual((len(phones), len(pads)), (6, 2))
        # newest "iPhone NN Pro", and the newest runtime that supports it (27.1 supports only Duo)
        self.assertTrue(all(d["deviceTypeIdentifier"] == "T.iPhone-18-Pro" for d in phones))
        self.assertTrue(all(d["runtime"] == "R.iOS-27-0" for d in devs))
        self.assertIn("simslim is not installed", r.stdout)

    def test_init_is_idempotent(self):
        self.run_sy("init")
        before = len([c for c in self.calls() if c.startswith("simctl create")])
        r = self.run_sy("init")
        after = len([c for c in self.calls() if c.startswith("simctl create")])
        self.assertEqual((r.returncode, before, after), (0, 8, 8), r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("adopted"), 8)

    def test_init_refuses_more_than_eight(self):
        r = self.run_sy("init", "--spec", "iphone:7,ipad:2")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.devices(), [])

    def test_init_takes_a_named_type(self):
        r = self.run_sy("init", "--spec", "iphone:5,ipad:2,iPhone Duo:1")
        self.assertEqual(r.returncode, 0, r.stderr)
        duo = [d for d in self.devices() if d["deviceTypeIdentifier"] == "T.iPhone-Duo"]
        self.assertEqual(len(duo), 1)
        self.assertEqual(duo[0]["runtime"], "R.iOS-27-1")

    # ---- preflight --------------------------------------------------------

    def test_preflight_counts_devices_outside_the_pool(self):
        self.write_state([self.outside("Booted %d" % i, state="Booted") for i in range(8)])
        r = self.run_sy("preflight")
        self.assertEqual(r.returncode, 1)
        self.assertIn("8 simulators are booted", r.stdout)

    def test_preflight_respects_the_memory_floor(self):
        self.set_free(20)
        r = self.run_sy("preflight")
        self.assertEqual(r.returncode, 1)
        self.assertIn("20% of memory is free", r.stdout)
        self.set_free(25)
        self.assertEqual(self.run_sy("preflight").returncode, 0)

    # ---- acquire and release ----------------------------------------------

    def test_acquire_leases_distinct_devices_per_owner(self):
        self.run_sy("init")
        a = self.run_sy("acquire", owner="/work/a")
        b = self.run_sy("acquire", owner="/work/b")
        a2 = self.run_sy("acquire", owner="/work/a")
        ua, ub, ua2 = (x.stdout.split()[1] for x in (a, b, a2))
        self.assertNotEqual(ua, ub)
        self.assertEqual(ua, ua2)
        self.assertIn("already yours", a2.stdout)
        booted = [d for d in self.devices() if d["state"] == "Booted"]
        self.assertEqual(len(booted), 2)

    def test_acquire_never_takes_a_booted_or_leased_device(self):
        self.run_sy("init", "--spec", "iphone:2")
        self.run_sy("acquire", owner="/work/a")
        st = load(self.state)
        other = [d for d in st["devices"] if d["state"] == "Shutdown"][0]
        other["state"] = "Booted"          # booted by hand, no lease
        dump(st, self.state)
        r = self.run_sy("acquire", owner="/work/c")
        self.assertEqual(r.returncode, 1)
        self.assertIn("booted or leased", r.stdout)

    def test_acquire_takes_a_stale_lease_on_a_shut_down_device(self):
        self.run_sy("init", "--spec", "iphone:1")
        udid = self.devices()[0]["udid"]
        lease = os.path.join(self.tmp, "home", "leases", udid)
        os.makedirs(lease)
        dump({"owner": "/gone/worktree", "since": time.time() - 13 * 3600}, os.path.join(lease, "lease.json"))
        r = self.run_sy("acquire", owner="/work/a")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("stale lease", r.stdout)

    def test_release_wipes_user_apps_and_snapshots_and_drops_the_lease(self):
        self.run_sy("init", "--spec", "iphone:1")
        udid = self.run_sy("acquire").stdout.split()[1]
        st = load(self.state)
        st["devices"][0]["apps"] = {"com.example.app": "User", "com.apple.Preferences": "System"}
        dump(st, self.state)
        snap = self.snapshot(udid)
        r = self.run_sy("release", udid)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self.calls()
        self.assertIn("simctl uninstall %s com.example.app" % udid, calls)
        self.assertNotIn("simctl uninstall %s com.apple.Preferences" % udid, calls)
        self.assertIn("simctl keychain %s reset" % udid, calls)
        self.assertEqual(self.devices()[0]["state"], "Shutdown")
        self.assertFalse(os.path.exists(snap))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "home", "leases", udid)))

    def test_release_refuses_another_owners_device_and_outsiders(self):
        self.write_state([self.outside("Theirs", state="Booted")])
        self.run_sy("init", "--spec", "iphone:1")
        udid = self.run_sy("acquire", owner="/work/a").stdout.split()[1]
        r = self.run_sy("release", udid, owner="/work/b")
        self.assertEqual(r.returncode, 1)
        self.assertIn("another agent", r.stderr)
        self.assertEqual(self.run_sy("release", "OUT-THEIRS").returncode, 2)
        self.assertEqual([d["state"] for d in self.devices() if d["udid"] == "OUT-THEIRS"], ["Booted"])

    # ---- retire and tidy --------------------------------------------------

    def test_retire_dry_run_then_apply(self):
        code = os.path.join(self.tmp, "code")
        os.makedirs(code)
        with open(os.path.join(code, "test.sh"), "w") as f:
            f.write('xcodebuild -destination "name=Named In Script"\n')
        self.write_state([self.outside("Old One"), self.outside("Booted One", state="Booted"),
                          self.outside("Fresh One", used=now_iso(2)), self.outside("Named In Script")])
        self.run_sy("init", "--spec", "iphone:1")
        dry = self.run_sy("retire", "--code", code)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertEqual(len(self.devices()), 5)          # nothing deleted on a dry run
        self.assertIn("Would delete 1 devices", dry.stdout)
        r = self.run_sy("retire", "--apply", "--code", code)
        names = sorted(d["name"] for d in self.devices())
        self.assertEqual(names, ["Booted One", "Fresh One", "Named In Script", "Simyard iPhone 1"], r.stdout)

    def test_retire_keeps_a_name_hidden_by_a_prefix_or_in_ci(self):
        code = os.path.join(self.tmp, "code")
        os.makedirs(os.path.join(code, ".github", "workflows"))
        with open(os.path.join(code, "run.sh"), "w") as f:
            f.write('xcodebuild -destination "name=Rex Duo 2"\n')
        with open(os.path.join(code, ".github", "workflows", "ci.yml"), "w") as f:
            f.write("destination: name=CI Phone\n")
        self.write_state([self.outside("Rex Duo"), self.outside("Rex Duo 2"), self.outside("CI Phone")])
        self.run_sy("init", "--spec", "iphone:1")
        self.run_sy("retire", "--apply", "--code", code)
        names = sorted(d["name"] for d in self.devices())
        # "Rex Duo" is a prefix of a named device, so it is kept too: the search errs towards keeping.
        self.assertEqual(names, ["CI Phone", "Rex Duo", "Rex Duo 2", "Simyard iPhone 1"])

    def test_tidy_clears_only_idle_shut_down_caches(self):
        idle, fresh, booted = (self.outside(n, state=s, used=u) for n, s, u in
                               (("Idle", "Shutdown", OLD), ("Fresh", "Shutdown", now_iso(1)), ("On", "Booted", OLD)))
        gone = self.outside("Gone", available=False)
        gone["runtime"] = "R.iOS-17-0"                          # no image installed: really gone
        unmatched = self.outside("Unmatched", available=False)  # image installed, just not matched now
        self.write_state([idle, fresh, booted, gone, unmatched])
        paths = {d["name"]: self.snapshot(d["udid"]) for d in (idle, fresh, booted)}
        dry = self.run_sy("tidy")
        self.assertTrue(all(os.path.exists(p) for p in paths.values()))
        self.assertIn("1 shut-down devices", dry.stdout)
        self.run_sy("tidy", "--apply")
        self.assertFalse(os.path.exists(paths["Idle"]))
        self.assertTrue(os.path.exists(paths["Fresh"]) and os.path.exists(paths["On"]))
        names = [d["name"] for d in self.devices()]
        self.assertNotIn("Gone", names)
        self.assertIn("Unmatched", names)
        self.assertNotIn("simctl delete unavailable", self.calls())

    def test_tidy_keeps_a_cache_that_is_held_open(self):
        idle = self.outside("Idle")
        self.write_state([idle])
        path = self.snapshot(idle["udid"])
        with open(os.path.join(path, "snap.bin"), "rb"):
            self.run_sy("tidy", "--apply")
            self.assertTrue(os.path.exists(path))
        self.run_sy("tidy", "--apply")
        self.assertFalse(os.path.exists(path))

    def test_status_json_reports_the_pool_and_outsiders(self):
        self.write_state([self.outside("Theirs", state="Booted")])
        self.run_sy("init", "--spec", "iphone:2")
        self.run_sy("acquire", owner="/work/a")
        r = self.run_sy("status", "--json")
        s = json.loads(r.stdout)
        self.assertEqual((s["cap"], s["booted"], len(s["pool"]), s["outside"]["count"]), (8, 2, 2, 1))
        self.assertEqual(sum(1 for p in s["pool"] if p["lease"]), 1)
        self.assertEqual(s["outside"]["booted"][0]["name"], "Theirs")


if __name__ == "__main__":
    unittest.main(verbosity=1)
