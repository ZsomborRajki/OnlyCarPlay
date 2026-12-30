#!/usr/bin/env python3
import configparser
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ihu import manifest, vbf
from ihu.toolchain import pe_info

OUT = ROOT / "build" / "iplayview"
PACKAGE = OUT / "pkg"
APP = manifest.read_conf(ROOT / "app" / "app.conf")
GRAPHICS = (OUT / "graphics-diag").exists() and (OUT / "graphics-diag").read_text() == "1"
DIAG = (OUT / "diag").exists() and (OUT / "diag").read_text() == "1"
VERSION = APP["VersionName"]
if DIAG:
    VERSION += "-perf"
elif GRAPHICS:
    VERSION += "-graphics"
EXE = APP["ViewProcess"]
ICONS = {"app_pane.png": 84, "icon.png": 84, "mini.png": 80, "tile_icon.png": 176}
COPIES = {
    "qml/main.qml": "app/qml/main.qml",
    "licenses/GPL-2.0.txt": "LICENSE",
    "licenses/openihu.txt": "ihu/openihu/LICENSE",
    "licenses/CarPlay-Core.txt": "third_party/carplay-core/NOTICE.txt",
    "licenses/ffmpeg-COPYING.LGPLv2.1": "third_party/carplay-core/third_party/ffmpeg/COPYING.LGPLv2.1",
    "licenses/ffmpeg-CREDITS": "third_party/carplay-core/third_party/ffmpeg/CREDITS",
    "licenses/NOTICE.txt": "NOTICE.txt",
}


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = configparser.ConfigParser(interpolation=None)
        cls.manifest.optionxform = str
        cls.manifest.read_string((PACKAGE / "ManifestFile.ini").read_text(encoding="utf-16"))

    def test_package_contents(self):
        files = set()
        for path in PACKAGE.rglob("*"):
            self.assertFalse(path.is_symlink(), path)
            if path.is_file():
                files.add(path.relative_to(PACKAGE).as_posix())
        self.assertEqual(files, {EXE, "ManifestFile.ini", *ICONS, *COPIES})
        for target, source in COPIES.items():
            expected = (ROOT / source).read_bytes()
            if target == "qml/main.qml":
                self.assertEqual(expected.count(b"@APP_VERSION@"), 1)
                expected = expected.replace(b"@APP_VERSION@", VERSION.encode("ascii"))
                report = (ROOT / "app/qml/report.inc").read_bytes() if DIAG or GRAPHICS else b""
                expected = expected.replace(b"@REPORT_CONTROL@", report)
                self.assertEqual(b"Export report to USB" in expected, DIAG or GRAPHICS)
            self.assertEqual((PACKAGE / target).read_bytes(), expected, target)

    def test_manifest_identity(self):
        common = self.manifest["Common"]
        self.assertEqual(common["PackageID"], "0x000000E5")
        self.assertEqual(common["PartNumber"], '"49000229AA"')
        self.assertEqual(common["ViewProcessName"], f'"{EXE}"')
        self.assertEqual(common["ApplicationName"], '"iPlayView"')
        self.assertEqual(common["LegacyName"], common["ApplicationName"])
        self.assertEqual(common["QtVersionRequirement"], "511")
        self.assertEqual(common["AudioOutputPriority"], "1")
        self.assertEqual(self.manifest["Framework"]["BuildVersion"], f'"v{VERSION}"')
        for section in self.manifest.values():
            self.assertFalse(any(key.startswith("ServiceProcess") for key in section))
            for key in ("ApplicationName", "ApplicationNameTTS"):
                if key in section:
                    self.assertEqual(section[key], common["ApplicationName"])

    def test_manifest_icons(self):
        names = {self.manifest["Common"][key] for key in ("IconPath", "IconPathOTA", "IconPathMinimized")}
        names.add(self.manifest["Framework"]["AppIcon"])
        self.assertEqual(names, {f'"{icon}"' for icon in ICONS})
        for name, side in ICONS.items():
            with Image.open(PACKAGE / name) as icon:
                self.assertEqual((icon.format, icon.mode, icon.size), ("PNG", "RGBA", (side, side)))
                icon.verify()
            with Image.open(PACKAGE / name) as icon:
                self.assertEqual(icon.getpixel((0, 0))[3], 0)
                pixels = list(icon.get_flattened_data())
                visible = [p for p in pixels if p[3] > 0]
                self.assertTrue(visible)
                self.assertTrue(all(p[:3] == (255, 255, 255) for p in visible))

    def test_arm_windows_ce(self):
        data = (PACKAGE / EXE).read_bytes()
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        self.assertEqual(data[pe:pe + 4], b"PE\0\0")
        self.assertEqual(struct.unpack_from("<H", data, pe + 4)[0], 0x1C2)
        self.assertEqual(struct.unpack_from("<H", data, pe + 24 + 68)[0], 9)
        relocations, _, entry = pe_info(PACKAGE / EXE)
        self.assertTrue(relocations <= {0, 3} and entry and entry % 4 == 0)

    def test_injected_code_reaches_nothing_outside(self):
        obj = (OUT / "obj" / "inside.o").read_bytes()
        sections, _, symbols, count = struct.unpack_from("<HIII", obj, 2)
        injected, places = set(), []
        for i in range(sections):
            name, *_, at, _, many, _, _ = struct.unpack_from("<8s6I2HI", obj, 20 + 40 * i)
            if name.startswith(b"/"):
                name = obj[symbols + 18 * count + int(name[1:].rstrip(b"\0")):]
            if name.startswith(b".text$in_"):
                injected.add(i + 1)
                places += [struct.unpack_from("<IIH", obj, at + 10 * k) for k in range(many)]
        self.assertEqual(len(injected), 3)
        self.assertTrue(places)
        for at, symbol, kind in places:
            place = "relocation at %x" % at
            self.assertIn(kind, (0x12, 0x14, 0x15), place)
            self.assertIn(struct.unpack_from("<h", obj, symbols + 18 * symbol + 12)[0], injected, place)

    def test_static_imports_and_clean_binary(self):
        _, imports, _ = pe_info(PACKAGE / EXE)
        self.assertEqual(set(imports), {"COREDLL.dll", "Qt5Core.dll", "Qt5Gui.dll", "Qt5Quick.dll"})
        forbidden = ("CreateProcess", "TerminateProcess", "Reg", "RemoveDirectory", "MoveFile", "ShellExecute")
        self.assertFalse([name for name in imports["COREDLL.dll"] if name.startswith(forbidden)])
        exe = (PACKAGE / EXE).read_bytes()
        for removed in (
            b"pairedTouch", b"pairHid", b"pairState", b"Removal", b"closeAsked()",
            b"Lysview", b"clusterMode", b"clusterTrim", b"settingsOpen",
            b"glBufferData", b"glVertexAttribPointer", b"glGetVertexAttribiv", b"glGenVertexArraysOES",
            b"glBeginQueryEXT", b"glDiscardFramebufferEXT", b"samplerExternalOES", b"texture2D(",
            b"cluster.cfg", b"cluster.next", b"cluster.bak", b"glBlendFuncSeparate",
        ):
            self.assertNotIn(removed, exe)
        for name in (b"#version 300 es", b"gl_VertexID", b"texelFetch", b"glBindSampler"):
            self.assertIn(name, exe)
        for name in (b"glGetStringi", b"eglQueryString", b"glGenVertexArrays", b"glFenceSync", "graphics.txt".encode("utf-16le")):
            self.assertEqual(name in exe, GRAPHICS, name)
        self.assertFalse(DIAG and GRAPHICS)
        self.assertEqual("performance".encode("utf-16le") in exe, DIAG)
        self.assertEqual("\\UH*".encode("utf-16le") in exe, DIAG or GRAPHICS)
        self.assertEqual(b"reportStatus" in exe, DIAG or GRAPHICS)
        self.assertEqual(b"restore_failures:" in exe, DIAG)
        self.assertEqual(b"iPlayView startup" in exe, DIAG)
        if DIAG:
            self.assertIn(b"iPlayView diag v" + VERSION.encode("ascii") + b" run=", exe)
        if not DIAG:
            for diag_str in ("diag.txt".encode("utf-16le"),
                             "startup.txt".encode("utf-16le"), b"iPlayView diag"):
                self.assertNotIn(diag_str, exe)

    def test_qml_ascii_only(self):
        qml = (PACKAGE / "qml" / "main.qml").read_text(encoding="utf-8")
        non_ascii = sorted({ch for ch in qml if ord(ch) >= 128})
        self.assertEqual(non_ascii, [], f"non-ASCII characters in QML: {non_ascii}")

    def test_usb_vbf_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "usb"
            unpacked = Path(tmp) / "unpacked"
            subprocess.check_call([
                sys.executable, str(ROOT / "ihu" / "vbf.py"), "pack", str(PACKAGE), str(out),
                "--sw-version", "AE", "--app-version", VERSION,
            ], stdout=subprocess.DEVNULL)
            files = list(out.glob("*.vbf"))
            self.assertEqual(len(files), 1)
            vbf_path = files[0]
            hdr, _, modules, _ = vbf.check(vbf_path.read_bytes())
            self.assertIn('sw_part_number = "31667039"', hdr)
            self.assertIn('sw_version = "AE"', hdr)
            self.assertEqual([m["P"] for m in modules], ["HDD3\\deploytemp\\", "SD\\deploytemp\\"])
            icon_files = [f[0] for f in modules[1]["files"]]
            self.assertEqual(icon_files, [
                "..\\Qt\\APPICON\\0x000000E5001.png",
                "..\\Qt\\OTAICON\\0x000000E5001.png",
            ])
            subprocess.check_call([
                sys.executable, str(ROOT / "ihu" / "vbf.py"), "unpack", str(vbf_path), str(unpacked),
            ], stdout=subprocess.DEVNULL)
            app_root = unpacked / "HDD3" / "Qt" / "0x000000E5" / "app"
            for rel in {EXE, "ManifestFile.ini", *ICONS, *COPIES}:
                self.assertEqual((app_root / rel).read_bytes(), (PACKAGE / rel).read_bytes(), rel)
            self.assertTrue((unpacked / "HDD3" / "Qt" / "0x000000E5" / "data" / "placeholder.txt").is_file())
            self.assertEqual(
                (unpacked / "SD" / "Qt" / "APPICON" / "0x000000E5001.png").read_bytes(),
                (PACKAGE / "app_pane.png").read_bytes(),
            )
            self.assertEqual(
                (unpacked / "SD" / "Qt" / "OTAICON" / "0x000000E5001.png").read_bytes(),
                (PACKAGE / "icon.png").read_bytes(),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
