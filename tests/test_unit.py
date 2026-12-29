#!/usr/bin/env python3
"""Runs iPlayView.exe in an ARM Unicorn emulator against simulated Sensus, DiPO, OMX, GLES2, and DTD1 interfaces."""
import os
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "build" / "iplayview"

STORIES = [
    "autolaunch_late_grant",
    "autolaunch", "autolaunch_full", "autolaunch_reopen", "autolaunch_expand", "autolaunch_timeout",
    "show", "audio", "loan", "collapse", "small", "menu", "jam", "silent", "nothing",
    "gone", "stale", "other", "closed", "refused", "back", "busy", "leave", "own",
    "faster", "clock", "swipes", "broken", "early", "again", "layout", "cancel",
    "blocked", "badsize", "noivi", "noqml", "nogl", "nomarker", "nocommand", "noguard",
    "nosettings", "restorefail", "remove", "touchfail", "touchrestore", "handoff",
    "lostexit", "idleloss", "replaced", "exitwaiting", "quietcamera", "unaccepted", "noshader",
    "cameratake", "cameragive", "cancelrace", "unplugthread", "abandoned", "slowexit",
    "guardretry", "cameratouch",
    "popuprelease", "camerarelease", "unknownrelease", "pausedstop", "pendingpopup",
    "lingeringowner", "lingeringstream", "streamread", "statuswrite",
    "latecamera", "latehome", "queuedcamera", "queuedhome",
    "queuedhomereturn", "queuedaudioreturn",
    "camerahidden", "cameratile", "cameragrant", "cameralate", "cameradenied",
    "cameracancel", "cameraunplug", "callhidden", "cameraagain", "cameraother",
    "cameraquick", "camerakey", "cameraread", "camerabadlayout", "audioloan",
    "camerastill", "camerahome", "cameratwice", "cameraswitch", "camerasmall",
    "camerasilent", "cameraslowgrant", "cameraidle", "cameranewinput", "camerabounce",
    "missingtouch",
    "touchread", "lostthread", "unplugstop", "sessionread", "connectedthread", "newinput",
    "framebuffergrow",
    "decoderretry", "pictureretry", "eventretry", "workretry", "omxretry",
    "clusterrestoreonce", "clusterrestorefails",
    "slowcopy", "longcopy", "stuckcopy", "slowdecoder", "combinedexit", "decodertimeout",
    "autolaunch_direct_hide",
    "starttimeout", "bufferfail", "handlefail", "deinitfail", "reopen", "redraw",
    "clustercamerastart",
    "cluster", "cluster8", "clusterrepair", "clusterheld", "clusterpersist",
    "backlog", "backlog_wrap", "backlog_splitcfg", "backlog_nokey",
    "backlog_splitcfg_multi_idr", "backlog_inline_cfg_trim",
    "clusterunknown",
    "slowrelease", "restart_tile", "settings_modal",
    "lateuiimport", "fastersteady", "settingsquicktap", "vbofail",
    "popupshort", "popupwrap", "popupstop", "popupcamera", "popupunplug", "popupguard",
    "popupcopy", "popupunread",
]

DIRECT_STORIES = [
    "direct", "direct_rgba", "direct_bad_pixels", "direct_few_bufs", "direct_open_fail",
    "direct_crash_once", "direct_crash_twice", "direct_small", "direct_cluster_modes",
    "direct_no_finish", "direct_ambiguous", "direct_hidden", "direct_delayed_return",
    "direct_delayed_resize", "direct_stuck_return",
    "direct_draw_failure", "direct_no_egl", "direct_no_destroy", "direct_no_preservation",
    "direct_alloc_idle", "direct_alloc_pending", "direct_destroy_failure", "direct_import_failure",
]

if (OUT / "direct-video").read_text() == "1":
    if len(sys.argv) > 1 and sys.argv[1] == "direct_default":
        sys.exit("Rebuild without IPLAYVIEW_DIRECT_VIDEO=1 to run direct_default")
    STORIES.extend(DIRECT_STORIES)
elif len(sys.argv) > 1 and sys.argv[1] in DIRECT_STORIES:
    sys.exit("Rebuild with IPLAYVIEW_DIRECT_VIDEO=1 to run direct video stories")
else:
    STORIES.append("direct_default")

if len(sys.argv) < 2 or sys.argv[1] not in STORIES:
    with ThreadPoolExecutor(min(len(STORIES), os.cpu_count() or 1)) as pool:
        flags = sys.argv[1:]
        done = list(pool.map(lambda s: subprocess.run([sys.executable, __file__, s] + flags, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT), STORIES))
    print("".join(d.stdout for d in done), end="")
    sys.exit("FAILED" if any(d.returncode for d in done) else 0)

from unicorn import Uc, UcError, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB
from unicorn.arm_const import *

STORY, VERBOSE = sys.argv[1], "-v" in sys.argv
PKG = str(OUT / "pkg")
UNIT = str(OUT / "test" / STORY)
HOME = "\\HDD3\\Qt\\0x000000E5\\"
EXE = "iPlayView.exe"
STUBS, HEAP, HEAP_SIZE, STACKS, STACK, BACK, SHARED = 0x70000000, 0x20000000, 0x08000000, 0x60000000, 0x100000, 0x700FFF00, 0x58000000
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
NEVER = float("inf")


def real(path): return os.path.join(UNIT, *[p for p in path.split("\\") if p])


def put(path, data=b""):
    os.makedirs(os.path.dirname(real(path)), exist_ok=True)
    open(real(path), "wb").write(data)


shutil.rmtree(UNIT, ignore_errors=True)
shutil.copytree(PKG, real(HOME + "app"))

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A15)
uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
u32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
i32 = lambda a: struct.unpack("<i", uc.mem_read(a, 4))[0]
s32 = lambda v: v - (1 << 32) if v >> 31 else v
w32 = lambda a, *v: uc.mem_write(a, struct.pack("<%dI" % len(v), *[x & 0xFFFFFFFF for x in v]))
wput = lambda a, t: uc.mem_write(a, t.encode("utf-16le") + b"\0\0")
for at, n in ((HEAP, HEAP_SIZE), (STUBS, 0x100000), (STACKS, 32 * STACK), (SHARED, 0x100000)):
    uc.mem_map(at, n)
heap_at, sizes, spare = HEAP, {}, {}


def cstr(a):
    b = b""
    while b"\0" not in b:
        b += bytes(uc.mem_read(a + len(b), 16))
    return b[:b.index(b"\0")].decode("latin-1")


def wstr(a, n=None):
    out = ""
    while n is None or len(out) < n:
        c = struct.unpack("<H", uc.mem_read(a + 2 * len(out), 2))[0]
        if n is None and not c:
            break
        out += chr(c)
    return out


def alloc(n):
    global heap_at
    n = max(16, (n + 15) & ~15)
    if spare.get(n):
        a = spare[n].pop()
        uc.mem_write(a, b"\0" * n)
    else:
        a, heap_at = heap_at, heap_at + n + 16
        assert heap_at < HEAP + HEAP_SIZE, "out of memory"
        uc.mem_write(a + n, b"\xA5" * 16)
    sizes[a] = n
    return a


exe = open(os.path.join(PKG, EXE), "rb").read()
pe = struct.unpack_from("<I", exe, 0x3C)[0]
opt = pe + 24
entry, base = struct.unpack_from("<I", exe, opt + 16)[0], struct.unpack_from("<I", exe, opt + 28)[0]
uc.mem_map(base, (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF)
for i in range(struct.unpack_from("<H", exe, pe + 6)[0]):
    vs, va, rs, ro = struct.unpack_from("<4I", exe, opt + struct.unpack_from("<H", exe, pe + 20)[0] + 40 * i + 8)
    uc.mem_write(base + va, exe[ro:ro + min(rs, vs)])
names, by_name = [], {}


def stub(name):
    if name not in by_name:
        by_name[name] = STUBS + 4 * len(names)
        uc.mem_write(by_name[name], b"\x70\x47\x00\xbf")
        names.append(name)
    return by_name[name] | 1


o = base + struct.unpack_from("<I", exe, opt + 104)[0]
while u32(o + 12):
    ilt, iat, k = base + (u32(o) or u32(o + 16)), base + u32(o + 16), 0
    while u32(ilt + 4 * k):
        n = cstr(base + u32(ilt + 4 * k) + 2)
        w32(iat + 4 * k, alloc(32) if n.startswith("?staticMetaObject") else stub(n))
        k += 1
    o += 20

now, stop, in_call, ended = 1000.0, None, 0, None
threads, current, stacks, born, pending = [], None, list(range(32)), [], []


class Thread:
    def __init__(self, fn, args, name):
        self.name, self.wake, self.on, self.then, self.waits_for = name, now, None, None, None
        self.place = stacks.pop(0)
        for r in R:
            uc.reg_write(r, 0)
        for r, a in zip(R, args):
            uc.reg_write(r, a & 0xFFFFFFFF)
        sp = STACKS + STACK * (self.place + 1) - 64
        for i, a in enumerate(args[4:]):
            w32(sp + 4 * i, a)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, BACK | 1)
        uc.reg_write(UC_ARM_REG_PC, fn)
        self.ctx, self.pc = uc.context_save(), fn


def run(t, result=None):
    global current, stop
    current, stop = t, None
    uc.context_restore(t.ctx)
    if result is not None:
        uc.reg_write(R[0], result & 0xFFFFFFFF)
    try:
        uc.emu_start(t.pc, BACK)
    except UcError as e:
        print("CRASH in", t.name, e, "pc %x lr %x sp %x" % tuple(uc.reg_read(r) for r in (UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP)))
        raise
    if stop is None:
        if t is gui and exiting:
            exit_state.update(rc=uc.reg_read(R[0]), elapsed=now - exiting, size=picture_size(), told=told(),
                              freed=Decoder.freed, status=Car.get(0xC2ADC), queue=u32(Car.QUEUE + 16),
                              owner=Car.get(Car.SCREEN + 0x1C), stream=Car.stream,
                              cluster=(Cluster.regs[0x1B6], Cluster.regs[0x1B7]),
                              cluster_reserved=bool(Cluster.reserved),
                              areas=[struct.unpack_from("<4I", Car.mem, a)
                                     for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)])
        t.wake = NEVER
        if t in threads:
            threads.remove(t)
            stacks.append(t.place)
        return "ended"
    t.pc, t.ctx = uc.reg_read(UC_ARM_REG_LR), uc.context_save()
    if stop != "Wait":
        t.waits_for = None
    return stop


def pause(why, until_, on=None, then=None):
    global stop
    assert not in_call, "the first thread waits in " + why
    assert not held, "asleep with the unit's lock %s" % held
    stop = why
    current.wake, current.on, current.then = until_, on, then
    uc.emu_stop()


def call(fn, *args):
    global in_call, current
    before, current = current, gui
    uc.context_restore(gui.ctx)
    for r, v in zip(R, args):
        uc.reg_write(r, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_LR, BACK | 1)
    in_call = 1
    uc.emu_start(fn, BACK)
    in_call = 0
    current = before
    return uc.reg_read(R[0])


files, events, next_handle, locks, last_error, held, soon_done = {}, {}, 100, {}, 0, [], []
guard_fails = [1 if STORY == "guardretry" else 0]
camera_on_read = [False]
exiting, exit_state = 0, {}
activations = []
touch_import_available = STORY != "missingtouch"
props, links, timers, drawn, updates, tiles = {}, {}, {}, {}, 0, []
layout = (0, 0, 0, 0, 0, 0, 0)
cluster_kind_reads = []
running, free_mb = ["nk.exe", "QtArbiter.exe", "DiPO.exe", EXE], 2000
MAY_WRITE = re.compile(r"\\HDD3\\Qt\\0x000000E5\\data(?:\\(?:full-try|plain-try|cluster\.cfg|plane\.(?:try|own|fix)|direct\.(?:try|try2|good|bad)))?", re.I)


