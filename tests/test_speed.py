#!/usr/bin/env python3
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, "speed.json")
TIGHT = {"gl", "redraws", "uploaded", "copied"}
PHASES = {
    "waiting": (4, 0, 2, False),
    "full view": (2, 120, 2, True),
    "hidden, with the map": (4, 0, 2, True),
    "hidden": (4, 0, 2, False),
    "full view (8-inch cluster)": (2, 120, 1, False),
}
METRICS = {
    "code": "bytes of code run",
    "copied": "bytes copied by memcpy",
    "uploaded": "bytes uploaded to OpenGL",
    "gl": "OpenGL calls",
    "redraws": "redraws requested",
    "calls": "host/OS calls",
    "wakes": "thread wakeups",
    "looks": "DiPO.exe memory reads",
    "cluster_writes": "cluster display flips",
}


def validate(name, g):
    seconds, frames, kind, map_active = PHASES[name]
    if g["seconds"] != seconds or any(g[k] != frames for k in ("came", "decoded", "drawn")):
        raise ValueError(f"{name}: expected {frames} frames in {seconds}s, got "
                         "%(came)d sent, %(decoded)d decoded, %(drawn)d drawn in %(seconds)gs" % g)
    if any(len(g[k]) != frames for k in ("sent", "outputs", "renders")):
        raise ValueError(f"{name}: incomplete frame timestamps")
    if frames and (g["size"] != [748, 856] or not g["gl"]):
        raise ValueError(f"{name}: expected 748x856 playback")
    if not frames and (g["gl"] or g["redraws"] or g["uploaded"]):
        raise ValueError(f"{name}: graphics work while idle")
    start = g["start"]
    end = start + seconds * 1000
    for i, (sent, (decoded, ready), (drawn, shown)) in enumerate(zip(g["sent"], g["outputs"], g["renders"])):
        seq = g["first"] + i
        if decoded != seq or drawn != seq:
            raise ValueError(f"{name}: expected frame {seq}, decoded {decoded}, drew {drawn}")
        if not (start <= sent <= ready <= shown <= end and shown - ready < 1 and shown - sent < 1000 / 60):
            raise ValueError(f"{name}: frame {seq} sent at {sent}, decoded at {ready}, drawn at {shown}")
        if i and abs(sent - g["sent"][i - 1] - 1000 / 60) > 0.01:
            raise ValueError(f"{name}: frame {seq} outside 60 fps cadence")

    if g["map_active"] != map_active or g["kind"] != kind or g["cluster_writes"] != len(g["flips"]):
        raise ValueError(f"{name}: unexpected cluster state or write count")
    if not map_active:
        if g["flips"] or g["buffers"]:
            raise ValueError(f"{name}: unexpected map activity")
        return
    if len(set(g["buffers"])) != 2 or len(g["flips"]) < 30:
        raise ValueError(f"{name}: expected two map buffers and at least 30 flips")
    previous, last = None, start
    for when, r1, a, r2, b in g["flips"]:
        if (r1, r2) != (0x1B6, 0x1B7) or a != b or a not in g["buffers"] or a == previous:
            raise ValueError(f"{name}: map buffers did not alternate on both registers")
        if not last <= when <= min(end, last + 100):
            raise ValueError(f"{name}: irregular map cadence at {when}")
        previous, last = a, when
    if end - last > 100:
        raise ValueError(f"{name}: map stopped before playback ended")


def measurements(stdout):
    got = {}
    for line in stdout.splitlines():
        if line.startswith("count "):
            name, _, data = line[6:].partition(" {")
            if name in got or name not in PHASES:
                raise ValueError(f"duplicate or unknown phase {name}")
            g = json.loads("{" + data)
            validate(name, g)
            got[name] = {k: g[k] for k in METRICS}
    if list(got) != list(PHASES):
        raise ValueError(f"expected phases {list(PHASES)}, got {list(got)}")
    return got


def within_budget(metric, total, baseline):
    return total * 100 <= baseline * (102 if metric in TIGHT else 110)


def main():
    runs = []
    for story in ("speed", "speed8"):
        ran = subprocess.run(
            [sys.executable, os.path.join(HERE, "test_unit.py"), story],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if ran.returncode:
            sys.exit(ran.stdout + f"FAILED: {story} story did not complete as expected")
        runs.append(ran.stdout)
    try:
        measured = measurements("\n".join(runs))
    except (ValueError, KeyError, TypeError) as error:
        sys.exit(f"FAILED: invalid speed measurements: {error}")

    if "--accept" in sys.argv:
        with open(BASELINE, "w") as f:
            json.dump(measured, f, indent=2)
            f.write("\n")
        print("Recorded window totals in tests/speed.json")
        return

    if not os.path.exists(BASELINE):
        sys.exit("FAILED: tests/speed.json missing; run with --accept first")
    with open(BASELINE) as f:
        noted = json.load(f)
    failed, improved = False, []
    for name, values in measured.items():
        seconds, frames, _, _ = PHASES[name]
        per = frames or seconds
        unit = "frame" if frames else "second"
        for k, total in values.items():
            old = noted[name][k]
            ok = within_budget(k, total, old)
            failed |= not ok
            label = f"{name}, per {unit}: {METRICS[k]}"
            pct = f" ({100 * total / old - 100:+.1f}%)" if old else ""
            detail = f"{label}   {total / per:.3f} vs {old / per:.3f}{pct}"
            print("ok    " if ok else "FAILED", detail)
            if total * 100 < old * 90:
                improved.append(detail)
    if improved:
        print("\nImproved by >10%. Run with --accept to tighten tests/speed.json:\n  " + "\n  ".join(improved))
    if failed:
        sys.exit("Regression detected. If intentional, run with --accept and commit tests/speed.json.")


if __name__ == "__main__":
    main()
