#!/usr/bin/env python3
import os
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

from ihu import manifest, toolchain

HERE = Path(__file__).resolve().parent
SDK = HERE / "ihu" / "openihu"
SRC = HERE / "src"
THIRD_PARTY = HERE / "third_party"
FFMPEG = THIRD_PARTY / "ffmpeg"
APP = HERE / "app"
OUT = HERE / "build" / "onlycarplay"
PKG = OUT / "pkg"
METER = OUT / "meter"
METER_EXE = "Meter.exe"
MAIN_PRIORITY = 251
CONF = manifest.read_conf(APP / "app.conf")

SOURCES = (
    "sys.c",
    "h264.c",
    "map_rows.c",
    "navigation.c",
    "decoder.c",
    "gl_view.c",
    "cluster.c",
    "song.c",
    "dipo.c",
    "inside.c",
    "into.c",
    "menu.c",
    "ring.c",
    "pinch.c",
    "reconnect.c",
    "touch.c",
    "carplay.c",
    "shell.cpp",
    "main.cpp",
)


ONLY_8_BIT = ("h264qpel.c", "h264dsp.c", "h264pred.c")


def map_decoder(tc):
    sources = sorted(p for glob in ("lib*/*.c", "lib*/arm/*.[cS]") for p in FFMPEG.glob(glob)
                     if not p.name.endswith("_template.c") and p.name not in ("neon.S", "asm.S"))
    sources += [SRC / "soft.c", SRC / "soft_back.S"]
    flags = tc.cflags + ["-I", SRC / "ffmpeg", "-I", SRC / "ffmpeg" / "libc", "-I", FFMPEG, "-w", "-std=c11",
                         "-fno-math-errno", "-DHAVE_AV_CONFIG_H", "-mfpu=neon", "-ffile-prefix-map=%s=." % HERE]
    objdir = OUT / "map"
    objdir.mkdir(parents=True, exist_ok=True)

    def compile_one(src):
        obj = objdir / ("-".join(src.relative_to(HERE).parts) + ".o")
        extra = ["-Dswitch(x)=switch(only_##x)", "-Donly_bit_depth=8", "-Donly_codec_id=AV_CODEC_ID_H264"] if src.name in ONLY_8_BIT else []
        subprocess.run(tc.cc + flags + extra + ["-c", "-o", obj, src], check=True)
        return str(obj)

    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        return list(pool.map(compile_one, sources))


def build_binary():
    tc = toolchain.Ihu(str(SDK), str(OUT))
    tc.cflags += ["-ffunction-sections", "-fdata-sections"]
    decoder = map_decoder(tc)
    tc.imports("coredll", [SDK / "spec" / "coredll.spec", SRC / "coredll_extra.spec"])
    tc.cxx_imports("qt", SRC / "qt.imports")
    flags = tc.cflags + [
        "-Wall", "-Wextra", "-Wno-c23-extensions", "-Wframe-larger-than=3900",
        "-ffile-prefix-map=%s=." % HERE,
        '-DAPP_NAME="%s"' % CONF["ApplicationName"],
        '-DAPP_VERSION="%s"' % CONF["VersionName"],
        '-DAPP_ID="%s"' % CONF["PackageID"],
    ]
    objdir = OUT / "obj"
    shutil.rmtree(objdir, ignore_errors=True)
    objdir.mkdir(parents=True, exist_ok=True)

    def compile_one(name):
        src = SRC / name
        obj = objdir / (src.stem + ".o")
        compiler = tc.cxx + ["-nostdinc++", "-Wno-unused-command-line-argument"] + tc.cxxflags if src.suffix == ".cpp" else tc.cc
        extra = ["-mfpu=neon"] if src.name == "map_rows.c" else []
        subprocess.run(compiler + flags + extra + ["-c", "-o", obj, src], check=True)
        return str(obj)

    with ThreadPoolExecutor() as pool:
        objects = list(pool.map(compile_one, SOURCES))
    return tc.link(CONF["ViewProcess"], objects + decoder, ["coredll", "qt"])