class Direct:
    enabled = STORY.startswith("direct")
    next_id, next_tex, next_img = 5, 11, 0xE6000001
    shader_order, prog_order, cur_prog = {}, {}, 0
    uniforms = {}
    fbo, fbo_tex, fbo_prog = 0, 0, 0
    images, textures = {}, {}
    seen, direct_draws, sub_after_direct, memcpy_after_direct = [], 0, 0, 0
    overwrite_errors = []
    pending_gpu = {}
    in_render = False
    ambiguous = STORY == "direct_ambiguous"
    return_delay, returning = 0, None
    reads = 0
    import_failure = False
    draw_failure = False
    gl_error = draw_errors = rejected_imports = 0

    @classmethod
    def check_released(cls, addr):
        assert cls.pending_gpu.get(addr, 0) <= now, "output returned before GPU completion"
        assert all(info[0] != addr for info in cls.textures.values()), "output has a live texture sibling"
        assert all(info[0] != addr for info in cls.images.values()), "output has a live EGLImage"

    @classmethod
    def create_image(cls):
        assert (arg(0), arg(1), arg(2)) == (0xE610, 0, 0x30B0)
        w, h, fmt, addr = struct.unpack("<4I", uc.mem_read(arg(3), 16))
        assert fmt == 2 and w * 4 == Decoder.ports[1][14] and not (addr & 15), (w, h, fmt, hex(addr))
        img = cls.next_img
        cls.next_img += 4
        cls.images[img] = (addr, w * 4, h)
        return img

    @classmethod
    def read_pixels(cls, w, h):
        cls.reads += 1
        assert cls.fbo != 0
        addr, stride, total_h = cls.textures[cls.fbo_tex]
        part = cls.uniforms[3]
        size = cls.uniforms[4]
        layout = cls.uniforms[5]
        rows = round(layout[1])
        assert round(layout[0]) == stride // 4 and round(layout[2]) == total_h == rows * 3 // 2
        ch = round(size[1])
        start_row = round(part[0] * ch)
        raw = bytes(uc.mem_read(addr, stride * total_h))
        shader_ord = cls.prog_order.get(cls.fbo_prog, "bgra")
        gpu_ord = "rgba" if STORY in ("direct_rgba", "direct_ambiguous") else "bgra"
        same_ord = shader_ord == gpu_ord

        def byte(x, y):
            if STORY == "direct_bad_pixels":
                return 9
            i = x & 3
            if not same_ord:
                i = (2, 1, 0, 3)[i]
            return raw[y * stride + (x & ~3) + i]

        clamp = lambda v: max(0, min(255, round(v)))
        Y = [[byte(x, start_row + y) for x in range(w)] for y in range(h)]
        c_lo = max(0, start_row // 2 - 1)
        c_hi = min(ch // 2 - 1, (start_row + h - 1) // 2 + 1)
        C = {cy: [byte(x, rows + cy) for x in range(w)] for cy in range(c_lo, c_hi + 1)}

        def colour(x, y, comp):
            px, py = x // 2, (start_row + y) // 2
            qx = max(0, min(w // 2 - 1, px + (1 if x & 1 else -1)))
            qy = max(0, min(ch // 2 - 1, py + (1 if y & 1 else -1)))
            return (9 * C[py][2 * px + comp] + 3 * C[py][2 * qx + comp] +
                    3 * C[qy][2 * px + comp] + C[qy][2 * qx + comp]) / 16 - 128

        out = bytearray()
        for y in reversed(range(h)):
            for x in range(w):
                l = (Y[y][x] - 16) * 1.1644
                u, v = colour(x, y, 0), colour(x, y, 1)
                out += bytes((clamp(l + 1.596 * v), clamp(l - 0.3918 * u - 0.813 * v), clamp(l + 2.0172 * u), 255))
        return bytes(out)


class Cluster:
    CARS = (0x81000000, 0x81200000)
    regs = {0x1B6: CARS[0], 0x1B7: CARS[1], 0x27D: 0x20}
    kind = 1 if STORY == "cluster8" else 2
    surfaces, buffers, reserved, writes, next_phys = {}, {}, set(), [], 0x82000000
    opened_dtd = False
    restore_failures = 0


class Decoder:
    comp, cb, state, ports, buffers, inputs, free_out, given, made, freed, delay, deaf, ready = 0, 0, 1, {}, {0: [], 1: []}, [], [], [], 0, 0, 0, False, 0
    use, open_ = "", 0
    failing = {"decoderretry": "decoder", "pictureretry": "pictures", "eventretry": "first event",
               "workretry": "work event", "omxretry": "handle", "bufferfail": "free",
               "handlefail": "release", "deinitfail": "deinit"}.get(STORY)
    starts = {"decoder": 0, "pictures": 0}
    event_count = 0
    copy_delay, copying, transition_delay = 0, None, 0

    @classmethod
    def fail_once(cls, resource):
        if resource != cls.failing:
            return False
        cls.failing = None
        return True


def arg(i): return uc.reg_read(R[i]) if i < 4 else u32(uc.reg_read(UC_ARM_REG_SP) + 4 * (i - 4))


def handle(v):
    global next_handle
    next_handle += 4
    files[next_handle] = v
    return next_handle


def changes(path):
    assert MAY_WRITE.fullmatch(path), "it writes to " + path
    return real(path)


def find_data(a, d, name):
    p = os.path.join(d, name)
    uc.mem_write(a, b"\0" * 560)
    w32(a, 0x10 if os.path.isdir(p) else 0x80)
    w32(a + 28, 0, os.stat(p).st_size)
    wput(a + 40, name)


def omx_state(d, new):
    d.state = new
    change = (u32(d.cb), (d.comp, 0, 0, 0, new, 0))
    if STORY == "starttimeout" and new == 2:
        return
    if d.transition_delay and new in (1, 2):
        soon_done.append((now + d.transition_delay, lambda: pending.append(change)))
    else:
        pending.append(change)


def on_call(_uc, at, _size, _):
    global updates, last_error
    n = names[(at - STUBS) // 4]
    r = 0
    if n.startswith("omx."):
        dec = Decoder
        assert dec.use and dec.comp == arg(0)
    elif n == "OMX_Deinit":
        assert not Decoder.use
    if n == "EnterCriticalSection":
        o = locks.get(arg(0))
        assert o is None or o[0] is current, "%s waits for a lock that %s holds while it sleeps" % (current.name, o[0].name)
        locks[arg(0)] = (current, (o[1] if o else 0) + 1)
        return
    if n == "LeaveCriticalSection":
        o = locks[arg(0)]
        assert o[0] is current
        locks[arg(0)] = (current, o[1] - 1) if o[1] > 1 else None
        return
    if n == "GetTickCount":
        r = int(now)
    elif n == "LocalAlloc":
        size = arg(1)
        if STORY == "framebuffergrow" and size == 748 * 856 * 3 // 2 and Decoder.fail_once("full frame"):
            r = 0
        else:
            r = alloc(size)
    elif n == "LocalFree":
        spare.setdefault(sizes.pop(arg(0)), []).append(arg(0))
    elif n == "memcpy":
        dst, src, count = arg(0), arg(1), arg(2)
        if Decoder.copy_delay and count == 748:
            b = next(b for b in Decoder.buffers[1] if u32(b + 8) <= src < u32(b + 8) + u32(b + 12))
            delay, Decoder.copy_delay, Decoder.copying = Decoder.copy_delay, 0, b

            def finish_copy():
                assert b in Decoder.buffers[1], "the frame reader lost its buffer"
                uc.mem_write(dst, bytes(uc.mem_read(src, count)))
                Decoder.copying = None
                return dst
            return pause("copy", now + delay, None, finish_copy)
        uc.mem_write(dst, bytes(uc.mem_read(src, count)))
        if Direct.direct_draws > 0 and count == 748:
            Direct.memcpy_after_direct += 1
        return
    elif n == "Sleep":
        return pause("Sleep", now + max(1, arg(0)))
    elif n == "CreateEventW":
        fail = False
        if not arg(3) and "DIPOQUEUEMEM" in files.values():
            Decoder.event_count += 1
            if Decoder.event_count in (1, 4):
                fail = Decoder.fail_once("first event" if Decoder.event_count == 1 else "work event")
        if not fail:
            r = handle("event " + (wstr(arg(3)) if arg(3) else ""))
            events[r] = bool(arg(2))
    elif n == "CreateMutexW":
        r = handle("mutex " + (wstr(arg(2)) if arg(2) else ""))
    elif n == "ReleaseMutex":
        held.remove(files[arg(0)])
        r = 1
    elif n == "EventModify":
        events[arg(0)] = arg(1) == 3
        r = 1
        if files[arg(0)] == "event DIPOQUEUEEVENT":
            events[arg(0)] = False
            Car.signal()
        if files[arg(0)] == "event UI_FUNCDB_SERVER_FUNCWAIT_07":
            Car.signalled = True
        if files[arg(0)] == "event EVHANDLER_EVNAME_7":
            Car.woken = True
    elif n in ("CreateProcessW", "TerminateProcess"):
        raise AssertionError("unexpected process control")
    elif n == "WaitForSingleObject":
        e, ms = arg(0), arg(1)
        if files[e] == "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_07" and Car.locked:
            def ours():
                held.append(files[e])
                return 0x80 if STORY == "abandoned" else 0
            return pause("Wait", now + ms, lambda: not Car.locked, lambda: 258 if Car.locked else ours())
        if files[e][:5] == "mutex":
            held.append(files[e])
            uc.reg_write(R[0], 0x80 if STORY == "abandoned" else 0)
            return

        def end():
            if events.get(e):
                events[e] = False
                return 0
            return 258
        current.waits_for = files[e]
        return pause("Wait", NEVER if ms == 0xFFFFFFFF else now + ms, lambda: events.get(e), end)
    elif n in ("GetLocalTime", "GetSystemTime"):
        uc.mem_write(arg(0), struct.pack("<8H", 2026, 12, 6, 26, 12, 30, 15, 0))
    elif n == "GetLastError":
        r = last_error
    elif n == "SetLastError":
        last_error = arg(0)
    elif n == "GetDiskFreeSpaceExW":
        uc.mem_write(arg(1), struct.pack("<Q", free_mb << 20))
        r = 1
    elif n == "GetModuleFileNameW":
        wput(arg(1), HOME + "app\\" + EXE)
        r = len(HOME) + 4 + len(EXE)
    elif n == "CreateFileMappingW":
        r = handle(wstr(arg(5)))
        last_error = 183 if files[r] in Car.shared else 0
    elif n == "MapViewOfFile":
        r = Car.shared[files[arg(0)]]
    elif n == "UnmapViewOfFile":
        assert arg(0) in Car.shared.values()
        r = 1
    elif n == "CreateFileW":
        name, w, how = wstr(arg(0)), arg(1) & 0x40000000, arg(4)
        if name == "DTD1:":
            assert STORY != "cluster8", "DTD1: must never be opened on an 8-inch cluster"
            Cluster.opened_dtd = True
            r = handle("DTD1:")
        else:
            p = changes(name) if w else real(name)
            try:
                if STORY == "nomarker" and name.endswith("full-try"):
                    raise OSError()
                r = handle(open(p, "rb" if not w else "r+b" if how == 3 or how == 4 and os.path.exists(p) else "w+b"))
            except OSError:
                r, last_error = 0xFFFFFFFF, 2
    elif n == "DeviceIoControl":
        assert files[arg(0)] == "DTD1:"
        code = arg(1)
        if code == 0x12090003:
            r = int(wstr(arg(2)) == "11.103")
        elif code == 0x8000000C:
            reg = u32(arg(2))
            w32(arg(4), Cluster.regs[reg])
            w32(arg(6), 4)
            r = 1
        elif code == 0x80000008:
            assert u32(arg(2)) == 2
            r1, v1, r2, v2 = u32(arg(2) + 4), u32(arg(2) + 8), u32(arg(2) + 16), u32(arg(2) + 20)
            if Cluster.restore_failures and (v1, v2) == Cluster.CARS:
                Cluster.restore_failures -= 1
            else:
                Cluster.regs[r1], Cluster.regs[r2] = v1, v2
                Cluster.writes.append((v1, v2))
                w32(arg(6), 0)
                r = 1
    elif n == "VirtualQuery":
        addr, out, sz = arg(0), arg(1), arg(2)
        for base_a, blk_n in sizes.items():
            if base_a <= addr < base_a + blk_n:
                w32(out, base_a, base_a, 0x04, blk_n, 0x1000, 0x04, 0x20000)
                r = sz
                break
    elif n == "ReadFile":
        d = files[arg(0)].read(arg(2))
        uc.mem_write(arg(1), d)
        w32(arg(3), len(d))
        r = 1
    elif n == "WriteFile":
        files[arg(0)].write(bytes(uc.mem_read(arg(1), arg(2))))
        w32(arg(3), arg(2))
        r = 1
    elif n == "SetFilePointer":
        files[arg(0)].seek(s32(arg(1)), arg(3))
        r = files[arg(0)].tell()
    elif n == "GetFileSize":
        f = files[arg(0)]
        if f.writable():
            f.flush()
        r = os.fstat(f.fileno()).st_size
    elif n == "FlushFileBuffers":
        files[arg(0)].flush()
        r = 1
    elif n in ("CloseHandle", "CloseToolhelp32Snapshot", "FindClose"):
        f = files.pop(arg(0), None)
        r = 1
        if hasattr(f, "close"):
            f.close()
    elif n in ("DeleteFileW", "MoveFileW", "CreateDirectoryW"):
        p = changes(wstr(arg(0)))
        try:
            os.remove(p) if n[0] == "D" else os.mkdir(p) if n[0] == "C" else os.rename(p, changes(wstr(arg(1))))
            r = 1
        except OSError:
            pass
    elif n == "GetFileAttributesW":
        p = real(wstr(arg(0)))
        r = 0xFFFFFFFF if not os.path.exists(p) else 0x10 if os.path.isdir(p) else 0x80
    elif n == "FindFirstFileW":
        d, _, pat = wstr(arg(0)).rpartition("\\")
        d = real(d)
        pat = pat.rstrip("*").lower()
        got = sorted(f for f in os.listdir(d) if f.lower().startswith(pat)) if os.path.isdir(d) else []
        if got:
            find_data(arg(1), d, got[0])
            r = handle([d, got[1:]])
        else:
            r = 0xFFFFFFFF
    elif n == "FindNextFileW":
        d, rest = files[arg(0)]
        if rest:
            find_data(arg(1), d, rest.pop(0))
            r = 1
    elif n == "wsprintfW":
        f, k, out, i = wstr(arg(1)), 2, "", 0
        while i < len(f):
            if f[i] != "%":
                out += f[i]
                i += 1
                continue
            j = i + 1
            while f[j] in "0123456789":
                j += 1
            out += wstr(arg(k)) if f[j] == "s" else ("%" + f[i + 1:j + 1]) % arg(k)
            k += 1
            i = j + 1
        wput(arg(0), out)
        r = len(out)
    elif n == "CreateThread":
        worker = None
        if "DIPOQUEUEMEM" in files.values():
            worker = {256 * 1024: "decoder", 128 * 1024: "pictures"}.get(arg(1))
        if STORY == "noguard" and "DIPOQUEUEMEM" in files.values():
            pass
        elif guard_fails[0] and "DIPOQUEUEMEM" in files.values():
            guard_fails[0] -= 1
        elif worker and Decoder.fail_once(worker):
            pass
        else:
            if worker:
                Decoder.starts[worker] += 1
            r = handle("thread")
            born.append((arg(2), arg(3)))
            arg(5) and w32(arg(5), 0x500)
    elif n in ("CeSetThreadPriority", "AddVectoredExceptionHandler"):
        r = 1
    elif n == "LoadLibraryW":
        dll = wstr(arg(0))
        allowed_dlls = ("coredll.dll", "toolhelp.dll", "ipilib.dll", "iviextension.dll", "libglesv2.dll", "libegl.dll", "libomxr_core.dll", "graphicslib.dll", "appsettinglib.dll")
        assert dll.lower() in allowed_dlls, dll
        if dll.lower() in ("graphicslib.dll", "appsettinglib.dll"):
            assert STORY != "clusterpersist", dll + " loaded when driver display is disabled by config"
        if not (STORY == "noivi" and dll == "IVIExtension.dll" or STORY == "nogl" and dll == "libGLESv2.dll"
                or STORY == "direct_no_egl" and dll.lower() == "libegl.dll"):
            r = handle(dll)
    elif n == "GetProcAddressW":
        symbol = wstr(arg(1))
        if STORY == "direct_no_finish" and symbol == "glFinish":
            r = 0
        elif touch_import_available or not symbol.startswith("?NotifyTouchEvent"):
            r = stub(symbol)
    elif n == "?Open@NPrimarySurface@@QAAHHH@Z":
        w32(arg(0) + 8, 2)
        w32(arg(0) + 32, Cluster.CARS[0], Cluster.CARS[1])
        r = 1
    elif n == "?Show@NPrimarySurface@@QAAXH@Z":
        Cluster.regs[0x27D] = 0x20
    elif n == "?GetWidth@NSurface@@QAAHXZ":
        r = 640
    elif n == "?GetHeight@NSurface@@QAAHXZ":
        r = 480
    elif n == "?GetCurrentDisplayingAddress@NSurface@@QAAKXZ":
        r = Cluster.CARS[0]
    elif n == "?GetCurrent3DRenderAddress@NSurface@@QAAKXZ":
        r = Cluster.surfaces[arg(0)]
    elif n == "NGFX_CreatePixmapSurface":
        buf = alloc(arg(0) * arg(1) * 4)
        phys_a = Cluster.next_phys
        Cluster.next_phys += 0x200000
        s = alloc(16)
        Cluster.surfaces[s] = phys_a
        Cluster.buffers[phys_a] = buf
        Cluster.reserved.add(s)
        r = s
    elif n == "NGFX_DeletePixmapSurface":
        s = arg(0)
        Cluster.reserved.remove(s)
        phys_a = Cluster.surfaces.pop(s)
        buf = Cluster.buffers.pop(phys_a)
        spare.setdefault(sizes.pop(buf), []).append(buf)
        spare.setdefault(sizes.pop(s), []).append(s)
        r = 1
    elif n == "NGFX_GetSurfaceInfo":
        w32(arg(2), 640, 480, 0, 0, 0, 0)
    elif n == "?Open@NUGMAccess@@QAAHKKPAK@Z":
        w32(arg(3), Cluster.buffers[arg(1)])
        r = 1
    elif n == "?Close@NUGMAccess@@QAAHXZ":
        r = 1
    elif n == "?GetCombinedInstrument@APS_SharedMemoryCarConfigGetter@@QAAEXZ":
        cluster_kind_reads.append(now)
        r = Cluster.kind
    elif n in ("??0NPrimarySurface@@QAA@XZ", "??0NUGMAccess@@QAA@XZ", "??0APS_SystemSetting@@QAA@XZ"):
        r = arg(0)
    elif n in ("??1NPrimarySurface@@UAA@XZ", "??1NUGMAccess@@UAA@XZ", "??1APS_SystemSetting@@UAA@XZ"):
        pass
    elif n == "??_FIPI_ExternalInterface@@QAAXXZ":
        uc.mem_write(arg(0), b"\1" * 0x600)
        Car.interface = arg(0)
    elif n == "?GetInstance@IPI_ExternalInterface@@KAPAV1@XZ":
        r = Car.interface
    elif n == "CreateToolhelp32Snapshot":
        r = handle([list(enumerate(running)), 0])
    elif n in ("Process32First", "Process32Next"):
        have, i = s = files[arg(0)]
        s[1] += 1
        if i < len(have):
            a = arg(1)
            assert u32(a) == 564, u32(a)
            r = 1
            w32(a + 8, 0x100 + have[i][0])
            wput(a + 36, have[i][1])
    elif n == "OpenProcess":
        assert arg(2) == Car.ID
        r = 0 if STORY == "closed" else handle("DiPO.exe")
        last_error = 5
    elif n == "ReadProcessMemory":
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        if camera_on_read[0] and a == Car.CLIENT + 0x160:
            camera_on_read[0] = False
            Car.said(0)
        if a == Car.blocked_read and Car.failed_reads:
            Car.failed_reads -= 1
        elif Car.lives and Car.LOW <= a and a + size <= Car.HIGH:
            uc.mem_write(arg(2), bytes(Car.mem[a:a + size]))
            w32(arg(4), size)
            r = 1
    elif n == "WriteProcessMemory":
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        assert a >= 0xC0000, "it writes into the code: %x" % a
        if Car.lives and STORY != "refused" and a != Car.blocked_write:
            Car.mem[a:a + size] = uc.mem_read(arg(2), size)
            Car.written.append((a, size))
            w32(arg(4), size)
            r = 1
    elif n == "?NotifyTouchEvent@IPI_DiPO@@SA?AW4IPI_RESULT@@EPAKK@Z":
        assert Car.interface, "IPILib without its object"
        assert arg(0) == 1, "only single-finger touches should be sent"
        Car.name_finger(arg(0), u32(arg(1)), arg(2))
    elif n == "OMX_Deinit" and Decoder.fail_once("deinit"):
        r = 1
    elif n == "OMX_FreeHandle" and Decoder.fail_once("release"):
        r = 1
    elif n == "OMX_FreeHandle":
        dec = Decoder
        assert dec.comp == arg(0)
        assert not any(dec.buffers.values())
        dec.freed += 1
        dec.use = ""
    elif n == "OMX_GetHandle" and Decoder.fail_once("handle"):
        r = 1
    elif n == "OMX_GetHandle":
        assert cstr(arg(1)) == "OMX.RENESAS.VIDEO.DECODER.H264"
        dec = Decoder
        assert not dec.use
        dec.use = "used"
        c = dec.comp = alloc(0x80)
        dec.cb = arg(3)
        dec.state = 1
        dec.inputs = []
        dec.free_out = []
        dec.buffers = {0: [], 1: []}
        dec.ports = {0: [0x60, 0, 0, 0, 4, 2, 0x80000] + [0] * 17, 1: [0x60, 0, 1, 1, 6, 4, 1 << 20] + [0] * 17}
        for off, f in ((0x14, "omx.command"), (0x18, "omx.get"), (0x1C, "omx.set"), (0x38, "omx.allocate"), (0x3C, "omx.free"), (0x40, "omx.empty"), (0x44, "omx.fill")):
            w32(c + off, stub(f))
        w32(arg(0), c)
    elif n == "omx.command":
        assert not Direct.returning, "state transition during an active output return"
        omx_state(dec, arg(2)) if arg(2) != 2 or dec.state == 3 else setattr(dec, "want_idle", True)
    elif n in ("omx.get", "omx.set"):
        what, a = arg(1), arg(2)
        if what == 0x01000004:
            w32(a + 8, 2, 0)
        elif what == 0x02000001:
            p = dec.ports[u32(a + 8)]
            if n == "omx.get":
                w32(a, *p)
            else:
                req = struct.unpack("<24I", uc.mem_read(a, 96))
                if req[2] == 1 and req[4] > 6 and STORY == "direct_few_bufs":
                    r = 0x80001005
                else:
                    p[:] = req
                    if p[2]:
                        p[6] = p[14] * p[15] * 3 // 2
    elif (n == "omx.allocate" and STORY in ("direct_alloc_idle", "direct_alloc_pending", "direct_no_egl", "direct_no_destroy")
          and arg(2) == 1 and len(dec.buffers[1]) == 6 and dec.ports[1][4] > 6):
        if STORY == "direct_alloc_idle":
            soon_done.append((now + 120, lambda: omx_state(dec, 2)))
        r = 0x80001000
    elif n == "omx.allocate":
        b = alloc(0x4C)
        w32(b, 0x4C, 0, alloc(arg(4)), arg(4))
        w32(arg(1), b)
        dec.buffers[arg(2)].append(b)
        if sum(len(x) for x in dec.buffers.values()) == dec.ports[0][4] + dec.ports[1][4]:
            omx_state(dec, 2)
    elif n == "omx.free" and dec.fail_once("free"):
        r = 1
    elif n == "omx.free":
        assert dec.state == 1
        b = arg(2)
        assert b != dec.copying, "the decoder freed the frame being read"
        buf_addr = u32(b + 8)
        assert all(info[0] != buf_addr for info in Direct.images.values()), "the decoder freed a buffer still referenced by an EGLImage"
        Direct.check_released(buf_addr)
        dec.buffers[arg(1)].remove(b)
        for x in (buf_addr, b):
            spare.setdefault(sizes.pop(x), []).append(x)
    elif n == "omx.fill":
        buf = arg(1)
        assert dec.state == 3 and buf in dec.buffers[1] and buf not in dec.free_out
        Direct.check_released(u32(buf + 8))
        if Direct.return_delay:
            delay, Direct.return_delay, Direct.returning = Direct.return_delay, 0, buf

            def finish_return():
                assert dec.state == 3 and buf in dec.buffers[1]
                Direct.returning = None
                dec.free_out.append(buf)
                return 0
            return pause("delayed OMX return", now + delay, None, finish_return)
        if STORY == "direct_open_fail" and dec.ports[1][4] > 6:
            r = 1
        else:
            dec.free_out.append(arg(1))
    elif n == "omx.empty":
        b = arg(1)
        assert dec.state == 3
        dec.inputs.append((bytes(uc.mem_read(u32(b + 8), u32(b + 0x10))), b))
        assert u32(b + 0x40) == 0x10
    elif n == "?fromWCharArray@QString@@SA?AV1@PBGH@Z":
        t = wstr(arg(1), arg(2))
        a = alloc(2 * len(t) + 2)
        wput(a, t)
        w32(arg(0), a)
        r = arg(0)
    elif n.startswith("?fromLocalFile"):
        w32(arg(0), u32(arg(1)))
        r = arg(0)
    elif n.startswith("?setSource"):
        props["source"] = wstr(u32(arg(1)))
    elif n == "??0QVariant@@QAA@H@Z":
        w32(arg(0), arg(1))
        r = arg(0)
    elif n.startswith("?setProperty"):
        props[cstr(arg(1))] = i32(arg(2))
        r = 1
    elif n.startswith("?rootObject"):
        r = 0 if STORY == "noqml" else 0x7000F000
    elif n.startswith("?connect@"):
        signal = cstr(arg(2))[1:]
        ok = not (STORY == "nocommand" and signal == "command(int,int)")
        if ok:
            links[signal] = (arg(3), cstr(arg(4))[1:], arg(5))
        w32(arg(0), int(ok))
        r = arg(0)
    elif n.startswith("?startTimer"):
        timers[len(timers) + 1] = [arg(1), now + arg(1), arg(0)]
        r = len(timers)
    elif n.startswith("?killTimer"):
        timers[arg(1)][1] = NEVER
    elif n.startswith("?timerId"):
        r = u32(arg(0))
    elif n.startswith("?activate@QMetaObject"):
        drawn["signals"] = drawn.get("signals", 0) + 1
        soon_done.append((now + .03, lambda: emit("frameReady()")))
    elif n.startswith("?requestActivate@QWindow"):
        activations.append(now)
    elif n.startswith("?requestFullScreenView"):
        requests.append(now)
    elif n.startswith("?update@"):
        updates += 1
    elif n.startswith("?exec@"):
        return pause("exec", NEVER)
    elif n == "?getWidgetAttribute@QIVIBuiltInSystemUI@@QBA?AUSystemUI_LayoutInfo@@XZ":
        w32(arg(1), *layout)
        r = arg(1)
    elif n.startswith("?requestGetStartUp"):
        w32(arg(1), 0, 0, 0, 0)
        r = arg(1)
    elif n.startswith("?registerApp"):
        tiles.append(wstr(u32(arg(1))))
    elif n.startswith("??0"):
        r = arg(0)
    elif n in ("glGetShaderiv", "glGetProgramiv"):
        w32(arg(2), int(STORY != "noshader"))
    elif n == "glGetIntegerv":
        w32(arg(1), *((0, 0, 768, 1024) if arg(0) == 0x0BA2 else (4,) if arg(0) == 0x0CF5 else (Direct.fbo,) if arg(0) == 0x8CA6 else (7,)))
    elif n == "glGetVertexAttribiv":
        w32(arg(2), 0)
    elif n == "glCreateShader" or n == "glCreateProgram":
        r = Direct.next_id
        Direct.next_id += 1
    elif n == "glShaderSource":
        src = cstr(u32(arg(2)))
        if "#define BYTES rgba" in src:
            Direct.shader_order[arg(0)] = "rgba"
        elif "#define BYTES bgra" in src:
            Direct.shader_order[arg(0)] = "bgra"
    elif n == "glAttachShader":
        if arg(1) in Direct.shader_order:
            Direct.prog_order[arg(0)] = Direct.shader_order[arg(1)]
    elif n == "glUseProgram":
        Direct.cur_prog = arg(0)
    elif n == "glGetUniformLocation":
        r = {"y": 1, "c": 2, "part": 3, "size": 4, "layout": 5}.get(cstr(arg(1)), -1)
    elif n == "glUniform2fv":
        Direct.uniforms[arg(0)] = struct.unpack("<2f", uc.mem_read(arg(2), 8))
    elif n == "glUniform3fv":
        Direct.uniforms[arg(0)] = struct.unpack("<3f", uc.mem_read(arg(2), 12))
    elif n == "glGenTextures":
        cnt = arg(0)
        ids = [Direct.next_tex + i for i in range(cnt)]
        Direct.next_tex += cnt
        w32(arg(1), *ids)
    elif n == "glDeleteTextures":
        for i in range(arg(0)):
            info = Direct.textures.pop(u32(arg(1) + 4 * i), None)
            if info:
                assert Direct.in_render and info[0] not in Direct.pending_gpu
    elif n == "glGenFramebuffers":
        w32(arg(1), 99)
    elif n == "glBindFramebuffer":
        Direct.fbo = arg(1)
    elif n == "glCheckFramebufferStatus":
        r = 0x8CD5
    elif n == "glFinish":
        assert Direct.in_render
        Direct.pending_gpu.clear()
    elif n == "glGetError":
        r, Direct.gl_error = Direct.gl_error, 0
    elif n == "glReadPixels":
        uc.mem_write(arg(6), Direct.read_pixels(arg(2), arg(3)))
    elif n == "eglGetCurrentDisplay":
        assert Direct.in_render
        r = 0xE610 if Direct.enabled else 0
    elif n == "eglGetProcAddress":
        name = cstr(arg(0))
        if Direct.enabled and not (STORY == "direct_no_destroy" and name == "eglDestroyImageKHR"):
            r = stub(name)
    elif n == "eglCreateImageKHR":
        assert Direct.in_render
        if arg(4):
            assert struct.unpack("<3I", uc.mem_read(arg(4), 12)) == (0x30D2, 1, 0x3038)
        if STORY == "direct_no_preservation" and arg(4):
            Direct.rejected_imports += 1
        else:
            r = 0 if Direct.import_failure else Direct.create_image()
    elif n == "eglDestroyImageKHR":
        assert arg(0) == 0xE610 and arg(1) in Direct.images
        assert Direct.in_render
        if STORY != "direct_destroy_failure":
            addr = Direct.images.pop(arg(1))[0]
            Direct.seen = [a for a in Direct.seen if a != addr]
            r = 1
    elif n == "glEGLImageTargetTexture2DOES":
        assert arg(0) == 0x0DE1 and arg(1) in Direct.images
        Direct.textures[drawn["bind"]] = Direct.images[arg(1)]
    elif n == "glGenBuffers":
        w32(arg(1), 21)
    elif n == "glBufferData":
        drawn.setdefault("vbo_sizes", {})[drawn.get("abuf", 0)] = 0 if STORY == "vbofail" else arg(1)
    elif n == "glGetBufferParameteriv":
        if arg(1) == 0x8764:
            w32(arg(2), drawn.get("vbo_sizes", {}).get(drawn.get("abuf", 0), 0))
    elif n == "glDeleteBuffers":
        drawn.setdefault("deleted_vbos", []).append(u32(arg(1)))
    elif n == "glBindBuffer":
        drawn["abuf"] = arg(1)
    elif n == "glVertexAttribPointer":
        drawn["vptr"] = (drawn.get("abuf", 0), arg(5))
    elif n == "glBindTexture":
        drawn["bind"] = arg(1)
    elif n == "glTexImage2D":
        if arg(8):
            drawn[arg(6)] = (arg(3), arg(4), bytes(uc.mem_read(arg(8), 8)))
        drawn.setdefault("tex", set()).add(drawn.get("bind"))
    elif n == "glTexSubImage2D":
        if Direct.direct_draws > 0:
            Direct.sub_after_direct += 1
        if arg(6) == 0x1909 and STORY in ("backlog", "backlog_wrap", "backlog_splitcfg", "backlog_nokey"):
            drawn[0x1909] = (arg(4), arg(5), bytes(uc.mem_read(arg(8), 8)))
        drawn.setdefault("sub", set()).add(drawn.get("bind"))
    elif n == "glViewport":
        drawn["last"] = tuple(arg(i) for i in range(4))
    elif n == "glDrawArrays":
        abuf, ptr = drawn.get("vptr", (0, 0))
        if abuf:
            assert drawn.get("vbo_sizes", {}).get(abuf, 0) >= 32, "drew from empty VBO %d" % abuf
        else:
            assert ptr != 0, "drew with null client vertex pointer"
        if Direct.fbo != 0:
            Direct.fbo_tex = drawn["bind"]
            Direct.fbo_prog = Direct.cur_prog
            Direct.pending_gpu[Direct.textures[Direct.fbo_tex][0]] = now + 80
        elif drawn["last"][2] == 84:
            drawn["pill"] = drawn["last"]
            drawn["pill_vptr"] = (abuf, ptr)
        elif Direct.draw_failure and drawn["bind"] in Direct.textures:
            Direct.pending_gpu[Direct.textures[drawn["bind"]][0]] = now + 80
            Direct.gl_error = 0x0505
            Direct.draw_errors += 1
        else:
            drawn["at"] = drawn["last"]
            drawn["quad_vptr"] = (abuf, ptr)
            drawn["n"] = drawn.get("n", 0) + 1
            drawn["when"] = now
            if drawn["bind"] in Direct.textures:
                assert not Direct.ambiguous
                if STORY in ("direct_rgba", "direct_ambiguous"):
                    assert Direct.prog_order[Direct.cur_prog] == "rgba"
                Direct.pending_gpu[Direct.textures[drawn["bind"]][0]] = now + 80
                Direct.direct_draws += 1
                Direct.seen.append(Direct.textures[drawn["bind"]][0])
            if STORY in ("backlog", "backlog_wrap", "backlog_splitcfg", "backlog_nokey") and 0x1909 in drawn:
                seq = struct.unpack_from("<I", drawn[0x1909][2], 4)[0]
                if seq < len(Car.sent_at):
                    drawn.setdefault("ages", []).append((now, seq, now - Car.sent_at[seq]))
    uc.reg_write(R[0], int(r) & 0xFFFFFFFF)


def bits(*parts): return "".join(format(v, "0%db" % n) for v, n in parts)
def ue(v): return "0" * (len(bin(v + 1)) - 3) + bin(v + 1)[2:]


def settings(w, h):
    mw, mh = (w + 15) // 16, (h + 15) // 16
    b = bits((100, 8), (0, 8), (31, 8)) + ue(0) + ue(1) + ue(0) + ue(0) + "00" + ue(0) + ue(2) + ue(4) + "0" + ue(mw - 1) + ue(mh - 1) + "11" + "1" + ue(0) + ue((mw * 16 - w) // 2) + ue(0) + ue((mh * 16 - h) // 2) + "0" + "1"
    b += "0" * (-len(b) % 8)
    raw = bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))
    return [b"\x27" + re.sub(b"\0\0(?=[\0-\3])", b"\0\0\3", raw), b"\x28\xee\x3c\x80"]


class Car:
    blocked_write = None
    blocked_read, failed_reads = None, 0
    LOW, HIGH, ID, RING = 0x10000, 0x300000, 0x102, 0x70800
    CLIENT, SCREEN, INPUT, THREAD, LIST, TOLD = 0x200000, 0x201000, 0x202000, 0x203000, 0x204000, 0x205000
    UNIT, OURS = (748, 480, 134, 86, 8, 60), (748, 856, 134, 153, 8, 60)
    mem, lives, written, says, asked_menu, asked_phone, fingers, sent, sent_at, lost = bytearray(HIGH), True, [], [], [], [], [], [], [], 0
    wrapped_key = False
    signalled, woken, locked, waits, todo, busy, slow = False, False, False, False, [], 0, 0
    answers, plays, phone_sends, stream, size, touches = True, True, True, False, None, []
    release_delay = 0
    interface, event_set, player, played = 0, False, "none", 0
    shared = {"UI_FUNCDB_SHAREDINFO_MEMORY": SHARED, "UI_FUNCDB_QUEUE_FUNCTION_07": SHARED + 0x8000, "DIPOQUEUEMEM": SHARED + 0x20000}
    LISTED, QUEUE, DATA = SHARED + 4, SHARED + 0x8000, SHARED + 0x20000
    normalized = []

    def get(a): return struct.unpack_from("<I", Car.mem, a)[0]
    def put(a, *v): struct.pack_into("<%dI" % len(v), Car.mem, a, *v)

    def begin():
        c, total = Car, 0x811C9DC5
        for _ in range(0x1A000 // 4 - 1):
            total = total * 0x01000193 & 0xFFFFFFFF
        c.put(0x38000 - 4, total ^ (0x4971FD1F * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF) if STORY != "other" else 1)
        c.put(0xC2ADC, 6)
        c.put(0xD038C, c.CLIENT)
        c.put(0xD0390, 1)
        c.put(0xD03A8, c.SCREEN, c.INPUT)
        c.mem[0xD03BC] = 1
        c.put(c.CLIENT + 0x2C, 0)
        c.put(c.CLIENT + 0x3C, c.CLIENT + 0x100)
        c.put(c.CLIENT + 0x160, *c.UNIT)
        c.put(c.INPUT + 0xC, 10, 424, 748, 480)
        c.locked, c.waits, c.todo = False, False, []
        c.hum()
        w32(c.LISTED + 0x80, 9)
        for i in range(9):
            wput(c.LISTED + 0x88 + 128 * i, "DIPO" if i == 7 else "PROGRAM%d" % i)
            wput(c.LISTED + 0x1488 + 128 * i, "EVHANDLER_EVNAME_%d" % i)
            w32(c.LISTED + 0x2888 + 4 * i, c.ID if i == 7 else 0x200 + i)
        w32(c.QUEUE, 0x10410, 0x10400, 12, 12, 0)
        w32(c.DATA, 0x11435612, 0x70700, 0x70700, 0, 2)

    def connect():
        c = Car
        if not c.get(c.CLIENT + 0x2C):
            w, h, wm, hm, _, rate = struct.unpack_from("<6I", c.mem, c.CLIENT + 0x160)
            c.put(c.TOLD + 0xC, 8, rate, 0, w, h, wm, hm)
            c.put(c.CLIENT + 0x2C, c.TOLD)
        c.size = struct.unpack_from("<2I", c.mem, c.TOLD + 0x18)
        c.put(0xD0390, 2)
        soon_done.append((now + 300, lambda: c.put(0xD0390, 4)))

    def unplug():
        Car.put(0xD0390, 1)
        Car.put(Car.SCREEN + 0x1C, 0)
        Car.stop()

    def phone(): return Car.get(0xD0390) in (3, 4)

    def round():
        c, q = Car, Car.QUEUE
        if now < c.busy or c.locked or not c.answers:
            return
        if c.waits:
            if not c.signalled:
                return
            c.signalled = c.waits = False
            c.woken = True
        if not c.woken:
            return
        if u32(q + 16):
            assert u32(q + 16) == 1 and (u32(q + 8), u32(q + 12), u32(q + 20)) == (8, 0, 0), "another function: %s" % [u32(q + 4 * i) for i in range(7)]
            v = u32(q + 24)
            c.says.append(v)
            slow, c.slow = c.slow, 0
            c.todo += [lambda: setattr(c, "busy", now + slow), lambda: c.said(v)]
            w32(q + 8, 0, 0)
            w32(q + 16, 4)
            c.locked = True
            soon_done.append((now + 2, c.answered))
            return
        c.woken = False
        while c.todo and now >= c.busy:
            c.todo.pop(0)()
        c.woken = bool(c.todo)

    def hum():
        Car.woken = True
        soon_done.append((now + 700, Car.hum))

    def answered():
        Car.signalled = Car.locked = False
        Car.waits = True

    def event(what):
        Car.todo.append(what)
        Car.woken = True

    def menu(v):
        Car.waits = False
        Car.event(lambda: Car.said(v))

    def said(v):
        c, before = Car, Car.get(0xC2ADC)
        if v != before:
            owner, popup = c.get(c.SCREEN + 0x1C), c.get(c.SCREEN + 0x58) == 3 and v == 5
            if popup:
                pass
            elif v in (2, 4, 6):
                c.car_takes(0)
            elif v in (0, 1):
                c.car_takes(2)
            elif v == 3 and owner != 3:
                c.mem[0xD03B9] = 1
            if not popup:
                c.put(c.SCREEN + 0x58, v)
            c.put(0xC2ADC, v)
        if not c.phone():
            return
        c.put(c.INPUT + 0x38, int(v == 3))
        if v == 3 and not c.get(c.INPUT + 8):
            c.put(c.INPUT + 8, c.THREAD)
            c.mem[c.THREAD + 0xF0:c.THREAD + 0x100] = c.mem[c.INPUT + 0xC:c.INPUT + 0x1C]
            c.put(c.THREAD + 0x108, c.LIST, c.LIST, c.LIST + 2000)
        if c.mem[0xD03B9]:
            c.mem[0xD03B9] = 0
            if not c.mem[0xD03BC] and c.get(0xD0398) == 0:
                c.asked_phone.append(now)
                soon_done.append((now + 300, lambda: c.event(c.phone_takes)))
        if v != 3 or not c.mem[0xD03ED]:
            c.mem[0xD03BC] = 0

    def car_takes(owner):
        if Car.release_delay and owner == 0:
            delay, Car.release_delay = Car.release_delay, 0
            soon_done.append((now + delay, lambda: (Car.put(Car.SCREEN + 0x1C, 0), Car.stop())))
            return
        Car.put(Car.SCREEN + 0x1C, owner)
        Car.stop()

    def phone_takes():
        c = Car
        if not c.phone():
            return
        if c.get(c.SCREEN + 0x1C) in (0, 1):
            c.asked_menu.append(True)
            c.put(c.SCREEN + 0x1C, 3)
        if not c.phone_sends or c.stream:
            return
        c.stream, c.mem[0xD03ED], c.player = True, 1, "waits"
        assert not u32(c.DATA + 20), "the player would end at once: the last one's stop is still set"
        sent = [0]

        def picture():
            if not c.stream:
                return
            if STORY == "camerastill" and len(c.asked_phone) > 1 and sent[0]:
                return
            n = sent[0]
            sent[0] += 1
            key = (not n) or (STORY in ("backlog", "backlog_wrap", "backlog_splitcfg") and n % 30 == 0)
            if STORY == "backlog_splitcfg" and key:
                sps_u, pps_u = settings(*c.size)
                pps_u = pps_u + b"\x80"
                idr_u = b"\x25" + bytes([1 + (len(c.sent) * 7 + i) % 255 for i in range(200)]) * 150 + b"\7" * (n % 4)
                if n % 60 == 0:
                    recs = [struct.pack("<Q", 0), struct.pack(">I", len(sps_u)) + sps_u + struct.pack(">I", len(pps_u)) + pps_u,
                            struct.pack("<Q", 0), struct.pack(">I", len(idr_u)) + idr_u]
                else:
                    recs = [struct.pack("<Q", 0), struct.pack(">I", len(sps_u)) + sps_u,
                            struct.pack("<Q", 0), struct.pack(">I", len(pps_u)) + pps_u,
                            struct.pack("<Q", 0), struct.pack(">I", len(idr_u)) + idr_u]
                wait = c.write(*recs)
                if not wait:
                    c.sent.append(b"\0\0\0\1" + sps_u + b"\0\0\0\1" + pps_u + b"\0\0\0\1" + idr_u)
                    c.sent_at.append(now)
            else:
                units = (settings(*c.size) if key else []) + [(b"\x25" if key else b"\x21") + bytes([1 + (len(c.sent) * 7 + i) % 255 for i in range(200)]) * (n % 7 * 9 + 1 if not key else 150) + b"\7" * (n % 4)]
                if STORY == "backlog_wrap" and key and Decoder.delay and not c.wrapped_key:
                    cur_p = u32(c.DATA + 4)
                    if cur_p < c.RING - 0x4000:
                        pad_need = (c.RING - 16 - cur_p) - 16
                        if pad_need > 20:
                            pad_u = b"\x21" + b"\x33" * (pad_need - 5)
                            if not c.write(struct.pack("<Q", 0), struct.pack(">I", len(pad_u)) + pad_u):
                                c.sent.append(b"\0\0\0\1" + pad_u)
                                c.sent_at.append(now)
                before_put = u32(c.DATA + 4)
                wait = c.write(struct.pack("<Q", 0), b"".join(struct.pack(">I", len(u)) + u for u in units))
                if not wait:
                    if key and Decoder.delay and u32(c.DATA + 4) < before_put:
                        c.wrapped_key = True
                    c.sent.append(b"".join(b"\0\0\0\1" + u for u in units))
                    c.sent_at.append(now)
            soon_done.append((now + (wait or (1000 / c.get(c.TOLD + 0x10))), picture))
        soon_done.append((now + (0 if STORY == "camerakey" else 200), picture))

    def stop():
        c = Car
        if c.stream and c.player == "waits":
            w32(c.DATA + 20, 1)
            c.signal()
            soon_done.append((now + 40, c.stopped))
        c.stream = False
        c.mem[0xD03ED] = 0

    def stopped():
        assert Car.player == "none" and not u32(Car.DATA + 20), "the player waits for its end forever"

    def signal():
        mine = [t for t in threads if t.waits_for == "event DIPOQUEUEEVENT" and t.on]
        if mine:
            next(events.__setitem__(e, True) for e, f in files.items() if f == "event DIPOQUEUEEVENT")
        elif Car.player == "waits":
            Car.player = "reads"
            soon_done.append((now + 1, Car.play))
        else:
            Car.event_set = True

    def play():
        c, h = Car, Car.DATA
        assert not [x for x in held if "DIPOQUEUE" in x]
        if not u32(h + 12):
            if u32(h + 20):
                w32(h + 20, 0)
                c.player = "none"
                return
            c.player = "waits"
            if c.event_set:
                c.event_set = False
                c.signal()
            return
        if not c.plays:
            return
        got, two = u32(h + 8), []
        for _ in range(2):
            got %= c.RING
            n = u32(h + 24 + got)
            got += 4
            two.append(bytes(uc.mem_read(h + 24 + (got + i) % c.RING, 1)[0] for i in range(min(n, 40))))
            got += n + 3 & ~3
            if got > c.RING:
                got -= c.RING
            w32(h + 12, u32(h + 12) - 4 - (n + 3 & ~3))
        assert len(two[0]) == 8 and len(two[1]) > 8, "half a pair for the player: %s" % two
        w32(h + 8, got)
        c.played += 1
        if two[1][4] == 0x27 and two[1][4:4 + len(settings(748, 480)[0])] != settings(748, 480)[0]:
            c.player = "failed"
            return
        c.play()

    def write(*records):
        c, h = Car, Car.DATA
        need = sum(4 + (len(r) + 3 & ~3) for r in records)
        assert not [x for x in held if "DIPOQUEUE" in x]
        if c.RING - u32(h + 12) < need:
            c.lost += 1
            return 500
        for r in records:
            at = u32(h + 4)
            if at == c.RING:
                at = 0
            w32(h + 24 + at, len(r))
            at += 4
            w32(h + 4, at)
            pad, part = -len(r) % 4, c.RING - at
            w32(h + 12, u32(h + 12) + 4 + len(r) + pad)
            uc.mem_write(h + 24 + at, r[:part])
            uc.mem_write(h + 24, r[part:])
            w32(h + 4, at + len(r) + pad if len(r) <= part else len(r) + pad - part)
        c.signal()
        return 0

    def record(down, x, y):
        w, h = picture_size()[:2]
        Car.touches.append((down, x, y))
        Car.normalized.append((x / w, y / h))

    def touch(finger, *points):
        c, t = Car, Car.THREAD

        def one(x, y, down):
            ax, ay, w, h = struct.unpack_from("<4I", c.mem, t + 0xF0)
            if not (ax <= x <= ax + w and ay <= y <= ay + h):
                x, y, down = ax, ay, 0
            if c.get(t + 0x100) == finger:
                c.record(down, x - ax, y - ay)
                if not down:
                    c.put(t + 0x100, 0)
            else:
                end = c.get(t + 0x10C)
                c.put(end, finger, int(now) & 0xFFFF, down, x, y)
                c.put(t + 0x10C, end + 20)
        for i, (x, y) in enumerate(points):
            soon_done.append((now + 10 * i, lambda x=x, y=y, d=int(i < len(points) - 1): one(x, y, d)))

    def name_finger(n, finger, since):
        c, t = Car, Car.THREAD
        assert n == 1 and c.get(c.INPUT + 0x38), "touches are not wanted"
        c.fingers.append(finger)
        ax, ay = struct.unpack_from("<2I", c.mem, c.INPUT + 0xC)
        if not c.get(t + 0x100):
            c.put(t + 0x100, finger)
        for at in range(c.get(t + 0x108), c.get(t + 0x10C), 20):
            f, when, down, x, y = struct.unpack_from("<5I", c.mem, at)
            if f == finger and when >= since:
                c.record(down, x - ax, y - ay)
                if not down:
                    c.put(t + 0x100, 0)
        c.put(t + 0x10C, c.get(t + 0x108))


uc.hook_add(UC_HOOK_CODE, on_call, begin=STUBS, end=STUBS + 0xEFFF)


def decode(d_):
    while d_.state == 3 and d_.inputs and d_.free_out and now >= d_.ready:
        d_.ready = now + d_.delay
        d, b = d_.inputs.pop(0)
        d_.given.append(d)
        pending.append((u32(d_.cb + 4), (d_.comp, 0, b)))
        if d_.deaf:
            continue
        out, p = d_.free_out.pop(0), d_.ports[1]
        out_va = u32(out + 8)
        Direct.check_released(out_va)
        if Direct.enabled and out_va in Direct.seen[-2:]:
            Direct.overwrite_errors.append(out_va)
        uc.mem_write(out + 0x38, bytes(uc.mem_read(b + 0x38, 8)))
        if Direct.enabled:
            frame_id = d_.made + 1
            row_y = bytes(16 + ((x * 13 + frame_id * 17) % 220) for x in range(p[14]))
            row_uv = bytes(64 + ((x * 29 + frame_id * 11) % 128) for x in range(p[14]))
            if Direct.ambiguous:
                row_y = bytes((16, 235)) * (p[14] // 2)
                row_uv = bytes((128,)) * p[14]
            band = 160 if p[13] >= 176 else 0
            for r_i in range(16):
                uc.mem_write(out_va + (band + r_i) * p[14], row_y)
            for r_i in range(max(0, band // 2 - 1), min(p[15] // 2, (band + 16) // 2 + 1)):
                uc.mem_write(out_va + (p[15] + r_i) * p[14], row_uv)
        else:
            for i in range(0, p[14] * p[13], p[14] * 100):
                uc.mem_write(out_va + i, b"\x51" * 8)
            if STORY in ("backlog", "backlog_wrap", "backlog_splitcfg", "backlog_nokey") and d in Car.sent:
                uc.mem_write(out_va + 4, struct.pack("<I", Car.sent.index(d)))
            uc.mem_write(out_va + p[14] * p[15], b"\xC0" * 8)
        w32(out + 0x10, p[14] * p[15] * 3 // 2)
        w32(out + 0x40, 0x10)
        d_.made += 1
        pending.append((u32(d_.cb + 8), (d_.comp, 0, out)))


SCRATCH = alloc(256)


def host_quit():
    global exiting
    assert not exiting and "closeAsked()" not in links
    exiting = now
    timers.clear()
    threads.append(gui)
    gui.wake, gui.then = now, lambda: 0


def emit(signal, *values):
    receiver, slot, _how = links[signal]
    meta = call(u32(u32(receiver)), receiver)
    strings, data = u32(meta + 4), u32(meta + 8)
    text = lambda i: bytes(uc.mem_read(strings + 16 * i + i32(strings + 16 * i + 12), i32(strings + 16 * i + 4))).decode()
    ids = {text(u32(data + 4 * (u32(data + 20) + 5 * i))) + "()": i for i in range(u32(data + 16))}
    w32(SCRATCH, 0, *[SCRATCH + 64 + 4 * i for i in range(len(values))])
    if values:
        w32(SCRATCH + 64, *values)
    Direct.in_render = signal == "afterRendering()"
    call(u32(meta + 12), receiver, 0, ids[slot], SCRATCH)
    Direct.in_render = False


def advance(ms):
    global now, updates
    end = now + ms
    while True:
        decode(Decoder)
        Car.round()
        for x in sorted((x for x in soon_done if x[0] <= now), key=lambda x: x[0]):
            soon_done.remove(x)
            x[1]()
        while pending:
            fn, a = pending.pop(0)
            threads.append(Thread(fn, a, "callback"))
        while born:
            fn, a = born.pop(0)
            threads.append(Thread(fn, (a,), "thread at %x" % fn))
        ran = False
        for t in list(threads):
            if t in threads and (t.wake <= now or (t.on and t.on())):
                then, t.on, t.then = t.then, None, None
                run(t, then() if then else None)
                ran = True
        for i, t in list(timers.items()):
            if t[1] <= now:
                t[1] = now + t[0]
                w32(SCRATCH + 128, i)
                call(u32(u32(t[2]) + 24), t[2], SCRATCH + 128)
        if updates and not exiting and layout[-1] != 2:
            updates = 0
            emit("afterRendering()")
            emit("frameSwapped()")
        if ran and any(t.wake <= now or (t.on and t.on()) for t in threads) or born or pending:
            continue
        if now >= end:
            return
        soon = [end] + [t.wake for t in threads if t.wake > now] + [t[1] for t in timers.values() if t[1] > now] + [x[0] for x in soon_done]
        soon += [Decoder.ready] * (Decoder.ready > now)
        now = max(now + .01, min(soon))


def until(what, ms=20000):
    end = now + ms
    while now < end and not what():
        advance(50)
    return bool(what())


LAYOUTS = {
    2: (0, 0, 0, 0, 0, 0, 2),
    3: (8, 320, 748, 576, 8, 499, 3),
    4: (10, 56, 748, 856, 10, 56, 4),
}


def place(state):
    global layout
    layout = LAYOUTS[state]
    emit("notifyWillSetWidgetState()")
    advance(100)
    emit("notifyDidSetWidgetState()")


requests = []
fails = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(detail)))
    if not ok:
        fails.append(what)


def start(before=lambda: None, initial_state=3, wait_ms=600):
    global gui, layout
    os.makedirs(real("\\HDD7\\Qt"), exist_ok=True)
    for old in ("SD2#APL#DiPO.exe", "programs.txt", "copy-0001.log"):
        put(HOME + "data\\out\\" + old, b"old")
    layout = LAYOUTS[initial_state]
    cmd = alloc(256)
    wput(cmd, '0x00000004 0x000000E5 "" "" 0:3:1:0:0x0a:2')
    Car.begin()
    before()
    gui = Thread(base + entry, (1, 0, cmd), "first thread")
    result = run(gui)
    if STORY in ("noivi", "nogl", "noqml", "nocommand"):
        check("startup fails closed without display integration", result == "ended" and not Car.written and not Car.says and "OpenProcess" not in names)
        return
    check(EXE + " starts", result == "exec")
    advance(wait_ms)


press = lambda what, value: emit("command(int,int)", what, value)
now_is = lambda *ks: tuple(props.get(n) for n in ks)
place_of = lambda x, y, w, h: (x, 1024 - y - h, w, h)
picture_size = lambda: struct.unpack_from("<6I", Car.mem, Car.CLIENT + 0x160)
told = lambda: struct.unpack_from("<4I", Car.mem, Car.TOLD + 0x18)


def connected(first_size=True):
    start(before=(lambda: None) if first_size else Car.connect, initial_state=3, wait_ms=600)
    check("launching in tile automatically requests full screen without resizing DiPO",
          len(requests) == 1 and not Car.written and not Car.says and picture_size() == Car.UNIT, (requests, props))
    requests.clear()
    place(4)
    if first_size:
        advance(600)
        check("entering full screen automatically prepares full size with zero clicks",
              now_is("car", "size", "requested") == (1, 2, 1) and picture_size() == Car.OURS, props)
        Car.connect()
    else:
        advance(300)


def live(where=(10, 56, 748, 856)):
    drawn.pop("at", None)
    if not props.get("requested"):
        press(2, 1)
    check("the page says that it asks", until(lambda: props["live"] == 1, 1500), props)
    check("the picture comes, in its place", until(lambda: "at" in drawn, 5000) and drawn["at"] == place_of(*where) and now_is("live", "pictureHeight") == (2, where[3]), (drawn, props))


def autolaunch():
    start(before=Car.connect, initial_state=3, wait_ms=600)
    check("tile launch requests full screen automatically", len(requests) == 1 and props.get("launching") == 1, (requests, props))
    place(4)
    check("full-screen CarPlay starts automatically with zero clicks",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)
    advance(1200)
    check("driver display mirroring engages automatically on 12.3-inch cluster",
          props.get("cluster") == 2 and len(Cluster.writes) >= 1, (props.get("cluster"), len(Cluster.writes)))


def autolaunch_full():
    start(before=Car.connect, initial_state=4, wait_ms=600)
    check("direct full-screen launch starts CarPlay with zero clicks and no extra full-screen request",
          not requests and until(lambda: props.get("live") == 2 and "at" in drawn, 5000), (requests, props))


def autolaunch_reopen():
    connected()
    live()
    place(3)
    check("Home cleanly stops CarPlay and stays on tile without bouncing back",
          until(lambda: now_is("live", "stopping", "requested", "size") == (0, 0, 0, 0), 4000), props)
    advance(1500)
    check("no automatic full-screen bounce after Home", not requests and not props.get("requested"), requests)
    place(2)
    advance(500)
    place(3)
    advance(600)
    check("reopening from hidden tile auto-requests full screen", len(requests) == 1, requests)
    place(4)
    check("reopening resumes full-screen CarPlay with zero clicks",
          until(lambda: props.get("live") == 2 and drawn["at"] == place_of(10, 56, 748, 856), 5000), props)


def autolaunch_expand():
    connected()
    live()
    place(3)
    check("Home stops CarPlay", until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000), props)
    advance(500)
    place(4)
    check("expanding tile directly to full screen auto-starts CarPlay with zero extra tap",
          until(lambda: props.get("live") == 2 and drawn["at"] == place_of(10, 56, 748, 856), 5000), props)


def autolaunch_timeout():
    start(initial_state=3, wait_ms=600)
    check("initial auto full-screen request sent once", len(requests) == 1 and props.get("launching") == 1, (requests, props))
    advance(5200)
    check("unanswered full-screen request times out cleanly without retries or DiPO writes",
          len(requests) == 1 and props.get("launching") == 0 and not Car.written and not Car.says, (requests, props))


def autolaunch_late_grant():
    autolaunch_timeout()
    place(4)
    advance(1000)
    check("late layout grant leaves playback and DiPO sizing idle",
          not props["requested"] and not Car.written and not Car.says, props)
    press(2, 1)
    check("explicit Open CarPlay can start after a late grant",
          until(lambda: now_is("requested", "size") == (1, 2), 1500), props)


def show():
    connected()
    check("existing files are preserved, no logs added", sorted(os.listdir(real(HOME + "data\\out"))) == ["SD2#APL#DiPO.exe", "copy-0001.log", "programs.txt"])
    check("nothing is said to the unit unasked", not Car.says and not any(a < 0x200000 for a, _ in Car.written), (Car.says, Car.written))
    live()
    advance(20000)
    check("shown on the page: size and iPhone", now_is("car", "size", "live") == (2, 2, 2), props)
    check("the unit is told once that CarPlay is on the screen, and its menu is not asked to switch", Car.says == [3] and not Car.asked_menu, (Car.says, Car.asked_menu))
    check("and still knows what the menu itself said", Car.get(0xC2ADC) == 6)
    check("the unit's player gets none of the large pictures, and goes on waiting", Car.played == 0 and Car.player == "waits" and Car.lost == 0, (Car.played, Car.player, Car.lost))
    n = len(Decoder.given)
    check("every picture reaches the decoder, whole and in order, also over the end of the ring", n > 1100 and Decoder.given == Car.sent[:n] and len(Car.sent) - n < 4, (n, len(Car.sent)))
    check("60 a second on the screen, in whole blocks for the decoder", drawn["n"] > 1100 and Decoder.ports[1][12:14] == [752, 864] and drawn[0x1909][:2] == (748, 856), (drawn["n"], Decoder.ports[1]))
    area = (10, 56, 748, 856)
    check("touches are taken where the picture is", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == area == struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0))
    Car.touch(5, (110, 156), (110, 156))
    advance(3)
    press(3, 1)
    advance(300)
    check("a short tap", Car.touches == [(1, 100, 100), (0, 100, 100)] and Car.fingers == [5], (Car.touches, Car.fingers))
    Car.touches.clear()
    way = [(200 + 5 * i, 700 - 10 * i) for i in range(40)]
    Car.touch(5, *way)
    advance(25)
    press(3, 1)
    advance(600)
    check("a swipe of the same finger, from its very start, and nothing of the tap", Car.touches == [(int(i < 39), x - 10, y - 56) for i, (x, y) in enumerate(way)], Car.touches)
    Car.touches.clear()
    press(3, 1)
    advance(1000)
    check("a press that the unit does not have does nothing", not Car.touches and len(Car.fingers) == 2)
    place(3)
    advance(1500)
    check("away from full view the car takes the screen back, and the phone stops", Car.says == [3, 6] and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream and Car.get(0xC2ADC) == 6, Car.says)
    check("the touches' place and cluster display are restored",
          struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480) and Decoder.freed == 1 and
          props["live"] == 0 and (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and not Cluster.reserved)
    check("Home restores the stock size", picture_size() == Car.UNIT and told() == Car.UNIT[:4] and props["requested"] == 0, props)
    place(4)
    check("re-entering full view resumes automatically", until(lambda: props["live"] == 2, 5000) and Car.says == [3, 6, 3], Car.says)
    check("full size restored after resuming from Home", picture_size() == Car.OURS and told() == Car.OURS[:4])
    edge(748, 856)
    os.makedirs(real("\\UH1"))
    place(3)
    advance(7000)
    check("nothing is written to a stick", not os.listdir(real("\\UH1")))
    check("the call queue is free and the unit is not waiting for a signal", not Car.waits and not Car.locked and u32(Car.QUEUE + 16) == 0)
    Car.unplug()
    advance(600)
    check("the player was let go", Car.player == "none")


def edge(w, h):
    x, y = 10 + w - 1, 56 + (856 - h) // 2 + h - 1
    Car.normalized.clear()
    Car.touch(9, (x, y), (x, y))
    advance(3)
    press(3, 1)
    advance(480)
    check(f"bottom-right down and up reach the correct position at {w} x {h}",
          Car.normalized == [((w - 1) / w, (h - 1) / h)] * 2, Car.normalized)


def small():
    connected(first_size=False)
    check("an iPhone that was there before keeps its size, touches with it, and that is said", now_is("car", "size") == (2, 1) and picture_size() == Car.UNIT and told() == Car.OURS[:4], (props, told()))
    live((10, 56 + 188, 748, 480))
    Car.touch(9, (10, 244), (757, 723))
    advance(3)
    press(3, 1)
    advance(200)
    check("touches count from the small picture's corner", Car.touches == [(1, 0, 0), (0, 747, 479)], Car.touches)
    check("the unit's player gets every picture of its own size", len(Car.sent) - Car.played < 2 and Car.player in ("waits", "reads"), (Car.played, len(Car.sent)))
    edge(748, 480)
    Car.unplug()
    advance(1500)
    check("the iPhone is pulled out: now the size is set", now_is("car", "size", "live") == (1, 2, 0) and picture_size() == Car.OURS and Decoder.freed == 1 and Car.says == [3], (props, Car.says))
    Car.connect()
    check("and comes back with the full size, shown at once", until(lambda: props["pictureHeight"] == 856, 6000) and drawn["at"] == place_of(10, 56, 748, 856), props)
    edge(748, 856)


def menu():
    connected()
    w32(Car.QUEUE + 8, 4, 0, 0)
    soon_done.append((now + 40, lambda: w32(Car.QUEUE + 8, 8, 0, 2)))
    soon_done.append((now + 90, lambda: w32(Car.QUEUE + 8, 0, 0, 0)))
    live()
    advance(1000)
    for name, first, wait in (("the reversing camera", 0, 5000), ("a call", 1, 3000), ("a message over the picture", 5, 2000)):
        n = len(Car.says)
        Car.menu(first)
        advance(wait)
        check(name + ": left alone", len(Car.says) == n and Car.get(0xC2ADC) == first, Car.says)
        before = drawn["n"], len(Car.fingers)
        emit("afterRendering()")
        press(3, 1)
        advance(100)
        check("no stale picture or touches during " + name,
              now_is("live", "pictureHeight") == (3, 0) and (drawn["n"], len(Car.fingers)) == before, props)
        Car.menu(6)
        given = len(Decoder.given)
        advance(4000)
        check("and after it the picture comes back", Car.says[n:] == [3] and len(Decoder.given) > given + 60 and Decoder.given[-1] in Car.sent[-3:], (Car.says[n:], len(Decoder.given) - given))
    Car.car_takes(0)
    advance(1500)
    check("the phone gives the screen back: the page is there again", props["live"] == 0 and Car.says[-1] == 3 and Decoder.freed == 1, (props, Car.says))
    advance(5000)
    check("and it stays", props["live"] == 0 and not Car.stream)
    live()
    Car.menu(3)
    place(2)
    advance(1500)
    check("the unit's own CarPlay view comes: nothing is said against it", Car.says[-1] == 3 and Car.get(0xC2ADC) == 3 and Car.stream, Car.says)
    check("an independent factory handoff completes cleanly", now_is("live", "car", "requested") == (0, 2, 0), props)
    check("the menu was never asked to switch", not Car.asked_menu)


def audio():
    connected()
    live()
    advance(1000)
    Car.menu(0)
    advance(2100)
    before = drawn["n"]
    emit("afterRendering()")
    check("a forced repaint cannot redraw CarPlay while reversing", drawn["n"] == before and props["live"] == 3)
    if STORY == "collapse":
        place(3)
        advance(1400)
        Car.menu(6)
        advance(4000)
        check("no request to regain the display after losing the layout",
              not requests and not props["requested"] and not Car.stream and picture_size() == Car.UNIT, props)
        return
    if STORY == "audio":
        Car.car_takes(0)
    if STORY == "audioloan":
        Car.car_takes(1)
    Car.menu(3)
    check("direct return to CarPlay audio gets new frames within two seconds",
          until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2000), props)
    advance(7500)
    check("no stock page switch, interrupted stream or delayed retry",
          not Car.asked_menu and Car.says == [3] and Car.stream and drawn["n"] > before + 370, (Car.says, drawn, props))
    edge(748, 856)


loan = collapse = audioloan = audio


def displaced(state=2, overlay=0):
    global layout
    if STORY == "camerasmall":
        connected(first_size=False)
        live((10, 244, 748, 480))
    else:
        connected()
        live()
    if STORY == "cameraquick":
        emit("notifyWillSetWidgetState()")
        advance(100)
        Car.said(0)
        before = drawn["n"], len(activations)
        layout = (0, 0, 0, 0, 0, 0, 2)
        emit("notifyDidSetWidgetState()")
    else:
        if STORY == "cameraread":
            Car.blocked_read, Car.failed_reads = 0xC2ADC, 1000
            Car.car_takes(0)
        else:
            Car.menu(overlay)
        advance(600)
        before = drawn["n"], len(activations)
        place(state)
    advance(1100)
    emit("afterRendering()")
    press(3, 1)
    check("no picture, touch, activation or request over the system view",
          now_is("covered", "pictureHeight") == (1, 0) and (drawn["n"], len(activations)) == before
          and not Car.fingers and not requests and Car.says == [3], (props, requests, Car.says))
    return before[0]


def camerahidden():
    global layout
    height = 480 if STORY == "camerasmall" else 856
    before = displaced(3 if STORY == "cameratile" else 2)
    if STORY in ("cameragrant", "camerabounce"):
        place(4)
        advance(500)
        check("a grant alone cannot clear the camera", not requests and not props["pictureHeight"] and
              props["covered"] and drawn["n"] == before, props)
    Car.car_takes(0)
    writes = len(Car.written)
    Car.menu(3)
    if STORY == "camerabounce":
        place(2)
    if STORY != "cameragrant":
        check("one full-screen request after the camera clears", until(lambda: requests, 1800)
              and len(requests) == 1 and not props["covered"], (props, requests))
        advance(1200)
        Car.touch(9, (55, 60), (200, 200))
        press(3, 1)
        emit("afterRendering()")
        advance(100)
        check("no size, input, ownership or display changes before the grant",
              Car.stream and Car.player != "failed" and len(Car.written) == writes
              and not Car.fingers and drawn["n"] == before and not props["pictureHeight"], (props, Car.written[writes:]))
        check("Sensus selected its factory CarPlay page", Car.asked_menu, Car.asked_menu)
        if STORY == "cameraslowgrant":
            advance(1800)
            layout = (10, 56, 748, 856, 10, 56, 4)
        else:
            place(4)
    if STORY == "camerahome":
        place(3)
        advance(6000)
        check("Home during the return cannot start another attempt", len(requests) == 1
              and not props["requested"] and props["live"] == 0 and Car.says == [3], (props, requests))
        return
    check("the interrupted session resumes on fresh frames without a tap",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 2000)
          and drawn["at"] == place_of(10, 56 + (856 - height) // 2, 748, height), props)
    advance(15500 if STORY == "camerastill" else 3500)
    check("no stream restart, decoder teardown, repeated request or replayed touch",
          Car.says == [3] and len(Car.asked_phone) == 2 and Car.stream and not Decoder.freed and not Car.fingers
          and len(requests) == int(STORY != "cameragrant"), (props, Car.says, requests))
    edge(748, height)
    if STORY == "cameratwice":
        Car.menu(0)
        advance(500)
        place(2)
        advance(700)
        Car.menu(3)
        check("the next camera gets its own request", until(lambda: len(requests) == 2, 1800), requests)
        place(4)
        advance(1900)
        check("a second return reuses the same session", props["pictureHeight"] == 856 and len(requests) == 2
              and Car.says == [3] and not Decoder.freed, (props, Car.says, requests))
    place(3)
    advance(1200)
    check("Home after a return restores the normal launcher and sizing",
          now_is("requested", "live", "size") == (0, 0, 0) and picture_size() == Car.UNIT
          and told() == Car.UNIT[:4] and Decoder.freed == 1, props)


cameratile = cameragrant = cameraquick = camerakey = cameraslowgrant = camerabounce = camerahidden
camerastill = camerahome = cameratwice = camerasmall = camerahidden


def cameralate():
    global layout
    connected()
    live()
    Car.menu(0)
    advance(750)
    if STORY == "camerasilent":
        advance(8500)
        layout = (0, 0, 0, 0, 0, 0, 2)
    Car.car_takes(0)
    Car.menu(3)
    advance(100)
    if STORY == "cameraswitch":
        emit("notifyWillSetWidgetState()")
        advance(800)
        layout = (0, 0, 0, 0, 0, 0, 2)
        emit("notifyDidSetWidgetState()")
    elif STORY != "camerasilent":
        place(2)
    check("a delayed factory page displacement gets one request", until(lambda: requests, 1800), requests)
    place(4)
    advance(2000)
    check("the original stream continues", props["pictureHeight"] == 856 and len(requests) == 1
          and Car.says == [3] and not Decoder.freed, (props, Car.says))


cameraswitch = camerasilent = cameralate


def cameraidle():
    connected()
    Car.menu(0)
    advance(700)
    place(2)
    Car.menu(3)
    advance(3000)
    place(4)
    advance(1000)
    check("a camera cannot relaunch a session that never displayed video", not requests
          and not props["requested"] and not props["pictureHeight"] and not Car.says, props)


def cameradenied():
    global layout
    before = displaced(overlay=1 if STORY == "callhidden" else 0)
    if STORY == "cameracancel":
        press(2, 0)
    if STORY == "cameraunplug":
        Car.unplug()
        advance(500)
        Car.connect()
        advance(500)
    if STORY == "cameraread":
        Car.failed_reads = 0
    if STORY == "cameranewinput":
        Car.put(0xD03AC, Car.INPUT + 0x400)
    Car.menu(2 if STORY == "cameraother" else 3)
    if STORY == "cameraagain":
        advance(70)
        Car.menu(0)
        advance(1600)
        check("a second camera prevents a request on a transient clear", not requests and
              props["covered"] and drawn["n"] == before, (props, requests))
        Car.menu(3)
    if STORY == "camerabadlayout":
        until(lambda: requests, 1800)
        layout = (10, 56, 748, 480, 10, 56, 4)
        emit("notifyDidSetWidgetState()")
    count = int(STORY in ("cameradenied", "cameraagain", "camerabadlayout"))
    advance(7500)
    check("the request budget expires and the session is cleaned up",
          len(requests) == count and not props["requested"] and not props["pictureHeight"]
          and props["live"] == (-6 if STORY in ("cameraread", "cameranewinput") else 0)
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4]
          and Car.says == [3] and Decoder.freed == 1, (props, Car.says, requests))
    place(4)
    advance(1000)
    check("a later layout cannot restart the session", not props["requested"] and
          drawn["n"] == before and Car.says == [3] and len(requests) == count, props)


cameracancel = cameraunplug = callhidden = cameraagain = cameraother = cameradenied
cameraread = camerabadlayout = cameranewinput = cameradenied


def jam():
    Car.plays = False
    connected(first_size=False)
    live((10, 56 + 188, 748, 480))
    advance(30000)
    check("a player that does not read does not hold up the picture", len(Decoder.given) > 1700 and Decoder.given == Car.sent[:len(Decoder.given)] and Car.lost < 3, (len(Decoder.given), len(Car.sent), Car.lost))
    check("the player never received a fragmented frame", Car.played == 0)


def silent():
    Car.answers = False
    connected()
    check("DiPO.exe does not answer", until(lambda: props["live"] == -2, 8000), props)
    check("the screen's owner is as before, and the queue is free", Car.get(Car.SCREEN + 0x1C) == 0 and u32(Car.QUEUE + 16) == 0)
    previous = list(Car.written)
    advance(5000)
    check("it is not tried again by itself", Car.written == previous and not props["requested"])


def nothing():
    Car.phone_sends = False
    connected()
    check("the phone sends nothing: three tries, then it is said", until(lambda: props["live"] == -3, 60000) and Car.says == [3, 6] * 3, (props, Car.says))
    check("no decoder was asked for", Decoder.comp == 0)


def gone():
    connected()
    live()
    Car.lives = False
    running.remove("DiPO.exe")
    advance(3000)
    check("losing the active process surfaces an unconfirmed restore", now_is("car", "live", "requested") == (-1, -6, 0)
          and Decoder.freed == 1, props)
    changes_before = list(Car.written)
    Car.lives = True
    running.insert(2, "DiPO.exe")
    Car.stop()
    Car.begin()
    Car.connect()
    press(2, 1)
    advance(5000)
    check("old session handles are never reused for a replacement process", now_is("car", "live") == (-1, -6)
          and Car.written == changes_before, props)


def idleloss():
    start(initial_state=2)
    Car.lives = False
    running.remove("DiPO.exe")
    advance(3000)
    check("an idle loss needs no rollback", now_is("car", "live") == (0, 0) and not Car.written, props)
    Car.lives = True
    running.insert(2, "DiPO.exe")
    Car.stop()
    Car.begin()
    Car.connect()
    check("idle discovery can recover without changing CarPlay", until(lambda: props["car"] == 2 and props["size"] == 0, 5000)
          and not Car.written and not Car.says, props)


def stale():
    start(Car.connect, initial_state=2)
    Car.mem[0xD03BC] = 0
    Car.menu(3)
    advance(2000)
    check("the unit's own CarPlay view has the picture", Car.stream and Car.asked_menu)
    n = len(Car.says)
    place(4)
    check("stale playback is stopped before requesting fresh frames", until(lambda: props["live"] == 2, 40000)
          and Car.says[n:] == [6, 3] and drawn.get("at") == place_of(10, 244, 748, 480), (props, Car.says))


def back():
    start(initial_state=2)
    Car.put(Car.CLIENT + 0x160, *Car.OURS)
    Car.connect()
    advance(700)
    check("a previous full size is left alone while hidden", props["car"] == 2 and not Car.written, props)
    place(4)
    live()
    check("the menu does not switch to the unit's own CarPlay", len(Car.asked_phone) == 1 and not Car.asked_menu)


def busy():
    connected()
    Car.slow = 9000
    check("an accepted request without a confirmed release blocks retries",
          until(lambda: now_is("live", "car", "requested") == (-6, -1, 0), 8000) and Car.says == [3], props)
    advance(9000)
    Car.menu(2)
    advance(3000)
    check("late as it is, it does not ask the phone any more, and the unit's own CarPlay does not come up", not Car.asked_phone and not Car.asked_menu and Car.get(Car.SCREEN + 0x1C) == 0, (Car.asked_phone, Car.says))
    before = len(Car.written)
    press(2, 1)
    advance(1500)
    check("a delayed acknowledgement cannot restart iPlayView", now_is("live", "requested") == (-6, 0) and len(Car.written) == before)


def unaccepted():
    connected()
    Car.busy = now + 9000
    check("an unaccepted request reports a timeout", until(lambda: props["live"] == -2, 8000) and not Car.says, props)
    check("a timeout restores ownership and both display sizes", Car.get(Car.SCREEN + 0x1C) == 0 and
          picture_size() == Car.UNIT and told() == Car.UNIT[:4])
    advance(9000)
    Car.menu(6)
    advance(3000)
    check("again nothing comes up", not Car.asked_phone and not Car.asked_menu)
    live()


def leave():
    connected()
    live()
    host_quit()
    advance(3000)
    check("the page is ended: the next iPhone gets the car's own size", picture_size() == Car.UNIT and told() == Car.UNIT[:4], (picture_size(), told()))
    check("and the program does end cleanly with cluster restored", gui not in threads and (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS)
    check("no mark is left", not os.path.exists(real(HOME + "data\\full-try")))


def autolaunch_direct_hide():
    connected()
    live()
    place(2)
    check("going directly from full screen to hidden cleans up",
          until(lambda: now_is("live", "stopping", "requested", "size") == (0, 0, 0, 0), 4000), props)
    check("the hidden application stays idle", not requests, requests)
    place(3)
    check("reopening a directly hidden app requests full screen automatically",
          until(lambda: len(requests) == 1, 1000), (requests, props))
    place(4)
    check("reopening resumes playback", until(lambda: props["live"] == 2, 5000), props)


def reopen():
    connected()
    live()
    check("no app signal can quit the event loop", "closeAsked()" not in links)
    for i in range(3):
        place(3)
        check("Home drains the previous session", until(lambda: now_is("live", "stopping", "requested", "size") == (0, 0, 0, 0), 4000), props)
        check("decoder released and input restored", Decoder.freed == i + 1 and Car.get(Car.INPUT + 0x10) == 424, Decoder.freed)
        place(2)
        advance(500)
        before = len(activations), list(Car.says), len(requests)
        place(3)
        advance(500)
        check("reopening activates the window and auto-requests full screen",
              len(activations) == before[0] + 1 and Car.says == before[1] and len(requests) == before[2] + 1 and not exiting, props)
        place(4)
        live()
        check("reopened playback accepts touch", tap())


def redraw():
    global updates
    start(initial_state=3, wait_ms=600)
    advance(5200)
    place(3)
    check("a grant with unchanged geometry requests a repaint", updates > 0)
    updates = 0
    before = len(activations)
    advance(2300)
    check("a stalled same-layout grant also gets a retry", len(activations) == before + 1, activations)
    emit("frameSwapped()")
    place(2)
    advance(500)
    place(3)
    updates = 0
    before = len(activations)
    advance(2300)
    check("a stalled return gets another show even after an earlier successful frame", len(activations) == before + 1, activations)
    emit("frameSwapped()")
    advance(6000)
    check("the next frame ends retries", len(activations) == before + 1)
    place(2)
    place(3)
    updates = 0
    before = len(activations)
    advance(10000)
    check("a missing frame gets bounded retries", 0 < len(activations) - before <= 3, activations)
    before = len(activations)
    place(3)
    updates = 0
    advance(2500)
    check("another notification for a stalled tile cannot reset the retry limit", len(activations) == before)
    place(2)
    place(3)
    updates = 0
    before = len(activations)
    Car.menu(0)
    advance(7000)
    check("a redraw retry cannot activate the window over a camera", props["covered"] and len(activations) == before)
    Car.menu(6)
    updates = 0
    advance(3000)
    check("remaining redraw retries run once the camera clears", len(activations) > before, activations)
    emit("frameSwapped()")
    check("window recovery never starts CarPlay", not Car.says and not Car.written)


def remove():
    connected(first_size=False)
    live((10, 244, 748, 480))
    place(3)
    Car.unplug()
    advance(1600)
    check("Home finishes cleanup before closing", now_is("stopping", "requested", "size", "live") == (0, 0, 0, 0), props)
    check("both display sizes are stock", picture_size() == Car.UNIT and told() == Car.UNIT[:4])
    area = (10, 424, 748, 480)
    check("both touch rectangles are stock", all(struct.unpack_from("<4I", Car.mem, a) == area
          for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)))
    changes_before = list(Car.written)
    host_quit()
    advance(3000)
    check("Host shutdown exits without another CarPlay request", gui not in threads and changes_before == Car.written)
    check("the installed app remains intact", open(real(HOME + "app\\" + EXE), "rb").read() == exe)
    check("unrelated files remain intact", open(real(HOME + "data\\out\\programs.txt"), "rb").read() == b"old")
    check("no recovery markers remain", os.listdir(real(HOME + "data")) == ["out"], os.listdir(real(HOME + "data")))


def restorefail():
    connected()
    live()
    Car.blocked_write = Car.TOLD + 0x18 if STORY == "restorefail" else Car.THREAD + 0xF0
    place(3)
    advance(1800)
    check("unconfirmed cleanup is visible", now_is("car", "live", "requested", "stopping") == (-1, -6, 0, 0), props)
    check("failed cleanup releases the decoder and hides the picture", Decoder.freed == 1 and not props["pictureHeight"])
    check("a failure in one record does not prevent independent cleanup", picture_size() == Car.UNIT
          and struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480))
    before = len(Car.written)
    place(4)
    press(2, 1)
    advance(1500)
    check("a restore failure blocks retries", len(Car.written) == before and not props["requested"])
    host_quit()
    advance(3000)
    check("the host can still close iPlayView after a restore fault", gui not in threads)


touchrestore = restorefail


def lostexit():
    connected()
    live()
    Car.answers = False
    place(3)
    advance(650)
    check("the launcher waits while the display release is outstanding", now_is("requested", "stopping") == (0, 1), props)
    advance(3000)
    check("unanswered release cannot report success", now_is("stopping", "live", "car") == (0, -6, -1), props)
    check("size and touch cleanup still ran", picture_size() == Car.UNIT and told() == Car.UNIT[:4]
          and struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480))
    check("the original status is restored after a timeout", Car.get(0xC2ADC) == 6 and u32(Car.QUEUE + 16) == 0)


def replaced():
    connected()
    live()
    area = (55, 66, 600, 400)
    Car.put(Car.INPUT + 0xC, *area)
    press(2, 0)
    advance(1500)
    check("iPlayView does not overwrite changed Sensus touch data", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == area)
    check("a conflicting touch restore is reported", now_is("requested", "live", "car") == (0, -6, -1), props)


def exitwaiting():
    start()
    place(4)
    advance(800)
    check("there is a pending size change before exiting", picture_size() == Car.OURS)
    host_quit()
    advance(2600)
    check("quitting with no iPhone restores settings and exits", picture_size() == Car.UNIT and gui not in threads
          and not Car.says and not os.path.exists(real(HOME + "data\\full-try")))


def quietcamera():
    start(before=lambda: Car.put(0xC2ADC, 0), initial_state=3, wait_ms=600)
    before = len(activations)
    place(2)
    place(4)
    advance(2600)
    check("the idle launcher yields to the camera without any CarPlay changes", props["covered"] == 1
          and not Car.says and not Car.written and not props["requested"] and not requests)
    check("layout changes cannot request focus over the camera", len(activations) == before, activations)
    Car.menu(6)
    advance(700)
    check("a cleared camera cannot start a session", props["covered"] == 0 and not Car.says and not Car.written)


def touchfail():
    Car.blocked_write = Car.THREAD + 0xF0
    connected()
    advance(4000)
    check("a failed touch placement prevents playback", (props["car"], props["live"], props["requested"]) == (-1, 0, 0)
          and "at" not in drawn and not Car.fingers, props)
    check("partial touch placement is undone", all(struct.unpack_from("<4I", Car.mem, a) == (10, 424, 748, 480)
          for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)))
    check("size restored after failed touch placement", picture_size() == Car.UNIT and told() == Car.UNIT[:4])


def nosettings():
    start(Car.connect, initial_state=2)
    Car.put(Car.CLIENT + 0x3C, 0)
    place(4)
    advance(1500)
    check("a missing settings record stops the request without writes", props["car"] == -1 and not Car.written and not Car.says, props)


def noguard():
    connected()
    advance(2000)
    check("no screen request without a running frame guard", props["live"] == -1 and not Car.says, props)
    check("stock geometry restored after a guard failure", picture_size() == Car.UNIT and told() == Car.UNIT[:4])


def noshader():
    connected()
    advance(3500)
    press(3, 1)
    advance(500)
    check("failure to draw the first picture ends playback", now_is("car", "requested", "live") == (-1, 0, 0)
          and "at" not in drawn and not Car.fingers, props)
    check("a graphics failure releases the display and restores sizing", picture_size() == Car.UNIT
          and told() == Car.UNIT[:4] and not Car.stream and Decoder.freed == 1)


def handoff():
    connected()
    w32(Car.QUEUE + 16, 2)
    Car.locked = True
    advance(550)
    Car.said(0)
    w32(Car.QUEUE + 16, 0)
    Car.locked = False
    advance(1200)
    check("a pending request yields to the camera", not Car.says and Car.get(0xC2ADC) == 0 and not Car.fingers
          and props["live"] == 3 and props["requested"] == 1, (props, Car.says))
    check("a handoff never overwrites the camera's ownership", Car.get(Car.SCREEN + 0x1C) == 2)
    Car.menu(6)
    check("CarPlay resumes once the camera clears", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def cameratake():
    connected()
    Car.slow = 600

    def camera():
        Car.todo.clear()
        Car.said(0)
    soon_done.append((now + 450, camera))
    advance(1200)
    check("camera during take() pauses cleanly without error", props["live"] == 3 and props["car"] == 2
          and props["requested"] == 1 and Car.get(Car.SCREEN + 0x1C) == 2 and Car.says == [3], (props, Car.says))
    Car.menu(6)
    check("CarPlay starts once camera clears", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def cameragive():
    connected()
    live()
    Car.slow = 600

    def camera():
        Car.todo.clear()
        Car.said(0)
    soon_done.append((now + 200, camera))
    place(3)
    advance(1800)
    check("camera during Home cleanup is not a restore failure", now_is("car", "live", "requested") == (2, 0, 0)
          and Car.get(0xC2ADC) == 0 and Car.says == [3, 6]
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4], (props, Car.says, Car.get(0xC2ADC)))
    Car.menu(6)
    place(4)
    live()


def cancelrace():
    connected()
    w32(Car.QUEUE + 16, 2)
    Car.locked = True
    advance(550)
    press(2, 0)
    w32(Car.QUEUE + 16, 0)
    Car.locked = False
    advance(1500)
    check("cancel during take() exits cleanly with no error", now_is("car", "live", "requested") == (2, 0, 0)
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4], props)
    live()


def unplugthread():
    connected(first_size=False)
    live((10, 244, 748, 480))
    Car.unplug()
    Car.put(Car.INPUT + 8, 0)
    advance(1500)
    check("unplug clearing touch thread does not trigger restore failure", now_is("car", "size", "live", "requested") == (1, 2, 0, 1)
          and struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480), props)
    Car.connect()
    check("reconnecting after thread teardown brings up full screen", until(lambda: props["pictureHeight"] == 856, 6000), props)
    edge(748, 856)


def abandoned():
    connected()
    live()
    advance(1000)
    place(3)
    advance(1500)
    check("abandoned IPC mutexes are released cleanly", not held and picture_size() == Car.UNIT and props["live"] == 0, (held, props))


def slowexit():
    connected()
    live()
    Car.slow = 2600
    host_quit()
    advance(6000)
    check_clean_exit()


def check_clean_exit():
    check("cleanup completed before main returned", gui not in threads and exit_state.get("rc") == 0
          and exit_state["size"] == Car.UNIT and exit_state["told"] == Car.UNIT[:4]
          and exit_state["freed"] == 1 and exit_state["status"] == 6 and exit_state["queue"] == 0
          and exit_state["owner"] == 0 and not exit_state["stream"]
          and exit_state["cluster"] == Cluster.CARS and not exit_state["cluster_reserved"]
          and exit_state["areas"] == [(10, 424, 748, 480)] * 2, exit_state)


def clusterrestoreonce():
    connected()
    live()
    check("mirror owns the display before shutdown", until(lambda: props["cluster"] == 2, 1500), props)
    Cluster.restore_failures = 1 if STORY == "clusterrestoreonce" else 1000
    host_quit()
    advance(5000)
    if STORY == "clusterrestoreonce":
        check_clean_exit()
    else:
        check("failed cluster restore is reported and preserves ownership data",
              exit_state.get("rc") == 1 and exit_state["cluster"] != Cluster.CARS and
              exit_state["cluster_reserved"] and os.path.exists(real(HOME + "data\\plane.own")), exit_state)
        check("DiPO cleanup still runs after a failed cluster restore",
              exit_state["size"] == Car.UNIT and exit_state["owner"] == 0 and not exit_state["stream"], exit_state)


clusterrestorefails = clusterrestoreonce


def slowdecoder():
    connected()
    live()
    Decoder.transition_delay = 1500
    if STORY == "combinedexit":
        Car.slow = 2600
        Decoder.copy_delay = 1800
        check("close starts with a frame in use", until(lambda: Decoder.copying, 1600))
    host_quit()
    advance(6000)
    check_clean_exit()


combinedexit = slowdecoder


def decodertimeout():
    connected()
    live()
    Decoder.transition_delay = 4000
    place(3)
    advance(5000)
    check("a missing idle acknowledgement reports failed recovery", now_is("live", "car", "requested") == (-6, -1, 0), props)
    check("the decoder keeps its buffers without a confirmed idle state", not Decoder.freed and len(Decoder.buffers[1]) == Decoder.ports[1][4])
    host_quit()
    advance(3000)
    check("an unconfirmed exit returns a failure", exit_state.get("rc") == 1, exit_state)


def starttimeout():
    connected()
    if STORY != "starttimeout":
        live()
        place(3)
    advance(6000)
    check("uncertain decoder ownership blocks playback", Decoder.failing is None
          and now_is("live", "car", "requested", "stopping") == (-6, -1, 0, 0), props)
    if STORY == "starttimeout":
        check("no buffers freed during an unconfirmed state change",
              not Decoder.freed and len(Decoder.buffers[1]) == Decoder.ports[1][4])
    check("decoder failure still restores both display sizes", picture_size() == Car.UNIT and told() == Car.UNIT[:4])
    before = len(Car.says)
    place(4)
    press(2, 1)
    advance(1800)
    check("no new decoder after failed shutdown", props["live"] == -6 and len(Car.says) == before)
    host_quit()
    advance(2000)
    check("shutdown failure reaches the main thread", exit_state.get("rc") == 1, exit_state)


bufferfail = handlefail = deinitfail = starttimeout


def slowcopy():
    connected()
    live()
    delay = {"slowcopy": 600, "longcopy": 1800, "stuckcopy": 30000}[STORY]
    Decoder.copy_delay = delay
    check("the picture worker has an output buffer", until(lambda: Decoder.copying, 1600))
    press(2, 0)
    advance(min(delay - 100, 1400))
    check("the reader keeps its buffer during stop", Decoder.copying in Decoder.buffers[1] and not Decoder.freed)
    check("playback stays disabled until teardown finishes", now_is("requested", "stopping") == (0, 1)
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4], props)
    press(2, 1)
    if STORY == "stuckcopy":
        advance(9000)
        check("a stuck reader blocks retries without freeing borrowed memory", now_is("live", "car", "requested") == (-6, -1, 0)
              and Decoder.copying in Decoder.buffers[1] and not Decoder.freed, props)
        host_quit()
        advance(2000)
        check("timeout is visible to the caller", exit_state.get("rc") == 1 and not exit_state["freed"], exit_state)
        return
    advance(1100)
    check("cleanup finishes once the reader is done", Decoder.copying is None and Decoder.freed == 1
          and now_is("requested", "stopping", "live") == (0, 0, 0), props)
    live()


longcopy = stuckcopy = slowcopy


def decoderretry():
    connected()
    advance(3500)
    check("the one-off initialization error is visible", Decoder.failing is None and now_is("live", "requested", "stopping") == (-4, 0, 0), props)
    check("the failed attempt leaves factory sizing", picture_size() == Car.UNIT and told() == Car.UNIT[:4])
    press(2, 1)
    check("one explicit retry brings back playback", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)
    check("only one decoder and picture worker run", Decoder.starts == {"decoder": 1, "pictures": 1}, Decoder.starts)
    host_quit()
    advance(3500)
    check_clean_exit()


pictureretry = eventretry = workretry = omxretry = decoderretry


def missingtouch():
    global touch_import_available
    start(before=Car.connect)
    place(4)
    check("missing touch support stops launch before changing DiPO",
          until(lambda: now_is("live", "requested") == (-7, 0), 1500) and
          not Car.written and not Car.says and "at" not in drawn, props)
    touch_import_available = True
    press(2, 1)
    check("retry starts playback once the import is available",
          until(lambda: now_is("live", "pictureHeight") == (2, 480), 5000), props)
    edge(748, 480)


def touchread():
    connected()
    live()
    Car.unplug()
    Car.blocked_read = Car.INPUT + 8
    Car.failed_reads = 1 if STORY == "touchread" else 1000
    press(2, 0)
    advance(1200)
    check("restore recovers the independent input rectangle", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480))
    if STORY == "touchread":
        check("a transient read failure does not discard the saved thread rectangle",
              struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480)
              and now_is("car", "live") == (1, 0), props)
    else:
        check("an unreadable thread is not a confirmed teardown", now_is("car", "live", "requested") == (-1, -6, 0), props)


