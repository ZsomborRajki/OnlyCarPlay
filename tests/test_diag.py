#!/usr/bin/env python3
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = str(ROOT / "build.py")
UNIT = str(ROOT / "tests" / "test_unit.py")
PACKAGE = str(ROOT / "tests" / "test_package.py")
PAGE = str(ROOT / "tests" / "test_page.py")
SPEED = str(ROOT / "tests" / "test_speed.py")

DIAG_STORIES = (
    "frame_schedule",
    "clustermixed",
    "diag_export",
    "diag_usb_poll",
    "diag_export_error",
    "diag_export_retry",
    "diag_export_handoff_retry",
    "boot_phone",
    "boot_replaced",
    "usb_settle",
    "usb_early",
    "usb_reassert",
    "usb_preconnected_gap",
    "usb_native_first",
    "usb_native_transition",
    "usb_native_slow",
    "usb_native_silent",
    "usb_native_staged",
    "usb_native_stream",
    "usb_spontaneous_during_claim",
    "usb_spontaneous_during_yield",
    "usb_gap",
    "usb_gap_delayed_stop",
    "usb_gap_delayed_owner",
    "usb_gap_home",
    "usb_gap_camera",
    "usb_gap_timeout",
    "unplugmidstop",
    "unplugmidgrant",
    "unplugcluster",
    "swapinputrect",
    "swapthreadrect",
    "lingeringowner",
    "lingeringstream",
    "ownerstop",
    "ownerstopinput",
    "ownerstopscreen",
    "ownerstopsession",
    "ownerstopread",
    "ownerstoprenew",
    "ownerstopcamera",
    "ownerstopcall",
    "ownerstoppopup",
    "streamread",
    "unplugboth",
    "unplugread",
    "unplugstream",
    "unplugreplace",
    "diag_matched_runs",
    "diag_cluster8",
    "diag_superseded_vs_failures",
    "diag_covered_and_redraw",
    "diag_bounded_log",
    "diag_tick_fallback",
    "diag_qpc_non1mhz",
)


def run(cmd, env=None):
    merged = os.environ.copy()
    for key in ("IPLAYVIEW_DIAG", "IPLAYVIEW_GRAPHICS_DIAG", "IPLAYVIEW_DIAG_NO_MIRROR",
                "IPLAYVIEW_CONNECT_MARKER", "IPLAYVIEW_DIRECT_BGRA", "IPLAYVIEW_UNCACHED_BGRA", "IPLAYVIEW_NV12_PIPELINED", "IPLAYVIEW_CROP_CHECK"):
        merged.pop(key, None)
    if env:
        merged.update(env)
    proc = subprocess.run(cmd, env=merged, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if proc.returncode:
        sys.exit(proc.stdout + f"FAILED: {' '.join(cmd)}")
    return proc.stdout


def print_matched_comparison(stdout):
    for line in stdout.splitlines():
        if line.startswith("diag_summary "):
            data = json.loads(line[len("diag_summary "):])
            print("\nMatched runs (mirroring on vs off):")
            for tag in ("on", "off"):
                r = data[tag]
                cf = r["center_frames"]
                cs = r["center_superseded"]
                ce = r["center_failures"]
                mf = r["cluster_frames"]
                print(
                    f"  mirror={r['session']['mirror']} ({r['session']['size']}, {r['session']['duration_ms']} ms): "
                    f"center arrived={cf['arrived']} decoded={cf['decoded']} drawn={cf['drawn']} "
                    f"superseded={cs['total']} failures={ce['total']} | "
                    f"cluster flips={mf['flips']} superseded={mf['superseded']} failures={mf['failures']}"
                )
                for group in ("center_timings_us", "cluster_timings_us"):
                    for label, st in r[group].items():
                        if st["n"]:
                            print(f"    {label}: n={st['n']} p50={st['p50']}us p95={st['p95']}us")
            return
    sys.exit("FAILED: diag_matched_runs did not emit diag_summary")


def main():
    try:
        print("== Building IPLAYVIEW_DIAG=1 ==")
        run([sys.executable, BUILD], {"IPLAYVIEW_DIAG": "1"})
        run([sys.executable, PACKAGE])
        run([sys.executable, PAGE])
        matched_out = ""
        for story in DIAG_STORIES:
            out = run([sys.executable, UNIT, story])
            print(out, end="")
            if story == "diag_matched_runs":
                matched_out = out
        print_matched_comparison(matched_out)

        print("\n== Verifying performance diagnostics take precedence over graphics probes ==")
        run([sys.executable, BUILD], {"IPLAYVIEW_DIAG": "1", "IPLAYVIEW_GRAPHICS_DIAG": "1"})
        run([sys.executable, PACKAGE])
        print(run([sys.executable, UNIT, "diag_export"]), end="")

        print("\n== Verifying explicit graphics export ==")
        run([sys.executable, BUILD], {"IPLAYVIEW_GRAPHICS_DIAG": "1"})
        run([sys.executable, PACKAGE])
        print(run([sys.executable, UNIT, "graphics"]), end="")
        print(run([sys.executable, UNIT, "graphics_no_target"]), end="")

        perf = {"IPLAYVIEW_DIAG": "1", "IPLAYVIEW_DIRECT_BGRA": "1"}
        print("\n== Checking per-buffer direct BGRA probes ==")
        run([sys.executable, BUILD], perf)
        for story in ("clustermixed", "clusterstaged", "clusterquery", "clustershortmap", "clusterbadquery"):
            print(run([sys.executable, UNIT, story]), end="")

        print("\n== Checking the pipelined performance comparison ==")
        run([sys.executable, BUILD], {**perf, "IPLAYVIEW_NV12_PIPELINED": "1"})
        run([sys.executable, PACKAGE])
        run([sys.executable, PAGE])
        for story in ("clustermixed", "clusterstaged", "clustercropstock"):
            print(run([sys.executable, UNIT, story]), end="")

        print("\n== Building IPLAYVIEW_DIAG=1 IPLAYVIEW_DIAG_NO_MIRROR=1 ==")
        run([sys.executable, BUILD], {**perf, "IPLAYVIEW_DIAG_NO_MIRROR": "1"})
        run([sys.executable, PACKAGE])
        run([sys.executable, PAGE])
        print(run([sys.executable, UNIT, "diag_build_nomirror"]), end="")
    finally:
        print("\n== Restoring default build ==")
        run([sys.executable, BUILD])

    print("== Verifying default build package and speed baseline ==")
    print(run([sys.executable, PACKAGE]), end="")
    print(run([sys.executable, SPEED]), end="")


if __name__ == "__main__":
    main()
