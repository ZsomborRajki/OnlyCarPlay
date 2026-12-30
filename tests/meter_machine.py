import re
import struct
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_MODE_THUMB
from unicorn.arm_const import *

OUT = Path(__file__).resolve().parents[1] / "build" / "iplayview"
HOME = "\\HDD3\\Qt\\0x000000E5\\"
STUBS, HEAP, STACKS, STACK, SHARED, BACK = 0x70000000, 0x20000000, 0x60000000, 0x100000, 0x58000000, 0x700FFF00
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
NEVER = float("inf")
CALL_MS, INSTRUCTION_MS = 0.004, 1e-6


def load(path):
    data = Path(path).read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    opt = pe + 24
    image = bytearray((struct.unpack_from("<I", data, opt + 56)[0] + 0xFFF) & ~0xFFF)
    for i in range(struct.unpack_from("<H", data, pe + 6)[0]):
        size, at, stored, offset = struct.unpack_from("<4I", data, opt + struct.unpack_from("<H", data, pe + 20)[0] + 40 * i + 8)
        image[at:at + min(size, stored)] = data[offset:offset + min(size, stored)]
    entry, base, imports = (struct.unpack_from("<I", data, opt + k)[0] for k in (16, 28, 104))
    return image, base, entry, imports


class Thread:
    def __init__(self, fn, value, place):
        self.pc, self.id, self.priority, self.wake, self.waits, self.spent = fn, 0x7001 + place, 251, 0, None, 0.0
        self.stopped, self.done, self.context = False, False, None
        self.regs = dict(zip(R, (value, 0, value, 0))) | {UC_ARM_REG_SP: STACKS + STACK * (place + 1) - 64, UC_ARM_REG_LR: BACK | 1}