lostthread = touchread


def unplugstop():
    connected()
    live()
    if STORY != "connectedthread":
        Car.unplug()
    Car.put(Car.INPUT + 8, 0)
    if STORY == "sessionread":
        Car.blocked_read, Car.failed_reads = 0xD0390, 1000
    press(2, 0)
    advance(1500)
    expected = (1, 0, 0) if STORY == "unplugstop" else (-1, -6, 0)
    check("only a confirmed disconnect permits a missing thread", now_is("car", "live", "requested") == expected, props)
    check("the independent display size was restored", picture_size() == Car.UNIT and told() == Car.UNIT[:4])


sessionread = connectedthread = unplugstop


def newinput():
    connected()
    live()
    replacement = Car.INPUT + 0x400
    Car.put(replacement + 8, Car.THREAD, 1, 2, 300, 400)
    Car.put(0xD03AC, replacement)
    before = len(Car.written)
    press(2, 0)
    advance(1600)
    touched = {replacement + 0xC, Car.INPUT + 0xC, Car.THREAD + 0xF0}
    check("no writes through a replacement input device", not any(address in touched for address, _ in Car.written[before:]))
    check("the changed device makes recovery uncertain", now_is("live", "car", "requested") == (-6, -1, 0), props)


def popuprelease():
    connected()
    live()
    target = {"popuprelease": 5, "pausedstop": 5, "pendingpopup": 5, "camerarelease": 0, "unknownrelease": 99}[STORY]
    if STORY == "pausedstop":
        Car.menu(target)
        advance(600)
        place(3)
    elif STORY == "pendingpopup":
        Car.slow = 600
        place(3)
        advance(200)
        Car.todo.clear()
        Car.said(target)
    else:
        Car.locked = True
        place(3)
        advance(40)
        Car.menu(target)
        Car.locked = False
    advance(1500)
    check("Home leaves the system overlay in control", Car.get(0xC2ADC) == target and props["covered"] == 1 and not props["requested"])
    if target == 0:
        check("confirmed camera takeover is clean", not Car.stream and Car.get(Car.SCREEN + 0x1C) == 2
              and now_is("live", "car") == (0, 2), props)
    else:
        check("an overlay without release is not a successful stop", Car.stream and Car.get(Car.SCREEN + 0x1C) == 3
              and now_is("live", "car") == (-6, -1), props)
        Car.menu(6)
        place(4)
        press(2, 1)
        advance(1300)
        check("the failed handoff remains visible and blocks retry", now_is("live", "requested", "covered") == (-6, 0, 0), props)


