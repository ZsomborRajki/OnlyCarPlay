#!/usr/bin/env python3
import random
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_LR, UC_ARM_REG_R0,
    UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_A15,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ihu import toolchain

DATA, SP, RETURN = 0x20000000, 0x30010000, 0x40000000
DST, Y, UV = DATA, DATA + 0x200000, DATA + 0x300000


def build(out):
    tc = toolchain.Ihu(str(ROOT / "ihu/openihu"), str(out))
    tc.imports("coredll", [ROOT / "ihu/openihu/spec/coredll.spec", ROOT / "src/coredll_extra.spec"])
    flags = tc.cflags + ["-Wall", "-Wextra", "-Werror", "-mfpu=neon", "-ffunction-sections", "-fdata-sections"]
    obj = out / "map_rows.o"
    subprocess.check_call(tc.cc + flags + ["-c", ROOT / "src/map_rows.c", "-o", obj])
    subprocess.check_call(toolchain.zig("lld-link") + [
        "/machine:arm", "/subsystem:windows", "/entry:map_rows_to_bgra", "/nodefaultlib",
        "/base:0x10000", "/filealign:0x1000", "/out:" + str(out / "rows.exe"), obj,
    ])
    return out


class Kernel:
    def __init__(self, exe):
        uc = self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A15)
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
        uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        image = exe.read_bytes()
        pe, = struct.unpack_from("<I", image, 0x3C)
        sections, = struct.unpack_from("<H", image, pe + 6)
        opt_size, = struct.unpack_from("<H", image, pe + 20)
        opt = pe + 24
        rva, _, _, base = struct.unpack_from("<IIII", image, opt + 16)
        size, = struct.unpack_from("<I", image, opt + 56)
        self.entry = (base + rva) | 1
        uc.mem_map(base, size)
        for i in range(sections):
            va, length, offset = struct.unpack_from("<III", image, opt + opt_size + 40 * i + 12)
            if length:
                uc.mem_write(base + va, image[offset:offset + length])
        uc.mem_map(DATA, 0x400000)
        uc.mem_map(SP - 0x10000, 0x11000)
        uc.mem_map(RETURN, 0x1000)

    def prepare(self, a, b, c, d, *stack):
        registers = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR)
        for reg, value in zip(registers, (a, b, c, d, SP, RETURN | 1)):
            self.uc.reg_write(reg, value)
        self.uc.mem_write(SP, struct.pack("<" + "i" * len(stack), *stack))

    def run(self):
        self.uc.emu_start(self.entry, RETURN)


def reference(y, uv):
    def channel(x):
        return min(255, max(0, (x + 32) >> 6))

    result = bytearray()
    for i, value in enumerate(y):
        lum = max(0, value - 16) * 149 >> 1
        u, v = uv[i & ~1] - 128, uv[i | 1] - 128
        result.extend((channel(lum + 129 * u), channel(lum - 25 * u - 52 * v), channel(lum + 102 * v), 255))
    return result


class MapRowsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = build(Path(tmp.name))

    def test_row_bounds_and_scalar_output(self):
        rng = random.Random(72)
        kernel = Kernel(self.out / "rows.exe")
        uc = kernel.uc
        accesses = []

        def record(uc, access, addr, size, value, _):
            accesses.append((access, addr, size))

        uc.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, record, begin=DATA, end=DATA + 0x3FFFFF)
        for count in (-16, 0, 1, 15, 16, 17, 31, 32, 33, 47, 48, 49, 63, 64, 80, 624, 640):
            n = max(0, count) // 16 * 16
            y0, y1, uv = (rng.randbytes(n) for _ in range(3))
            expected = (reference(y0, uv), reference(y1, uv))
            for pad, d0, d1 in ((0, 0, 0), (2, 0, 0), (2, 16, 16), (2, 4, 4), (6, 4, 0), (14, 0, 4)):
                with self.subTest(count=count, offsets=(pad, d0, d1)):
                    dest = (DST + 64 + d0, DST + 4096 + d1)
                    planes = (Y + pad, Y + 4096 + pad, UV + pad, UV + 4096 + pad)
                    for addr, data in zip(planes, (y0, y1, uv[::2], uv[1::2])):
                        if n:
                            uc.mem_write(addr, data)
                    for addr in dest:
                        uc.mem_write(addr - 32, b"\xA5" * (64 + n * 4))
                    kernel.prepare(*dest, *planes, count)
                    accesses.clear()
                    kernel.run()
                    for access, addr, size in accesses:
                        rows, length = (planes, n) if access == UC_MEM_READ else (dest, n * 4)
                        self.assertTrue(any(row <= addr and addr + size <= row + (length // 2 if row >= UV else length) for row in rows),
                                        (access, hex(addr), size))
                    for addr, pixels in zip(dest, expected):
                        guard = b"\xA5" * 32
                        self.assertEqual(uc.mem_read(addr - 32, n * 4 + 64), guard + pixels + guard)


class EdgeStrengthTests(unittest.TestCase):
    def test_as_the_standard_says(self):
        built, rng = ROOT / "build/onlycarplay/OnlyCarPlay.exe", random.Random(5)
        kernel = Kernel(built)
        kernel.entry = int(re.search(r"^ 0001:\w+\s+strengths\s+(\w{16})", Path(f"{built}.map").read_text(), re.M)[1], 16) | 1
        nnz, ref, mv, to = (DATA + 0x1000 * i for i in range(4))
        seen = set()
        for _ in range(3000):
            lists, edges, far = rng.choice((1, 2)), rng.choice((1, 4)), rng.choice((1, 4, 40, 4000))
            counts = [rng.choice((0, 0, 0, 1, 16)) for _ in range(40)]
            refs = [[rng.choice((0, 0, 0, 1, 2)) for _ in range(40)] for _ in range(2)]
            moves = [[[rng.randint(-far, far) for _ in range(2)] for _ in range(40)] for _ in range(2)]
            kernel.uc.mem_write(nnz, bytes(counts))
            kernel.uc.mem_write(ref, bytes(refs[0] + refs[1]))
            kernel.uc.mem_write(mv, struct.pack("<160h", *(v for one in moves for pair in one for v in pair)))
            kernel.prepare(to, nnz, ref, mv, lists == 2, edges, 1, 0, 0, 0)
            kernel.run()
            got = struct.unpack("<32h", kernel.uc.mem_read(to, 64))

            def differs(a, i, b, k):
                return refs[a][i] != refs[b][k] or any(abs(x - y) >= 4 for x, y in zip(moves[a][i], moves[b][k]))

            for across in (0, 1):
                for edge in range(edges if across else 4):
                    for n in range(4):
                        i = 12 + (n + 8 * edge if across else edge + 8 * n)
                        k = i - (8 if across else 1)
                        moved = differs(0, i, 0, k)
                        if lists == 2:
                            moved = (moved or differs(1, i, 1, k)) and (differs(0, i, 1, k) or differs(1, i, 0, k))
                        expected = 2 if counts[i] or counts[k] else int(moved)
                        self.assertEqual(got[16 * across + 4 * edge + n], expected, (across, edge, n, lists))
                        seen.add((across, expected, lists))
        self.assertEqual(len(seen), 12)


if __name__ == "__main__":
    unittest.main()
