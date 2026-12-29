"""Measure requested video storage at the ARM emulator's API boundary."""
import json
from collections import Counter


class AllocationProfile:
    def __init__(self):
        self.live = {}
        self.created = Counter()
        self.peak = 0
        self.peak_by_kind = Counter()
        self.fail_local = None

    @staticmethod
    def local_kind(size):
        # Distinct request sizes for the 748 x 856 synthetic stream.
        if size == 0x70800 + 8192:
            return "ring"
        if size == 748 * 16 * 4:
            return "readback"
        if size and size % 65536 == 0:
            return "queue"
        return "other"

    def reject_local(self, size):
        if self.fail_local != self.local_kind(size):
            return False
        self.fail_local = None
        return True

    def counts(self):
        return Counter(kind for kind, _ in self.live)

    def sizes(self):
        size = Counter()
        for (kind, _), n in self.live.items():
            size[kind] += n
        return size

    def add(self, kind, handle, size=0):
        key = (kind, handle)
        assert handle and key not in self.live, key
        self.live[key] = size
        self.created[kind] += 1
        self.peak = max(self.peak, sum(self.live.values()))
        if size:
            self.peak_by_kind[kind] = max(self.peak_by_kind[kind], self.sizes()[kind])

    def invalidate(self):
        # The lost context owns GL storage. EGL resources still need explicit destruction.
        self.live = {k: v for k, v in self.live.items() if k[0] not in ("vbo", "texture")}

    def record(self, name, result, arg, read, drawn):
        if name == "LocalAlloc" and result:
            self.add(self.local_kind(arg(1)), result, arg(1))
        elif name == "LocalFree":
            key, = [k for k in self.live if k[0] in ("ring", "readback", "queue", "other") and k[1] == arg(0)]
            del self.live[key]
        elif name == "omx.allocate" and not result:
            self.add(("input", "output")[arg(2)], read(arg(1)), arg(4))
        elif name == "omx.free" and not result:
            del self.live[("input", "output")[arg(1)], arg(2)]
        elif name == "NGFX_CreatePixmapSurface" and result:
            self.add("mirror", result, arg(0) * arg(1) * 4)
        elif name == "NGFX_DeletePixmapSurface" and result:
            del self.live["mirror", arg(0)]
        elif name == "glBufferData":
            self.add("vbo", drawn["abuf"], arg(1))
        elif name == "glDeleteBuffers":
            del self.live["vbo", read(arg(1))]
        elif name == "glTexImage2D":
            assert arg(6) == 0x1908  # RGBA probe
            self.add("texture", drawn["bind"], arg(3) * arg(4) * 4)
        elif name == "glDeleteTextures":
            for i in range(arg(0)):
                self.live.pop(("texture", read(arg(1) + 4 * i)), None)
        elif name == "eglCreateImageKHR" and result:
            self.add("image", result)  # Imports existing OMX storage.
        elif name == "eglDestroyImageKHR" and result:
            del self.live["image", arg(1)]
        elif name == "eglCreateSyncKHR" and result:
            self.add("fence", result)
        elif name == "eglDestroySyncKHR" and result:
            del self.live["fence", arg(1)]

    def report(self, session, phase):
        count = self.counts()
        size = self.sizes()
        print("allocations", session, phase, json.dumps(dict(
            created=self.created, live=count, bytes=size,
            live_bytes=sum(size.values()), peak_bytes=self.peak, peak_by_kind=self.peak_by_kind), sort_keys=True))
        self.peak = sum(size.values())
        self.peak_by_kind = size
        self.created.clear()
        return count