camerarelease = unknownrelease = pausedstop = pendingpopup = popuprelease


def lingeringowner():
    connected()
    live()
    Car.menu(0)
    advance(600)
    if STORY == "lingeringowner":
        Car.put(Car.SCREEN + 0x1C, 3)
    elif STORY == "lingeringstream":
        Car.mem[0xD03ED] = 1
    else:
        Car.blocked_read, Car.failed_reads = 0xD03ED, 1000
    place(3)
    advance(1600)
    check("Home requires both a released owner and a confirmed stopped stream",
          now_is("live", "car", "requested") == (-6, -1, 0) and Car.says == [3], props)
    check("the camera state was preserved", Car.get(0xC2ADC) == 0 and props["covered"] == 1)


lingeringstream = streamread = lingeringowner


def statuswrite():
    connected()
    Car.blocked_write = 0xC2ADC
    advance(3500)
    check("own status cannot be mistaken for the factory CarPlay page",
          now_is("live", "car", "requested") == (-6, -1, 0) and not props.get("covered") and Car.says == [3], (props, Car.says))
    check("failed menu restore still restores sizing and suppresses video",
          picture_size() == Car.UNIT and told() == Car.UNIT[:4] and "at" not in drawn)
    Car.menu(6)
    advance(1000)
    check("the warning remains visible once the menu changes", props["live"] == -6 and not props.get("covered"), props)


