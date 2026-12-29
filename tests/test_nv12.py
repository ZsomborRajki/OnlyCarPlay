#!/usr/bin/env python3
"""Compare the shipping and experimental Thumb-2 NEON loops in Unicorn."""
import argparse
import random
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_LR, UC_ARM_REG_R0,
    UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_A15,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ihu import toolchain

WIDTH, HEIGHT = 640, 480
DATA, SP, RETURN = 0x20000000, 0x30010000, 0x40000000
DST, Y, UV = DATA, DATA + 0x200000, DATA + 0x300000
SOURCES = (ROOT / "src/nv12.c", ROOT / "tests/nv12_pipelined.c")
# Zero pitch repeats the same three aligned scratch rows as render_nv12.
# Nonzero pitches walk synthetic NV12 planes directly from the crop origin.
CASES = (
    ("staged 748", 0, 2, 0),
    ("staged 640", 0, 0, 0),
    ("packed", 640, 0, 0),
    ("crop", 748, 54, 0),
    ("crop", 752, 54, 0),
    ("crop", 768, 54, 0),
    ("crop", 768, 54, 16),
    ("crop", 1024, 54, 4),
)


def build(out, source):
    tc = toolchain.Ihu(str(ROOT / "ihu/openihu"), str(out))
    tc.imports("coredll", [ROOT / "ihu/openihu/spec/coredll.spec", ROOT / "src/coredll_extra.spec"])
    flags = tc.cflags + ["-Wall", "-Wextra", "-Werror", "-mfpu=neon", "-ffunction-sections", "-fdata-sections"]
    objects = []
    for path in (source, ROOT / "tests/nv12_frame.c"):
        obj = out / (path.stem + ".o")
        subprocess.check_call(tc.cc + flags + ["-c", path, "-o", obj])
        objects.append(obj)
    for entry in ("nv12_two_rows_to_bgra", "convert_frame"):
        subprocess.check_call(toolchain.zig("lld-link") + [
            "/machine:arm", "/subsystem:windows", "/entry:" + entry, "/nodefaultlib",
            "/base:0x10000", "/filealign:0x1000", "/out:" + str(out / (entry + ".exe")), *objects,
        ])
    return out


class Kernel:
    def __init__(self, out, entry="nv12_two_rows_to_bgra"):
        uc = self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A15)
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
        uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        image = (out / (entry + ".exe")).read_bytes()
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


def frame_args(pitch, src, dst):
    return DST + dst, Y + src, Y + (pitch or 704) + src, UV + src, pitch