class Meter:
    def __init__(self, unit, files=None, missing=(), exe=OUT / "meter" / "Meter.exe"):
        self.unit, self.files, self.missing = unit, {} if files is None else files, set(missing)
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A15)
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
        uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        image, self.base, entry, imports = load(exe)
        for at, size in ((HEAP, 0x100000), (STUBS, 0x100000), (STACKS, 8 * STACK), (SHARED, 0x100000), (self.base, len(image))):
            uc.mem_map(at, size)
        uc.mem_write(self.base, bytes(image))
        self.names, self.by_name, self.handles, self.next_handle = [], {}, {}, 0x40
        self.threads, self.current, self.suspended, self.last_error = [], None, None, 0
        self.calls, self.written, self.ended, self.quit, self.views, self.qt = 0, [], None, False, {}, 0
        at = self.base + imports
        while self.u32(at + 12):
            names, slots, k = self.base + (self.u32(at) or self.u32(at + 16)), self.base + self.u32(at + 16), 0
            while self.u32(names + 4 * k):
                self.w32(slots + 4 * k, self.stub(self.text(self.base + self.u32(names + 4 * k) + 2)))
                k += 1
            at += 20
        uc.hook_add(UC_HOOK_CODE, self.on_call, begin=STUBS, end=STUBS + 0xFFFFF)
        uc.hook_add(UC_HOOK_BLOCK, self.on_block, begin=self.base, end=self.base + len(image) - 1)
        uc.mem_write(HEAP, '0x00000004 0x000000E5 "" ""\0'.encode("utf-16le"))
        self.threads.append(Thread(self.base + entry, HEAP, 0))

    def u32(self, at): return struct.unpack("<I", self.uc.mem_read(at, 4))[0]
    def w32(self, at, *v): self.uc.mem_write(at, struct.pack("<%dI" % len(v), *[x & 0xFFFFFFFF for x in v]))
    def put(self, at, text): self.uc.mem_write(at, text.encode("utf-16le") + b"\0\0")

    def text(self, at):
        out = b""
        while b"\0" not in out:
            out += bytes(self.uc.mem_read(at + len(out), 8))
        return out[:out.index(b"\0")].decode("latin-1")

    def wide(self, at):
        out = ""
        while (c := struct.unpack("<H", self.uc.mem_read(at + 2 * len(out), 2))[0]):
            out += chr(c)
        return out

    def stub(self, name):
        if name not in self.by_name:
            self.by_name[name] = STUBS + 4 * len(self.names)
            self.uc.mem_write(self.by_name[name], b"\x70\x47\x00\xbf")
            self.names.append(name)
        return self.by_name[name] | 1

    def handle(self, what):
        self.next_handle += 4
        self.handles[self.next_handle] = what
        return self.next_handle

    def arg(self, i):
        return self.uc.reg_read(R[i]) if i < 4 else self.u32(self.uc.reg_read(UC_ARM_REG_SP) + 4 * (i - 4))

    def on_block(self, _uc, _at, size, _):
        self.current.spent += size / 3 * INSTRUCTION_MS

    def pause(self, until, on=None):
        self.current.wake, self.current.waits, self.current.stopped = until, on, True
        self.uc.emu_stop()

    def on_call(self, _uc, at, _size, _):
        name = self.names[(at - STUBS) // 4]
        self.calls += 1
        self.current.spent += CALL_MS
        if self.suspended:
            assert name in ("GetThreadContext", "ResumeThread"), f"{name} while a thread is stopped"
        found = getattr(self, "do_" + re.sub(r"\W+", "_", name), None)
        assert found, "the meter calls " + name
        result = found(*[self.arg(i) for i in range(found.__code__.co_argcount - 1)])
        self.uc.reg_write(R[0], int(result or 0) & 0xFFFFFFFF)

    def ready(self, t):
        return not t.done and (t.wake <= self.unit.now or bool(t.waits and t.waits()))

    def wakes(self):
        return min([t.wake for t in self.threads if not t.done], default=NEVER)

    def step(self):
        while any([self.run(t) for t in list(self.threads) if self.ready(t)]):
            pass

    def run(self, t):
        uc, signalled = self.uc, bool(t.waits and t.waits(True))
        if t.context:
            uc.context_restore(t.context)
            uc.reg_write(R[0], 0 if signalled else 0x102)
        else:
            for r, v in t.regs.items():
                uc.reg_write(r, v)
        self.current, t.stopped, t.waits = t, False, None
        for at, look in self.views.items():
            uc.mem_write(at, bytes(look()))
        uc.emu_start(t.pc, BACK)
        if t.stopped:
            t.pc, t.context = uc.reg_read(UC_ARM_REG_LR), uc.context_save()
            return True
        assert not self.suspended
        t.done = True
        if t is self.threads[0]:
            self.ended = uc.reg_read(R[0])
            for other in self.threads:
                other.done = True
        return True

    def do_LoadLibraryW(self, name): return self.handle(("dll", self.wide(name)))
    def do_GetProcAddressW(self, _dll, name): return 0 if self.wide(name) in self.missing else self.stub(self.wide(name))
    def do_GetTickCount(self): return int(self.unit.now)
    def do_GetLastError(self): return self.last_error
    def do_InitializeCriticalSection(self): return 0
    def do_EnterCriticalSection(self): return 0
    def do_LeaveCriticalSection(self): return 0
    def do_CreateDirectoryW(self, _path): return 1
    def do_CreateEventW(self): return self.handle({"set": False})
    def do_Sleep(self, ms): self.pause(self.unit.now + max(ms, .01))
    def do_CeGetTotalProcessors(self): return 2
    def do_CloseToolhelp32Snapshot(self, h): return bool(self.handles.pop(h))

    def do_GetModuleFileNameW(self, _module, to, _n):
        self.put(to, HOME + "app\\Meter.exe")
        return len(HOME + "app\\Meter.exe")

    def do_wsprintfW(self, to, form):
        values = iter([self.arg(i) for i in range(2, 6)])
        text = re.sub(r"%(0\d)?([sd])", lambda m: self.wide(next(values)) if m[2] == "s" else ("%" + (m[1] or "") + "d") % next(values), self.wide(form))
        self.put(to, text)
        return len(text)

    def do_CloseHandle(self, h):
        what = self.handles.pop(h)
        if isinstance(what, dict) and "path" in what and what["mode"] == "w":
            self.written.append(what["path"])
        return 1

    def do_CreateFileW(self, path, access, _share, _security, how):
        path = self.wide(path)
        if access & 0x40000000:
            assert re.fullmatch(re.escape(HOME) + r"data\\meter(\.txt|\.try|\.sample)|\\UH\d+\\iPlayView-meter(-before)?\.txt", path), "it writes " + path
            assert how == 2
            if not self.unit.may_write(path):
                return -1
            self.files[path] = b""
            return self.handle({"path": path, "mode": "w"})
        return self.handle({"path": path, "mode": "r"}) if path in self.files else -1

    def do_ReadFile(self, h, to, room, got):
        data = self.files[self.handles[h]["path"]][:room]
        self.uc.mem_write(to, data)
        self.w32(got, len(data))
        return 1

    def do_WriteFile(self, h, data, n, put):
        path = self.handles[h]["path"]
        if not self.unit.may_write(path):
            return 0
        self.files[path] = bytes(self.uc.mem_read(data, n))
        self.w32(put, n)
        return 1

    def do_FlushFileBuffers(self, h): return self.unit.may_write(self.handles[h]["path"])
    def do_GetFileAttributesW(self, path): return 0x80 if self.wide(path) in self.files else -1
    def do_DeleteFileW(self, path): return self.files.pop(self.wide(path), None) is not None

    def do_MoveFileW(self, old, new):
        assert self.wide(new) not in self.files
        self.files[self.wide(new)] = self.files.pop(self.wide(old))
        return 1

    def find(self, to, left):
        if not left:
            return 0
        name, folder = left.pop(0)
        self.uc.mem_write(to, b"\0" * 560)
        self.w32(to, 0x10 if folder else 0x80)
        self.put(to + 40, name)
        return 1

    def do_FindFirstFileW(self, pattern, to):
        assert self.wide(pattern) == "\\UH*"
        left = [("UHx", True), ("UH7", False)] + [(s, True) for s in self.unit.sticks]
        self.find(to, left)
        return self.handle(left)

    def do_FindNextFileW(self, h, to): return self.find(to, self.handles[h])
    def do_FindClose(self, h): return bool(self.handles.pop(h) is not None)

    def do_EventModify(self, h, how):
        assert how == 3
        self.handles[h]["set"] = True
        return 1

    def do_WaitForSingleObject(self, h, ms):
        event = self.handles[h]

        def ready(take=False):
            was = event["set"]
            if take:
                event["set"] = False
            return was
        self.pause(self.unit.now + ms, ready)

    def do_CreateThread(self, _security, stack, fn, value, flags, id_):
        assert (stack, flags) == (65536, 0x10000)
        t = Thread(fn, value, len(self.threads))
        self.threads.append(t)
        self.w32(id_, t.id)
        return self.handle(t)

    def do_CeSetThreadPriority(self, h, priority):
        (self.current if h == 65 else self.handles[h]).priority = priority
        return 1

    def do_GetLocalTime(self, to):
        ms = int(self.unit.now + self.unit.clock)
        self.uc.mem_write(to, struct.pack("<8H", 2030, 1, 0, 2, ms // 3600000 % 24, ms // 60000 % 60, ms // 1000 % 60, ms % 1000))

    def do_GlobalMemoryStatus(self, at):
        assert self.u32(at) == 32
        self.w32(at + 8, 1 << 30, 800 << 20)

    def do_CeGetIdleTimeEx(self, core, to):
        if core > 2:
            return 0
        self.w32(to, int(self.unit.now * (0.7 if core == 1 else 0.5)))
        return 1

    def programs(self):
        own = (0x701, "Meter.exe", [(t.id, t.priority, t.spent) for t in self.threads if not t.done])
        return self.unit.programs() + [own]

    def do_CreateToolhelp32Snapshot(self, flags, pid):
        kind = flags & ~0x40000000
        assert flags >> 30 == 1 and kind in (2, 6, 8)
        programs = self.programs()
        return self.handle({
            "Process": [(p, n) for p, n, _ in programs],
            "Thread": [(id_, p, priority) for p, _, threads in programs for id_, priority, _ in threads],
            "Module": self.unit.modules(pid) if kind == 8 else [],
        })

    def listed(self, h, kind, to, size):
        assert self.u32(to) == size
        left = self.handles[h][kind]
        return left.pop(0) if left else None

    def do_Process32First(self, h, to):
        p = self.listed(h, "Process", to, 564)
        if not p:
            return 0
        self.w32(to + 8, p[0])
        self.put(to + 36, p[1])
        return 1

    do_Process32Next = do_Process32First

    def do_Thread32First(self, h, to):
        t = self.listed(h, "Thread", to, 36)
        if not t:
            return 0
        self.w32(to + 8, *t)
        return 1

    do_Thread32Next = do_Thread32First

    def do_Module32First(self, h, to):
        m = self.listed(h, "Module", to, 1076)
        if not m:
            return 0
        self.w32(to + 20, *m[:2])
        self.put(to + 32, m[2])
        return 1

    do_Module32Next = do_Module32First

    def do_OpenProcess(self, _access, inherit, pid):
        assert not inherit
        return self.handle(("process", pid)) if any(p == pid for p, _, _ in self.programs()) else 0

    def do_ReadProcessMemory(self, h, at, to, n, got):
        data = self.unit.read(self.handles[h][1], at, n)
        if data is None:
            return 0
        self.uc.mem_write(to, bytes(data))
        self.w32(got, n)
        return 1

    def do_VirtualQueryEx(self, h, at, to, size):
        assert size == 28 and self.handles[h][0] == "process"
        regions = [(0x10000, 0x90000, 0x1000), (0xA0000, 0xF60000, 0x10000), (0x1000000, 0x2000000, 0x1000)]
        found = next((r for r in regions if r[0] <= at < r[0] + r[1]), None)
        if not found:
            return 0
        self.w32(to, found[0], found[0], 4, found[1], found[2], 4, 0x20000)
        return 28

    def do_OpenThread(self, _access, inherit, id_):
        assert not inherit
        return self.handle(("thread", id_)) if any(id_ == t for _, _, threads in self.programs() for t, _, _ in threads) else 0

    def do_GetThreadTimes(self, h, *_):
        id_ = self.handles[h][1]
        spent = next((s for _, _, threads in self.programs() for t, _, s in threads if t == id_), None)
        if spent is None:
            return 0
        for i, v in enumerate((0, 0, int(spent * 2500), int(spent * 7500))):
            self.uc.mem_write(self.arg(1 + i), struct.pack("<Q", v))
        return 1

    def do_SuspendThread(self, h):
        assert not self.suspended
        self.suspended = h
        return 0

    def do_GetThreadContext(self, h, to):
        assert self.suspended == h and self.u32(to) == 0x43 and not to & 7
        pc, lr = self.unit.where(self.handles[h][1])
        self.w32(to + 60, lr, pc)
        return 1

    def do_ResumeThread(self, h):
        assert self.suspended == h
        self.suspended = None
        return 1

    def do_CreateFileMappingW(self, file, _security, protection, _high, size, name):
        assert (file, protection, size) == (0xFFFFFFFF, 4, 0x100)
        name = self.wide(name)
        self.last_error = 183 if name in self.unit.shared else 0
        return self.handle(("map", name))

    def do_MapViewOfFile(self, h, access):
        assert access == 4, "it may only look at what the car's programs share"
        name = self.handles[h][1]
        at = SHARED + 0x10000 * list(self.unit.shared).index(name)
        self.views[at] = self.unit.shared[name]
        self.uc.mem_write(at, bytes(self.views[at]()))
        return at

    def do_UnmapViewOfFile(self, at): return bool(self.views.pop(at))

    def do__0QCoreApplication_QAA_AAHPAPADH_Z(self, app, argc, argv, version):
        assert version == 0x050100 and self.u32(argc) == 5
        assert self.text(self.u32(argv + 8)) == "0x000000E5" and self.text(self.u32(argv)).endswith("\\Meter.exe")
        self.qt = 1
        return app

    def do__exec_QCoreApplication_SAHXZ(self):
        self.qt = 2
        self.pause(NEVER, lambda _take=False: self.quit)