def latecamera():
    connected()
    home = STORY in ("latehome", "queuedhome", "queuedhomereturn")
    queued = STORY.startswith("queued")
    if home:
        live()
    Car.slow = 600
    camera = Car.menu if queued else Car.said
    soon_done.append((now + (200 if home else 450), lambda: camera(0)))
    if home:
        place(3)
    before = drawn.get("n", 0)
    advance(4000)
    if queued:
        check("the menu's queued camera retains control", Car.get(0xC2ADC) == 0 and Car.get(Car.SCREEN + 0x1C) == 2)
    else:
        check("the delayed action really ran after the camera", Car.get(0xC2ADC) == (6 if home else 3))
    Car.touch(9, (55, 60), (200, 200))
    emit("afterRendering()")
    press(3, 1)
    advance(300)
    check("a late command cannot expose video or touch controls over the camera",
          props["covered"] == 1 and not props["pictureHeight"] and not Car.fingers
          and drawn.get("n", 0) == before, (props, Car.says))
    if home:
        check("an interrupted release stays stopped", not props["requested"] and not Car.stream
              and Car.says == [3, 6] and props["live"] == 0, props)
    else:
        check("no second request behind the camera", Car.says == [3] and props["live"] == 3)
    clear_status = 6 if STORY == "queuedhomereturn" else 3 if STORY == "queuedaudioreturn" else 2
    Car.menu(clear_status)
    advance(800)
    check("an independent menu transition clears the overlay", not props["covered"], props)
    if not home:
        check("playback recovers after the menu transition", until(lambda: props["live"] == 2 and "at" in drawn, 8000), props)


