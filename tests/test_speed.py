#!/usr/bin/env python3
"""Deterministic Unicorn performance regression check for iPlayView.

  build/tools/bin/python build.py && build/tools/bin/python tests/test_speed.py
  build/tools/bin/python tests/test_speed.py --accept   # record new baseline in tests/speed.json

Counts are deterministic across machines (code bytes executed, heap bytes written,
OpenGL bytes uploaded, OpenGL calls, redraw requests, host calls, thread wakeups,
DiPO memory reads, and cluster register flips). They catch CPU/syscall/transfer
regressions automatically, while real head-unit latency still depends on hardware.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, "speed.json")
TIGHT = {"gl": 1.02, "redraws": 1.02, "uploaded": 1.02, "written": 1.02}
METRICS = {
    "code": "bytes of code run",
    "written": "bytes written to memory",
    "uploaded": "bytes uploaded to OpenGL",
    "gl": "OpenGL calls",
    "redraws": "redraws requested",
    "calls": "host/OS calls",
    "wakes": "thread wakeups",
    "looks": "DiPO.exe memory reads",
    "cluster_writes": "cluster display flips",
}

ran = subprocess.run(
    [sys.executable, os.path.join(HERE, "test_unit.py"), "speed"],
    text=True,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
)
got = {}
for line in ran.stdout.splitlines():
    if line.startswith("count "):
        head, _, data = line[6:].partition(" {")
        got[head] = json.loads("{" + data)
if ran.returncode or len(got) != 4:
    sys.exit(ran.stdout + "FAILED: speed story did not complete as expected")

fails, measured = [], {}


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAILED") + " " + what + detail)
    if not ok:
        fails.append(what)


for name, g in got.items():
    if g["came"]:
        check(
            "%s: every frame that comes is decoded and drawn once" % name,
            abs(g["decoded"] - g["came"]) < 3 and abs(g["drawn"] - g["came"]) < 3,
            "   %(came)d came, %(decoded)d decoded, %(drawn)d drawn" % g,
        )
        check(
            "%s: drawn as soon as decoded" % name,
            g["latest"] < 1.0,
            "   at most %.2f ms later" % g["latest"],
        )
    else:
        check(
            "%s: nothing is drawn while idle" % name,
            not g["drawn"] and not g["gl"],
            "   %(drawn)d drawn, %(gl)d gl" % g,
        )
    per = g["came"] or g["seconds"]
    measured[name + (", per frame" if g["came"] else ", per second")] = {
        k: round(g[k] / per, 1) for k in METRICS
    }

if "--accept" in sys.argv:
    if fails:
        sys.exit("FAILED: refusing to record failing baseline")
    with open(BASELINE, "w") as f:
        json.dump(measured, f, indent=2)
        f.write("\n")
    print("Recorded baseline in tests/speed.json")
    sys.exit(0)

if not os.path.exists(BASELINE):
    sys.exit("FAILED: tests/speed.json missing; run with --accept first")

noted, improved = json.load(open(BASELINE)), []
for name, values in measured.items():
    for k, v in values.items():
        old = noted[name][k]
        limit = old * TIGHT.get(k, 1.10) + (0.5 if k in TIGHT else 1.0)
        pct = " (%+.0f%%)" % (100 * v / old - 100) if old else ""
        check("%s: %s" % (name, METRICS[k]), v <= limit, "   %s vs %s%s" % (v, old, pct))
        if old and v < old / 1.10 - 1.0:
            improved.append("%s: %s (%s -> %s)" % (name, METRICS[k], old, v))

if improved:
    print("\nImproved by >10%%; run with --accept to tighten tests/speed.json:\n  " + "\n  ".join(improved))
if fails:
    print("\nRegression detected. If intentional, run with --accept and commit tests/speed.json.")
sys.exit(1 if fails else 0)
