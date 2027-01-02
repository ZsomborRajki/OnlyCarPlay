#!/usr/bin/env python3
import bisect
import json
import re
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = HERE.parent / "build" / "onlycarplay" / "OnlyCarPlay.exe.map"
SYMBOL = re.compile(r"^ 0001:[0-9a-f]{8}\s+(\S+)\s+([0-9a-f]{16})\s+(\S+)$")


class Functions:
    def __init__(self, path=MAP):
        found = {}
        for line in Path(path).read_text().splitlines():
            m = SYMBOL.match(line)
            if m and not m[1].startswith((".L", "$")):
                found.setdefault(int(m[2], 16) & ~1, "%s (%s)" % (m[1], re.sub(r"\.(c|S)?\.?o$", "", m[3]).split("-")[-1]))
        self.starts = sorted(found)
        self.names = [found[a] for a in self.starts]
        self.loops = {a for a, name in found.items() if re.match(r"(memset|memcpy|memmove) \(crt0", name)}

    def __call__(self, at):
        i = bisect.bisect_right(self.starts, at & ~1) - 1
        return self.names[i] if i >= 0 else hex(at)


def instructions(code):
    n = at = 0
    while at < len(code):
        at += 4 if struct.unpack_from("<H", code, at)[0] >> 11 in (0x1D, 0x1E, 0x1F) else 2
        n += 1
    return n


class WorkProfile:
    def __init__(self, read):
        self.read, self.name = read, Functions()
        self.length = {}
        self.clear()

    def clear(self):
        self.blocks, self.copies, self.calls, self.wakes = Counter(), Counter(), Counter(), Counter()

    def cost(self, at, size):
        if (at, size) not in self.length:
            self.length[at, size] = instructions(self.read(at, size))
        return self.length[at, size]

    def thread(self, t):
        if t.foreign:
            return "in DiPO.exe"
        m = re.fullmatch("thread at ([0-9a-f]+)", t.name)
        return self.name(int(m[1], 16)).split(" ")[0] if m else t.name

    def report(self, phase, frames, seconds):
        work = Counter()
        for (t, at, size), n in self.blocks.items():
            work[self.thread(t), self.name(at)] += n * self.cost(at, size)
        copied, calls, wakes = Counter(), Counter(), Counter()
        for (t, how, back, size), n in self.copies.items():
            copied[self.thread(t), self.name(back) + " by " + how] += n * size
        for (t, name), n in self.calls.items():
            calls[self.thread(t), name] += n
        for t, n in self.wakes.items():
            wakes[self.thread(t)] += n
        rows = lambda c, top: [[*k, n] if isinstance(k, tuple) else [k, n] for k, n in c.most_common(top)]
        print("work", json.dumps(dict(phase=phase, per=frames or seconds, unit="picture" if frames else "second",
                                      instructions=sum(work.values()), work=rows(work, 40), copied=rows(copied, 16),
                                      calls=rows(calls, 40), wakes=rows(wakes, 20))))


def show(got, top):
    per, unit = got["per"], got["unit"]
    print("\n%s: %.0f instructions a %s" % (got["phase"], got["instructions"] / per, unit))
    for thread, name, n in got["work"][:top]:
        print("  %5.1f%% %12.0f  %-18s %s" % (100 * n / got["instructions"], n / per, thread, name))
    for title, rows in (("bytes moved", got["copied"]), ("calls", got["calls"][:top])):
        for thread, name, n in rows:
            print("  %-12s %12.2f  %-18s %s" % (title, n / per, thread, name))
    print("  wakes        " + ", ".join("%s %.2f" % (name, n / per) for name, n in got["wakes"]))


if __name__ == "__main__":
    for story in ("speed", "speed8"):
        ran = subprocess.run([sys.executable, HERE / "test_unit.py", story], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if ran.returncode:
            sys.exit(ran.stdout)
        for line in ran.stdout.splitlines():
            if line.startswith("work "):
                show(json.loads(line[5:]), int(sys.argv[1]) if len(sys.argv) > 1 else 16)