latehome = queuedcamera = queuedhome = queuedhomereturn = queuedaudioreturn = latecamera


def guardretry():
    connected()
    advance(2000)
    check("first guard failure reports stream unavailable", now_is("car", "live", "requested") == (2, -1, 0), props)
    live()
    check("explicit retry starts guard and shows video", props["live"] == 2 and "at" in drawn, props)


def cameratouch():
    connected()
    live()
    camera_on_read[0] = True
    advance(600)
    check("transient status change during sizes() pauses instead of refusing",
          props["car"] == 2 and props["live"] == 3 and props["requested"] == 1, props)
    Car.menu(6)
    check("recovers cleanly after transient status race", until(lambda: props["live"] == 2, 5000), props)


def own():
    start(Car.connect, initial_state=2)
    Car.mem[0xD03BC] = 0
    Car.menu(3)
    advance(3000)
    check("stock CarPlay still gets its pictures while iPlayView is hidden",
          Car.stream and Car.played > 50 and not Car.written and not Car.says and not requests, (Car.stream, Car.played, Car.player))


def faster():
    connected()
    signal = Car.signal

    def first():
        Car.signal = signal
        if Car.player == "waits":
            Car.player = "reads"
            soon_done.append((now + .5, Car.play))
        else:
            signal()
    Car.signal = first
    live()
    advance(5000)
    check("the unit's player is faster once and fails: the picture stays all the same", Car.player == "failed" and drawn["n"] > 100 and Car.lost == 0, (Car.player, drawn, Car.lost))


def tap(x=300, y=400, told=True):
    Car.touches.clear()
    Car.touch(1, (x, y), (x, y))
    advance(3)
    if told:
        press(3, 1)
    advance(700)
    return Car.touches == [(1, x - 10, y - 56), (0, x - 10, y - 56)]


def clock():
    global now
    connected()
    live()
    got = []
    for wait in (1, 30000, 34000, 40000, 66000, 100, 20000, 131000):
        now += wait
        advance(300)
        got.append(tap())
    check("taps arrive at any time across 16-bit timestamp rollovers", all(got), got)
    place(3)
    advance(1500)
    place(4)
    until(lambda: props["live"] == 2, 5000)
    check("and after the home screen", tap())
    Car.unplug()
    advance(1500)
    Car.connect()
    advance(1500)
    until(lambda: props["live"] == 2, 5000)
    check("and after the iPhone was unplugged", tap())


def cluster():
    connected()
    check("driver display starts armed by default and does not touch DTD1: before CarPlay is live",
          props.get("cluster") == 1 and not Cluster.writes and not Cluster.opened_dtd, props)
    live()
    advance(2800)
    check("active CarPlay mirrors 640x480 frames to driver display and clears plane.try",
          props.get("cluster") == 2 and len(Cluster.writes) >= 30 and
          Cluster.regs[0x1B6] in Cluster.buffers and Cluster.regs[0x1B6] == Cluster.regs[0x1B7] and
          os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.try")),
          (props.get("cluster"), len(Cluster.writes), hex(Cluster.regs[0x1B6])))
    buf = Cluster.buffers[Cluster.regs[0x1B6]]
    sample = struct.unpack_from("<4I", uc.mem_read(buf, 16), 0)
    check("NEON converter produced opaque BGRA pixels", all((px >> 24) == 0xFF for px in sample) and any(px != 0xFF000000 for px in sample), [hex(x) for x in sample])
    for mode in (1, 2, 3, 0):
        press(5, mode)
        advance(220)
        check("driver display framing mode %d renders cleanly and persists" % mode,
              props.get("clusterMode") == mode and props.get("cluster") == 2 and
              open(real(HOME + "data\\cluster.cfg"), "rb").read() == bytes([1, mode, 32]), props)
    Car.menu(0)
    advance(600)
    check("camera restores Sensus driver display addresses and frees buffers",
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and
          not Cluster.reserved and not os.path.exists(real(HOME + "data\\plane.own")),
          (hex(Cluster.regs[0x1B6]), hex(Cluster.regs[0x1B7]), Cluster.reserved))
    Car.menu(6)
    check("driver display resumes after camera clears", until(lambda: props.get("cluster") == 2, 5000), props)
    press(4, 0)
    advance(500)
    check("opting out restores Sensus driver display immediately while CarPlay keeps playing",
          props.get("cluster") == 0 and props.get("live") == 2 and
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and not Cluster.reserved and
          open(real(HOME + "data\\cluster.cfg"), "rb").read() == bytes([0, 0, 32]), props)
    place(3)
    advance(1000)
    press(5, 2)
    press(7, 44)
    press(4, 1)
    advance(200)
    check("cluster toggle, framing, and trim also work on compact tile",
          props.get("cluster") == 1 and props.get("clusterMode") == 2 and props.get("clusterTrim") == 44 and
          open(real(HOME + "data\\cluster.cfg"), "rb").read() == bytes([1, 2, 44]), props)


def cluster8():
    connected()
    live()
    advance(1000)
    check("8-inch driver display is skipped automatically without touching DTD1: registers",
          props.get("cluster") == -1 and not Cluster.writes and not Cluster.opened_dtd and not Cluster.reserved and props.get("live") == 2, props)
    press(4, 0)
    advance(300)
    check("clearing unavailable state returns toggle to OFF", props.get("cluster") == 0, props)


def clusterunknown():
    Cluster.kind = 0
    connected()
    live()
    advance(4100)
    check("an unknown driver display never opens DTD1 while center CarPlay stays live",
          not Cluster.opened_dtd and not Cluster.writes and now_is("cluster", "live") == (-1, 2), props)
    Cluster.kind = 2
    press(4, 1)
    check("mirroring can be retried after the cluster type becomes known",
          until(lambda: props["cluster"] == 2, 1500), props)


def clusterrepair():
    stale = (0x82000000, 0x82200000)
    Cluster.regs[0x1B6], Cluster.regs[0x1B7] = stale[0], stale[0]
    put(HOME + "data\\plane.own", struct.pack("<2I", *stale))
    start(initial_state=2)
    check("startup repair restores Sensus addresses from leftover plane.own",
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and
          not os.path.exists(real(HOME + "data\\plane.own")) and
          not os.path.exists(real(HOME + "data\\plane.fix")),
          (hex(Cluster.regs[0x1B6]), hex(Cluster.regs[0x1B7])))


def clusterheld():
    put(HOME + "data\\plane.try", b"1")
    connected()
    live()
    advance(600)
    check("leftover plane.try holds driver display until explicitly retried",
          props.get("cluster") == -2 and not Cluster.writes, props)
    press(4, 1)
    advance(800)
    check("tapping retry clears plane.try hold and starts mirroring",
          props.get("cluster") == 2 and len(Cluster.writes) >= 1, props)
    place(3)
    advance(1500)
    check("Home cleanly closes driver display mirror",
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and not Cluster.reserved)


def clustercamerastart():
    Cluster.kind = 0
    connected()
    live()
    check("waiting on cluster detection before the first flip",
          until(lambda: bool(cluster_kind_reads), 1000) and not Cluster.writes)
    Car.menu(0)
    check("CarPlay pauses for the camera", until(lambda: now_is("live", "covered") == (3, 1), 1000), props)
    Cluster.kind = 2
    advance(600)
    check("the pending mirror frame is discarded and its resources are released",
          not Cluster.writes and not Cluster.reserved and
          not os.path.exists(real(HOME + "data\\plane.own")), Cluster.writes)
    Car.menu(6)
    check("mirroring starts after the camera clears", until(lambda: props["cluster"] == 2, 5000), props)


def clusterpersist():
    put(HOME + "data\\cluster.cfg", bytes([0, 3, 48]))
    connected()
    live()
    advance(1500)
    check("saved OFF preference, Tall mode, and 48 px trim are loaded and never touch DTD1:",
          props.get("cluster") == 0 and props.get("clusterMode") == 3 and props.get("clusterTrim") == 48 and
          not Cluster.writes and not Cluster.opened_dtd, props)