def render_icon(side, share):
    glyph = Image.new("L", (1080, 1080))
    draw = ImageDraw.Draw(glyph)
    draw.arc((20, 10, 1080, 1070), 40, 320, 255, 104)
    for end in ((916, 233), (916, 847)):
        draw.circle(end, 52, 255)
    triangle = [(454, 384), (728, 540), (454, 696)]
    draw.polygon(triangle, 255)
    draw.line(triangle + triangle[:2], 255, 64, "curve")
    inner = round(side * share)
    mask = Image.new("L", (side, side))
    mask.paste(glyph.resize((inner, inner), Image.Resampling.LANCZOS), ((side - inner) // 2, (side - inner) // 2))
    icon = Image.new("RGBA", (side, side), "white")
    icon.putalpha(mask)
    return icon


def package():
    exe = build_binary()
    shutil.rmtree(PKG, ignore_errors=True)
    (PKG / "qml").mkdir(parents=True)
    qml = (APP / "qml" / "main.qml").read_bytes()
    (PKG / "qml" / "main.qml").write_bytes(qml.replace(b"@APP_VERSION@", CONF["VersionName"].encode("ascii")))
    for name, side, share in (("app_pane", 84, 0.66), ("icon", 84, 0.66), ("mini", 80, 0.72), ("tile_icon", 176, 0.76)):
        render_icon(side, share).save(PKG / (name + ".png"))
    shutil.copy(exe, PKG)
    licenses = PKG / "licenses"
    licenses.mkdir()
    shutil.copy(HERE / "LICENSE", licenses / "GPL-2.0.txt")
    shutil.copy(SDK / "LICENSE", licenses / "openihu.txt")
    shutil.copy(HERE / "NOTICE.txt", licenses / "NOTICE.txt")
    shutil.copy(THIRD_PARTY / "CarPlay-Core.txt", licenses)
    shutil.copy(FFMPEG / "COPYING.LGPLv2.1", licenses / "ffmpeg-COPYING.LGPLv2.1")
    shutil.copy(FFMPEG / "CREDITS", licenses / "ffmpeg-CREDITS")
    manifest.write_manifest(CONF, PKG / "ManifestFile.ini")
    size = sum(f.stat().st_size for f in PKG.rglob("*") if f.is_file())
    print(f"{CONF['ApplicationName']} package: {PKG} ({size:,} bytes)")


def read_map(exe):
    found = re.findall(r"^ 000(\d):[0-9a-f]{8} {7}(\S+) +([0-9a-f]{16}) +(\S+)$", Path(exe + ".map").read_text(), re.M)
    return [(int(at, 16), name, section) for section, name, at, _ in found]


def read_image(exe, at):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
    for i in range(struct.unpack_from("<H", data, pe + 6)[0]):
        name, bytes_, start, stored, offset = struct.unpack_from("<8s4I", data, table + 40 * i)
        if base + start <= at < base + start + bytes_:
            return data[offset + at - base - start:][:min(bytes_, stored) & ~3]
    raise ValueError(hex(at))


def shell_offsets(tc, flags):
    source, listing = METER / "offsets.cpp", METER / "offsets.s"
    names = {"FRAMES": "frames", "CHANGING": "changing", "VISIBLE": "window_visible", "RENDER_PENDING": "render_pending"}
    source.write_text('#include "shell.cpp"\n' + "".join(
        f'extern "C" const unsigned {k} = __builtin_offsetof(Shell, {v});\n' for k, v in names.items()))
    subprocess.run(tc.cxx + ["-nostdinc++", "-w", "-fno-access-control", "-I", SRC] + tc.cxxflags + flags
                   + ["-S", "-o", listing, source], check=True)
    at = {k: int(re.search(rf"^{k}:\n\s+\.long\s+(\d+)", listing.read_text(), re.M)[1]) for k in names}
    at["FIRST"], at["LAST"] = sorted((at["FRAMES"], at["RENDER_PENDING"]))
    return [f"#define SHELL_{k} {v}u" for k, v in at.items()]


def meter_header(tc, flags, exe, letters):
    symbols = read_map(exe)
    places = {}
    for at, name, _ in symbols:
        places.setdefault(name, []).append(at)
    source = (SRC / "meter.c").read_text()
    lines = []
    words = re.findall(r"\bX\((\w+), (?:\d|SLOTS)\)", source) + re.findall(r"\bAT_(\w+)\b(?!#)", source)
    for name in sorted(set(words) - {""}):
        if len(places.get(name, ())) != 1:
            sys.exit(f"The meter needs {name}, which {exe} has {len(places.get(name, ()))} times")
        lines.append(f"#define AT_{name} {places[name][0]:#x}u")
    text = read_image(exe, 0x11000)
    total = 0x811C9DC5
    for word, in struct.iter_unpack("<I", text):
        total = (total ^ word) * 0x01000193 & 0xFFFFFFFF
    threads = {}
    for path in sorted(SRC.glob("*.c*")):
        for name, priority in re.findall(r"sys_spawn_thread\((\w+),[^;]*?, (\d+)\)", path.read_text()):
            if int(priority) != MAIN_PRIORITY:
                threads.setdefault(int(priority), []).append(name)
    functions = {}
    for at, name, section in symbols:
        if section == "1" and not name.startswith((".L", "$")):
            member = re.match(r"\?(\w+)@(\w+)@@", name)
            functions.setdefault(at & ~1, f"{member[2]}::{member[1]}" if member else name)
    joined = "\n".join(f'  "{functions[at]}\\0"' for at in sorted(functions))
    lines += [
        f'#define METER_LETTERS "{letters}"',
        f"#define METER_ID {int.from_bytes(letters.encode(), 'little')}u",
        f'#define METER_VERSION "{CONF["VersionName"]}"',
        f'#define METER_EXE L"{METER_EXE}"',
        f'#define APP_EXE L"{CONF["ViewProcess"]}"',
        "#define APP_TEXT 0x11000u",
        f"#define APP_TEXT_BYTES {len(text):#x}u",
        f"#define APP_SUM {total:#x}u",
        *shell_offsets(tc, flags),
        "static const struct { int priority; const char *name; } THREAD_NAMES[] = { %s };"
        % ", ".join('{ %d, "%s" }' % (k, "/".join(v)) for k, v in sorted(threads.items())),
        "static const u32 FUNCTION_AT[] = { %s };" % ", ".join(map("{:#x}u".format, sorted(functions))),
        "static const char FUNCTION_NAMES[] =",
        joined + ";",
    ]
    (Path(tc.inc) / "meter_build.h").write_text("\n".join(lines) + "\n")


def build_meter(letters):
    shutil.rmtree(METER, ignore_errors=True)
    tc = toolchain.Ihu(str(SDK), str(METER))
    tc.cflags += ["-ffunction-sections", "-fdata-sections"]
    tc.imports("coredll", [SDK / "spec" / "coredll.spec", SRC / "coredll_extra.spec"])
    flags = tc.cflags + ["-Wall", "-Wextra", "-Wframe-larger-than=3900",
                         "-ffile-prefix-map=%s=." % HERE, '-DAPP_NAME=""', '-DAPP_VERSION=""', '-DAPP_ID=""']
    meter_header(tc, flags, str(OUT / CONF["ViewProcess"]), letters)
    subprocess.run(tc.cc + flags + ["-c", "-o", METER / "meter.o", SRC / "meter.c"], check=True)
    exe = tc.link(METER_EXE, [str(METER / "meter.o")], ["coredll"])
    pkg = METER / "pkg"
    shutil.copytree(PKG, pkg)
    shutil.copy(exe, pkg)
    ini = pkg / "ManifestFile.ini"
    text = ini.read_text("utf-16")
    service = f'ServiceProcessName{text.count("ServiceProcessName") + 1}     = "{METER_EXE}"\n'
    ini.write_text(text.replace("QtVersionRequirement", service + "QtVersionRequirement", 1), "utf-16", newline="\n")
    build_usb(letters, pkg, METER / "usb")
    vbf, = (METER / "usb").glob("*.vbf")
    vbf.rename(vbf.with_stem(vbf.stem + "_meter"))


def build_usb(letters, pkg=PKG, out=OUT / "usb"):
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([
        sys.executable, HERE / "ihu" / "vbf.py", "pack", pkg, out,
        "--sw-version", letters, "--app-version", CONF["VersionName"],
    ])


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        package()
    elif len(args) == 2 and args[0] in ("usb", "meter") and re.fullmatch("[A-Z]{2}", args[1]):
        package()
        (build_usb if args[0] == "usb" else build_meter)(args[1])
    else:
        sys.exit("Usage: python build.py [usb|meter <AA-ZZ>]")