def fill_frame(kernel):
    rng = random.Random(72)
    kernel.uc.mem_write(Y, rng.randbytes(1024 * HEIGHT))
    kernel.uc.mem_write(UV, rng.randbytes(1024 * HEIGHT // 2))


def profile_pair(out, src, dst):
    kernel = Kernel(out)
    counts = Counter()

    def instruction(uc, addr, size, _):
        counts["instructions"] += 1
        # Thumb-2 Advanced SIMD data processing encodings begin with EF or FF.
        if size == 4 and uc.mem_read(addr + 1, 1)[0] in (0xEF, 0xFF):
            counts["vector arithmetic/permutes/constants"] += 1

    def memory(uc, access, addr, size, value, _):
        counts["input bytes read" if access == UC_MEM_READ else "output bytes written"] += size

    kernel.uc.hook_add(UC_HOOK_CODE, instruction)
    kernel.uc.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, memory, begin=DATA, end=DATA + 0x3FFFFF)
    kernel.prepare(DST + dst, DST + dst + WIDTH * 4, Y + src, Y + 704 + src, UV + src, WIDTH)
    kernel.run()
    return counts


class Nv12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.builds = [build(Path(tmp.name) / source.stem, source) for source in SOURCES]

    def test_row_bounds_and_scalar_output(self):
        rng = random.Random(72)
        for out in self.builds:
            kernel = Kernel(out)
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
                    with self.subTest(kernel=out.name, count=count, offsets=(pad, d0, d1)):
                        dest = (DST + 64 + d0, DST + 4096 + d1)
                        planes = (Y + pad, Y + 4096 + pad, UV + pad)
                        for addr, data in zip(planes, (y0, y1, uv)):
                            if n:
                                uc.mem_write(addr, data)
                        for addr in dest:
                            uc.mem_write(addr - 32, b"\xA5" * (64 + n * 4))
                        kernel.prepare(*dest, *planes, count)
                        accesses.clear()
                        kernel.run()
                        for access, addr, size in accesses:
                            rows, length = (planes, n) if access == UC_MEM_READ else (dest, n * 4)
                            self.assertTrue(any(row <= addr and addr + size <= row + length for row in rows),
                                            (access, hex(addr), size))
                        for addr, pixels in zip(dest, expected):
                            guard = b"\xA5" * 32
                            self.assertEqual(uc.mem_read(addr - 32, n * 4 + 64), guard + pixels + guard)

    def test_frames(self):
        kernels = [Kernel(out, "convert_frame") for out in self.builds]
        for kernel in kernels:
            fill_frame(kernel)
        for label, pitch, src, dst in CASES:
            with self.subTest(case=label, pitch=pitch, src=src, dst=dst):
                length = WIDTH * (HEIGHT if pitch else 2) * 4
                outputs = []
                for i, kernel in enumerate(kernels):
                    kernel.uc.mem_write(DST + dst, bytes([i]) * length)
                    kernel.prepare(*frame_args(pitch, src, dst))
                    kernel.run()
                    outputs.append(kernel.uc.mem_read(DST + dst, length))
                self.assertEqual(*outputs)

    def test_memory_traffic(self):
        for out in self.builds:
            for src, dst in ((0, 0), (2, 0), (2, 4)):
                counts = profile_pair(out, src, dst)
                self.assertEqual(counts["input bytes read"], WIDTH * 3)
                self.assertEqual(counts["output bytes written"], WIDTH * 8)


def exhaustive(builds):
    kernels = [Kernel(out) for out in builds]
    chroma = bytes(c for u in range(256) for v in range(256) for c in (u, v))
    n = len(chroma)
    for kernel in kernels:
        kernel.uc.mem_write(UV, chroma)
    for y in range(0, 256, 2):
        outputs = []
        for kernel in kernels:
            kernel.uc.mem_write(Y, bytes([y]) * n + bytes([y + 1]) * n)
            kernel.prepare(DST, DST + n * 4, Y, Y + n, UV, n)
            kernel.run()
            outputs.append(kernel.uc.mem_read(DST, n * 8))
        if outputs[0] != outputs[1]:
            raise AssertionError(f"Mismatch at Y={y} or {y+1}")
    print("All 16,777,216 YUV triplets match the shipping loop.")


def benchmark(builds):
    print("Kernel work per 640x480 frame (one staged row pair multiplied by 240)")
    print("Byte counts exclude stack and constant accesses.")
    for out in builds:
        counts = profile_pair(out, 2, 0)
        print(out.name, ", ".join(f"{n * HEIGHT // 2:,} {key}" for key, n in counts.items()))
    print("Unicorn host ms/frame, median / nearest-rank p95 of 40 samples. No IHU timing inference.")
    print("layout         pitch  src+  dst+     baseline       pipelined")
    kernels = [Kernel(out, "convert_frame") for out in builds]
    for kernel in kernels:
        fill_frame(kernel)
    for label, pitch, src, dst in CASES:
        samples = [[], []]
        args = frame_args(pitch, src, dst)
        for iteration in range(44):
            for i in ((0, 1) if iteration % 2 == 0 else (1, 0)):
                kernel = kernels[i]
                kernel.prepare(*args)
                start = time.perf_counter_ns()
                kernel.run()
                elapsed = time.perf_counter_ns() - start
                if iteration >= 4:
                    samples[i].append(elapsed / 1e6)
        timings = [f"{statistics.median(s):6.2f}/{sorted(s)[37]:5.2f}" for s in samples]
        print(f"{label:14} {pitch or '-':>5} {src:5} {dst:5}   " + "   ".join(timings))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", action="store_true", help="compare host timings under ARM emulation")
    parser.add_argument("--exhaustive", action="store_true", help="compare all YUV triplets")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Nv12Tests))
    if not result.wasSuccessful():
        sys.exit(1)
    if args.bench or args.exhaustive:
        with tempfile.TemporaryDirectory() as tmp:
            builds = [build(Path(tmp) / source.stem, source) for source in SOURCES]
            if args.exhaustive:
                exhaustive(builds)
            if args.bench:
                benchmark(builds)