def framebuffergrow():
    connected(first_size=False)
    live((10, 244, 748, 480))
    Car.unplug()
    advance(1500)
    Decoder.failing = "full frame"
    Car.connect()
    check("playback survives a failed allocation while growing the frame pool",
          until(lambda: props["pictureHeight"] == 856, 6000), props)
    advance(1000)
    frame_sizes = (748 * 480 * 3 // 2, 748 * 856 * 3 // 2)
    buffers = [n for n in sizes.values() if n in frame_sizes]
    check("the pool retires old frames and keeps at most four full-size buffers",
          bool(buffers) and len(buffers) <= 4 and all(n == frame_sizes[1] for n in buffers), buffers)


def backlog():
    connected()
    live()
    advance(120)
    check("double-buffered GL texture pairs are both allocated and updated",
          drawn.get("tex") == {11, 12, 13, 14} and drawn.get("sub") == {11, 12, 13, 14},
          (drawn.get("tex"), drawn.get("sub")))
    Decoder.delay = 80
    drawn.pop("ages", None)
    advance(2500)
    first_half = list(drawn.get("ages", []))
    first_peak = max((a for _, _, a in first_half), default=0)
    first_last = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    first_total = len(Car.sent)
    check("backlog stays bounded after 2.5 s of slow decoding",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          first_last > first_total - 45 and first_peak < 900,
          (first_last, first_total, round(first_peak, 1), Car.says, Car.lost))
    advance(2500)
    all_slow = list(drawn.get("ages", []))
    second_half = all_slow[len(first_half):]
    second_peak = max((a for _, _, a in second_half), default=0)
    max_gap = max((all_slow[i][0] - all_slow[i - 1][0] for i in range(1, len(all_slow))), default=0)
    last_seq = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    total_sent = len(Car.sent)
    check("5 s slowdown does not grow lag across keyframe intervals or cycle the display",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          len(Decoder.given) < total_sent - 10 and last_seq > total_sent - 45 and
          second_peak <= first_peak + 80 and max_gap <= 120,
          (last_seq, total_sent, round(first_peak, 1), round(second_peak, 1), round(max_gap, 1), Car.says, Car.lost))
    Decoder.delay = 0
    drawn.pop("ages", None)
    advance(600)
    rec = list(drawn.get("ages", []))
    rec_tail = rec[-5:]
    rec_peak = max((a for _, _, a in rec_tail), default=999)
    rec_gap = max((rec_tail[i][0] - rec_tail[i - 1][0] for i in range(1, len(rec_tail))), default=999)
    check("playback recovers to live frame age and cadence after backlog clears",
          props["live"] == 2 and Decoder.given[-1] in Car.sent[-3:] and rec_peak < 100 and rec_gap <= 40,
          (round(rec_peak, 1), round(rec_gap, 1)))


def backlog_wrap():
    connected()
    live()
    advance(120)
    Decoder.delay = 80
    drawn.pop("ages", None)
    advance(3500)
    ages = [a for _, _, a in drawn.get("ages", [])]
    last_seq = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    check("wrapped keyframe record is found and decoded during ring saturation",
          Car.wrapped_key and props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          last_seq > len(Car.sent) - 45 and max(ages, default=9999) < 900,
          (Car.wrapped_key, last_seq, len(Car.sent), round(max(ages, default=-1), 1), Car.says, Car.lost))
    Decoder.delay = 0
    advance(600)
    check("playback stays live after wrapped backlog recovery",
          props["live"] == 2 and Decoder.given[-1] in Car.sent[-3:])


def backlog_splitcfg():
    connected()
    live()
    advance(120)
    Decoder.delay = 80
    drawn.pop("ages", None)
    advance(3500)
    ages = [a for _, _, a in drawn.get("ages", [])]
    last_seq = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    sps_b, pps_b = settings(748, 856)
    cfg_prefix = b"\0\0\0\1" + sps_b + b"\0\0\0\1" + pps_b + b"\x80\0\0\0\1\x25"
    split_keys_fed = [d for d in Decoder.given if d.startswith(cfg_prefix)]
    check("split SPS/PPS + IDR records preserve codec config and bound lag during saturation",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          len(split_keys_fed) >= 5 and all(d in Car.sent for d in Decoder.given) and
          last_seq > len(Car.sent) - 45 and max(ages, default=9999) < 900,
          (len(split_keys_fed), last_seq, len(Car.sent), round(max(ages, default=-1), 1), Car.says, Car.lost))
    Decoder.delay = 0
    advance(600)
    check("split-config stream recovers cleanly to live playback",
          props["live"] == 2 and Decoder.given[-1] in Car.sent[-3:])


def backlog_nokey():
    connected()
    live()
    advance(120)
    Decoder.delay = 80
    advance(1500)
    n_slow = len(Decoder.given)
    check("slow decoder with no new keyframe never skips reference P-frames",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          Decoder.given == Car.sent[:n_slow] and len(Car.sent) - n_slow > 30,
          (n_slow, len(Car.sent), Car.says, Car.lost))
    Decoder.delay = 0
    advance(1200)
    n_end = len(Decoder.given)
    check("queued P-frames drain in exact order and return to live once decoder catches up",
          props["live"] == 2 and Decoder.given == Car.sent[:n_end] and len(Car.sent) - n_end < 4,
          (n_end, len(Car.sent)))


def backlog_splitcfg_multi_idr():
    connected()
    live()
    advance(120)
    orig_write = Car.write
    Car.write = lambda *_: 20
    Decoder.delay = 5000
    Decoder.ready = now + 5000
    for i in range(30):
        p = b"\x21" + bytes([1 + (i * 13 + j) % 250 for j in range(600)])
        orig_write(struct.pack("<Q", 0), struct.pack(">I", len(p)) + p)
    advance(80)
    sps480, pps_base = settings(748, 480)
    pps_new = pps_base + b"\x55"
    idr_a = b"\x25" + b"\xAA" * 600
    idr_b = b"\x25" + b"\xBB" * 600
    for u in (sps480, pps_new, idr_a, idr_b):
        orig_write(struct.pack("<Q", 0), struct.pack(">I", len(u)) + u)
    advance(40)
    Decoder.delay = 0
    Decoder.ready = now
    advance(500)
    expected_b = b"\0\0\0\1" + sps480 + b"\0\0\0\1" + pps_new + b"\0\0\0\1" + idr_b
    fed_a = any(b"\xAA" * 600 in d for d in Decoder.given)
    fed_b = any(d == expected_b for d in Decoder.given)
    check("saturated scan carries split SPS/PPS forward past IDR A to IDR B and switches to 480 lines",
          fed_b and not fed_a and props["pictureHeight"] == 480 and
          drawn["at"] == place_of(10, 244, 748, 480) and Car.says == [3] and Car.lost == 0,
          (fed_b, fed_a, props["pictureHeight"], drawn.get("at"), Car.says, Car.lost))


def backlog_inline_cfg_trim():
    connected()
    live()
    advance(120)
    orig_write = Car.write
    Car.write = lambda *_: 20
    Decoder.delay = 5000
    Decoder.ready = now + 5000
    for i in range(6):
        p = b"\x21" + bytes([10 + i]) * 400
        orig_write(struct.pack("<Q", 0), struct.pack(">I", len(p)) + p)
    advance(40)
    sps856, pps_base = settings(748, 856)
    pps_new = pps_base + b"\x77"
    idr1 = b"\x25" + b"\xD1" * 600
    inline_rec = b"".join(struct.pack(">I", len(u)) + u for u in (sps856, pps_new, idr1))
    orig_write(struct.pack("<Q", 0), inline_rec)
    mid_ps = []
    for i in range(3):
        p = b"\x21" + bytes([0xE0 + i]) * 400
        mid_ps.append(p)
        orig_write(struct.pack("<Q", 0), struct.pack(">I", len(p)) + p)
    advance(30)
    idr2 = b"\x25" + b"\xCC" * 600
    orig_write(struct.pack("<Q", 0), struct.pack(">I", len(idr2)) + idr2)
    advance(30)
    Decoder.delay = 0
    Decoder.ready = now
    advance(400)
    expected_idr1 = b"\0\0\0\1" + sps856 + b"\0\0\0\1" + pps_new + b"\0\0\0\1" + idr1
    expected_idr2 = b"\0\0\0\1" + idr2
    idx1 = next((i for i, d in enumerate(Decoder.given) if d == expected_idr1), -1)
    idx2 = next((i for i, d in enumerate(Decoder.given) if d == expected_idr2), -1)
    dropped_mid = all(not any(p in d for d in Decoder.given) for p in mid_ps)
    check("trimming for a bare IDR preserves queued inline SPS/PPS while dropping stale P-frames",
          idx1 >= 0 and idx2 > idx1 and dropped_mid and
          props["live"] == 2 and Car.says == [3] and Car.lost == 0,
          (idx1, idx2, dropped_mid, props["live"], Car.says, Car.lost))


def swipes():
    connected()
    live()
    advance(500)
    named = lambda: len(Car.fingers)
    way = [(600 - 10 * i, 500) for i in range(40)]
    Car.touch(1, *way)
    advance(1000)
    check("a swipe that the page is not told of arrives whole, and once", Car.touches == [(int(i < 39), x - 10, y - 56) for i, (x, y) in enumerate(way)] and named() == 1, Car.touches)
    check("a tap that the page is not told of does not: it may be the unit's own", not tap(told=False) and named() == 1, Car.touches)
    Car.touch(1, *[(700, 20 + 10 * i) for i in range(40)])
    advance(1000)
    check("nor a swipe that comes in from outside the picture", named() == 1, Car.touches)
    advance(5000)
    press(3, 1)
    advance(1000)
    check("and those are not passed on later", named() == 1, Car.touches)
    check("then a tap as ever", tap())


def broken():
    connected()
    live()
    advance(2000)
    Car.stop()
    n = len(Car.sent)
    advance(300)
    check("the stream ends by itself: the page says that it asks again", props["live"] == 1 and props["pictureHeight"] == 0, props)
    check("and the picture is back soon, with touches", until(lambda: props["live"] == 2, 4000) and len(Car.sent) > n and tap(), props)
    Car.phone_sends = False
    Car.stop()
    advance(3000)
    Car.unplug()
    advance(2000)
    Car.phone_sends = True
    Car.connect()
    check("the iPhone's connection ends too: once it is back, so is the picture, without a tap", until(lambda: props["live"] == 2, 8000), props)


def early():
    begin = Car.begin
    Car.begin = lambda: (begin(), Car.put(0xD0390, 2))
    start(initial_state=2)
    check("no size change while hidden, even while connecting", not Car.written)
    place(4)
    advance(500)
    Car.connect()
    live()
    check("the first iPhone after full view has the full size", Car.size == (748, 856) and now_is("car", "size") == (2, 2), (Car.size, props))
    check("a mark says that it is being tried", os.path.exists(real(HOME + "data\\full-try")))
    advance(60000)
    check("and is gone after a minute", not os.path.exists(real(HOME + "data\\full-try")))


def again():
    put(HOME + "data\\full-try")
    start()
    place(4)
    advance(1000)
    check("an interrupted start stops auto-launch and requires explicit retry", not Car.written and now_is("live", "requested") == (-5, 0), props)
    check("the previous marker is cleared", not os.path.exists(real(HOME + "data\\full-try")))
    press(2, 1)
    advance(600)
    check("a new tap sets the size", picture_size() == Car.OURS)


def layout():
    global layout
    start(initial_state=3, wait_ms=600)
    press(1, 1)
    press(2, 1)
    press(3, 1)
    advance(500)
    check("compact view never starts a session before full layout", not Car.written and not Car.says)
    layout = (10, 56, 748, 480, 10, 56, 4)
    emit("notifyDidSetWidgetState()")
    press(2, 1)
    advance(600)
    check("unexpected full-screen geometry is rejected", not Car.written and not Car.says and not props["requested"])


def cancel():
    start()
    place(4)
    advance(800)
    check("waiting with the full size prepared", picture_size() == Car.OURS and props["requested"])
    press(2, 0)
    advance(700)
    check("Cancel restores the stock size without a phone", picture_size() == Car.UNIT and not props["requested"])
    Car.connect()
    advance(2500)
    check("late phone stays on stock CarPlay", Car.size == Car.UNIT[:2] and not Car.says and not Car.asked_phone)
    press(2, 1)
    advance(1200)
    press(2, 0)
    advance(1200)
    check("Cancel restores the next connection too", picture_size() == Car.UNIT and told() == Car.UNIT[:4] and not props["requested"])


def blocked():
    start(initial_state=2)
    Car.menu(0)
    advance(500)
    place(4)
    press(2, 1)
    advance(2500)
    check("no resize or screen request while the camera is active", not Car.written and not Car.says and props["live"] == 3, props)
    Car.menu(6)
    advance(600)
    check("size prepared when the camera is done", picture_size() == Car.OURS, props)


def badsize():
    start(initial_state=2)
    Car.put(Car.CLIENT + 0x160, 999, 888)
    place(4)
    advance(700)
    check("unrecognized dimensions are left alone", props["car"] == -1 and not Car.written and not Car.says, props)


def nomarker():
    start()
    place(4)
    advance(800)
    check("no session without a recovery marker", not Car.written and not Car.says and not props["requested"], props)


noivi = noqml = nogl = nocommand = start


def other():
    start()
    place(4)
    advance(300)
    Car.connect()
    press(1, 1)
    press(2, 1)
    advance(3000)
    check("another DiPO.exe is not touched and never asks full screen", now_is("car", "size", "live") == (-2, 0, 0) and not Car.written and not Car.says and not requests, (props, Car.written, requests))


def closed():
    start()
    place(4)
    press(1, 1)
    press(2, 1)
    advance(3000)
    check("no way in", props["car"] == -1 and not Car.written and not requests, props)


def slowrelease():
    connected()
    live()
    Car.release_delay = 450
    place(3)
    advance(1500)
    check("delayed iPhone AirPlay stop on Home succeeds cleanly without restore failure",
          now_is("live", "car", "requested", "stopping") == (0, 2, 0, 0) and
          picture_size() == Car.UNIT and told() == Car.UNIT[:4] and not Car.stream, props)
    place(4)
    check("reopening after delayed Home release starts CarPlay immediately",
          until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def restart_tile():
    connected()
    live()
    Car.blocked_write = Car.TOLD + 0x18
    place(3)
    advance(1800)
    check("restore failure with healthy decoder enables Restart on tile",
          now_is("car", "live", "canRestart") == (-1, -6, 1), props)
    Car.blocked_write = None
    requests.clear()
    press(6, 1)
    advance(600)
    check("tapping Restart resets CarPlay and auto-requests full screen",
          len(requests) == 1 and props["car"] == 2 and props["live"] == 0, (requests, props))
    place(4)
    check("CarPlay resumes automatically after Restart",
          until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)
    Decoder.transition_delay = 4000
    place(3)
    advance(5000)
    check("stuck OMX decoder does not allow soft Restart",
          now_is("car", "live", "canRestart") == (-1, -6, 0), props)
    press(6, 1)
    advance(600)
    check("Restart command is refused when decoder shutdown failed",
          now_is("car", "live") == (-1, -6), props)


def settings_modal():
    connected()
    live()
    advance(500)
    check("Settings pill is rendered at top-center over full-screen CarPlay",
          drawn.get("pill") == place_of(342, 62, 84, 32), drawn.get("pill"))
    Car.touch(4, (384, 78), (416, 92))
    advance(200)
    check("drifting a tap inside the Settings pill never forwards a CarPlay swipe",
          not Car.fingers, Car.fingers)
    before_draws = drawn["n"]
    before_cluster = len(Cluster.writes)
    press(8, 1)
    advance(500)
    Car.touch(5, (200, 300), (200, 300))
    Car.touch(6, *[(600 - 10 * i, 500) for i in range(25)])
    press(3, 1)
    press(7, 44)
    press(5, 1)
    advance(600)
    check("Settings modal pauses center GL draws and suppresses CarPlay touches while keeping cluster live",
          props.get("settingsOpen") == 1 and drawn["n"] == before_draws and not Car.fingers and
          len(Cluster.writes) > before_cluster + 3 and props.get("cluster") == 2 and
          props.get("clusterMode") == 1 and props.get("clusterTrim") == 44 and
          open(real(HOME + "data\\cluster.cfg"), "rb").read() == bytes([1, 1, 44]),
          (props, drawn["n"] - before_draws, len(Cluster.writes) - before_cluster, Car.fingers))
    Decoder.deaf = True
    advance(250)
    before_static = len(Cluster.writes)
    press(7, 60)
    advance(250)
    check("changing trim re-renders driver display immediately even on a static parked frame",
          len(Cluster.writes) > before_static and props.get("clusterTrim") == 60,
          (len(Cluster.writes) - before_static, props))
    Decoder.deaf = False
    press(7, 44)
    advance(250)
    press(8, 0)
    advance(500)
    check("Closing Settings resumes CarPlay instantly with no reconnect",
          props.get("settingsOpen") == 0 and drawn["n"] > before_draws + 5 and Car.says == [3] and not Car.fingers,
          (props, drawn["n"] - before_draws, Car.says, Car.fingers))
    check("fresh touch works after closing Settings", tap())
    press(8, 1)
    advance(100)
    Car.menu(0)
    advance(400)
    check("camera automatically closes Settings modal", props.get("settingsOpen") == 0 and props.get("covered") == 1, props)


def lateuiimport():
    start(initial_state=3, wait_ms=600)
    ui_lib, scr_list, scr_arr = 0x180000, 0x223000, 0x223100
    w, h, wm, hm, _, rate = Car.UNIT
    Car.put(Car.TOLD + 0xC, 8, rate, 0, w, h, wm, hm)
    Car.put(Car.CLIENT + 0x2C, 0)
    Car.put(scr_arr, Car.TOLD)
    Car.put(scr_list, 0x0156)
    Car.put(scr_list + 0x1C, 1, scr_arr)
    Car.put(ui_lib + 0xA24FC, scr_list)
    Car.put(0xBF124, ui_lib + 0x730E8)
    requests.clear()
    place(4)
    advance(600)
    check("late UI import resolves screen list and updates both local and negotiated geometry",
          now_is("car", "size", "requested") == (1, 2, 1) and
          picture_size() == Car.OURS and told() == Car.OURS[:4],
          (props, picture_size(), told()))


def fastersteady():
    connected()
    live()
    advance(300)
    signal = Car.signal
    stolen = {}

    def steal_once():
        Car.signal = signal
        if Car.player == "waits":
            stolen["idx"] = len(Car.sent)
            stolen["at"] = now
            Car.player = "reads"
            soon_done.append((now + 0.5, Car.play))
        else:
            signal()

    Car.signal = steal_once
    while "idx" not in stolen and now < 50000:
        advance(1)
    assert "idx" in stolen, "native reader never won a wakeup"
    idx = stolen["idx"]
    while len(Decoder.given) <= idx and now - stolen["at"] < 500:
        advance(1)
    delay = now - stolen["at"]
    advance(300)
    check("steady-state wakeup stolen by native player stays latency-bounded and keeps playback live",
          len(Decoder.given) > idx and delay <= 10.0 and Car.lost == 0 and props["live"] == 2 and drawn["n"] > 20,
          (len(Decoder.given), idx, delay, Car.lost, props["live"], drawn["n"]))


def settingsquicktap():
    connected()
    live()
    advance(200)
    press(8, 1)
    advance(200)
    Car.touch(5, (200, 300), (200, 300))
    advance(100)
    Car.touches.clear()
    Car.fingers.clear()
    press(8, 0)
    advance(11)
    Car.touch(7, (300, 400), (300, 400))
    advance(3)
    press(3, 1)
    advance(250)
    check("fresh tap 11 ms after closing Settings is delivered without replaying stale touches",
          Car.touches == [(1, 290, 344), (0, 290, 344)] and Car.fingers == [7],
          (Car.touches, Car.fingers))


def vbofail():
    connected()
    live()
    advance(200)
    qbuf, qptr = drawn.get("quad_vptr", (-1, 0))
    pbuf, pptr = drawn.get("pill_vptr", (-1, 0))
    verts = struct.unpack("<8f", uc.mem_read(qptr, 32)) if qptr else ()
    check("failed VBO allocation deletes the empty buffer and falls back to client quad_verts",
          21 in drawn.get("deleted_vbos", []) and qbuf == 0 and pbuf == 0 and
          qptr != 0 and pptr == qptr and verts == (-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0),
          (drawn.get("deleted_vbos"), (qbuf, qptr), (pbuf, pptr), verts))


def popupshort():
    connected()
    live()
    advance(1200)
    check("cluster mirroring is active before popup", until(lambda: props.get("cluster") == 2, 2000), props)
    Car.menu(5)
    check("popup pauses center and cluster without DiPO calls",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3 and props.get("cluster") == 1, 600)
          and Car.says == [3], (props, Car.says))
    before_writes = len(Car.written)
    before_drawn = drawn["n"]
    before_cluster = len(Cluster.writes)
    before_fingers = len(Car.fingers)
    before_updates = updates
    before_given = len(Decoder.given)
    Decoder.copy_delay = 50
    advance(200)
    emit("afterRendering()")
    Car.touch(5, (200, 300), (200, 300))
    advance(3)
    press(3, 1)
    advance(100)
    check("short popup keeps decoding cheaply with zero draws, copies, cluster flips, touches, or DiPO writes",
          len(Decoder.given) > before_given + 10 and Decoder.copy_delay == 50 and
          updates == before_updates and drawn["n"] == before_drawn and
          len(Cluster.writes) == before_cluster and
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and
          len(Car.fingers) == before_fingers and len(Car.written) == before_writes and
          now_is("live", "covered", "pictureHeight") == (3, 1, 0),
          (len(Decoder.given) - before_given, Decoder.copy_delay, updates - before_updates,
           drawn["n"] - before_drawn, len(Cluster.writes) - before_cluster,
           len(Car.fingers) - before_fingers, Car.written[before_writes:], props))
    Decoder.copy_delay = 0
    before = drawn["n"]
    cleared = now
    Car.menu(3)
    ok = until(lambda: drawn["n"] > before, 500)
    resume_ms = drawn.get("when", 0) - cleared
    check("short popup resumes promptly without cycling display or losing frames",
          ok and resume_ms < 250 and Car.says == [3] and Car.lost == 0 and Decoder.freed == 0 and
          now_is("live", "covered", "pictureHeight") == (2, 0, 856) and
          len(Car.written) == before_writes and Decoder.given[-1] in Car.sent[-3:],
          (ok, resume_ms, Car.says, Car.lost, Decoder.freed, props, Car.written[before_writes:]))
    check("touch and cluster mirroring recover immediately after short popup",
          tap() and until(lambda: props.get("cluster") == 2, 1500), (Car.touches, props))
    place(3)
    advance(1200)
    check("Home after popup resume restores normal launcher and sizing",
          now_is("requested", "live", "size") == (0, 0, 0) and picture_size() == Car.UNIT and
          told() == Car.UNIT[:4] and Decoder.freed == 1, props)


def popupwrap():
    connected()
    live()
    advance(1200)
    check("cluster mirroring is active before long popup", until(lambda: props.get("cluster") == 2, 2000), props)
    Car.menu(5)
    check("popup enters covered state",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3 and props.get("cluster") == 1, 600), props)
    before_writes = len(Car.written)
    before_drawn = drawn["n"]
    before_cluster = len(Cluster.writes)
    before_fingers = len(Car.fingers)
    before_updates = updates
    before_given = len(Decoder.given)
    Decoder.copy_delay = 50
    for _ in range(3):
        advance(2000)
        emit("afterRendering()")
        Car.touch(6, (250, 350), (250, 350))
        advance(3)
        press(3, 1)
    advance(100)
    check("multi-wrap popup stays synced across ring wraps with zero copies, draws, cluster flips, touches, or DiPO writes",
          Car.lost == 0 and len(Decoder.given) > before_given + 300 and Decoder.copy_delay == 50 and
          updates == before_updates and drawn["n"] == before_drawn and
          len(Cluster.writes) == before_cluster and
          (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and
          len(Car.fingers) == before_fingers and len(Car.written) == before_writes and Car.says == [3],
          (Car.lost, len(Decoder.given) - before_given, Decoder.copy_delay, updates - before_updates,
           drawn["n"] - before_drawn, len(Cluster.writes) - before_cluster,
           len(Car.fingers) - before_fingers, Car.written[before_writes:], Car.says))
    Decoder.copy_delay = 0
    before = drawn["n"]
    cleared = now
    Car.menu(3)
    ok = until(lambda: drawn["n"] > before, 500)
    resume_ms = drawn.get("when", 0) - cleared
    check("multi-wrap popup resumes promptly without a 3-second display restart",
          ok and resume_ms < 250 and Car.says == [3] and Car.lost == 0 and Decoder.freed == 0 and
          now_is("live", "covered", "pictureHeight") == (2, 0, 856) and
          Decoder.given[-1] in Car.sent[-3:],
          (ok, resume_ms, Car.says, Car.lost, Decoder.freed, props))
    check("touches work after multi-wrap popup resume", tap(), Car.touches)
    edge(748, 856)


def popupstop():
    connected()
    live()
    advance(700)
    Car.menu(5)
    advance(500)
    Car.car_takes(0)
    before_writes = len(Car.written)
    advance(400)
    check("stopped stream during popup discards cleanly without DiPO writes",
          now_is("live", "covered") == (3, 1) and not Car.stream and len(Car.written) == before_writes,
          (props, Car.stream, Car.written[before_writes:]))
    before = drawn["n"]
    Car.menu(3)
    check("return after owner release restarts stream cleanly without extra IPC",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 2000) and Car.says == [3] and Car.stream,
          (props, Car.says, Car.stream))
    Car.menu(5)
    advance(400)
    Car.stop()
    advance(300)
    before = drawn["n"]
    Car.menu(3)
    check("return after silent stream stop during popup recovers without hanging",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 7000) and
          Car.stream and Decoder.given[-1] in Car.sent[-3:],
          (props, Car.says, Car.stream))


