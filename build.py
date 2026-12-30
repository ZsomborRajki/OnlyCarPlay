#!/usr/bin/env python3
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from ihu import manifest, toolchain

HERE = Path(__file__).resolve().parent
SDK = HERE / "ihu" / "openihu"
SRC = HERE / "src"
APP = HERE / "app"
ICON_SRC = HERE / "assets" / "icon.png"
OUT = HERE / "build" / "iplayview"
PKG = OUT / "pkg"
CONF = manifest.read_conf(APP / "app.conf")

DIAG = os.environ.get("IPLAYVIEW_DIAG") == "1"
NO_MIRROR = DIAG and os.environ.get("IPLAYVIEW_DIAG_NO_MIRROR") == "1"
PIPELINED = os.environ.get("IPLAYVIEW_NV12_PIPELINED") == "1"
UNCACHED = os.environ.get("IPLAYVIEW_UNCACHED_BGRA") == "1"
if UNCACHED and (not DIAG or NO_MIRROR or PIPELINED or os.environ.get("IPLAYVIEW_DIRECT_BGRA") != "1"):
    raise ValueError("Uncached BGRA requires the standard performance build with direct BGRA enabled")
GRAPHICS_DIAG = not DIAG and os.environ.get("IPLAYVIEW_GRAPHICS_DIAG") == "1"
if DIAG:
    CONF["VersionName"] += "-perf-nomirror" if NO_MIRROR else "-perf"
    if PIPELINED and not NO_MIRROR:
        CONF["VersionName"] += "-pipelined"
    if UNCACHED:
        CONF["VersionName"] += "-uncached"
elif GRAPHICS_DIAG:
    CONF["VersionName"] += "-graphics"

SOURCES = (
    "sys.c",
    "h264.c",
    "nv12.c",
    "decoder.c",
    "gl_view.c",
    "cluster.c",
    "dipo.c",
    "ring.c",
    "touch.c",
    "carplay.c",
    "shell.cpp",
    "main.cpp",
)


def build_binary():
    tc = toolchain.Ihu(str(SDK), str(OUT))
    tc.cflags += ["-ffunction-sections", "-fdata-sections"]
    tc.imports("coredll", [SDK / "spec" / "coredll.spec", SRC / "coredll_extra.spec"])
    tc.cxx_imports("qt", SRC / "qt.imports")
    flags = tc.cflags + [
        "-Wall", "-Wextra", "-Wframe-larger-than=3900",
        "-ffile-prefix-map=%s=." % HERE,
        '-DAPP_NAME="%s"' % CONF["ApplicationName"],
        '-DAPP_VERSION="%s"' % CONF["VersionName"],
    ]
    for option in ("IPLAYVIEW_CROP_CHECK", "IPLAYVIEW_DIRECT_BGRA", "IPLAYVIEW_CONNECT_MARKER", "IPLAYVIEW_DIAG"):
        if os.environ.get(option) == "1":
            flags.append("-D" + option + "=1")
    if GRAPHICS_DIAG:
        flags.append("-DIPLAYVIEW_GRAPHICS_DIAG=1")
    if UNCACHED:
        flags.append("-DIPLAYVIEW_UNCACHED_BGRA=1")
    if NO_MIRROR:
        flags.append("-DIPLAYVIEW_DIAG_NO_MIRROR=1")
    objdir = OUT / "obj"
    shutil.rmtree(objdir, ignore_errors=True)
    objdir.mkdir(parents=True, exist_ok=True)

    def compile_one(name):
        src = SRC / name
        obj = objdir / (src.stem + ".o")
        compiler = tc.cxx + ["-nostdinc++", "-Wno-unused-command-line-argument"] + tc.cxxflags if src.suffix == ".cpp" else tc.cc
        extra = ["-mfpu=neon"] if name == "nv12.c" else []
        if name == "nv12.c" and PIPELINED:
            src = HERE / "tests" / "nv12_pipelined.c"
        subprocess.run(compiler + flags + extra + ["-c", "-o", obj, src], check=True)
        return str(obj)

    sources = SOURCES + (("diag.c",) if DIAG else ())
    with ThreadPoolExecutor() as pool:
        objects = list(pool.map(compile_one, sources))
    return tc.link(CONF["ViewProcess"], objects, ["coredll", "qt"])


