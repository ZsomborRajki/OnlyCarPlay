#!/usr/bin/env python3
import re
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from ihu import manifest
from ihu.toolchain import pe_info
from meter_machine import HOME, OUT, Meter, load

HEADER = OUT / "meter" / "inc" / "meter_build.h"
VERSION = re.search(r"VersionName *= *(\S+)", (ROOT / "app" / "app.conf").read_text())[1]
STICK = f"\\UH0\\OnlyCarPlay-meter-{VERSION}.txt"
KEPT = HOME + "data\\meter.txt"
TRY = HOME + "data\\meter.try"
SAMPLE = HOME + "data\\meter.sample"
APP, DIPO, SHELL = 0x501, 0x502, 0x800000
CLIENT = 0x80000


def defined(name):
    return int(re.search(rf"#define {name} (\w+?)u\n", HEADER.read_text())[1], 0)


class Unit:
    def __init__(self, app=True, dipo=True):
        self.now, self.clock, self.sticks, self.lost, self.shared = 1000, 9 * 3600000, [], False, {}
        self.image, self.base = load(OUT / "OnlyCarPlay.exe")[:2]
        self.asked, self.app, self.dipo, self.swaps, self.made, self.decoded, self.drawn, self.events = 0, app, dipo, 0, 0, 0, 0, []
        self.places = {name: int(at, 0) for name, at in re.findall(r"DIPO_(\w+) = (0x\w+)", (ROOT / "src" / "dipo.h").read_text())}
        total = int(re.search(r"DIPO_CODE_SUM = (\w+)", (ROOT / "src" / "dipo.c").read_text())[1], 0)
        self.car, kept = bytearray(0xE0000), 0x811C9DC5
        for _ in range(0x1A000 // 4 - 1):
            kept = kept * 0x01000193 & 0xFFFFFFFF
        struct.pack_into("<I", self.car, 0x38000 - 4, kept ^ total * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF)
        self.set("active_shell", SHELL)
        self.busy = {0x601: 0.0, 0x611: 0.0, 0x612: 0.0, 0x613: 0.0}
        self.libraries, self.idlers = [(0x40000000, 0x100000, "coredll.dll"), (0x41000000, 0x80000, "Qt5Quick.dll")], []

    def set(self, name, value, i=0): struct.pack_into("<I", self.image, defined("AT_" + name) + 4 * i - self.base, value & 0xFFFFFFFF)
    def get(self, name): return struct.unpack_from("<I", self.image, defined("AT_" + name) - self.base)[0]
    def says(self, name, value): struct.pack_into("<I", self.car, self.places[name], value)

    def programs(self):
        found = [(0x400, "NK.EXE", [(0x601, 255, self.busy[0x601])])]
        if self.app:
            found.append((APP, "OnlyCarPlay.exe", [(0x611, 251, self.busy[0x611]), (0x612, 246, self.busy[0x612])]))
        if self.dipo:
            found.append((DIPO, "DiPO.exe", [(0x613, 251, self.busy[0x613])] + [(i, 251, 0) for i in self.idlers]))
        return found

    def modules(self, pid):
        assert pid == APP
        return list(self.libraries)

    def where(self, id_):
        places = [int(v[:-1], 0) for v in re.search(r"FUNCTION_AT\[\] = \{ (.*) \}", HEADER.read_text())[1].split(", ")]
        return (0x41001234, places[7] + 5) if id_ == 0x611 else (places[9] + 2, 0)

    def read(self, pid, at, n):
        if pid == APP and self.app:
            if at >= SHELL:
                shell = bytearray(256)
                struct.pack_into("<I", shell, defined("SHELL_FRAMES"), self.swaps)
                struct.pack_into("<I", shell, defined("SHELL_RENDER_PENDING"), self.asked)
                return bytes(shell[at - SHELL:at - SHELL + n])
            return self.image[at - self.base:at - self.base + n] if self.base <= at and at + n <= self.base + len(self.image) else None
        return self.car[at:at + n] if pid == DIPO and self.dipo and at + n <= len(self.car) else None

    def may_write(self, path):
        stick = re.match(r"\\(UH\d+)\\", path)
        return not self.lost and (not stick or stick[1] in self.sticks)

    def arrives(self):
        self.set("frames_in", self.get("frames_in") + 1)

    def decodes(self, came):
        self.newest = self.made % 6
        self.made += 1
        self.set("frame_ts", came, self.newest)
        self.set("decoder_frames", self.made)

    def flips(self):
        self.set("frame_count", self.get("frame_count") + 1)
        self.set("last_flip", self.now)

    def asks(self): self.asked = 1

    def draws(self):
        self.asked = 0
        self.set("slot_gl", self.newest)
        self.set("rendering", 1)

    def drew(self): self.set("rendering", 0)
    def swaps_it(self): self.swaps += 1

    def presses(self):
        seq = self.get("press_seq") + 1
        self.set("presses", self.now, (seq & 1) * 3)
        self.set("press_seq", seq)

    def picture(self, came, decode=10, draw=6, screen=2):
        self.decoded = max(came + decode, self.decoded + 2)
        self.events += [(came, self.arrives), (self.decoded, lambda: self.decodes(came))]
        if draw is not None:
            self.drawn = max(self.decoded + draw, self.drawn + 2)
            begins = self.drawn - screen - 1
            self.events += [(self.decoded, self.asks), (begins, self.draws), (begins + 1, self.drew), (self.drawn, self.swaps_it)]

    def play(self):
        for name, value in dict(app_layout=4, carplay_live=2, carplay_link=3, usb_phase=0).items():
            self.set(name, value)


def run(unit, meter, ms):
    end = unit.now + ms
    unit.events.sort(key=lambda e: e[0])
    while unit.now < end:
        unit.now += 1
        while unit.events and unit.events[0][0] <= unit.now:
            unit.events.pop(0)[1]()
        unit.busy[0x601] += .5
        unit.busy[0x611] += .08
        unit.busy[0x612] += .02
        meter.step()


def says(files, path=KEPT):
    return files[path].decode("ascii")


class MeterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, ROOT / "build.py"], check=True, stdout=subprocess.DEVNULL)
        cls.released = (OUT / "OnlyCarPlay.exe").read_bytes()
        subprocess.run([sys.executable, ROOT / "build.py", "meter", "ZZ"], check=True, stdout=subprocess.DEVNULL)

    def leave(self, unit, meter):
        meter.quit = True
        run(unit, meter, 3100)
        self.assertEqual(meter.ended, 0)
        self.assertFalse(meter.suspended)

    def plug(self, unit, meter):
        unit.sticks = ["UH0"]
        end = unit.now + 20000
        while not meter.files.get(STICK) and unit.now < end:
            run(unit, meter, 500)
        return says(meter.files, STICK)

    def test_package(self):
        normal, extra = OUT / "pkg", OUT / "meter" / "pkg"
        names = lambda root: {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(self.released, (extra / "OnlyCarPlay.exe").read_bytes())
        self.assertEqual(names(extra) - names(normal), {"Meter.exe"})
        self.assertFalse(names(normal) - names(extra))
        for name in names(normal) - {"ManifestFile.ini"}:
            self.assertEqual((normal / name).read_bytes(), (extra / name).read_bytes(), name)
        added = set((extra / "ManifestFile.ini").read_text("utf-16").splitlines()) - set((normal / "ManifestFile.ini").read_text("utf-16").splitlines())
        self.assertEqual(added, {'ServiceProcessName1     = "Meter.exe"'})
        self.assertEqual({dll.lower() for dll in pe_info(OUT / "meter" / "Meter.exe")[1]}, {"coredll.dll"})

    def test_pacing(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 500)
        unit.play()
        came = unit.now + 1500
        for i in range(1500):
            came += {400: 100, 800: 120}.get(i, 17)
            unit.picture(came, {600: 90}.get(i, 10), {700: 85, 1000: None}.get(i, 6))
        run(unit, meter, came - unit.now)
        got = self.plug(unit, meter)
        self.assertEqual(got, says(meter.files, STICK))
        self.assertIn("OnlyCarPlay: this build. DiPO: this build", got)
        self.assertRegex(got, r"decoded 1500, shown 149\d ")
        rate, lasted = (float(re.search(p, got)[1]) for p in (r"arrived 1500 \(([\d.]+)/s", r"full, 0:00:(\d+)"))
        self.assertLess(1500 / (lasted + 1) - .1, rate)
        self.assertLessEqual(rate, 1500 / lasted)
        self.assertRegex(got, r"between arrivals +17\.\d +17 +17 +17 +120")
        self.assertRegex(got, r"decoded to shown +\d+\.\d +[4-8] ")
        self.assertIn("from the phone 2, from the decoder 1, from drawing 1", got)
        worst = got.split("longest delays of our own")[1].split("processor")[0].splitlines()[2:4]
        self.assertEqual(len([w for w in worst if " full " in w]), 2, worst)
        self.assertRegex(got, r"OnlyCarPlay\.exe 251 +#1553 .* (7\.9|8\.0) +- +(24|25)%")
        self.assertRegex(got, r"OnlyCarPlay\.exe 246 decoder_thread .* (1\.9|2\.0) +- +(24|25)%")
        self.leave(unit, meter)

    def test_picture_drawn_right_after_the_one_before(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 500)
        unit.play()
        for i in range(600):
            unit.picture(unit.now + 1500 + 17 * i, draw=18, screen=15)
        run(unit, meter, 1500 + 17 * 600 + 100)
        got = self.plug(unit, meter)
        self.assertRegex(got, r"shown (599|600) .* never shown 0 \(0\.0%\).*, drawn again 0,")
        mean = lambda name: float(re.search(name + r" +(\d+\.\d)", got)[1])
        self.assertLess(abs(mean("for the screen") - 15), 2.5)
        self.assertLess(mean("for its turn") + mean("for Qt") + mean("in drawing"), 5)
        self.assertLess(abs(mean("decoded to shown") - 18), 2)
        self.assertRegex(got.split("the last pictures")[1], r"(?: 17/1[0-3]/\d\d){8}\r\n")
        self.leave(unit, meter)

    def test_pictures_too_close(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 500)
        unit.play()
        for i in range(200):
            came = unit.now + 1500 + 34 * i
            unit.picture(came, draw=None)
            unit.picture(came + 8)
        run(unit, meter, 1500 + 34 * 200 + 100)
        self.assertRegex(self.plug(unit, meter), r"never shown (199|200) \(50\.0%\), of these with the next close behind (199|200), drawn again 0,")
        self.leave(unit, meter)

    def test_touch(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 500)
        unit.play()
        begin = unit.now + 1500
        for i in range(20):
            at = begin + 1000 * i
            unit.events.append((at, unit.presses))
            for k in range(20):
                unit.picture(at + 60 + 17 * k)
            unit.events.append((at + 200, unit.presses))
        run(unit, meter, 21000)
        got = self.plug(unit, meter)
        mean, half = re.search(r"touch to new picture +(\d+\.\d) +(\d+)", got).groups()
        self.assertLess(abs(float(mean) - 76), 4)
        self.assertLess(abs(int(half) - 76), 4)
        self.leave(unit, meter)

    def test_beside_the_real_program(self):
        for story in ("meter", "reconnect_meter", "camera_meter"):
            done = subprocess.run([sys.executable, ROOT / "tests" / "test_unit.py", story], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertEqual(done.returncode, 0, done.stdout)

    def test_no_app(self):
        unit = Unit(app=False, dipo=False)
        meter = Meter(unit)
        run(unit, meter, 12000)
        got = self.plug(unit, meter)
        self.assertIn("OnlyCarPlay: not running. DiPO: not running", got)
        self.assertNotIn("pictures:", got)
        self.assertEqual(meter.qt, 2)
        self.leave(unit, meter)

    def test_app_ends(self):
        unit = Unit()
        meter = Meter(unit)
        unit.play()
        for i in range(200):
            unit.picture(unit.now + 1500 + 17 * i)
        run(unit, meter, 4000)
        unit.app = False
        unit.says("STATUS", 3)
        run(unit, meter, 14000)
        got = self.plug(unit, meter)
        self.assertIn("OnlyCarPlay: not running", got)
        self.assertRegex(got, r"shown 1\d\d ")
        self.assertRegex(got, r"app 1>0")
        self.assertRegex(got, r"word 0>3")
        self.leave(unit, meter)

    def test_other_build(self):
        unit = Unit()
        unit.image[0x3000] ^= 1
        meter = Meter(unit)
        unit.play()
        run(unit, meter, 5000)
        got = self.plug(unit, meter)
        self.assertIn("OnlyCarPlay: another build, not measured", got)
        self.assertNotIn("pictures:", got)
        self.leave(unit, meter)

    def test_stick(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 12000)
        self.assertNotIn(STICK, meter.files)
        self.assertLessEqual(len(meter.written), 2, meter.written)
        real = unit.may_write
        broken = []

        def pulled(path):
            if path == STICK and path in meter.files and not broken:
                broken.append(path)
                unit.sticks = []
            return real(path)
        unit.may_write = pulled
        unit.sticks = ["UH0"]
        run(unit, meter, 6000)
        self.assertEqual(broken, [STICK])
        self.assertEqual(meter.files[STICK], b"")
        self.assertIn("timeline", self.plug(unit, meter))
        self.leave(unit, meter)

    def test_run_before_is_kept(self):
        files = {KEPT: b"the drive before"}
        unit = Unit()
        meter = Meter(unit, files)
        run(unit, meter, 3000)
        self.plug(unit, meter)
        self.assertEqual(files[STICK.replace(".txt", "-before.txt")], b"the drive before")
        self.leave(unit, meter)

    def test_start_guard(self):
        files = {}
        for start, (measures, qt) in enumerate(((True, 2), (True, 2), (False, 2), (False, 0), (False, 0))):
            unit = Unit()
            meter = Meter(unit, files)
            run(unit, meter, 3000)
            self.assertEqual((len(meter.threads) > 2, meter.qt), (measures, qt), start)
        files = {}
        for start in range(4):
            unit = Unit()
            meter = Meter(unit, files)
            run(unit, meter, 3000)
            self.assertEqual(len(meter.threads), 3, start)
            self.leave(unit, meter)
            self.assertNotIn(TRY, files)
        unit = Unit()
        meter = Meter(unit, {})
        run(unit, meter, 58000)
        self.assertIn(TRY, meter.files)
        run(unit, meter, 5000)
        self.assertNotIn(TRY, meter.files)

    def test_sampling(self):
        for left_behind in (False, True):
            files = {SAMPLE: b"ZZ\0\0\1\0\0\0"} if left_behind else {}
            unit = Unit()
            meter = Meter(unit, files)
            unit.play()
            for i in range(2640):
                unit.picture(unit.now + 100 + 17 * i)
            unit.events += [(unit.now + 100 + 66 * i, unit.flips) for i in range(1000)]
            run(unit, meter, 45000)
            got = self.plug(unit, meter)
            arrived, decoded = map(int, re.search(r"arrived (\d+) .*decoded (\d+)", got).groups())
            self.assertLess(abs(arrived - decoded), 10)
            self.assertEqual(arrived > 2600, left_behind)
            self.assertEqual("where OnlyCarPlay's time goes, full+map" in got, not left_behind)
            self.assertEqual(re.findall(r"map \d>\d", got), ["map 0>1"])
            self.assertEqual(SAMPLE in files, left_behind)
            if not left_behind:
                self.assertRegex(got, r"\d\d\.\d%  Qt5Quick\.dll from \w+ in OnlyCarPlay\.exe 251 #1553")
            self.leave(unit, meter)

    def test_libraries_change_between_samples(self):
        unit = Unit()
        meter = Meter(unit)
        unit.play()
        for i in range(5000):
            unit.picture(unit.now + 100 + 17 * i)
        run(unit, meter, 42000)
        unit.libraries.insert(0, (0x42000000, 0x10000, "late.dll"))
        unit.events += [(unit.now + 66 * i, unit.flips) for i in range(1000)]
        run(unit, meter, 43000)
        got = self.plug(unit, meter)
        for view in ("full", "full+map"):
            self.assertRegex(got.split(f"time goes, {view},")[1], r"^.*\r\n +\d\d\.\d%  Qt5Quick\.dll from ")
        self.assertNotIn("late.dll", got)
        self.leave(unit, meter)

    def test_many_threads(self):
        unit = Unit(app=False)
        meter = Meter(unit)
        for start in range(3):
            unit.idlers = [0x10000 * (start + 1) + i for i in range(80)]
            run(unit, meter, 11000)
        unit.app = True
        unit.play()
        run(unit, meter, 25000)
        self.assertRegex(self.plug(unit, meter), r"OnlyCarPlay\.exe 251 +#1553 .* (7\.9|8\.0)")
        self.leave(unit, meter)

    def test_gives_the_queue_back(self):
        unit = Unit()
        table = bytearray(0x3000)
        struct.pack_into("<I", table, 0x84, 1)
        struct.pack_into("<I", table, 0x288C, DIPO)
        unit.shared = {"UI_FUNCDB_SHAREDINFO_MEMORY": lambda: table,
                       "UI_FUNCDB_QUEUE_FUNCTION_00": lambda: struct.pack("<9I", 0, 0x10400, 0, 0, 0, 0, 3, 0, 0)}
        meter = Meter(unit)
        held = lambda: [what[1] for what in meter.handles.values() if isinstance(what, tuple) and what[0] == "map"]
        unit.says("CLIENT", CLIENT)
        run(unit, meter, 3000)
        self.assertEqual(held(), ["UI_FUNCDB_QUEUE_FUNCTION_00"])
        unit.dipo = False
        run(unit, meter, 500)
        self.assertEqual(held(), [])
        self.assertFalse(meter.views)
        self.assertIn("menu 3", self.plug(unit, meter))
        self.leave(unit, meter)

    def test_missing_calls(self):
        unit = Unit()
        meter = Meter(unit, missing={"GetThreadContext", "CeGetIdleTimeEx", "OpenThread", "VirtualQueryEx"})
        unit.play()
        run(unit, meter, 45000)
        got = self.plug(unit, meter)
        self.assertRegex(got, "not on this unit: OpenThread GetThreadContext CeGetIdleTimeEx VirtualQueryEx")
        self.leave(unit, meter)

    def test_timeline_holds_a_drive(self):
        unit = Unit()
        meter = Meter(unit)
        run(unit, meter, 300)
        for i in range(9000):
            unit.set("usb_phase", i % 5)
            unit.set("app_layout", 2 + i % 3)
            run(unit, meter, 45)
        got = self.plug(unit, meter)
        self.assertRegex(got, r"\.\.\. \d+ changes are not kept \.\.\.")
        self.assertRegex(got, r"timeline\r\n09:00:01\.\d+ ")
        self.assertLess(len(got), 512 * 1024 - 2)
        self.assertTrue(got.endswith("\r\n"))
        self.leave(unit, meter)


if __name__ == "__main__":
    unittest.main()