def popupcamera():
    connected()
    live()
    advance(700)
    Car.menu(5)
    advance(600)
    before_writes = len(Car.written)
    Car.menu(0)
    advance(1500)
    check("popup-to-camera preserves camera takeover without DiPO mutations",
          Car.get(0xC2ADC) == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and not Car.stream and
          now_is("live", "covered") == (3, 1) and Car.says == [3] and len(Car.written) == before_writes,
          (Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C), Car.stream, props, Car.says, Car.written[before_writes:]))
    before = drawn["n"]
    Car.menu(3)
    check("return from popup-to-camera resumes cleanly",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 2000) and Car.says == [3] and tap(),
          (props, Car.says, Car.touches))
    Car.menu(5)
    advance(400)
    Car.menu(0)
    advance(300)
    place(2)
    advance(1200)
    check("popup-to-camera displacement exits cleanly",
          now_is("live", "car", "requested") == (0, 2, 0) and Decoder.freed == 1 and
          picture_size() == Car.UNIT, props)


def popupunplug():
    connected()
    live()
    advance(700)
    Car.menu(5)
    advance(500)
    Car.unplug()
    before_writes = len(Car.written)
    before_drawn = drawn["n"]
    advance(500)
    check("unplug during popup stays quiet while covered",
          now_is("car", "covered") == (1, 1) and drawn["n"] == before_drawn and
          len(Car.written) == before_writes, (props, Car.written[before_writes:]))
    Car.menu(3)
    advance(1200)
    check("popup clear after unplug tears down cleanly",
          now_is("car", "live") == (1, 0) and Decoder.freed == 1 and Car.says == [3], (props, Car.says))
    Car.connect()
    check("reconnecting after popup unplug restores playback cleanly",
          until(lambda: props["live"] == 2 and props["pictureHeight"] == 856, 6000) and tap(),
          (props, Car.touches))


def popupguard():
    connected()
    live()
    advance(700)
    Car.menu(99)
    advance(120)
    given = len(Decoder.given)
    advance(500)
    check("unknown status never ingests frames while covered",
          now_is("live", "covered") == (3, 1) and len(Decoder.given) == given and Car.says == [3],
          (props, len(Decoder.given) - given, Car.says))
    Car.menu(6)
    check("playback recovers after unknown status",
          until(lambda: props["live"] == 2, 4000), props)
    advance(200)
    Car.menu(5)
    advance(120)
    orig_input = Car.get(0xD03AC)
    Car.put(0xD03AC, Car.INPUT + 0x400)
    advance(120)
    given = len(Decoder.given)
    advance(500)
    check("popup with mismatched input stops ingesting while covered",
          now_is("live", "covered") == (3, 1) and len(Decoder.given) == given,
          (props, len(Decoder.given) - given))
    Car.put(0xD03AC, orig_input)
    advance(200)
    Decoder.delay = 80
    advance(320)
    orig_write = Car.write
    Car.write = lambda *_: 400
    before = drawn["n"]
    before_made = Decoder.made
    Decoder.delay = 0
    Car.menu(3)
    advance(300)
    check("in-flight covered-time frames decoding after popup clear cannot trigger resume",
          Decoder.made > before_made and drawn["n"] == before and props["live"] != 2,
          (Decoder.made - before_made, drawn["n"] - before, props))
    Car.write = orig_write
    check("first post-clear picture resumes promptly without display restart",
          until(lambda: drawn["n"] > before and props["live"] == 2, 700) and
          Car.says == [3, 3] and Decoder.freed == 0,
          (drawn["n"] - before, props, Car.says, Decoder.freed))


def popupcopy():
    connected()
    live()
    advance(1200)
    Decoder.copy_delay = 300
    check("a frame copy is suspended before the popup opens", until(lambda: Decoder.copying, 1000))
    Car.menu(5)
    check("popup enters covered state while copy is suspended",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3, 250), props)
    before_signals = drawn.get("signals", 0)
    before_drawn = drawn["n"]
    check("suspended copy finishes while popup is still open", until(lambda: Decoder.copying is None, 500))
    advance(50)
    check("copy finishing during popup does not emit frameReady or draw",
          drawn.get("signals", 0) == before_signals and drawn["n"] == before_drawn and props["live"] == 3,
          (drawn.get("signals", 0) - before_signals, drawn["n"] - before_drawn, props))
    Car.menu(3)
    check("popup clears cleanly after suppressed copy",
          until(lambda: props["live"] == 2 and drawn["n"] > before_drawn, 600), props)
    advance(100)
    Decoder.copy_delay = 600
    check("second frame copy is suspended before popup", until(lambda: Decoder.copying, 1000))
    orig_write = Car.write
    Car.write = lambda *_: 20
    Car.menu(5)
    check("second popup enters covered state",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3, 250), props)
    Car.menu(3)
    check("popup clears while pre-popup copy is still suspended", Decoder.copying is not None)
    before_signals = drawn.get("signals", 0)
    before_drawn = drawn["n"]
    check("pre-popup copy finishes after clear", until(lambda: Decoder.copying is None, 800))
    advance(120)
    check("copy outlasting popup cannot publish stale frame or activate playback",
          drawn.get("signals", 0) == before_signals and drawn["n"] == before_drawn and props["live"] != 2,
          (drawn.get("signals", 0) - before_signals, drawn["n"] - before_drawn, props))
    Car.write = orig_write
    check("first post-clear picture resumes promptly after suppressed copy",
          until(lambda: drawn["n"] > before_drawn and props["live"] == 2, 700) and
          Car.says == [3] and Decoder.freed == 0,
          (drawn["n"] - before_drawn, props, Car.says, Decoder.freed))


def popupunread():
    connected()
    live()
    advance(700)
    Car.menu(5)
    check("popup enters covered state",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3, 250), props)
    Decoder.delay = 5000
    Decoder.ready = now + 5000
    advance(700)
    check("decoder queue filled and unread records remain in ring during popup",
          len(Car.sent) > len(Decoder.given) + 28, (len(Car.sent), len(Decoder.given)))
    orig_write = Car.write
    Car.write = lambda *_: 20
    frozen_sent = len(Car.sent)
    before_signals = drawn.get("signals", 0)
    before_drawn = drawn["n"]
    Car.menu(3)
    advance(100)
    Decoder.delay = 0
    Decoder.ready = now
    advance(400)
    check("unread popup ring records update decoder references without publishing or activating",
          len(Decoder.given) == frozen_sent and drawn.get("signals", 0) == before_signals and
          drawn["n"] == before_drawn and props["live"] != 2,
          (len(Decoder.given), frozen_sent, drawn.get("signals", 0) - before_signals,
           drawn["n"] - before_drawn, props))
    Car.write = orig_write
    check("first post-clear picture resumes promptly without display restart",
          until(lambda: drawn["n"] > before_drawn and props["live"] == 2, 700) and
          Car.says == [3] and Car.lost == 0 and Decoder.freed == 0,
          (drawn["n"] - before_drawn, props, Car.says, Car.lost, Decoder.freed))


def direct_default():
    connected()
    live()
    advance(1600)
    check("packed playback uses stock buffers despite full driver support",
          Decoder.ports[1][4] == 6 and not Direct.reads and not Direct.direct_draws and drawn["n"] > 65)
    host_quit()
    advance(5000)
    check_clean_exit()


direct_no_finish = direct_default


def direct_no_egl():
    connected()
    live()
    advance(1600)
    check("missing EGL capabilities leave the output port at stock capacity",
          Decoder.ports[1][4] == 6 and props["live"] == 2 and drawn["n"] > 65 and not Direct.reads)
    host_quit()
    advance(5000)
    check_clean_exit()


direct_no_destroy = direct_no_egl


def direct_no_preservation():
    connected()
    live()
    advance(1600)
    check("rejected preservation keeps packed video without an unpreserved retry",
          Direct.rejected_imports == 1 and not Direct.reads and not Direct.direct_draws
          and drawn["n"] > 65 and props["live"] == 2)


def direct_draw_failure():
    connected()
    live()
    check("direct rendering starts before the fault", until(lambda: Direct.direct_draws > 10, 800))
    Direct.draw_failure = True
    before = Direct.direct_draws
    advance(1200)
    check("one failed direct draw drains GPU work and resumes packed video",
          Direct.draw_errors == 1 and Direct.direct_draws == before and Direct.sub_after_direct > 50
          and not Direct.images and not Direct.textures and not Direct.pending_gpu and props["live"] == 2)
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_alloc_idle():
    connected()
    live()
    advance(1600)
    check("a confirmed Idle transition allows stock retry after partial allocation",
          Decoder.freed == 1 and Decoder.ports[1][4] == 6 and drawn["n"] > 65 and not Direct.direct_draws)


def direct_alloc_pending():
    connected()
    advance(6000)
    check("an incomplete port without an Idle confirmation retains the component",
          now_is("live", "car", "requested", "stopping") == (-6, -1, 0, 0) and not Decoder.freed
          and len(Decoder.buffers[1]) == 6 < Decoder.ports[1][4], props)
    host_quit()
    advance(3000)
    check("unconfirmed allocation shutdown is bounded", exit_state.get("rc") == 1 and not Decoder.freed, exit_state)


def direct_destroy_failure():
    connected()
    advance(6000)
    check("a failed EGLImage release retains OMX storage and stops playback",
          Direct.images and not Direct.textures and not Decoder.freed and props["live"] == -6, props)
    host_quit()
    advance(3000)
    check("failed release reaches main without hanging", exit_state.get("rc") == 1 and not Decoder.freed, exit_state)


def direct_ambiguous():
    connected()
    live()
    check("neutral alternating luma defers both matching byte orders",
          until(lambda: Direct.reads >= 4, 800) and not Direct.direct_draws and not Direct.images)
    Direct.ambiguous = False
    check("informative colour selects RGBA", until(lambda: Direct.direct_draws > 20, 1200))


def direct_import_failure():
    connected()
    live()
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    Direct.import_failure = True
    before = Direct.direct_draws
    advance(1200)
    check("a later failed import resumes packed frames",
          Direct.sub_after_direct > 50 and Direct.direct_draws == before and not Direct.images and props["live"] == 2)


def direct_hidden():
    connected()
    live()
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    before = Direct.direct_draws
    for _ in range(5):
        emit("afterRendering()")
    check("repeated draws of a single frame each complete", Direct.direct_draws == before + 5
          and not Direct.pending_gpu and not Direct.images and not Direct.textures)
    place(2)
    check("hiding without another render drains OMX", until(lambda: Decoder.freed == 1, 4000))
    place(4)
    check("direct playback resumes after hiding", until(lambda: Direct.direct_draws > before + 40, 5000))
    host_quit()
    advance(5000)
    check("exit without Qt rendering releases the second generation",
          exit_state.get("rc") == 0 and Decoder.freed == 2 and not Direct.images and not Direct.textures, exit_state)


def direct_delayed_return():
    resize = STORY == "direct_delayed_resize"
    connected(first_size=not resize)
    live((10, 244, 748, 480) if resize else (10, 56, 748, 856))
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    Direct.return_delay = 30000 if STORY == "direct_stuck_return" else 1200
    check("OMX output return is active", until(lambda: Direct.returning, 500))
    if resize:
        Car.unplug()
    else:
        press(2, 0)
    advance(700)
    check("shutdown waits for the active return", Direct.returning in Decoder.buffers[1] and not Decoder.freed)
    if STORY == "direct_stuck_return":
        advance(8500)
        check("a missing return blocks retries without freeing the port",
              props["live"] == -6 and Direct.returning in Decoder.buffers[1] and not Decoder.freed, props)
        host_quit()
        advance(3000)
        check("failed drain reaches main", exit_state.get("rc") == 1 and not Decoder.freed, exit_state)
        return
    check("shutdown completes after return", until(lambda: Decoder.freed == 1, 2000) and not Direct.returning)
    if resize:
        advance(600)
        Car.connect()
    live()
    check("the next generation renders", until(lambda: Direct.direct_draws > 50, 1800))


direct_stuck_return = direct_delayed_resize = direct_delayed_return


def direct():
    connected()
    live()
    advance(2500)
    data_files = lambda: set(os.listdir(real(HOME + "data")))
    check("direct zero-copy OMX EGLImage path activates and verifies pixels",
          Direct.direct_draws > 110 and Direct.sub_after_direct == 0 and Direct.memcpy_after_direct == 0,
          (Direct.direct_draws, Direct.sub_after_direct, Direct.memcpy_after_direct))
    check("direct.good is persisted after 100 direct frames and direct.try cleared",
          "direct.good" in data_files() and "direct.try" not in data_files(), data_files())
    check("OMX never overwrites a direct buffer still on screen", not Direct.overwrite_errors, Direct.overwrite_errors)
    check("driver display cluster mirrors cleanly from direct OMX buffers",
          props.get("cluster") == 2 and len(Cluster.writes) >= 2, (props.get("cluster"), len(Cluster.writes)))
    place(3)
    check("Home cleanly releases EGLImages before freeing OMX buffers",
          until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000) and
          Decoder.freed == 1 and not Direct.images,
          (props, Decoder.freed, Direct.images))
    place(4)
    live()
    before_draws = Direct.direct_draws
    advance(1500)
    check("reopening re-engages direct mode without re-creating direct.try",
          Direct.direct_draws > before_draws + 50 and "direct.try" not in data_files() and "direct.good" in data_files(),
          (Direct.direct_draws - before_draws, data_files()))
    Car.menu(0)
    advance(800)
    Car.menu(3)
    advance(1500)
    check("camera takeover and return keeps direct zero-copy healthy",
          props.get("live") == 2 and not Direct.overwrite_errors, (props, Direct.overwrite_errors))
    host_quit()
    advance(5000)
    check("clean exit destroys all EGLImages and keeps direct.good",
          exit_state.get("rc") == 0 and not Direct.images and "direct.good" in data_files() and "direct.try" not in data_files(),
          (exit_state, Direct.images, data_files()))


def direct_rgba():
    connected()
    live()
    advance(2500)
    check("FBO self-test falls back from bgra to rgba byte order and activates direct mode",
          Direct.direct_draws > 100 and Direct.sub_after_direct == 0 and
          "direct.good" in os.listdir(real(HOME + "data")),
          (Direct.direct_draws, Direct.sub_after_direct, os.listdir(real(HOME + "data"))))


def direct_bad_pixels():
    connected()
    live()
    advance(2000)
    files_now = set(os.listdir(real(HOME + "data")))
    check("FBO self-test rejects corrupted EGLImage output and falls back to glTexSubImage2D",
          Direct.direct_draws == 0 and not Direct.images and drawn["n"] > 80 and
          "direct.bad" in files_now and "direct.try" not in files_now,
          (Direct.direct_draws, Direct.images, drawn["n"], files_now))


def direct_few_bufs():
    connected()
    live()
    advance(2000)
    check("OMX rejecting extra output buffers falls back cleanly to glTexSubImage2D",
          Decoder.ports[1][4] == 6 and Direct.direct_draws == 0 and drawn["n"] > 80,
          (Decoder.ports[1][4], Direct.direct_draws, drawn["n"]))


def direct_open_fail():
    connected()
    live()
    advance(2000)
    check("OMX failing open with extra buffers retries cleanly with stock buffer count",
          Decoder.ports[1][4] == 6 and Decoder.freed == 1 and Direct.direct_draws == 0 and drawn["n"] > 80,
          (Decoder.ports[1][4], Decoder.freed, Direct.direct_draws, drawn["n"]))


def direct_crash_once():
    put(HOME + "data\\direct.try", b"1")
    connected()
    live()
    advance(1500)
    files_now = set(os.listdir(real(HOME + "data")))
    check("prior direct crash skips direct mode once and writes direct.try2",
          Direct.direct_draws == 0 and Decoder.ports[1][4] == 6 and
          "direct.try2" in files_now and "direct.try" not in files_now and "direct.bad" not in files_now,
          (Direct.direct_draws, Decoder.ports[1][4], files_now))


def direct_crash_twice():
    put(HOME + "data\\direct.try", b"1")
    put(HOME + "data\\direct.try2", b"1")
    connected()
    live()
    advance(1500)
    files_now = set(os.listdir(real(HOME + "data")))
    check("two direct crashes latch direct.bad permanently",
          Direct.direct_draws == 0 and Decoder.ports[1][4] == 6 and
          "direct.bad" in files_now and "direct.try" not in files_now and "direct.try2" not in files_now,
          (Direct.direct_draws, Decoder.ports[1][4], files_now))


def direct_small():
    connected(first_size=False)
    live((10, 56 + 188, 748, 480))
    advance(1500)
    check("direct zero-copy works for stock 748x480 stream",
          Direct.direct_draws > 50 and Direct.sub_after_direct == 0 and not Direct.overwrite_errors,
          (Direct.direct_draws, Direct.sub_after_direct, Direct.overwrite_errors))
    Car.unplug()
    advance(1200)
    Car.connect()
    live((10, 56, 748, 856))
    before_draws = Direct.direct_draws
    advance(1500)
    check("reconnecting at 748x856 releases old EGLImages and re-activates direct mode",
          Direct.direct_draws > before_draws + 50 and not Direct.overwrite_errors,
          (Direct.direct_draws - before_draws, Direct.overwrite_errors))


def direct_cluster_modes():
    connected()
    live()
    advance(2000)
    check("direct zero-copy active before exercising cluster modes", Direct.direct_draws > 80, Direct.direct_draws)
    for mode in (0, 1, 2, 3):
        before_writes = len(Cluster.writes)
        press(5, mode)
        check(f"cluster mode {mode} renders cleanly from direct OMX buffer",
              until(lambda: len(Cluster.writes) > before_writes, 1000) and not Direct.overwrite_errors,
              (mode, len(Cluster.writes) - before_writes, Direct.overwrite_errors))


def refused():
    start()
    place(4)
    advance(600)
    check("nothing can be written: said, and nothing more is tried", now_is("car", "size") == (-1, 0), props)
    Car.connect()
    advance(700)
    press(2, 1)
    advance(3000)
    check("not by Show CarPlay either", not Car.says and props["live"] == 0)


print("----", STORY)
globals()[STORY]()
broken = [hex(a) for a, n in sizes.items() if bytes(uc.mem_read(a + n, 16)) != b"\xA5" * 16]
check("no write behind a block of memory", not broken, broken)
if VERBOSE:
    print("state", props, "calls", Car.says, "memory writes", len(Car.written))
sys.exit(1 if fails else 0)