def render_icon(side, share):
    with Image.open(ICON_SRC).convert("RGBA") as raw:
        alpha = raw.getchannel("A")
    inner = round(side * share)
    mask = alpha.resize((inner, inner), Image.Resampling.LANCZOS)
    canvas_a = Image.new("L", (side, side), 0)
    canvas_a.paste(mask, ((side - inner) // 2, (side - inner) // 2))
    canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    canvas.putalpha(canvas_a)
    return canvas


def package():
    exe = build_binary()
    if PKG.exists():
        shutil.rmtree(PKG)
    (PKG / "qml").mkdir(parents=True)
    qml = (APP / "qml" / "main.qml").read_bytes()
    report = (APP / "qml" / "report.inc").read_bytes() if DIAG or GRAPHICS_DIAG else b""
    qml = qml.replace(b"@REPORT_CONTROL@", report)
    (PKG / "qml" / "main.qml").write_bytes(qml.replace(b"@APP_VERSION@", CONF["VersionName"].encode("ascii")))
    for name, side, share in (("app_pane", 84, 0.66), ("icon", 84, 0.66), ("mini", 80, 0.72), ("tile_icon", 176, 0.76)):
        render_icon(side, share).save(PKG / (name + ".png"))
    shutil.copy(exe, PKG)
    (OUT / "crop-check").write_text("1" if os.environ.get("IPLAYVIEW_CROP_CHECK") == "1" else "0")
    (OUT / "uncached-bgra").write_text("1" if UNCACHED else "0")
    (OUT / "direct-bgra").write_text("1" if os.environ.get("IPLAYVIEW_DIRECT_BGRA") == "1" else "0")
    (OUT / "connect-marker").write_text("1" if os.environ.get("IPLAYVIEW_CONNECT_MARKER") == "1" else "0")
    (OUT / "graphics-diag").write_text("1" if GRAPHICS_DIAG else "0")
    (OUT / "diag").write_text("1" if DIAG else "0")
    (OUT / "diag-no-mirror").write_text("1" if NO_MIRROR else "0")
    (OUT / "nv12-pipelined").write_text("1" if PIPELINED else "0")
    licenses = PKG / "licenses"
    licenses.mkdir()
    shutil.copy(HERE / "LICENSE", licenses / "GPL-2.0.txt")
    shutil.copy(SDK / "LICENSE", licenses / "openihu.txt")
    shutil.copy(HERE / "NOTICE.txt", licenses / "NOTICE.txt")
    manifest.write_manifest(CONF, PKG / "ManifestFile.ini")
    size = sum(f.stat().st_size for f in PKG.rglob("*") if f.is_file())
    print(f"{CONF['ApplicationName']} package: {PKG} ({size:,} bytes)")


def build_usb(letters):
    out = OUT / "usb"
    if out.exists():
        shutil.rmtree(out)
    subprocess.check_call([
        sys.executable, HERE / "ihu" / "vbf.py", "pack", PKG, out,
        "--sw-version", letters, "--app-version", CONF["VersionName"],
    ])
    vbf = next(out.glob("*.vbf"))
    target = out / f"{CONF['ApplicationName']}_v{CONF['VersionName']}.vbf"
    if vbf != target:
        vbf.rename(target)
        print(f"renamed {vbf.name} -> {target.name}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        package()
    elif len(args) == 2 and args[0] == "usb" and re.fullmatch("[A-Z]{2}", args[1]):
        package()
        build_usb(args[1])
    else:
        sys.exit("Usage: python build.py [usb <AA-ZZ>]")
