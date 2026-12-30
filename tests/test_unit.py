#!/usr/bin/env python3
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from frame_trace import FrameTrace

OUT = Path(__file__).resolve().parents[1] / "build" / "iplayview"

STORIES = [
    "boot_wait", "full_rate",
    "boot_phone", "boot_during", "boot_empty", "boot_unplug", "boot_rival", "boot_replaced",
    "boot_camera", "boot_call", "boot_worker_failed", "boot_touch_failed", "boot_probe_failed",
    "usb_hidden", "usb_tile", "usb_staged", "usb_silent", "usb_denied", "usb_home", "usb_cancel",
    "usb_connecting_tile", "usb_brief_tile", "usb_grant_stop_during_will",
    "usb_connecting_home", "usb_manual", "usb_preconnected",
    "usb_resize", "usb_split_grant", "usb_grant_unplug", "usb_split_unplug", "usb_expired_grant",
    "usb_grant_tile", "usb_grant_cancel", "usb_grant_reconnect",
    "usb_camera", "usb_call", "usb_popup", "usb_unplug", "usb_other", "usb_live", "usb_timeout",
    "usb_early_hide", "usb_idle_hide", "usb_slow_native", "usb_slow_video", "usb_early_unplug",
    "usb_brief_live", "usb_brief_silent", "usb_brief_cancel", "usb_established",
    "usb_brief_staged", "usb_brief_partial", "usb_brief_delayed", "usb_brief_home",
    "usb_black", "usb_black_tile", "usb_black_cancel", "usb_black_stale", "usb_black_stopped",
    "usb_black_silent_stale", "usb_black_partial_stale",
    "usb7_wired", "usb7_wired_shutdown", "usb7_black", "usb7_stale", "usb7_dongle", "usb7_dongle_shutdown",
    "usb7_native_will", "usb7_native_resume", "usb7_prepare_will", "usb7_prepare_resume",
    "usb7_grant_home", "usb7_grant_hidden", "usb7_grant_cancel", "usb7_split_grant",
    "usb7_drain_unplug", "usb7_drain_stop", "usb7_drain_repeat", "usb7_drain_owner", "usb7_split_owner",
    "usb7_dongle_late", "usb7_dongle_expired", "usb7_dongle_cancel", "usb7_dongle_established",
    "usb7_dongle_silent", "usb7_owner_car", "usb7_owner_call", "usb7_owner_lent", "usb7_owner_late", "usb7_owner_screen",
    "usb7_held_home", "usb7_held_hidden", "usb7_held_cancel", "usb7_held_unplug", "usb7_held_camera",
    "usb7_held_call", "usb7_held_stopped", "usb7_held_owner", "usb7_held_timeout", "usb7_held_guard",
    "usb7_wired_input", "usb_retry_no_key",
    "usb7_held_input", "usb7_held_client", "usb7_held_settings", "usb7_held_told", "usb7_held_session",
    "usb7_held_gl", "usb7_held_transition", "usb7_held_screen",
    "usb_retry_replay", "usb_retry_silent_grant", "usb_retry_current", "usb_retry_wrapped", "usb_retry_loading",
    "usb7_held_deadline", "usb7_held_split", "usb7_held_recheck", "usb7_held_repeat",
    "usb7_home", "usb7_camera", "usb7_call", "usb7_unplug", "usb7_cancel", "usb7_other", "usb7_established",
    "usb_hold", "usb_hold_slow", "usb_hold_lag", "usb_hold_stuck", "usb_hold_session", "usb_hold_repeat",
    "usb_hold_will", "usb_hold_home", "usb_hold_silent", "usb_hold_hidden", "usb_hold_camera", "usb_hold_call",
    "usb_hold_cancel", "usb_hold_unplug", "usb_hold_expired", "usb_hold_owner", "usb_hold_page", "usb_hold_empty",
    "usb_hold_key", "usb_hold_cursor", "usb_hold_sustained", "usb_hold_recheck", "usb_hold_recheck_expired",
    "usb_hold_early_home", "usb_hold_early_call", "usb_hold_early_camera", "usb_hold_early_7",
    "usb_settle", "usb_settle_stage", "usb_settle_input", "usb_settle_preconnected",
    "usb_settle_home", "usb_settle_cancel", "usb_settle_camera", "usb_settle_call", "usb_settle_unplug", "usb_settle_lent",
    "usb_retry", "usb_retry_lag", "usb_retry_repeat", "usb_retry_native", "usb_retry_silent", "usb_retry_released",
    "usb_retry_delayed", "usb_retry_short_silent", "usb_retry_short_resume", "usb_retry_short_grant", "usb_retry_early", "usb_retry_recent", "usb_retry_extra",
    "usb_retry_home", "usb_retry_cancel", "usb_retry_camera", "usb_retry_call", "usb_retry_unplug",
    "usb_retry_will", "usb_retry_hidden", "usb_retry_partial", "usb_retry_owner", "usb_retry_rival",
    "usb_retry_identity", "usb_retry_pending", "usb_retry_menu", "usb_retry_stock", "usb_retry_long",
    "usb_retry_adopt", "usb_retry_stale", "usb_retry_empty",
    "usb_retry_bounce_exit", "usb_retry_bounce_stock", "usb_retry_bounce_grant", "usb_retry_bounce_resume",
    "usb_retry_bounce_home", "usb_retry_bounce_cancel", "usb_retry_bounce_camera", "usb_retry_bounce_call",
    "usb_retry_bounce_unplug", "usb_retry_bounce_rival", "usb_retry_bounce_session", "usb_retry_bounce_expired",
    "usb_retry_bounce_owner", "usb_retry_bounce_will", "usb_retry_bounce_late", "usb_retry_bounce_early",
    "usb_retry_bounce_hidden_identity", "usb_retry_bounce_cursor_race",
    "usb_retry_race_owner", "usb_retry_race_screen", "usb_retry_race_input", "usb_retry_race_menu",
    "usb_retry_ipc_owner", "usb_retry_ipc_screen", "usb_retry_ipc_input", "usb_retry_ipc_menu",
    "usb_grant_call", "usb_grant_camera", "usb_grant_media", "usb_grant_other", "usb_grant_stopped",
    "usb_expired_staged", "usb_cancelled_staged", "usb_grant_transition",
    "allocations", "allocations8", "allocation_failures", "allocation_recovery",
    "autolaunch_late_grant", "autolaunch_no_swap", "autolaunch_late_swap", "autolaunch_lost_context",
    "autolaunch_stale_swap", "autolaunch_stale_render", "autolaunch_no_sync", "autolaunch_geometry_churn",
    "autolaunch_retry", "autolaunch_reopen_after_did", "manual_full_retry",
    "autolaunch_silent_hide", "autolaunch_slow_transition", "autolaunch_slow_expand", "manual_try_again_retry",
    "autolaunch", "autolaunch_full", "autolaunch_reopen", "autolaunch_expand", "autolaunch_timeout",
    "show", "audio", "loan", "collapse", "small", "menu", "jam", "silent", "nothing",
    "gone", "stale", "other", "closed", "refused", "back", "busy", "leave", "own",
    "touchorder",
    "touchhistory",
    "faster", "clock", "swipes", "broken", "early", "again", "layout", "cancel",
    "blocked", "badsize", "noivi", "noqml", "nogl", "nomarker", "nocommand", "noguard",
    "nosettings", "restorefail", "remove", "touchfail", "touchrestore", "handoff",
    "lostexit", "idleloss", "replaced", "exitwaiting", "quietcamera", "unaccepted", "noshader",
    "pendingcancel", "pendinghome", "pendingexit", "pendingfactory", "pendingcamera", "pendingcall", "pendinginput", "pendingtimeout",
    "pendingresetinput", "pendingresetread", "pendingresetinputunplug", "pendingresetgap",
    "pendingreset", "pendingresetunplug", "steadyreleased", "steadychanged", "steadystream",
    "pendingoverlap", "pendingexhausted", "steadyprevious",
    "pendingdeadline", "pendingprevious", "pendingecho", "pendingrace", "pendingqueue", "pendinggap",
    "cameratake", "cameragive", "cancelrace", "unplugthread", "abandoned", "slowexit",
    "steadypoll", "camerapollhidden", "camerapolltile", "camerapollsize",
    "camerapollmedia", "camerapollother",
    "guardretry", "cameratouch",
    "readcovered", "readidle", "readfinish", "readstatus", "readclientrace", "readthreadrace",
    "readsettingsrace", "readtoldrace", "readownerrace",
    "readnewclient", "readlateclient", "readcamerarace", "readcallrace", "readfinishgeometry", "readfinishverify",
    "readcamerasize", "readcameratouch", "readcamerasizeguard", "readcamerasyncguard", "readcameratouchguard",
    "readpopuprace", "readpopupsize", "readpopuptouch", "readcalltouch", "readcameraenable",
    "readinputenable", "readthreadenable", "readstatusenable", "readenable", "readrecoverenable",
    "readthreadsize", "readthreadplace", "readinputplace", "readownerenable",
    "inactivewait", "waitingpoll", "waitingconnect",
    "livecheck", "readstill", "readresize", "readowner", "readglobals", "readsize", "readthread",
    "readcamera", "readtake", "readchanged", "readprocess", "readinput", "readscreen", "readsession", "readverify",
    "popuprelease", "camerarelease", "unknownrelease", "pausedstop", "pendingpopup",
    "lingeringowner", "lingeringstream", "streamread", "statuswrite",
    "ownerstop", "ownerstopinput", "ownerstopscreen", "ownerstopsession", "ownerstopread", "ownerstoprenew",
    "ownerstopcamera", "ownerstopcall", "ownerstoppopup",
    "latecamera", "latehome", "queuedcamera", "queuedhome",
    "queuedhomereturn", "queuedaudioreturn",
    "camerahidden", "cameratile", "cameragrant", "cameralate", "cameradenied",
    "cameracancel", "cameraunplug", "callhidden", "cameraagain", "cameraother",
    "cameraquick", "camerakey", "cameraread", "camerabadlayout", "audioloan",
    "camerastill", "camerahome", "cameratwice", "cameraswitch", "camerasmall",
    "camerasilent", "cameraslowgrant", "cameraidle", "cameranewinput", "camerabounce",
    "missingtouch",
    "touchread", "lostthread", "unplugstop", "sessionread", "connectedthread", "newinput",
    "unplugmidstop", "unplugmidgrant", "unplugcluster", "swapinputrect", "swapthreadrect",
    "unpluginput", "unplugscreen", "unplugboth", "unplugprevious", "unplugpending",
    "unplugowner", "unplugstream", "unplugread", "unplugreplace", "unplugnewscreen", "unplugconnected",
    "frameburst", "framebounds", "frameresize", "frame_delay", "frame_delay8", "frame_schedule",
    "submitstop", "submitresize", "submitstuck",
    "inputstop", "inputresize", "retrystop", "retryresize", "inputstuck",
    "decoderretry", "pictureretry", "eventretry", "workretry", "omxretry",
    "refill", "refillhard", "refillsplit", "refillbare", "refillids", "refillexhaust", "refillpermanent", "refillstop", "refillresize",
    "clusterrestoreonce", "clusterrestorefails",
    "clusteridle", "clusterfallback",
    "slowdecoder", "combinedexit", "decodertimeout",
    "autolaunch_direct_hide",
    "starttimeout", "bufferfail", "handlefail", "deinitfail", "reopen", "redraw",
    "clustercamerastart",
    "clusterstaged", "clustermixed", "clusteruncached", "clusterquery", "clustershortmap", "clusterbadquery",
    "clustercadence", "clusteridentical",
    "clusterfresh", "clusterstatic", "clusterresize", "clustercommit", "clustercommitstop", "clustercommitstuck", "clustercommitlate", "clusterprecommit", "clusterblx",
    "clustercamerablx", "clustercovercommit",
    "cluster", "cluster8", "clusterrepair", "clusterheld",
    "backlog", "backlog_wrap", "backlog_splitcfg", "backlog_nokey", "backlog_boundary",
    "backlog_splitcfg_short", "backlog_recovery_trim", "backlog_recovery_scan",
    "splitcfg_reopen", "splitcfg_prefix", "backlog_repeated_sps",
    "backlog_splitcfg_multi_idr", "backlog_inline_cfg_trim", "backlog_configured_idrs",
    "clustercrop", "clustercropstock",
    "clusterunknown", "clusterdtdretry", "clusterdtdlimit",
    "slowrelease", "restart_tile",
    "lateuiimport", "fastersteady", "es2",
    "guardaud", "guardannex", "guardstock", "guardunknown", "guardshort",
    "guardzero", "guardoversize", "guardedge", "guard362", "guard363", "guard364", "guard368",
    "guardspslimit", "guardbadlimit", "guardnulshort", "guardnulsparse",
    "guardlimit", "guardoverlimit", "guardtail", "guardtailwrap", "guardbadannex", "guardbadshort",
    "popupshort", "popupwrap", "popupstop", "popupcamera", "popupunplug", "popupguard",
    "popupunread",
    "glhome", "glcamera",
    "glcontextwait", "glfirstdraw", "glfirstloss", "glrevalidate", "glreclaim", "usb_firstdraw", "glqueryloss",
    "glvertices", "glwarmup", "glwarmup_full", "glwarmup_retry", "glwarmup_loss", "glwarmup_cancel",
    "reorder_off", "reorder_open_fail", "reorder_stall_fallback", "reorder_unsupported",
    "reorder_partial", "reorder_partial_stuck",
    "unsorted_input_error", "reorder_short_output", "reorder_offset_output",
    "late_unsorted_executing", "config_only", "home_during_open_retry", "short_unsorted_stream",
    "build_0f5d5c05", "wrongplaces", "rival_mutex", "rival_process",
    "loss_drain", "loss_drain_failed", "rival_camera", "rival_popup", "rival_cluster", "rival_cluster_retry", "rival_cluster_stuck",
    "rival_late_grant", "rival_idle_camera", "rival_idle_restart", "rival_used_restart",
    "rival_poll_read", "rival_restore_read", "rival_stop_read", "rival_changed_pid", "rival_changed_input",
    "first_poll_loss", "rival_lookup", "rival_gone", "rival_activation", "rival_claim", "rival_live", "rival_restore",
    "connecting3", "lateword", "sametime", "callreturn",
    "wordzero", "wordnonzero", "wordunchanged", "wordcancel",
    "calltomedia", "calltoother", "calltooff", "calltocamera",
    "callmediaunread", "callmediafallback", "callmenulost", "callcamerafallback",
    "callownerknown", "callownerinput", "callownerscreen",
    "rival_reply", "rival_reply_pid", "rival_reply_owner", "rival_reply_session",
    "claimreadlost", "claimreadowner", "claimreadinput", "claimreadscreen", "claimreadunplug",
    "ownerbounce", "claimbounce", "claimmedia", "callloan", "wordcleanup", "wordinstall",
    "slowconnect", "wordread", "wordtimeout", "wordunplug", "wordretry", "wordblocked",
    "wordreplaced", "wordchanged", "wordstale", "callclaim", "ownerfirst", "ownerreturn", "callagain",
]

DIRECT_STORIES = [
    "direct", "direct_rgba", "direct_bad_pixels", "direct_few_bufs", "direct_open_fail",
    "direct_small", "direct_cluster_crop",
    "direct_no_sampler", "direct_no_finish", "direct_no_display", "direct_display_loss", "direct_context",
    "direct_ambiguous", "direct_ambiguous_timeout", "direct_probe_stripe",
    "direct_hidden", "direct_hidden_stalled", "direct_delayed_return",
    "direct_delayed_resize", "direct_stuck_return", "direct_delayed_swap", "direct_no_fence",
    "direct_probe_sync_failure", "direct_probe_wait_failure",
    "direct_probe_destroy_sync_once", "direct_probe_destroy_sync_stuck",
    "direct_sync_failure", "direct_delayed_release",
    "direct_probe_loss", "direct_import_loss", "direct_partial", "direct_partial_no_reorder",
    "direct_draw_failure", "direct_draw_host_error", "direct_no_egl", "direct_no_destroy", "direct_no_preservation",
    "direct_alloc_idle", "direct_alloc_pending", "direct_destroy_failure", "direct_teardown_host_error",
    "direct_import_failure",
]

STORIES.extend(DIRECT_STORIES)

DIAG_STORIES = [
    "diag_usb_poll",
    "diag_export",
    "diag_export_error", "diag_export_retry", "diag_export_handoff_retry",
    "diag_matched_runs",
    "diag_cluster8",
    "diag_superseded_vs_failures",
    "diag_covered_and_redraw",
    "diag_bounded_log",
    "diag_tick_fallback",
    "diag_qpc_non1mhz",
]

STORIES.extend(DIAG_STORIES)

MISSING_RENDERER = {
    "direct_no_sampler": "glBindSampler", "direct_no_finish": "glFinish", "direct_no_destroy": "eglDestroyImageKHR",
    "direct_no_fence": "eglCreateSyncKHR", "graphics_no_error": "glGetError",
    "graphics_no_target": "glEGLImageTargetTexture2DOES", "graphics_no_proc": "eglGetProcAddress",
}
QUERY_ERRORS = {
    "graphics_unit": 0x84E0, "graphics_sampler": 0x8919, "graphics_fbo": 0x8CAA,
    "graphics_buffer": 0x88EF, "graphics_pixel": 0x0CF5,
}
GRAPHICS_STORIES = [
    *QUERY_ERRORS, "graphics_fence_retry",
    "graphics_lost", "graphics_retry", "graphics_exhausted", "graphics_no_error", "graphics_no_target", "graphics_no_proc",
    "graphics", "graphics_partial", "graphics_link_failure", "graphics_bad_pixels", "graphics_incomplete", "graphics_error", "graphics_bounds", "graphics_no_context",
]
STORIES.extend(GRAPHICS_STORIES)

MARKER_STORIES = {
    "lateword", "slowconnect", "wordread", "wordtimeout", "wordunplug", "wordretry", "wordblocked",
    "wordreplaced", "wordchanged", "wordcleanup",
}

READ_ONLY_STORIES = {"wordzero", "wordnonzero", "wordunchanged", "wordcancel"}
marker = OUT / "connect-marker"
graphics_flag = OUT / "graphics-diag"
graphics_enabled = graphics_flag.exists() and graphics_flag.read_text() == "1"
diag_flag = OUT / "diag"
crop_flag = OUT / "crop-check"
crop_enabled = crop_flag.exists() and crop_flag.read_text() == "1"
direct_flag = OUT / "direct-bgra"
uncached_flag = OUT / "uncached-bgra"
uncached_bgra = uncached_flag.exists() and uncached_flag.read_text() == "1"
direct_bgra_enabled = direct_flag.exists() and direct_flag.read_text() == "1"
diag_enabled = diag_flag.exists() and diag_flag.read_text() == "1"
excluded = set(READ_ONLY_STORIES if marker.exists() and marker.read_text() == "1" else MARKER_STORIES)
if not graphics_enabled:
    excluded.update(GRAPHICS_STORIES)
else:
    GRAPHICS_STORIES.extend(s for s in MISSING_RENDERER if s not in GRAPHICS_STORIES)
if not diag_enabled:
    excluded.update(DIAG_STORIES)

INTERNAL_STORIES = {"clustercost", "speed", "speed8", "clusterheld_recover", "diag_build_nomirror"}

if len(sys.argv) < 2 or (sys.argv[1] not in STORIES and sys.argv[1] not in INTERNAL_STORIES):
    STORIES = [s for s in STORIES if s not in excluded]
    with ThreadPoolExecutor(min(len(STORIES), os.cpu_count() or 1)) as pool:
        flags = sys.argv[1:]
        done = list(pool.map(lambda s: subprocess.run([sys.executable, __file__, s] + flags, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT), STORIES))
    print("".join(d.stdout for d in done), end="")
    sys.exit("FAILED" if any(d.returncode for d in done) else 0)

from unicorn import Uc, UcError, UC_ARCH_ARM, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_THUMB
from unicorn.arm_const import *

STORY, VERBOSE = sys.argv[1], "-v" in sys.argv
if STORY in excluded:
    if STORY in GRAPHICS_STORIES:
        sys.exit(f"Rebuild with IPLAYVIEW_GRAPHICS_DIAG=1 to run {STORY}")
    if STORY in DIAG_STORIES:
        sys.exit(f"Rebuild with IPLAYVIEW_DIAG=1 to run {STORY}")
    sys.exit(f"Rebuild with IPLAYVIEW_CONNECT_MARKER={int(STORY in MARKER_STORIES)} to run {STORY}")
PKG = str(OUT / "pkg")
UNIT = os.environ.get("IPLAYVIEW_TEST_UNIT") or str(OUT / "test" / STORY)
HOME = "\\HDD3\\Qt\\0x000000E5\\"
EXE = "iPlayView.exe"
STUBS, HEAP, HEAP_SIZE, STACKS, STACK, BACK, SHARED = 0x70000000, 0x20000000, 0x08000000, 0x60000000, 0x100000, 0x700FFF00, 0x58000000
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
NEVER = float("inf")


def real(path): return os.path.join(UNIT, *[p for p in path.split("\\") if p])


def put(path, data=b""):
    os.makedirs(os.path.dirname(real(path)), exist_ok=True)
    open(real(path), "wb").write(data)


if not os.environ.get("IPLAYVIEW_TEST_KEEP"):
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
    work["wakes"] += 1
    if t is Cluster.worker and t.waits_for:
        Cluster.wakes += 1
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
                              freed=Decoder.freed, status=Car.get(Car.STATUS), queue=u32(Car.QUEUE + 16),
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
    t.pc = uc.reg_read(UC_ARM_REG_PC) | 1 if stop == "Retry" else uc.reg_read(UC_ARM_REG_LR)
    t.ctx = uc.context_save()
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
owned_mutexes = {}
owner_handoffs = []
process_scans = []
work = dict.fromkeys(("wakes", "calls", "gl", "written", "uploaded", "looks", "redraws", "code"), 0)
trace_timing = STORY in ("speed", "speed8", "frame_delay", "frame_delay8")
track_frames = trace_timing or STORY in ("frame_schedule", "backlog", "backlog_wrap", "backlog_splitcfg", "backlog_splitcfg_short", "backlog_nokey")
outputs, renders, flips = [], [], []
frame_trace = FrameTrace()
frame_trace.unit = 0x84C1
guard_fails = [1 if STORY == "guardretry" else 0]
camera_on_read = [False]
exiting, exit_state = 0, {}
activations = []
shows = []
did_reports = []
layout_events = []
touch_import_available = STORY != "missingtouch"
props, links, timers, drawn, updates, tiles = {}, {}, {}, {}, 0, []
layout = (0, 0, 0, 0, 0, 0, 0)
cluster_kind_reads = []
diag_writes = []
usb_scans = []
startup_faults = ["read", "create", "short", "append", "write"] if STORY == "diag_export_retry" else []
qpc_freq = 24_000_000 if STORY == "diag_qpc_non1mhz" else 1_000_000
qpc_fail_until = 0
running, free_mb = ["nk.exe", "QtArbiter.exe", "DiPO.exe", EXE], 2000
MAY_WRITE = re.compile(
    r"\\HDD3\\Qt\\0x000000E5\\data(?:\\(?:full-try|plain-try|plane\.(?:try|own|fix)|direct\.(?:try|try2|good|bad)"
    + (r"|diag\.txt|handoff(?:\.next)?\.txt|startup(?:\.prev)?\.txt" if diag_enabled else r"")
    + (r"|graphics\.txt" if graphics_enabled else r"")
    + r"))?"
    + (r"|\\UH[0-9]+\\iPlayView-graphics\.txt" if graphics_enabled and (STORY == "graphics" or STORY in MISSING_RENDERER) else r"")
    + (r"|\\UH[0-9]+\\iPlayView-performance\.txt" if diag_enabled and STORY.startswith("diag_export") else r""),
    re.I,
)


class Graphics:
    attempts = 0
    writes = []
    calls = Counter()
    failed_query = QUERY_ERRORS.get(STORY)
    vao = 42
    sampler = 0
    buffers = {0x88EB: 0, 0x88EC: 0}
    pixel = {0x0D02: 0, 0x0D03: 0, 0x0D04: 0, 0x0D05: 4, 0x0CF2: 0, 0x0CF3: 0, 0x0CF4: 0, 0x0CF5: 4}
    pattern = {}
    gl = "GL_OES_EGL_image GL_OES_EGL_image_external GL_EXT_discard_framebuffer"
    egl = "EGL_KHR_image_base EGL_KHR_image_pixmap"
    if STORY == "graphics_partial":
        gl = "GL_OES_EGL_image_external"
        egl = "NO_EGL_KHR_fence_sync"
    elif STORY == "graphics_bounds":
        gl = egl = "Z" * 14000
    elif STORY not in GRAPHICS_STORIES:
        gl = egl = ""
    strings = {
        0x1F00: "Vendor", 0x1F01: "Demo GPU", 0x1F02: "OpenGL ES 2.0" if STORY == "es2" else "OpenGL ES 3.0",
        0x1F03: gl, 0x8B8C: "OpenGL ES GLSL ES 3.00",
        0x3053: "EGL vendor", 0x3054: "1.4", 0x3055: egl, 0x308D: "OpenGL_ES",
    }


class Direct:
    no_display = STORY == "direct_no_display"
    next_id, next_tex, next_img, next_sync = 5, 11, 0xE6000001, 0xE7000001
    shader_order, prog_order, cur_prog = {}, {}, 0
    uniforms = {}
    caps = set()
    fbo, read_fbo, fbo_tex, fbo_prog = 0, 0, 0, 0
    images, textures, syncs = {}, {}, {}
    seen, direct_draws, frame_uploads, memcpy_after_direct = [], 0, 0, 0
    overwrite_errors = []
    pending_gpu = {}
    last_drawn_addr = None
    in_render = False
    ambiguous = STORY in ("direct_ambiguous", "direct_ambiguous_timeout")
    return_delay, returning = 0, None
    gpu_delay = 80
    withhold_swaps = 0
    delay_render_until = 0
    callback_delay = .03
    reads = 0
    imports = destroys = finishes = swap_seq = 0
    import_failure = False
    few_bufs = STORY == "direct_few_bufs"
    sync_failure = STORY == "direct_probe_sync_failure"
    wait_failure = STORY == "direct_probe_wait_failure"
    destroy_sync_failures = (1 if STORY == "direct_probe_destroy_sync_once"
                             else -1 if STORY == "direct_probe_destroy_sync_stuck" else 0)
    draw_failure = False
    gl_error = link_error = draw_errors = rejected_imports = context_losses = 0

    @classmethod
    def is_gpu_pending(cls, addr):
        entry = cls.pending_gpu.get(addr)
        if not entry:
            return False
        deadline, retire_swap = entry
        if retire_swap is not None and cls.swap_seq >= retire_swap:
            cls.pending_gpu.pop(addr, None)
            return False
        if now >= deadline:
            cls.pending_gpu.pop(addr, None)
            return False
        return True

    @classmethod
    def prune_gpu(cls):
        for addr in list(cls.pending_gpu):
            cls.is_gpu_pending(addr)

    @classmethod
    def create_sync(cls, dpy):
        assert cls.in_render and dpy == 0xE610
        assert arg(1) == 0x30F9 and arg(2) == 0
        snap = {}
        for addr, entry in list(cls.pending_gpu.items()):
            if cls.is_gpu_pending(addr):
                snap[addr] = entry
        handle = cls.next_sync
        cls.next_sync += 4
        cls.syncs[handle] = (dpy, snap)
        return handle

    @classmethod
    def is_sync_signaled(cls, handle):
        _dpy, snap = cls.syncs[handle]
        for addr, (deadline, retire_swap) in snap.items():
            if addr not in cls.pending_gpu:
                continue
            if retire_swap is not None and cls.swap_seq >= retire_swap:
                continue
            if now >= deadline:
                continue
            return False
        return True

    @classmethod
    def check_reusable(cls, addr):
        assert not cls.is_gpu_pending(addr), "output returned before GPU completion"

    @classmethod
    def check_freeable(cls, addr):
        assert not cls.is_gpu_pending(addr), "output freed before GPU completion"
        assert all(info[0] != addr for info in cls.images.values()), "output has a live EGLImage"
        assert all(info[0] != addr for info in cls.textures.values()), "output has a live texture sibling"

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
        assert cls.fbo == cls.read_fbo == 99 and not any(Graphics.buffers.values())
        assert list(Graphics.pixel.values()) == [0, 0, 0, 4] * 2
        synthetic = cls.fbo_tex in Graphics.pattern
        if synthetic:
            addr, stride, total_h = Graphics.pattern[cls.fbo_tex]
        else:
            cls.reads += 1
            addr, stride, total_h = cls.textures[cls.fbo_tex]
        rows = total_h * 2 // 3
        left, top, width, ch = cls.uniforms[cls.fbo_prog]
        start_row = top + 1 - h
        assert left == 0 and w == width and 0 <= start_row <= ch - h and ch <= rows
        raw = bytes(uc.mem_read(addr, stride * total_h))
        shader_ord = cls.prog_order[cls.fbo_prog]
        gpu_ord = "rgba" if synthetic or STORY in ("direct_rgba", "direct_ambiguous") else "bgra"
        same_ord = shader_ord == gpu_ord

        def byte(x, y):
            if STORY == "graphics_bad_pixels" or not synthetic and STORY == "direct_bad_pixels":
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
    kind = 1 if STORY in ("cluster8", "speed8", "frame_delay8", "diag_cluster8") else 2
    surfaces, buffers, reserved, writes, next_phys = {}, {}, set(), [], 0x82000000
    opened_dtd = False
    wakes = 0
    fail_event = False
    dtd_opens, dtd_open_failures = 0, 0
    fail_second_pixmap = False
    restore_failures = 0
    patterned = STORY in ("clustercrop", "clustercropstock", "clusterstaged", "clustermixed", "clusteruncached", "clusterquery")
    allocations, row_copies = {}, Counter()
    nocache = set()
    pause_flip = False
    paused = False
    delays, flips = [], []
    worker, wait_late = None, 0
    motion = "scroll" if STORY in ("speed", "direct_cluster_crop", "clustercadence", "diag_matched_runs") else None
    y, u, v, samples = 80, 128, 128, 0
    sources = set()

    @classmethod
    def active(cls):
        return cls.regs[0x1B6] in cls.buffers and cls.regs[0x1B6] == cls.regs[0x1B7]

    @classmethod
    def restored(cls):
        return (cls.regs[0x1B6], cls.regs[0x1B7]) == cls.CARS and not cls.reserved


FRAME_PITCH = 768 if os.environ.get("IPLAYVIEW_PITCHED_NV12") == "1" else 748
FULL_FRAME = FRAME_PITCH * 856 * 3 // 2
COPY_SIZES = (748, 768 * 856, 768 * 428)


class Decoder:
    submitted_at = []
    notifications = 0
    comp, cb, state, ports, buffers, inputs, free_out, given, made, freed, delay, deaf, ready = 0, 0, 1, {}, {0: [], 1: []}, [], [], [], 0, 0, 0, False, 0
    use, open_ = "", 0
    failing = {"decoderretry": "decoder", "pictureretry": "pictures", "eventretry": "first event",
               "workretry": "work event", "omxretry": "handle", "bufferfail": "free",
               "handlefail": "release", "deinitfail": "deinit"}.get(STORY)
    starts = {"decoder": 0, "pictures": 0}
    submit = preempt = None
    event_count = 0
    copy_delay, copying, transition_delay = 0, None, 0
    refill = None
    burst, notifications = [], 0
    reorder, reorder_sets = 1, []
    allocation_failures = 0
    awaiting_run = False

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
    if STORY == "late_unsorted_executing" and new == 3 and not d.reorder:
        d.awaiting_run = True

        def acknowledge():
            d.awaiting_run = False
            pending.append(change)
        soon_done.append((now + 2100, acknowledge))
        return
    if STORY == "starttimeout" and new == 2:
        return
    if d.transition_delay and new in (1, 2):
        soon_done.append((now + d.transition_delay, lambda: pending.append(change)))
    else:
        pending.append(change)


profile = None
if STORY.startswith("allocation") or STORY == "backlog_boundary":
    from allocation_profile import AllocationProfile
    profile = AllocationProfile()

gl_calls = [] if STORY.startswith("glwarmup") or STORY in (
    "glhome", "glcamera", "glcontextwait", "glqueryloss", "es2", "glvertices", "direct_context", "direct_probe_loss"
) else None


def on_call(_uc, at, _size, _):
    global updates, last_error
    n = names[(at - STUBS) // 4]
    if (STORY in GRAPHICS_STORIES or STORY.startswith("diag_export")) and n.startswith(("gl", "egl")):
        Graphics.calls[n] += 1
    if gl_calls is not None and n.startswith("gl"):
        gl_calls.append(n)
    r = 0
    if n not in ("EnterCriticalSection", "LeaveCriticalSection"):
        work["calls"] += 1
    if n.startswith("gl"):
        work["gl"] += 1
    if n.startswith("omx."):
        dec = Decoder
        assert dec.use and dec.comp == arg(0)
        assert not dec.awaiting_run, "OMX operation before Executing acknowledgement"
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
        if Decoder.preempt is current:
            Decoder.preempt = None
            return pause("before submission", NEVER)
        if Car.yield_after_read:
            Car.yield_after_read = False
            return pause("let the ring guard handle the resolution change", now + 1)
        return
    if n == "GetTickCount":
        r = int(now) & 0xFFFFFFFF
    elif n == "QueryPerformanceFrequency":
        uc.mem_write(arg(0), struct.pack("<Q", qpc_freq))
        r = 1
    elif n == "QueryPerformanceCounter":
        if now >= qpc_fail_until:
            uc.mem_write(arg(0), struct.pack("<Q", int(round(now * (qpc_freq / 1000.0)))))
            r = 1
    elif n == "LocalAlloc":
        size = arg(1)
        if profile and profile.reject_local(size):
            r = 0
        elif STORY == "reorder_raw_output" and not Decoder.freed and size in (FULL_FRAME, 748 * 856 * 3 // 2):
            r = 0
        elif size in (FULL_FRAME, 748 * 856 * 3 // 2) and Decoder.fail_once("full frame"):
            r = 0
        else:
            r = alloc(size)
    elif n == "LocalFree":
        spare.setdefault(sizes.pop(arg(0)), []).append(arg(0))
    elif n == "memcpy":
        dst, src, count = arg(0), arg(1), arg(2)
        work["written"] += count
        if count == 640 * 8:
            for phys, buf in Cluster.buffers.items():
                if buf <= dst < buf + 640 * 480 * 4:
                    Cluster.row_copies[phys] += 1
                    break
        if Decoder.copy_delay and count in COPY_SIZES:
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
        fail = Cluster.fail_event and not arg(1) and not arg(3)
        if fail:
            Cluster.fail_event = False
        if not arg(3) and "DIPOQUEUEMEM" in files.values():
            Decoder.event_count += 1
            if Decoder.event_count in (1, 4):
                fail = Decoder.fail_once("first event" if Decoder.event_count == 1 else "work event")
        if not fail:
            r = handle("event " + (wstr(arg(3)) if arg(3) else ""))
            events[r] = bool(arg(2))
    elif n == "CreateMutexW":
        mname = wstr(arg(2)) if arg(2) else ""
        if mname:
            last_error = 183 if owned_mutexes.get(mname, 0) > 0 else 0
            owned_mutexes[mname] = owned_mutexes.get(mname, 0) + 1
        r = handle("mutex " + mname)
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
        if STORY == "pendingqueue" and files[e] == "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_07" and Car.stream and Car.says == [3]:
            Car.put(0xD0390, 3)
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
        if STORY == "inactivewait" and current is Car.poll_worker:
            Car.worker_waits.append((now, ms, e))
        current.waits_for = files[e]
        if current is Cluster.worker and ms != 0xFFFFFFFF:
            ms += Cluster.wait_late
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
        if STORY.startswith("usb7_prepare_") and files[arg(0)] == "DIPOQUEUEMEM":
            Car.opening_ring = True
            return pause("ring preparation", now + 100, then=lambda: r)
    elif n == "UnmapViewOfFile":
        assert arg(0) in Car.shared.values()
        r = 1
    elif n == "CreateFileW":
        name, w, how = wstr(arg(0)), arg(1) & 0x40000000, arg(4)
        if name == "DTD1:":
            assert STORY not in ("cluster8", "speed8", "frame_delay8"), "DTD1: must never be opened on an 8-inch cluster"
            Cluster.dtd_opens += 1
            if Cluster.dtd_open_failures:
                Cluster.dtd_open_failures -= 1
                r, last_error = 0xFFFFFFFF, 5
            else:
                Cluster.opened_dtd = True
                r = handle("DTD1:")
        else:
            p = changes(name) if w else real(name)
            try:
                if w and name.endswith("startup.txt") and startup_faults[:1] == ["create" if how == 2 else "append"]:
                    startup_faults.pop(0)
                    raise OSError()
                if STORY == "nomarker" and name.endswith("full-try"):
                    raise OSError()
                if w and name.startswith("\\UH") and STORY == "diag_export_error":
                    raise OSError()
                if w and name.lower().endswith("\\diag.txt"):
                    diag_writes.append(now)
                if w and name.endswith("graphics.txt"):
                    assert not Direct.in_render
                    Graphics.writes.append(name)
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
            if reg == 0x27D:
                Cluster.samples += 1
            if STORY in ("clusterprecommit", "clustercovercommit", "clusteridentical") and Cluster.pause_flip and reg == 0x27D:
                Cluster.paused = True
                return pause("Retry", NEVER, on=lambda: not Cluster.pause_flip)
            w32(arg(4), Cluster.regs[reg])
            w32(arg(6), 4)
            if reg == 0x1B6 and Cluster.flips and Cluster.delays:
                delay = Cluster.delays.pop(0)
                if delay:
                    return pause("cluster work", now + delay, then=lambda: 1)
            r = 1
        elif code == 0x80000008:
            assert u32(arg(2)) == 2
            r1, v1, r2, v2 = u32(arg(2) + 4), u32(arg(2) + 8), u32(arg(2) + 16), u32(arg(2) + 20)
            if STORY in ("clusterblx", "clustercamerablx") and not Cluster.writes:
                if STORY == "clustercamerablx":
                    assert now_is("live", "covered") == (3, 1)
                else:
                    assert now_is("live", "pictureHeight") == (2, 480)
                assert bytes(uc.mem_read(arg(2), arg(3))) == Cluster.request
                buf = Cluster.buffers[v1]
                Cluster.retired = not any(uc.mem_read(buf, sizes[buf]))
            if Cluster.pause_flip and v1 in Cluster.buffers:
                Cluster.pending = arg(2), bytes(uc.mem_read(arg(2), arg(3))), v1
                Cluster.paused = True
                return pause("Retry", NEVER, on=lambda: not Cluster.pause_flip)
            if Cluster.restore_failures and (v1, v2) == Cluster.CARS:
                Cluster.restore_failures -= 1
            else:
                Cluster.regs[r1], Cluster.regs[r2] = v1, v2
                Cluster.writes.append((v1, v2))
                if v1 in Cluster.buffers:
                    Cluster.worker = current
                    Cluster.flips.append(now)
                if STORY in ("speed", "speed8"):
                    flips.append((now, r1, v1, r2, v2))
                w32(arg(6), 0)
                r = 1
    elif n == "VirtualQuery":
        addr, out, sz = arg(0), arg(1), arg(2)
        for base_a, blk_n in sizes.items():
            if base_a <= addr < base_a + blk_n:
                protect, kind, r = 0x04, 0x20000, sz
                if addr in Cluster.buffers.values():
                    blk_n = addr - base_a + 640 * 480 * 4 - (STORY == "clustershortmap")
                    if STORY == "clusterbadquery":
                        r = 0
                        break
                    if STORY == "clusterquery":
                        if len(Cluster.buffers) == 1:
                            r -= 4
                            kind = 0
                        else:
                            kind = 0x1000000
                    if addr in Cluster.nocache:
                        protect |= 0x200
                w32(out, base_a, base_a, 0x04, blk_n, 0x1000, protect, kind)
                break
    elif n == "ReadFile":
        d = files[arg(0)].read(arg(2))
        if files[arg(0)].name.endswith("startup.txt") and startup_faults[:1] == ["read"]:
            startup_faults.pop(0)
            d = d[:-1]
        uc.mem_write(arg(1), d)
        w32(arg(3), len(d))
        r = 1
    elif n == "WriteFile":
        data = bytes(uc.mem_read(arg(1), arg(2)))
        if files[arg(0)].name.endswith("startup.txt") and startup_faults[:1] in (["short"], ["write"]):
            data = data[:7] if startup_faults.pop(0) == "short" else b""
        if STORY == "diag_export_handoff_retry" and files[arg(0)].name.endswith("handoff.txt"):
            data = data[:7]
        files[arg(0)].write(data)
        w32(arg(3), len(data))
        r = int(bool(data))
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
        if isinstance(f, str) and f.startswith("mutex ") and len(f) > 6:
            mname = f[6:]
            if owned_mutexes.get(mname, 0) > 0:
                owned_mutexes[mname] -= 1
                if mname == "CarPlayCoreOwner" and not owned_mutexes[mname]:
                    owner_handoffs.append((tuple(Cluster.regs[a] for a in (0x1B6, 0x1B7)), set(Cluster.reserved)))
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
        if wstr(arg(0)) == "\\UH*":
            assert current is not gui and not Direct.in_render
            usb_scans.append(now)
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
        writer = Direct.in_render and arg(1) == 64 * 1024
        if writer:
            Graphics.attempts += 1
        if (STORY == "boot_worker_failed" and arg(1) == 128 * 1024) or (STORY == "boot_touch_failed" and not arg(1)):
            pass
        elif writer and (STORY == "graphics_exhausted" or STORY == "graphics_retry" and Graphics.attempts == 1):
            pass
        elif STORY == "noguard" and "DIPOQUEUEMEM" in files.values():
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
        if not (STORY == "noivi" and dll == "IVIExtension.dll" or STORY == "nogl" and dll == "libGLESv2.dll"
                or STORY == "direct_no_egl" and dll.lower() == "libegl.dll"):
            r = handle(dll)
    elif n == "GetProcAddressW":
        symbol = wstr(arg(1))
        if symbol in ("glGenVertexArrays", "glBindSampler") or STORY == "graphics_partial" and symbol in ("glFenceSync", "glGetStringi"):
            r = 0
        elif symbol == MISSING_RENDERER.get(STORY):
            r = 0
        elif touch_import_available or not symbol.startswith("?NotifyTouchEvent"):
            r = stub(symbol)
        if STORY == "rival_lookup" and symbol == "SetLastError":
            r = 0
        if STORY == "diag_tick_fallback" and symbol in ("QueryPerformanceCounter", "QueryPerformanceFrequency"):
            r = 0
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
    elif n == "NGFX_CreatePixmapSurface" and Cluster.fail_second_pixmap and Cluster.reserved:
        Cluster.fail_second_pixmap = False
        r = 0
    elif n == "NGFX_CreatePixmapSurface":
        size = arg(0) * arg(1) * 4
        if Cluster.patterned or STORY == "clustershortmap":
            base_a = alloc(size + 48)
            buf = (base_a + 31) & ~15
            if STORY == "clusterstaged" and not Cluster.buffers:
                buf += 4
            if STORY == "clusteruncached" or (STORY in ("clusterstaged", "clustermixed") and Cluster.buffers):
                Cluster.nocache.add(buf)
            Cluster.allocations[buf] = base_a
            uc.mem_write(buf - 8, b"\xA5" * 8)
            uc.mem_write(buf + size, b"\xA5" * 8)
        else:
            buf = alloc(size)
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
        buf = Cluster.allocations.pop(buf, buf)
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
        process_scans.append(now)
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
        work["looks"] += 1
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        if STORY == "inactivewait" and a == 0xD038C:
            Car.poll_worker = current
            Car.poll_reads.append(now)
        if STORY == "pendingrace" and Car.stream and Car.says == [3] and a == 0xD03A8:
            Car.put(0xD03AC, Car.INPUT + 0x400)
        if STORY == "touchhistory" and Car.LIST <= a < Car.LIST + 2000:
            assert size <= 64 * 20 and a + size == Car.get(Car.THREAD + 0x10C), (a, size)
            Car.touch_reads.append(a)
        if STORY == "steadypoll" and a in (0xD038C, 0xC2ADC, 0xD03AC):
            Car.poll_reads.append(a)
        if STORY == "claimmedia":
            if a == Car.SCREEN + 0x58 and Car.get(a) == 0:
                Car.correction_read = True
            elif a == 0xD03A8 and Car.correction_read:
                Car.correction_read = False
                Car.said(2)
                Car.correction_transition = (Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C))
        if a == 0xD03AC and Car.word_handoff:
            Car.word_handoff -= 1
            if not Car.word_handoff:
                Car.put(Car.INPUT + 0x40, 1)
        if STORY == "wordstale" and a == 0xC2ADC and Car.get(0xD0390) == 2:
            Car.put(0xD0390, 4)
            Car.put(Car.INPUT + 0x40, 0)
        if Car.camera_on_echo and a == Car.SCREEN + 0x1C and Car.get(0xC2ADC) == 3 and Car.says == [3]:
            Car.camera_on_echo = False
            if STORY == "ownerbounce":
                Car.said(0)
                Car.said(3)
            else:
                Car.car_takes(2)
                soon_done.append((now + 100, lambda: Car.said(0)))
        if camera_on_read[0] and a == Car.CLIENT + 0x160:
            camera_on_read[0] = False
            if STORY == "camerapollsize":
                Car.size = (748, 480)
                units = settings(*Car.size) + [b"\x25" + b"\x44" * 200]
                payload = b"".join(struct.pack(">I", len(unit)) + unit for unit in units)
                assert Car.write(struct.pack("<Q", 0), payload) == 0
                Car.yield_after_read = True
                Car.poll_reads.append(a)
            Car.said(0)
        elif STORY == "camerapollsize" and 0 < len(Car.poll_reads) < 4 and a in (Car.CLIENT + 0x160, 0xC2ADC, 0xD038C):
            Car.poll_reads.append(a)
        if Car.on_read:
            Car.on_read(a)
        if STORY == "callownerscreen" and a == Car.SCREEN + 0x58 and Car.get(0xC2ADC) == 2:
            Car.put(0xD03A8, Car.SCREEN + 0x400)
            Car.blocked_read, Car.failed_reads = 0xD03AC, 1
        if STORY == "callownerknown" and a == 0xC2ADC and Car.failed_reads and Car.menu_on_reclaim is None and Car.status_failures < 2:
            Car.status_failures += 1
        elif STORY == "callmenulost" and a == 0xC2ADC and Car.failed_reads and Car.menu_on_reclaim is None:
            Car.status_failures += 1
        elif a == Car.blocked_read and Car.failed_reads:
            Car.failed_reads -= 1
            if STORY == "readcamera":
                Car.said(0)
            elif STORY == "readtake":
                Car.car_takes(0)
            elif STORY == "readscreen":
                Car.put(0xD03A8, Car.SCREEN + 0x400)
            elif STORY == "readsession":
                Car.put(0xD0390, 3)
            elif STORY == "readchanged":
                Car.put(Car.CLIENT + 0x160, 999, 888)
            elif STORY == "readprocess":
                running.insert(2, "replacement.exe")
            elif STORY == "readinput":
                Car.put(0xD03AC, Car.INPUT + 0x400)
        elif Car.lives and Car.LOW <= a and a + size <= Car.HIGH:
            uc.mem_write(arg(2), bytes(Car.mem[a:a + size]))
            w32(arg(4), size)
            r = 1
    elif n == "WriteProcessMemory":
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        assert a >= 0xC0000, "it writes into the code: %x" % a
        if Car.lives and STORY != "refused" and a != Car.blocked_write:
            if Car.camera_on_status_restore and a == 0xC2ADC and size == 4 and u32(arg(2)) == 6:
                Car.camera_on_status_restore = False
                Car.said(1 if STORY == "callclaim" else 0)
            if STORY == "claimbounce" and a == 0xC2ADC and size == 4 and u32(arg(2)) == 0:
                Car.said(3)
            reclaim_menu = None
            if (Car.menu_on_reclaim is not None and a == Car.SCREEN + 0x1C and size == 4 and
                    u32(arg(2)) == 3 and Car.get(a) in (1, 2) and Car.get(0xC2ADC) == 3):
                reclaim_menu, Car.menu_on_reclaim = Car.menu_on_reclaim, None
                if STORY not in ("callownerknown", "callownerinput"):
                    Car.said(reclaim_menu)
            Car.mem[a:a + size] = uc.mem_read(arg(2), size)
            if reclaim_menu is not None and STORY in ("callownerknown", "callownerinput"):
                Car.said(reclaim_menu)
                if STORY == "callownerinput":
                    Car.blocked_read, Car.failed_reads = 0xD03AC, 1
            Car.written.append((a, size))
            if STORY == "readverify" and a == Car.THREAD + 0xF0:
                Car.blocked_read, Car.failed_reads = a, 1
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
        dec.inputs_accepted = 0
        dec.inputs = []
        dec.configured = False
        dec.free_out = []
        dec.reorder = 1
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
                if req[2] == 1 and req[4] > 6 and Direct.few_bufs:
                    r = 0x80001005
                else:
                    p[:] = req
                    if p[2]:
                        p[6] = p[14] * p[15] * 3 // 2
        elif what == 0x7F004000:
            assert u32(a) == 0x10 and u32(a + 8) == 1
            if STORY in ("reorder_unsupported", "direct_partial_no_reorder"):
                r = 0x8000101A
            elif n == "omx.get":
                w32(a + 12, dec.reorder)
            else:
                dec.reorder = u32(a + 12)
                dec.reorder_sets.append(dec.reorder)
    elif (n == "omx.allocate" and STORY in ("direct_partial", "direct_partial_no_reorder")
          and dec.ports[1][4] > 6 and len(dec.buffers[1]) == 2 and not dec.allocation_failures):
        dec.allocation_failures += 1
        r = 1
    elif (n == "omx.allocate" and not dec.reorder and len(dec.buffers[1]) == 2 and
          (STORY == "reorder_partial_stuck" or (STORY == "reorder_partial" and not dec.allocation_failures))):
        dec.allocation_failures += 1
        r = 1
    elif (n == "omx.allocate" and STORY in ("direct_alloc_idle", "direct_alloc_pending", "direct_no_egl", "direct_no_destroy")
          and arg(2) == 1 and len(dec.buffers[1]) == 6 and dec.ports[1][4] > 6):
        if STORY == "direct_alloc_idle" and not dec.allocation_failures:
            soon_done.append((now + 120, lambda: omx_state(dec, 2)))
        dec.allocation_failures += 1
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
        Direct.check_freeable(buf_addr)
        dec.buffers[arg(1)].remove(b)
        for x in (buf_addr, b):
            spare.setdefault(sizes.pop(x), []).append(x)
    elif n == "omx.fill":
        buf = arg(1)
        assert dec.state == 3 and buf in dec.buffers[1] and buf not in dec.free_out
        assert not any(lock and lock[0] is current for lock in locks.values())
        Direct.check_reusable(u32(buf + 8))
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
        elif STORY in ("reorder_open_fail", "home_during_open_retry") and dec.reorder == 0:
            if STORY == "home_during_open_retry":
                dec.failed_fill = True
                dec.transition_delay = 500
            r = 1
        elif dec.refill:
            r = dec.refill(buf)
        if not r:
            dec.free_out.append(buf)
    elif n == "omx.empty" and dec.comp == getattr(dec, "reject_input", None):
        r = 0x80001005
    elif n == "omx.empty" and STORY == "unsorted_input_error" and not dec.reorder and dec.inputs_accepted >= 8:
        r = 0x80001005
    elif n == "omx.empty":
        dec.inputs_accepted += 1
        if STORY in ("guardspslimit", "frame_delay", "frame_delay8"):
            dec.submitted_at.append(now)
        b = arg(1)
        assert dec.state == 3 and b in dec.buffers[0] and all(x != b for _, x in dec.inputs)
        assert not any(lock and lock[0] is current for lock in locks.values())
        if dec.submit:
            r = dec.submit(b)
        else:
            assert u32(b + 0x40) == 0x10
        if not r:
            dec.inputs.append((bytes(uc.mem_read(u32(b + 8), u32(b + 0x10))), b))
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
        if STORY == "autolaunch_no_sync" and signal == "beforeSynchronizing()":
            ok = False
        if ok:
            if signal == "frameSwapped()" and arg(5) == 1:
                signal = "directSwap"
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
        Decoder.notifications += 1
        soon_done.append((now + Direct.callback_delay, lambda: emit("frameReady()")))
    elif n.startswith("?show@QWindow"):
        shows.append(now)
    elif n.startswith("?requestActivate@QWindow"):
        activations.append(now)
    elif n == "?hide@QWindow@@QAAXXZ":
        layout_events.append("hide")
        if STORY not in ("direct_hidden", "direct_hidden_stalled", "glcamera") and "sceneGraphInvalidated()" in links:
            soon_done.append((now + .03, lambda: emit("sceneGraphInvalidated()")))
    elif n.startswith("?reportDidSetWidgetStateCompleted"):
        layout_events.append("did")
        did_reports.append(now)
    elif n.startswith("?requestFullScreenView"):
        layout_events.append("request")
        requests.append(now)
    elif n.startswith("?update@"):
        updates += 1
        work["redraws"] += 1
    elif n.startswith("?exec@"):
        return pause("exec", NEVER)
    elif n == "?getWidgetAttribute@QIVIBuiltInSystemUI@@QBA?AUSystemUI_LayoutInfo@@XZ":
        w32(arg(1), *layout)
        r = arg(1)
    elif n.startswith("?requestGetStartUp"):
        Cluster.fail_event = STORY == "clusterfallback"
        w32(arg(1), 0, 0, 0, 0)
        r = arg(1)
    elif n.startswith("?registerApp"):
        tiles.append(wstr(u32(arg(1))))
    elif n.startswith("??0QGuiApplication@") and Car.delay_qt:
        return pause("qt", NEVER)
    elif n.startswith("??0"):
        r = arg(0)
    elif n == "eglGetCurrentContext":
        assert Direct.in_render
        r = 0 if STORY == "graphics_no_context" else 0xE620
    elif n in ("glGetString", "eglQueryString"):
        assert Direct.in_render and (n == "glGetString" or arg(0) == 0xE610)
        key = arg(0) if n == "glGetString" else arg(1)
        if STORY != "graphics_partial" or key != 0x308D:
            value = Graphics.strings[key].encode() + b"\0"
            r = alloc(len(value))
            uc.mem_write(r, value)
    elif n == "glGetStringi":
        assert arg(0) == 0x1F03 and Direct.in_render
        value = Graphics.gl.split()[arg(1)].encode() + b"\0"
        r = alloc(len(value))
        uc.mem_write(r, value)
    elif n == "glGenVertexArrays":
        assert Direct.in_render and arg(0) == 1
        w32(arg(1), 123)
    elif n == "glBindVertexArray":
        Graphics.vao = arg(0)
    elif n == "glIsVertexArray":
        r = arg(0) == Graphics.vao == 123
    elif n == "glDeleteVertexArrays":
        assert arg(0) == 1 and u32(arg(1)) == 123 and Graphics.vao != 123
    elif n == "glFenceSync":
        assert Direct.in_render and (arg(0), arg(1)) == (0x9117, 0)
        r = 8888
    elif n == "glClientWaitSync":
        assert Direct.in_render and (arg(0), arg(1), arg(2), arg(3)) == (8888, 0, 0, 0)
        r = 0x911B
    elif n == "glDeleteSync":
        assert arg(0) == 8888 and Direct.in_render
    elif n == "glGetProgramiv" and STORY == "graphics_link_failure":
        w32(arg(2), 0)
    elif n in ("glGetShaderiv", "glGetProgramiv"):
        w32(arg(2), int(STORY != "noshader"))
    elif n == "glGetIntegerv" and arg(0) == Graphics.failed_query:
        Direct.gl_error = 0x507 if STORY == "glqueryloss" else 0x502
        Graphics.failed_query = None
    elif n == "glGetIntegerv":
        w32(arg(1), *{
            **{k: (v,) for k, v in Graphics.pixel.items()},
            0x821B: (3,), 0x821C: (0,), 0x821D: (len(Graphics.gl.split()),),
            0x0D33: (4096,), 0x8869: (16,), 0x8872: (16,), 0x8B4D: (48,), 0x8D57: (8,),
            0x8919: (Graphics.sampler,),
            0x8CAA: (Direct.read_fbo,),
            0x88ED: (Graphics.buffers[0x88EB],),
            0x88EF: (Graphics.buffers[0x88EC],),
            0x85B5: (Graphics.vao,),
            0x0BA2: drawn.get("last", (0, 0, 768, 1024)),
            0x8B8D: (Direct.cur_prog,),
            0x8CA6: (Direct.fbo,),
            0x84E0: (frame_trace.unit,),
            0x8069: (frame_trace.bindings.get(frame_trace.unit, 0),),
        }[arg(0)])
    elif n == "glIsEnabled":
        r = arg(0) in Direct.caps
    elif n == "glEnable":
        Direct.caps.add(arg(0))
    elif n == "glDisable":
        Direct.caps.discard(arg(0))
    elif n == "glBindSampler":
        assert arg(0) == 0
        Graphics.sampler = arg(1)
    elif n == "glPixelStorei":
        Graphics.pixel[arg(0)] = arg(1)
    elif n == "glBindBuffer":
        assert arg(0) in Graphics.buffers
        Graphics.buffers[arg(0)] = arg(1)
    elif n == "glCreateShader" or n == "glCreateProgram":
        r = Direct.next_id
        Direct.next_id += 1
    elif n == "glShaderSource":
        src = cstr(u32(arg(2)))
        assert src.startswith("#version 300 es\n")
        assert "gl_VertexID" in src or "texelFetch" in src and "ivec2(gl_FragCoord.xy)" in src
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
        assert cstr(arg(1)) == "frame"
        r = 3
    elif n == "glUniform4i":
        assert arg(0) == 3
        Direct.uniforms[Direct.cur_prog] = tuple(arg(i) for i in range(1, 5))
    elif n == "glGenTextures":
        cnt = arg(0)
        ids = [Direct.next_tex + i for i in range(cnt)]
        Direct.next_tex += cnt
        w32(arg(1), *ids)
    elif n == "glDeleteTextures":
        for i in range(arg(0)):
            Graphics.pattern.pop(u32(arg(1) + 4 * i), None)
            info = Direct.textures.pop(u32(arg(1) + 4 * i), None)
            if info:
                assert Direct.in_render and not Direct.is_gpu_pending(info[0])
    elif n == "glGenFramebuffers":
        w32(arg(1), 99)
    elif n == "glBindFramebuffer":
        assert arg(0) in (0x8CA8, 0x8CA9, 0x8D40)
        if arg(0) != 0x8CA8:
            Direct.fbo = arg(1)
        if arg(0) != 0x8CA9:
            Direct.read_fbo = arg(1)
    elif n == "glFramebufferTexture2D":
        assert Direct.fbo == 99
    elif n == "glCheckFramebufferStatus":
        r = 0x8CD6 if STORY == "graphics_incomplete" else 0x8CD5
    elif n == "glFinish":
        assert Direct.in_render
        Direct.finishes += 1
        Direct.pending_gpu.clear()
    elif n == "glReadPixels":
        uc.mem_write(arg(6), Direct.read_pixels(arg(2), arg(3)))
        if STORY == "direct_import_loss" and Direct.fbo_tex in Direct.textures:
            Direct.gl_error = 0x0507
        elif Direct.fbo_tex in Direct.textures:
            Direct.pending_gpu.pop(Direct.textures[Direct.fbo_tex][0], None)
    elif n == "eglGetCurrentDisplay":
        assert Direct.in_render
        r = 0 if Direct.no_display else 0xE610
    elif n == "eglGetProcAddress":
        name = cstr(arg(0))
        if STORY == "graphics_partial" and name in ("glFenceSync", "glGetStringi"):
            r = 0
        elif name != MISSING_RENDERER.get(STORY):
            r = stub(name)
    elif n == "eglCreateSyncKHR":
        r = 0 if Direct.sync_failure and Direct.images else Direct.create_sync(arg(0))
    elif n == "eglClientWaitSyncKHR":
        if STORY in GRAPHICS_STORIES:
            assert arg(2) == arg(4) == arg(5) == 0
        assert arg(0) == 0xE610 and arg(1) in Direct.syncs
        r = 0 if Direct.wait_failure else (0x30F6 if Direct.is_sync_signaled(arg(1)) else 0x30F5)
    elif n == "eglDestroySyncKHR":
        assert arg(0) == 0xE610 and arg(1) in Direct.syncs
        if Direct.destroy_sync_failures and (Direct.reads or STORY == "graphics_fence_retry"):
            if Direct.destroy_sync_failures > 0:
                Direct.destroy_sync_failures -= 1
            r = 0
        else:
            Direct.syncs.pop(arg(1))
            r = 1
    elif n == "eglCreateImageKHR":
        assert Direct.in_render
        if arg(4):
            assert struct.unpack("<3I", uc.mem_read(arg(4), 12)) == (0x30D2, 1, 0x3038)
        if STORY == "direct_no_preservation" and arg(4):
            Direct.rejected_imports += 1
        else:
            r = 0 if Direct.import_failure else Direct.create_image()
            if r:
                Direct.imports += 1
    elif n == "eglDestroyImageKHR":
        assert arg(0) == 0xE610 and arg(1) in Direct.images
        assert not Direct.is_gpu_pending(Direct.images[arg(1)][0])
        Direct.destroys += 1
        if STORY != "direct_destroy_failure":
            addr = Direct.images.pop(arg(1))[0]
            Direct.seen = [a for a in Direct.seen if a != addr]
            r = 1
    elif n == "glEGLImageTargetTexture2DOES":
        assert arg(0) == 0x0DE1 and arg(1) in Direct.images
        Direct.textures[drawn["bind"]] = Direct.images[arg(1)]
    elif n == "glLinkProgram":
        assert Direct.in_render
        if Direct.link_error and gl_calls.count(n) == 2:
            Direct.gl_error, Direct.link_error = Direct.link_error, 0
        if STORY == "direct_probe_loss" and Car.phone() and not Direct.context_losses:
            Direct.context_losses += 1
            Direct.gl_error = 0x0507
    elif n == "glGetError":
        r = drawn.pop("host_error", 0) or drawn.pop("error", 0) or Direct.gl_error
        Direct.gl_error = 0
    elif n == "glActiveTexture":
        frame_trace.unit = arg(0)
        drawn["unit"] = arg(0)
    elif n == "glBindTexture":
        frame_trace.bind(arg(0), arg(1))
        drawn["bind"] = arg(1)
    elif n == "glTexImage2D":
        assert not Graphics.buffers[0x88EC] and drawn["bind"] and (STORY != "graphics" or drawn["bind"] not in (76, 77))
        assert not any(list(Graphics.pixel.values())[4:7])
        if arg(6) in (0x1903, 0x8227):
            assert (arg(3), arg(4), arg(8)) == (1, 1, 0) and arg(2) == {0x1903: 0x8229, 0x8227: 0x822B}[arg(6)]
        else:
            assert arg(6) == 0x1908
        if arg(8):
            if Direct.images:
                Direct.frame_uploads += 1
            assert graphics_enabled and not Direct.images and arg(6) == 0x1908
            Graphics.pattern[drawn["bind"]] = (arg(8), arg(3) * 4, arg(4))
            work["uploaded"] += arg(3) * arg(4) * 4
    elif n == "glTexSubImage2D":
        raise AssertionError("Unexpected frame upload")
    elif n == "glViewport":
        drawn["last"] = tuple(arg(i) for i in range(4))
    elif n == "glDrawArrays":
        assert (arg(0), arg(1), arg(2)) == (4, 0, 3)
        texture = frame_trace.sampled()
        assert not Direct.caps and texture == drawn["bind"] and not Graphics.sampler
        assert Direct.cur_prog in Direct.prog_order
        if Direct.fbo == 99:
            Direct.fbo_tex = texture
            Direct.fbo_prog = Direct.cur_prog
            if Direct.fbo_tex not in Graphics.pattern:
                Direct.pending_gpu[Direct.textures[Direct.fbo_tex][0]] = (now + 80, None)
        elif Direct.draw_failure and texture in Direct.textures:
            Direct.pending_gpu[Direct.textures[texture][0]] = (now + 80, None)
            Direct.gl_error = 0x0505
            Direct.draw_errors += 1
        else:
            drawn["at"] = drawn["last"]
            drawn["n"] = drawn.get("n", 0) + 1
            drawn["when"] = now
            if STORY == "clusteridle":
                renders.append(now)
            assert not Direct.ambiguous
            if STORY in ("direct_rgba", "direct_ambiguous"):
                assert Direct.prog_order[Direct.cur_prog] == "rgba"
            addr, pitch, total = Direct.textures[texture]
            x, y, width, height = drawn["at"]
            assert Direct.uniforms[Direct.cur_prog] == (x, y + height - 1, width, height)
            assert width <= pitch and height <= total * 2 // 3
            Direct.pending_gpu[addr] = (now + Direct.gpu_delay, Direct.swap_seq + 2)
            Direct.last_drawn_addr = addr
            Direct.direct_draws += 1
            Direct.seen.append(addr)
            if track_frames:
                seq = struct.unpack_from("<I", uc.mem_read(addr, 8), 4)[0]
                if trace_timing:
                    renders.append((seq, now))
                elif seq is not None and seq < len(Car.sent_at):
                    drawn.setdefault("ages", []).append((now, seq, now - Car.sent_at[seq]))
    if profile:
        profile.record(n, r, arg, u32, drawn)
    uc.reg_write(R[0], int(r) & 0xFFFFFFFF)


def bits(*parts): return "".join(format(v, "0%db" % n) for v, n in parts)
def ue(v): return "0" * (len(bin(v + 1)) - 3) + bin(v + 1)[2:]


def settings(w, h, seq=0):
    mw, mh = (w + 15) // 16, (h + 15) // 16
    b = bits((100, 8), (0, 8), (31, 8)) + ue(seq) + ue(1) + ue(0) + ue(0) + "00" + ue(0) + ue(2) + ue(4) + "0" + ue(mw - 1) + ue(mh - 1) + "11" + "1" + ue(0) + ue((mw * 16 - w) // 2) + ue(0) + ue((mh * 16 - h) // 2) + "0" + "1"
    b += "0" * (-len(b) % 8)
    raw = bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))
    return [b"\x27" + re.sub(b"\0\0(?=[\0-\3])", b"\0\0\3", raw), b"\x28\xee\x3c\x80"]


class Car:
    delay_qt = False
    poll_reads = []
    poll_worker, worker_waits = None, []
    touch_reads = []
    yield_after_read = False
    blocked_write = None
    blocked_read, failed_reads = None, 0
    SHIFT = -0x10 if STORY == "build_0f5d5c05" else 0
    SUM = 0x0F5D5C05 if STORY == "build_0f5d5c05" else 0x4971FD1F
    STATUS = 0xC2ADC + SHIFT
    CLIENT_PTR = 0xD038C + SHIFT
    SESSION = 0xD0390 + SHIFT
    ASK_KIND = 0xD0398 + SHIFT
    SCREEN_PTR = 0xD03A8 + SHIFT
    INPUT_PTR = 0xD03AC + SHIFT
    ASK = 0xD03B9 + SHIFT
    ASK_NOT = 0xD03BC + SHIFT
    STREAM = 0xD03ED + SHIFT
    status_failures = 0
    menu_on_reclaim = None
    correction_read = False
    correction_transition = None
    word_handoff = 0
    camera_on_echo = False
    camera_on_status_restore = False
    on_read = None
    LOW, HIGH, ID, RING = 0x10000, 0x300000, 0x102, 0x70800
    CLIENT, SCREEN, INPUT, THREAD, LIST, TOLD = 0x200000, 0x201000, 0x202000, 0x203000, 0x204000, 0x205000
    UNIT, OURS = (748, 480, 134, 86, 8, 60), (748, 856, 134, 153, 8, 60)
    mem, lives, written, says, asked_menu, asked_phone, fingers, sent, sent_at, lost = bytearray(HIGH), True, [], [], [], [], [], [], [], 0
    wrapped_key = False
    signalled, woken, locked, waits, todo, busy, slow = False, False, False, False, [], 0, 0
    answers, plays, phone_sends, stream, size, touches = True, True, True, False, None, []
    release_delay = 0
    grant_delay = 300
    first_burst = 0
    picture_delay = 200
    interface, event_set, player, played = 0, False, "none", 0
    shared = {"UI_FUNCDB_SHAREDINFO_MEMORY": SHARED, "UI_FUNCDB_QUEUE_FUNCTION_07": SHARED + 0x8000, "DIPOQUEUEMEM": SHARED + 0x20000}
    LISTED, QUEUE, DATA = SHARED + 4, SHARED + 0x8000, SHARED + 0x20000
    normalized = []

    def get(a): return struct.unpack_from("<I", Car.mem, a)[0]
    def put(a, *v): struct.pack_into("<%dI" % len(v), Car.mem, a, *v)

    def begin():
        c, total = Car, 0x811C9DC5
        places = [c.STATUS, c.CLIENT_PTR, c.SESSION, c.ASK_KIND, c.SCREEN_PTR, c.INPUT_PTR, c.ASK, c.ASK_NOT, c.STREAM]
        if STORY == "wrongplaces":
            places[5] = 0
        c.put(0x1E000, *places)
        for off in range(0x1E000, 0x38000 - 4, 4):
            total = ((total ^ c.get(off)) * 0x01000193) & 0xFFFFFFFF
        c.put(0x38000 - 4, total ^ (c.SUM * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF) if STORY != "other" else 1)
        c.put(c.STATUS, 6)
        c.put(c.CLIENT_PTR, c.CLIENT)
        c.put(c.SESSION, 1)
        c.put(c.SCREEN_PTR, c.SCREEN, c.INPUT)
        c.mem[c.ASK_NOT] = 1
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
        c.put(c.SESSION, 2)
        if STORY == "connecting3":
            soon_done.append((now + 300, lambda: c.put(c.SESSION, 3)))
            soon_done.append((now + 1800, lambda: (c.put(c.SESSION, 4), c.put(c.INPUT + 0x40, 0))))
        elif STORY == "slowconnect":
            soon_done.append((now + 300, lambda: c.put(c.SESSION, 3)))
            soon_done.append((now + 4500, lambda: c.put(c.SESSION, 4)))
            soon_done.append((now + 7400, lambda: c.put(c.INPUT + 0x40, 0)))
        elif STORY in ("lateword", "waitingconnect") or (STORY.startswith("word") and STORY != "wordzero"):
            soon_done.append((now + 300, lambda: c.put(c.SESSION, 4)))
            if STORY in ("lateword", "wordread"):
                soon_done.append((now + 1800, lambda: c.put(c.INPUT + 0x40, 0)))
        else:
            soon_done.append((now + 300, lambda: (c.put(c.SESSION, 4), c.put(c.INPUT + 0x40, 0))))

    def unplug():
        Car.put(Car.SESSION, 1)
        Car.put(Car.SCREEN + 0x1C, 0)
        Car.stop()

    def phone(): return Car.get(Car.SESSION) in (3, 4)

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
        c, before = Car, Car.get(Car.STATUS)
        if v != before:
            owner, popup = c.get(c.SCREEN + 0x1C), c.get(c.SCREEN + 0x58) == 3 and v == 5
            if popup:
                pass
            elif v in (2, 4, 6):
                c.car_takes(0)
            elif v in (0, 1):
                c.car_takes(2)
            elif v == 3 and owner != 3:
                c.mem[c.ASK] = 1
            if not popup:
                c.put(c.SCREEN + 0x58, v)
            c.put(c.STATUS, v)
        if not c.phone():
            return
        c.put(c.INPUT + 0x38, int(v == 3))
        if v == 3 and not c.get(c.INPUT + 8):
            c.put(c.INPUT + 8, c.THREAD)
            c.mem[c.THREAD + 0xF0:c.THREAD + 0x100] = c.mem[c.INPUT + 0xC:c.INPUT + 0x1C]
            c.put(c.THREAD + 0x108, c.LIST, c.LIST, c.LIST + 2000)
        if c.mem[c.ASK]:
            c.mem[c.ASK] = 0
            if not c.mem[c.ASK_NOT] and c.get(c.ASK_KIND) == 0:
                c.asked_phone.append(now)
                soon_done.append((now + c.grant_delay, lambda: c.event(c.phone_takes)))
        if v != 3 or not c.mem[c.STREAM]:
            c.mem[c.ASK_NOT] = 0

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
        if c.get(c.SCREEN + 0x1C) in ((0, 1, 2) if STORY == "callreturn" else (0, 1)):
            c.asked_menu.append(True)
            c.put(c.SCREEN + 0x1C, 3)
        if not c.phone_sends or c.stream:
            return
        c.stream, c.mem[c.STREAM], c.player = True, 1, "waits"
        assert not u32(c.DATA + 20), "the player would end at once: the last one's stop is still set"
        sent = [0]

        def picture():
            if not c.stream:
                return
            if c.first_burst and sent[0] == c.first_burst:
                c.first_burst = 0
                return
            if STORY in ("readstill", "readstatus", "readclientrace", "readthreadrace",
                          "readsettingsrace", "readtoldrace", "readownerrace", "readnewclient", "readlateclient") and sent[0] >= 10:
                return
            if STORY in ("short_unsorted_stream", "unsorted_input_error") and sent[0] >= 12:
                return
            if STORY == "camerastill" and len(c.asked_phone) > 1 and sent[0]:
                return
            n = sent[0]
            sent[0] += 1
            key = (not n) or (STORY in ("backlog", "backlog_wrap", "backlog_splitcfg", "backlog_splitcfg_short", "diag_superseded_vs_failures") and n % 30 == 0)
            if STORY == "diag_covered_and_redraw":
                key = n == 1
            if STORY == "readresize" and n == 10:
                c.size = (748, 480)
                c.blocked_read, c.failed_reads = c.SCREEN + 0x1C, 1
                Decoder.deaf = True
                key = True
            if STORY in ("backlog_splitcfg", "backlog_splitcfg_short") and key:
                sps_u, pps_u = settings(*c.size)
                if STORY == "backlog_splitcfg":
                    pps_u += b"\x80"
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
                if key and STORY in ("guardaud", "guardstock", "guardzero", "guardoversize", "guardedge"):
                    units.insert(0, b"\x09\xf0")
                if key and STORY in ("guardnulshort", "guardnulsparse"):
                    units.insert(0, b"\x09\xf0")
                    units[-1] = units[-1][:190 if STORY == "guardnulshort" else 300]
                    units.append(b"\0")
                if key and STORY in ("guardlimit", "guardoverlimit", "guardspslimit", "guardbadlimit"):
                    if STORY in ("guardlimit", "guardoverlimit"):
                        units.insert(0, b"\x09\xf0")
                    units.extend([b"\x0c\x80"] * (8 if STORY == "guardlimit" else 9))
                    if STORY == "guardbadlimit":
                        units[-2] = b"\0"
                if key and STORY in ("guardzero", "guardoversize", "guardedge"):
                    filler = 252 - sum(4 + len(u) for u in units[:-1]) - 4
                    units.insert(-1, b"\x0c" + b"\xff" * (filler - 2) + b"\x80")
                if key and STORY in ("guard362", "guard363", "guard364", "guard368", "guardtail", "guardtailwrap"):
                    tail = b"\0\0\0\1\x0a" if STORY in ("guardtail", "guardtailwrap") else b""
                    size = 363 if tail else int(STORY[-3:])
                    units[0] = b"\x67" + units[0][1:]
                    units[-1] = units[-1][:size - 9 - sum(map(len, units[:-1]))]
                    payload = b"".join(b"\0\0\1" + u for u in units) + tail
                elif STORY in ("guardannex", "guardbadannex", "guardbadshort"):
                    if key and STORY != "guardannex":
                        size = 190 if STORY == "guardbadshort" else 300
                        units[-1] = b"\xa5" + units[-1][1:size]
                    payload = b"".join(b"\0\0\0\1" + u for u in units)
                else:
                    payload = b"".join(struct.pack(">I", len(u)) + u for u in units)
                if key and STORY in ("guardzero", "guardoversize"):
                    size = 0 if STORY == "guardzero" else len(payload) - 256 + 1
                    payload = payload[:252] + struct.pack(">I", size) + payload[256:]
                if key and STORY == "guardshort":
                    payload = struct.pack(">I", len(units[0]) + 1) + units[0]
                wait = c.write(struct.pack("<Q", 0), payload)
                if not wait:
                    if key and Decoder.delay and u32(c.DATA + 4) < before_put:
                        c.wrapped_key = True
                    c.sent.append(b"".join(b"\0\0\0\1" + u for u in units))
                    c.sent_at.append(now)
            interval = 61 if c.first_burst else 1000 / c.get(c.TOLD + 0x10)
            if STORY == "readresize" and n == 9:
                interval += 2
            soon_done.append((now + (wait or interval), picture))
        soon_done.append((now + (0 if STORY == "camerakey" else c.picture_delay), picture))

    def stop():
        c = Car
        if c.stream and c.player == "waits":
            w32(c.DATA + 20, 1)
            c.signal()
            soon_done.append((now + 40, c.stopped))
        c.stream = False
        c.mem[c.STREAM] = 0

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
            if f == finger and ((when - since) & 0xffff) < 0x8000:
                c.record(down, x - ax, y - ay)
                if not down:
                    c.put(t + 0x100, 0)
        c.put(t + 0x10C, c.get(t + 0x108))


uc.hook_add(UC_HOOK_CODE, on_call, begin=STUBS, end=STUBS + 0xEFFF)


def decode(d_):
    if len(d_.inputs) < len(d_.burst):
        return
    while d_.state == 3 and d_.inputs and d_.free_out and now >= d_.ready:
        d_.ready = now + d_.delay
        d, b = d_.inputs.pop(0)
        d_.given.append(d)
        pending.append((u32(d_.cb + 4), (d_.comp, 0, b)))
        if STORY.startswith("refill") and not d_.configured:
            types = [u[0] & 31 for u in d.split(b"\0\0\0\1") if u]
            if types[:3] != [7, 8, 5]:
                continue
            d_.configured = True
        if d_.deaf or (STORY in ("reorder_stall_fallback", "short_unsorted_stream", "unsorted_input_error") and d_.reorder == 0):
            continue
        out, p = d_.free_out.pop(0), d_.ports[1]
        out_va = u32(out + 8)
        Direct.check_reusable(out_va)
        if out_va in Direct.seen[-2:]:
            Direct.overwrite_errors.append(out_va)
        uc.mem_write(out + 0x38, bytes(uc.mem_read(b + 0x38, 8)))
        if STORY == "cluster" and p[12] >= 748 and p[13] >= 856:
            y_base = u32(out + 8)
            uv_base = y_base + p[14] * p[15]
            uc.mem_write(y_base, b"\x10" * (p[14] * p[13]))
            uc.mem_write(uv_base, b"\x80" * (p[14] * (p[13] // 2)))
            for rx, ry, val in ((54, 338, 235), (53, 338, 120), (54, 337, 120),
                                (154, 538, 80), (693, 817, 160), (694, 817, 235), (693, 818, 235)):
                uc.mem_write(y_base + ry * p[14] + rx, bytes([val]))
        elif STORY == "small":
            stride = p[14]
            y_base = u32(out + 8)
            uv_base = y_base + stride * p[15]
            top = 0 if p[13] == 480 else 338
            for x, y, uv in ((54, top, (112, 152)), (692, top + 478, (152, 112))):
                uc.mem_write(y_base + y * stride + x, bytes([80, 100]))
                uc.mem_write(y_base + (y + 1) * stride + x, bytes([120, 140]))
                uc.mem_write(uv_base + (y // 2) * stride + x, bytes(uv if top == 0 else uv[::-1]))
        if Cluster.patterned:
            pitch, rows = p[14:16]
            padding = bytes(pitch - 748)
            luma = b"".join(row + padding for row in Cluster.luma)
            chroma = b"".join(row + padding for row in Cluster.chroma)
            repeats = rows // len(Cluster.luma)
            uc.mem_write(u32(out + 8), luma * repeats + chroma * repeats)
        elif STORY in ("clusterfresh", "clusterstatic", "clusterresize", "clusterblx", "clustercamerablx"):
            pixels = p[14] * p[15]
            uc.mem_write(u32(out + 8), bytes([17 + d_.made]) * pixels + b"\x80" * (pixels // 2))
            if STORY == "clusterstatic":
                d_.deaf = True
        if STORY in ("clusteridle", "clusterfallback"):
            outputs.append(now)
            uc.mem_write(out_va + 338 * p[14] + 54, bytes([17 + d_.made % 200]))
            uc.mem_write(out_va + (p[15] + 169) * p[14] + 54, b"\x80\x80")
        if STORY == "direct_probe_stripe":
            pixels = p[14] * p[15]
            uc.mem_write(out_va, b"\x10" * pixels + b"\x80" * (pixels // 2))
            frame_id = d_.made + 1
            row_y = bytes(16 + ((x * 13 + frame_id * 17) % 220) for x in range(p[14]))
            for r_i in range(407, 413):
                uc.mem_write(out_va + r_i * p[14], row_y)
        elif not Cluster.patterned and not (STORY == "clusterresize" and p[13] == 480):
            frame_id = d_.made + 1
            row_y = bytes(16 + ((x * 13 + frame_id * 17) % 220) for x in range(p[14]))
            row_uv = bytes(64 + ((x * 29 + frame_id * 11) % 128) for x in range(p[14]))
            if Direct.ambiguous:
                row_y = bytes((16, 235)) * (p[14] // 2)
                row_uv = bytes((128,)) * p[14]
            band = 160 if p[13] >= 176 else 0
            if STORY in ("frame_delay", "frame_delay8") and p[13] >= 856:
                band = 338
            for r_i in range(16):
                uc.mem_write(out_va + (band + r_i) * p[14], row_y)
            for r_i in range(max(0, band // 2 - 1), min(p[15] // 2, (band + 16) // 2 + 1)):
                uc.mem_write(out_va + (p[15] + r_i) * p[14], row_uv)
        if Cluster.motion and p[13] >= 856:
            pitch, rows = p[14:16]
            crop = out_va + 338 * pitch
            if Cluster.motion == "scroll":
                uc.mem_write(crop, row_y * 480)
            elif Cluster.motion == "map":
                uc.mem_write(crop + 240 * pitch + 372, bytes([16 + (d_.made // 12) % 220]) * 8)
            elif STORY == "clusteridentical":
                Cluster.sources.add(out_va)
                uc.mem_write(crop + 479 * pitch + 693, bytes([Cluster.y, d_.made % 256]))
                uc.mem_write(out_va + (rows + 408) * pitch + 692, bytes([Cluster.u, Cluster.v]))
        if track_frames:
            seq = Car.sent.index(d) if d in Car.sent else 0xFFFFFFFF
            uc.mem_write(out_va + 4, struct.pack("<I", seq))
            if trace_timing:
                outputs.append((seq, now))
        filled, offset = p[14] * p[15] * 3 // 2, 0
        if d_.burst:
            value, filled, offset = d_.burst.pop(0)
            if value:
                uc.mem_write(u32(out + 8) + offset, bytes([value]) * 8)
            d_.deaf = not d_.burst
        if STORY == "reorder_short_output" and not d_.reorder:
            filled = 748 * 856 * 3 // 2 - 1
        elif STORY == "reorder_offset_output" and not d_.reorder:
            offset = 16
            filled = p[14] * p[15] * 3 // 2 - offset
        w32(out + 0x10, filled, offset)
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
    if signal == "afterRendering()" and "beforeSynchronizing()" in links:
        deliver("beforeSynchronizing()")
    if signal == "frameSwapped()" and "directSwap" in links:
        deliver("directSwap")
    deliver(signal, *values)


def deliver(signal, *values):
    receiver, slot, _how = links[signal]
    meta = call(u32(u32(receiver)), receiver)
    strings, data = u32(meta + 4), u32(meta + 8)
    text = lambda i: bytes(uc.mem_read(strings + 16 * i + i32(strings + 16 * i + 12), i32(strings + 16 * i + 4))).decode()
    ids = {text(u32(data + 4 * (u32(data + 20) + 5 * i))) + "()": i for i in range(u32(data + 16))}
    w32(SCRATCH, 0, *[SCRATCH + 64 + 4 * i for i in range(len(values))])
    if values:
        w32(SCRATCH + 64, *values)
    Direct.in_render = signal == "afterRendering()"
    if signal == "sceneGraphInvalidated()":
        if profile:
            profile.invalidate()
        Direct.textures.clear()
        Direct.pending_gpu.clear()
    call(u32(meta + 12), receiver, 0, ids[slot], SCRATCH)
    Direct.in_render = False
    if signal == "frameSwapped()":
        Direct.swap_seq += 1
        Direct.prune_gpu()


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
        if updates and not exiting and layout[-1] not in (2, 7) and now >= Direct.delay_render_until:
            updates = 0
            emit("afterRendering()")
            if Direct.withhold_swaps > 0:
                Direct.withhold_swaps -= 1
            else:
                emit("frameSwapped()")
        if ran and any(t.wake <= now or (t.on and t.on()) for t in threads) or born or pending:
            continue
        if now >= end:
            return
        soon = [end] + [t.wake for t in threads if t.wake > now] + [t[1] for t in timers.values() if t[1] > now] + [x[0] for x in soon_done]
        soon += [Decoder.ready] * (Decoder.ready > now)
        soon += [Direct.delay_render_until] * (Direct.delay_render_until > now)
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
    7: (0, 0, 0, 0, 0, 0, 7),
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


def start(before=lambda: None, initial_state=3, wait_ms=600, during_qt=None):
    global gui, layout
    os.makedirs(real("\\HDD7\\Qt"), exist_ok=True)
    for old in ("SD2#APL#DiPO.exe", "programs.txt", "copy-0001.log"):
        put(HOME + "data\\out\\" + old, b"old")
    layout = LAYOUTS[initial_state]
    cmd = alloc(256)
    wput(cmd, '0x00000004 0x000000E5 "" "" 0:3:1:0:0x0a:2')
    Car.begin()
    before()
    failed = STORY in ("noivi", "nogl", "noqml", "nocommand", "direct_no_egl") or (
        not graphics_enabled and STORY in MISSING_RENDERER)
    Car.delay_qt = failed or STORY in MISSING_RENDERER or during_qt is not None
    gui = Thread(base + entry, (1, 0, cmd), "first thread")
    result = run(gui)
    if Car.delay_qt:
        assert result == "qt", result
        check("only the discovery worker starts before Qt", len(born) == 1)
        if during_qt:
            during_qt()
        else:
            advance(500)
            check("startup has a provisional DiPO handle", "DiPO.exe" in files.values())
        check("discovery cannot take ownership, resize, open IPC or start playback",
              "CarPlayCoreOwner" not in owned_mutexes and not Car.written and not Car.says and not requests and
              not Decoder.use and all(name not in files.values() for name in Car.shared))
        result = run(gui)
    if failed:
        if result == "Sleep":
            threads.append(gui)
            advance(500)
        check("startup fails closed and stops discovery without display integration",
              gui.wake == NEVER and not threads and not born and not Car.written and not Car.says and
              "CarPlayCoreOwner" not in owned_mutexes and "DiPO.exe" not in files.values())
        return
    check(EXE + " starts", result == "exec")
    advance(wait_ms)


press = lambda what, value: emit("command(int,int)", what, value)
now_is = lambda *ks: tuple(props.get(n) for n in ks)
place_of = lambda x, y, w, h: (x, 1024 - y - h, w, h)
picture_size = lambda: struct.unpack_from("<6I", Car.mem, Car.CLIENT + 0x160)
told = lambda: struct.unpack_from("<4I", Car.mem, Car.TOLD + 0x18)


def connected(first_size=True):
    start(before=(lambda: None) if first_size else Car.connect, initial_state=3, wait_ms=900)
    check("launching in tile automatically requests full screen without resizing DiPO",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400 and
          not Car.written and not Car.says and picture_size() == Car.UNIT,
          (requests, shows, props))
    requests.clear()
    place(4)
    if first_size:
        advance(600)
        check("entering full screen automatically prepares full size with zero clicks",
              now_is("car", "size", "requested") == (1, 2, 1) and picture_size() == Car.OURS, props)
        Car.connect()
    else:
        advance(300)


def connected_settling():
    connected()
    advance(1000)
    check("display acquisition waits for a stable phone", not Car.says and not Car.asked_phone)


def live(where=(10, 56, 748, 856)):
    drawn.pop("at", None)
    if not props.get("requested"):
        press(2, 1)
    check("the page says that it asks", until(lambda: props["live"] == 1, 1500), props)
    check("the picture comes, in its place", until(lambda: "at" in drawn, 5000) and drawn["at"] == place_of(*where) and now_is("live", "pictureHeight") == (2, where[3]), (drawn, props))


def graphics():
    path = HOME + "data\\graphics.txt"
    put(path, b"x" * 40000)
    if STORY == "graphics" or STORY in MISSING_RENDERER:
        for mount in ("UH", "UH0other", "UH12", "UH13"):
            put("\\" + mount + "\\keep", b"test")
        put("\\UH1", b"regular file")
    if STORY == "graphics_fence_retry":
        Direct.destroy_sync_failures = 1
    if STORY in ("graphics_error", "graphics_lost"):
        Direct.gl_error = 0x507 if STORY == "graphics_lost" else 0x502
    frame_trace.bindings = {0x84C0: 76, 0x84C1: 77}
    Direct.fbo, Direct.read_fbo, Direct.cur_prog = 51, 52, 53
    Direct.caps = {0x0BE2, 0x0C11}
    Graphics.sampler = 54
    Graphics.buffers = {0x88EB: 55, 0x88EC: 56}
    pixel = [800, 4, 5, 8, 820, 6, 7, 1]
    Graphics.pixel.update(zip(Graphics.pixel, pixel))
    start()
    if STORY in ("graphics_retry", "graphics_exhausted"):
        for _ in range(5):
            emit("afterRendering()")
        advance(300)
        if STORY == "graphics_exhausted":
            check("bounded writer attempts", Graphics.attempts == 3 and not Graphics.writes and Graphics.calls["eglGetCurrentContext"] == 1)
            return
        check("one retry after thread creation failure", Graphics.attempts == 2)
    raw = Path(real(path)).read_bytes()
    check("report ends with completion marker", raw.endswith(b"report_complete=1\n"))
    sys.path.insert(0, str(OUT.parents[1]))
    from ihu import manifest
    version = manifest.read_conf(OUT.parents[1] / "app" / "app.conf")["VersionName"]
    version += "-graphics"
    check("bounded report before phone connection", len(raw) <= 32768 and raw.startswith(f"iPlayView={version}\n".encode())
          and not Car.written and not Car.says and not Direct.reads and not Direct.finishes)
    report = dict(line.split("=", 1) for line in raw.decode("ascii").splitlines())
    calls = Graphics.calls
    check("Qt state and resources preserved", Graphics.vao == 42 and frame_trace.bindings == {0x84C0: 76, 0x84C1: 77}
          and frame_trace.unit == 0x84C1 and not Direct.syncs and not Direct.images and not Graphics.pattern
          and (Direct.fbo, Direct.read_fbo, Direct.cur_prog, Graphics.sampler) == (51, 52, 53, 54)
          and Direct.caps == {0x0BE2, 0x0C11} and Graphics.buffers == {0x88EB: 55, 0x88EC: 56}
          and list(Graphics.pixel.values()) == pixel and drawn.get("last", (0, 0, 768, 1024)) == (0, 0, 768, 1024))
    if STORY in MISSING_RENDERER:
        check("missing renderer functions preserve inventory", report[MISSING_RENDERER[STORY]] == "missing"
              and report["GL_EXTENSIONS"] == Graphics.gl and report["EGL_EXTENSIONS"] == Graphics.egl
              and report["playback"].startswith("disabled") and report["fence.poll_zero_timeout"] == "skipped"
              and not any(calls[n] for n in ("glGetError", "glGenVertexArrays", "glCreateShader", "eglCreateSyncKHR")))
        check("blocked tile releases discovery without ownership or automatic USB access",
              props["car"] == -1 and not usb_scans and "DiPO.exe" not in files.values() and
              "CarPlayCoreOwner" not in owned_mutexes, props)
        press(9, 1)
        advance(400)
        check("missing renderer inventory exports directly from tile",
              props["reportStatus"] == 2 and Path(real(r"\UH12\iPlayView-graphics.txt")).read_bytes() == raw, props)
        place(4)
        Car.connect()
        press(2, 1)
        advance(1200)
        check("playback disabled", now_is("car", "requested") == (-1, 0) and not Car.written and not Car.says and not Direct.images, props)
    elif STORY in QUERY_ERRORS:
        check("failed snapshot never mutates transfer state or binds an FBO",
              Graphics.failed_query is None and not any(calls[n] for n in
              ("glBindBuffer", "glPixelStorei", "glBindFramebuffer", "glGenFramebuffers", "glReadPixels")))
        if STORY in ("graphics_unit", "graphics_sampler"):
            check("failed Qt snapshot only unwinds a temporary texture switch",
                  report["offscreen.snapshot"] == "failed" and calls["glActiveTexture"] == (2 if STORY == "graphics_sampler" else 0)
                  and not any(calls[n] for n in ("glDisable", "glBindSampler", "glUseProgram", "glBindTexture", "glViewport")))
        else:
            check("failed transfer snapshot restores Qt", report["framebuffer.rgba"] == "failed" and report["offscreen.restore"] == "passed")
    elif STORY == "graphics_fence_retry":
        check("diagnostic retries the same live fence once and reports both results",
              calls["eglDestroySyncKHR"] == 2 and calls["eglCreateSyncKHR"] == 1
              and report["fence.destroy"] == "failed" and report["fence.destroy_retry"] == "passed")
    elif STORY == "graphics_retry":
        check("probes only run once", calls["eglCreateSyncKHR"] == calls["glGenVertexArrays"] == 1)
    elif STORY == "graphics_no_context":
        check("no GL calls without a current context", "no current" in report["context"] and not calls["glGetString"])
    elif STORY == "graphics_bounds":
        check("oversized extension strings marked", all(report[k].endswith(" [truncated]") for k in ("GL_EXTENSIONS", "EGL_EXTENSIONS")))
    elif STORY == "graphics_partial":
        check("missing indexed extension and GL sync entry points leave other probes available",
              report["glGetStringi"] == report["glFenceSync"] == "missing" and report["GL_EXTENSIONS"] == Graphics.gl
              and report["gl_sync.poll_zero_timeout"] == "skipped" and report["fence.poll_zero_timeout"] == "signaled"
              and report["EGL_CLIENT_APIS"] == "(unavailable)" and report["pixels.nv12_rgba"] == "passed"
              and not calls["glGetStringi"] and not calls["glFenceSync"])
    elif STORY == "graphics_lost":
        check("GL calls stop on context loss", report["context"] == "lost" and calls["glGetString"] == 1
              and not calls["glGetIntegerv"] and not calls["glCreateShader"] and not calls["eglCreateSyncKHR"])
    elif STORY == "graphics_error":
        check("inventory survives prior GL errors without probing", report["GL_EXTENSIONS"] == Graphics.gl
              and report["probes"] == "skipped (prior GL error)"
              and not any(calls[n] for n in ("glGenVertexArrays", "glCreateShader", "eglCreateSyncKHR")))
    elif STORY == "graphics_link_failure":
        check("failed links cleaned up without rendering", report["shader.rgba"] == report["shader.bgra"] == "failed"
              and calls["glDeleteShader"] == 4 and calls["glDeleteProgram"] == 2 and not calls["glDrawArrays"])
    elif STORY == "graphics_bad_pixels":
        check("readback detects incorrect pixels", report["pixels.nv12_bgra"] == report["pixels.nv12_rgba"] == "failed"
              and calls["glReadPixels"] == 2)
    elif STORY == "graphics_incomplete":
        check("no draws into incomplete target", report["framebuffer.rgba"] == "failed"
              and not calls["glReadPixels"] and not calls["glDrawArrays"] and calls["glDeleteFramebuffers"] == 1)
    else:
        check("raw GL and EGL identity", report["GL_VENDOR"] == "Vendor" and report["GL_RENDERER"] == "Demo GPU"
              and report["GL_VERSION"] == "OpenGL ES 3.0" and report["GL_SHADING_LANGUAGE_VERSION"] == "OpenGL ES GLSL ES 3.00"
              and report["EGL_VENDOR"] == "EGL vendor" and report["EGL_VERSION"] == "1.4" and report["EGL_CLIENT_APIS"] == "OpenGL_ES"
              and report["GL_EXTENSIONS"] == Graphics.gl and report["EGL_EXTENSIONS"] == Graphics.egl)
        check("ES 3 limits and indexed extension inventory",
              calls["glGetStringi"] == int(report["GL_NUM_EXTENSIONS"]) == len(Graphics.gl.split())
              and report["GL_MAJOR_VERSION"] == "3" and report["GL_MINOR_VERSION"] == "0"
              and report["GL_MAX_TEXTURE_SIZE"] == "4096" and report["GL_MAX_SAMPLES"] == "8")
        check("core probes run without ES 2 extension names",
              all(report[k] == "passed" for k in ("extensions.indexed", "vao.bind_restore", "texture.R8", "texture.RG8",
                  "shader.bgra", "shader.rgba", "pixels.nv12_bgra", "pixels.nv12_rgba", "offscreen.restore", "fence.destroy"))
              and report["gl_sync.poll_zero_timeout"] == "pending" and report["fence.poll_zero_timeout"] == "signaled"
              and report["native_pixmap.NV12_import"] == "untested" and calls["glReadPixels"] == calls["glDeleteProgram"] == 2
              and calls["glDeleteShader"] == 4 and calls["glDeleteTextures"] == 5
              and all(calls[n] == 1 for n in ("glDeleteVertexArrays", "glDeleteSync", "eglClientWaitSyncKHR", "eglDestroySyncKHR")))
        check("graphics startup only captures locally", not usb_scans and Graphics.writes == [path])
        place(4)
        press(9, 1)
        advance(400)
        check("first valid USB mount receives identical bytes", Path(real("\\UH12\\iPlayView-graphics.txt")).read_bytes() == raw)
        check("graphics export confirmed", props["reportStatus"] == 2 and len(usb_scans) == 1)
        advance(200)
        Car.connect()
        live()
        place(3)
        check("Home restores factory state", until(lambda: Decoder.freed == 1 and picture_size() == Car.UNIT, 3000)
              and not Direct.syncs and not Direct.images)
    emit("sceneGraphInvalidated()")
    emit("afterRendering()")
    advance(300)
    expected = [path] + (["\\UH12\\iPlayView-graphics.txt"] if STORY == "graphics" or STORY in MISSING_RENDERER else [])
    check("single capture across redraws and context rebuild", Graphics.writes == expected and calls["eglQueryString"] <= 4)


graphics_unit = graphics_sampler = graphics_fbo = graphics_buffer = graphics_pixel = graphics_fence_retry = graphics
graphics_retry = graphics_exhausted = graphics_no_error = graphics_no_target = graphics_no_proc = graphics
graphics_lost = graphics_partial = graphics_error = graphics_bounds = graphics_no_context = graphics
graphics_link_failure = graphics_bad_pixels = graphics_incomplete = graphics


def boot_phone():
    reads = []
    Car.on_read = lambda addr: reads.append((addr, Car.get(Car.SESSION)))

    def during_qt():
        advance(500)
        if STORY == "boot_during":
            Car.connect()
        advance(9500)
        sessions = [value for addr, value in reads if addr == Car.SESSION]
        check("the worker observes the current connection during a slow Qt launch",
              sessions and sessions[-1] == (1 if STORY == "boot_empty" else 4) and
              (STORY != "boot_during" or sessions[0] == 1), sessions)
        check("only code verification and phone discovery run before Qt finishes",
              all(0x1E000 <= addr < 0x38000 or addr == Car.SESSION for addr, _ in reads) and
              len(process_scans) == 1 and len(threads) == 1)
        reads.clear()
        if STORY == "boot_unplug":
            Car.unplug()
        elif STORY == "boot_rival":
            running.append("Lysview.exe")
        elif STORY == "boot_replaced":
            running.insert(2, "replacement.exe")
            Car.ID += 1
            Car.put(0x1E000, 0)
        elif STORY in ("boot_camera", "boot_call"):
            Car.put(Car.STATUS, int(STORY == "boot_call"))

    start(before=Car.connect if STORY not in ("boot_empty", "boot_during") else lambda: None,
          initial_state=4, during_qt=during_qt)
    if diag_enabled:
        log = Path(real(HOME + r"data\startup.txt")).read_bytes()
        check("startup diagnostics distinguish early phone detection from playback readiness",
              log.index(b"stage=discovery") < log.index(b"stage=qt") < log.index(b"stage=worker") and
              log.count(b"stage=early_phone") == int(STORY != "boot_empty") and
              (STORY == "boot_empty" or log.index(b"stage=early_phone") < log.index(b"stage=shell")), log)
    if STORY in ("boot_rival", "boot_replaced", "boot_touch_failed"):
        expected = {"boot_rival": -3, "boot_replaced": -2, "boot_touch_failed": -1}[STORY]
        check("a changed process, competing owner or failed touch startup drops the early handle",
              props["car"] == expected and not props["requested"] and not Car.says and not Car.written and
              "DiPO.exe" not in files.values() and not owned_mutexes.get("CarPlayCoreOwner"), props)
        return
    check("setup rechecks current state without repeating code verification",
          any(addr == Car.CLIENT_PTR for addr, _ in reads) and not any(addr == 0x1E000 for addr, _ in reads))
    if STORY in ("boot_camera", "boot_call"):
        check("the current camera or call blocks activation", props["covered"] and not props["requested"] and
              not Car.written and not Car.says and not requests, props)
    elif STORY in ("boot_empty", "boot_unplug"):
        check("an absent phone waits at the full size without a display claim",
              now_is("car", "size", "requested") == (1, 2, 1) and not Car.says, props)
    else:
        check("an early phone starts without a tap", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


boot_during = boot_empty = boot_unplug = boot_rival = boot_replaced = boot_camera = boot_call = boot_touch_failed = boot_phone


def boot_worker_failed():
    start(initial_state=4)
    check("worker creation failure disables playback", props["car"] == -1 and not props["requested"] and
          not process_scans and not Car.written and not Car.says, props)
    host_quit()
    advance(500)
    check("shutdown does not wait for an unstarted worker", exit_state.get("rc") == 0, exit_state)


def boot_probe_failed():
    Car.blocked_read, Car.failed_reads = Car.SESSION, 1

    def during_qt():
        advance(500)
        check("a failed early read closes the provisional handle", not Car.failed_reads and "DiPO.exe" not in files.values())

    start(before=Car.connect, initial_state=4, during_qt=during_qt)
    check("normal startup retries immediately after a failed early probe", props["car"] == 2 and
          props["requested"] and len(process_scans) >= 2, props)
    check("video still starts", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def boot_wait():
    slot = running.index("DiPO.exe")
    running.pop(slot)
    start(initial_state=3, wait_ms=2500)
    check("no takeover before DiPO is running",
          props["car"] == 0 and not requests and not Car.written and not Car.says, props)
    running.insert(slot, "DiPO.exe")
    check("late DiPO startup triggers one full-screen request", until(lambda: len(requests) == 1, 3000), requests)
    place(4)
    check("waits at full size for a wired phone",
          until(lambda: picture_size() == Car.OURS and props["requested"], 1500), props)
    Car.connect()
    check("phone arrival starts video without a tap",
          until(lambda: props["live"] == 2 and "at" in drawn, 5000) and len(requests) == 1, props)


def usb_partial_layout():
    global layout
    layout = (10, 56, 748, 480, 10, 56, 4)
    emit("notifyDidSetWidgetState()")


def usb_takeover():
    global layout
    if STORY == "usb_preconnected":
        start(before=Car.connect, initial_state=4, wait_ms=150)
    elif STORY == "usb_manual":
        autolaunch_timeout()
        requests.clear()
        emit("fullScreenAsked()")
        check("the button requests fullscreen", len(requests) == 1, requests)
        requests.clear()
        place(4)
        advance(600)
    else:
        if STORY == "usb_firstdraw":
            Direct.delay_render_until = now + 20000
        start(initial_state=4, wait_ms=8000)
    if STORY == "usb_firstdraw":
        check("waiting before the first draw leaves DiPO alone", props["requested"] and not Car.written and not Car.says)
        Car.connect()
    elif STORY != "usb_preconnected":
        check("fullscreen is waiting for USB", picture_size() == Car.OURS and props["requested"], props)
        if STORY == "usb_home":
            place(3)
        if STORY in ("usb_early_hide", "usb_idle_hide", "usb_early_unplug"):
            place(2)
            advance(1800 if STORY == "usb_idle_hide" else 250)
        Car.connect()
    if STORY == "usb_live":
        live()
        advance(2200)
    if STORY == "usb_resize":
        usb_partial_layout()
        advance(100)
    if STORY == "usb_silent":
        layout = LAYOUTS[2]
    elif STORY == "usb_connecting_tile":
        Car.said(3)
        place(3)
    elif STORY in ("usb_connecting_home", "usb_staged"):
        place(3)
    elif STORY not in ("usb_home", "usb_tile", "usb_live", "usb_early_hide", "usb_idle_hide", "usb_early_unplug"):
        place(2)
    advance(300)
    if STORY in ("usb_timeout", "usb_slow_native"):
        advance(13000 if STORY == "usb_timeout" else 6500)
    if STORY == "usb_early_unplug":
        Car.unplug()
        advance(500)
        Car.connect()
        advance(500)
    if STORY == "usb_slow_video":
        Car.said(3)
        advance(1200)
        check("no fullscreen request while native playback is still starting", not requests, requests)
        Car.said(6)
        advance(600)
    Car.said(3)
    Car.phone_takes()
    native_at = now
    if STORY in ("usb_tile", "usb_live"):
        place(3)
    if STORY == "usb_staged":
        place(2)
    advance(300)
    check("the factory page gets time to settle", not requests, requests)
    return native_at


def usb_cancel():
    usb_takeover()
    if STORY == "usb_cancel":
        press(2, 0)
    elif STORY == "usb_unplug":
        Car.unplug()
    interruptions = {"usb_camera": 0, "usb_call": 1, "usb_popup": 5, "usb_other": 6}
    if STORY in interruptions:
        Car.said(interruptions[STORY])
        advance(600)
        Car.said(3)
    advance(6000)
    check("no automatic return after interruption or deliberate exit",
          not requests and not props["requested"], (requests, props))


usb_home = usb_connecting_home = usb_preconnected = usb_live = usb_timeout = usb_cancel
usb_camera = usb_call = usb_popup = usb_unplug = usb_other = usb_cancel
usb_idle_hide = usb_early_unplug = usb_cancel


def usb_hidden():
    native_at = usb_takeover()
    check("USB takeover prompts one fullscreen request after settling",
          until(lambda: requests, 2000) and requests[0] - native_at >= 700, (requests, props))
    advance(6000 if STORY == "usb_denied" else 400)
    check("Sensus owns the stream until fullscreen is granted",
          len(requests) == 1 and not props["requested"] and not props["pictureHeight"] and
          not Car.says and Car.stream and not Cluster.active(), (requests, props, Car.says))
    if STORY == "usb_denied":
        return
    if STORY == "usb_grant_tile":
        place(3)
        advance(1200)
        check("a grant through the tile does not repeat the fullscreen request", len(requests) == 1, requests)
    if STORY in ("usb_split_grant", "usb_split_unplug"):
        usb_partial_layout()
        advance(1000)
        check("partial bounds cannot start playback or trigger another request",
              not props["requested"] and not Car.says and len(requests) == 1, (props, requests))
    if STORY in ("usb_grant_unplug", "usb_split_unplug", "usb_expired_grant", "usb_grant_cancel",
                 "usb_grant_reconnect", "usb_grant_call", "usb_grant_camera", "usb_grant_media", "usb_grant_other",
                 "usb_grant_stopped", "usb_grant_stop_during_will", "usb_expired_staged", "usb_cancelled_staged"):
        if STORY in ("usb_expired_grant", "usb_expired_staged"):
            advance(6000)
        elif STORY in ("usb_grant_cancel", "usb_cancelled_staged"):
            press(2, 0)
        elif STORY == "usb_grant_stop_during_will":
            soon_done.append((now + 50, Car.stop))
        elif STORY in ("usb_grant_media", "usb_grant_other", "usb_grant_stopped"):
            if STORY == "usb_grant_stopped":
                Car.stop()
            else:
                Car.said(2 if STORY == "usb_grant_media" else 6)
            advance(500)
        elif STORY in ("usb_grant_call", "usb_grant_camera"):
            Car.said(int(STORY == "usb_grant_call"))
            advance(500)
            Car.said(3)
            Car.phone_takes()
            advance(500)
        else:
            Car.unplug()
            if STORY == "usb_grant_reconnect":
                advance(700)
                Car.connect()
                advance(700)
        writes = len(Car.written)
        if STORY in ("usb_expired_staged", "usb_cancelled_staged"):
            if STORY == "usb_cancelled_staged":
                advance(6000)
            place(3)
            advance(1000)
            check("stale tile grants cannot rearm fullscreen requests", len(requests) == 1, requests)
            usb_partial_layout()
            advance(500)
        place(4)
        advance(1500)
        check("a stale grant leaves stock settings and playback alone",
              not props["requested"] and picture_size() == Car.UNIT and len(Car.written) == writes
              and not Car.says and len(requests) == 1, (props, Car.written[writes:], requests))
        return
    if STORY == "usb_grant_transition":
        soon_done.append((now + 50, lambda: Car.said(6)))
    place(4)
    if STORY == "usb_firstdraw":
        advance(600)
        check("the grant waits for ES 3 validation", props["requested"] and not Car.written and not Car.says, props)
        Direct.delay_render_until = 0
        emit("afterRendering()")
    expected = (10, 244, 748, 480) if STORY in ("usb_firstdraw", "usb_early_hide") else (10, 56, 748, 856)
    check("fullscreen playback starts without reopening the app",
          until(lambda: props["live"] == 2 and "at" in drawn, 6500) and
          drawn["at"] == place_of(*expected), (props, Car.says, drawn))
    place(3)
    advance(2000)
    check("Home still exits after USB return", len(requests) == 1 and not props["requested"], (requests, props))


usb_firstdraw = usb_tile = usb_staged = usb_silent = usb_denied = usb_manual = usb_hidden
usb_resize = usb_split_grant = usb_grant_unplug = usb_split_unplug = usb_expired_grant = usb_hidden
usb_connecting_tile = usb_grant_stop_during_will = usb_hidden
usb_grant_tile = usb_grant_cancel = usb_grant_reconnect = usb_hidden
usb_grant_call = usb_grant_camera = usb_grant_media = usb_grant_other = usb_grant_stopped = usb_hidden
usb_expired_staged = usb_cancelled_staged = usb_grant_transition = usb_hidden
usb_early_hide = usb_slow_native = usb_slow_video = usb_hidden


def usb_brief_live():
    global layout
    connected()
    live()
    if STORY == "usb_established":
        advance(3500)
    if STORY != "usb_brief_home":
        Car.said(3)
    if STORY == "usb_brief_delayed":
        Car.stop()
    if STORY == "usb_brief_silent":
        layout = LAYOUTS[2]
    elif STORY == "usb_brief_tile":
        place(3)
    elif STORY == "usb_brief_home":
        place(3)
        advance(13000)
        check("Home immediately after the first frame keeps the launcher idle",
              not requests and not props["requested"] and not Car.stream, (props, requests))
        if diag_enabled:
            log = Path(real(HOME + r"data\handoff.txt")).read_bytes()
            check("Home ends the observed first picture without a return request",
                  b"event=3 from=3 to=0 reason=15\n" in log, log)
        return
    else:
        if STORY == "usb_brief_staged":
            place(3)
            advance(500)
            check("a live tile alone cannot request a return", not requests, requests)
        elif STORY == "usb_brief_partial":
            usb_partial_layout()
            advance(250)
        place(2)
    if STORY == "usb_brief_delayed":
        advance(1800)
        check("native video is allowed to start after the first picture", not requests, requests)
        Car.phone_takes()
    advance(500)
    check("native takeover releases the app picture before any return",
          not requests and not props["requested"] and not props["pictureHeight"] and
          not Cluster.active() and Car.stream and Car.says == [3], (props, requests, Car.says))
    writes = len(Car.written)
    if STORY == "usb_brief_cancel":
        press(2, 0)
    if STORY in ("usb_brief_cancel", "usb_established"):
        advance(13000)
        check("cancel and deliberate factory handoffs keep native playback",
              not requests and not props["requested"] and len(Car.written) == writes and Car.stream,
              (props, requests, Car.written[writes:]))
        if STORY == "usb_established" and diag_enabled:
            log = Path(real(HOME + r"data\handoff.txt")).read_bytes()
            check("the trace includes departures that did not start recovery",
                  b"event=1 from=4 to=2 reason=0\n" in log and b"event=2 from=2 to=0 reason=5\n" in log, log)
        return
    check("a brief first picture still permits a single fullscreen request",
          until(lambda: requests, 2000) and len(requests) == 1 and len(Car.written) == writes and Car.stream,
          (props, requests, Car.written[writes:]))
    place(4)
    check("granted fullscreen resumes playback without a tap",
          until(lambda: props["pictureHeight"] == 856 and props["live"] == 2, 6500), (props, Car.says))
    if diag_enabled:
        log = Path(real(HOME + r"data\startup.txt")).read_bytes()
        check("startup log identifies takeover, request and grant",
              all(log.count(b"stage=usb_" + stage + b"\n") == 1 for stage in
                  (b"early_live", b"native", b"request", b"grant")), log)
    place(3)
    advance(1800)
    check("Home remains effective after automatic return", len(requests) == 1 and not props["requested"], props)


usb_brief_tile = usb_brief_silent = usb_brief_cancel = usb_established = usb_brief_live
usb_brief_staged = usb_brief_partial = usb_brief_delayed = usb_brief_home = usb_brief_live


def usb_black():
    global layout
    connected()
    if STORY == "usb_black_tile":
        advance(300)
        Car.said(3)
        place(3)
    else:
        place(2)
        advance(300)
        Car.said(3)
    advance(2200)
    check("a CarPlay page without video gets time to start",
          not requests and not Car.says and not Car.stream and not props["requested"], (requests, props, Car.says))
    writes = len(Car.written)
    if STORY == "usb_black_cancel":
        press(2, 0)
        advance(13000)
        check("Cancel stops black tile recovery", not requests and len(Car.written) == writes, (requests, props))
        return
    check("a stable native page can recover even if no video arrives",
          until(lambda: requests, 2000) and len(requests) == 1 and not Car.says and len(Car.written) == writes,
          (requests, props, Car.written[writes:]))
    if STORY in ("usb_black_stale", "usb_black_stopped", "usb_black_silent_stale", "usb_black_partial_stale"):
        if STORY == "usb_black_partial_stale":
            usb_partial_layout()
            advance(500)
        if STORY == "usb_black_stopped":
            Car.phone_takes()
            advance(500)
            Car.stop()
        else:
            Car.said(6)
        if STORY == "usb_black_silent_stale":
            layout = LAYOUTS[4]
        else:
            advance(500)
            place(4)
        advance(4000)
        check("a factory page that closed cannot grant a stale recovery",
              not props["requested"] and not Car.says and len(Car.written) == writes, (props, Car.says))
        return
    place(4)
    check("a grant starts a fresh playback session after a black native tile",
          until(lambda: props["pictureHeight"] == 856 and "at" in drawn, 6500) and len(requests) == 1,
          (props, requests, Car.says))
    if diag_enabled:
        log = Path(real(HOME + r"data\handoff.txt")).read_bytes()
        check("the trace distinguishes native CarPlay without video and a successful return",
              b"event=3 from=7 to=5 reason=0\n" in log and b"event=4 from=5 to=1 reason=0\n" in log, log)


usb_black_tile = usb_black_cancel = usb_black_stale = usb_black_stopped = usb_black
usb_black_silent_stale = usb_black_partial_stale = usb_black


def usb7_depart():
    global layout
    layout = LAYOUTS[7]
    emit("notifyWillSetWidgetState()")
    emit("notifyDidSetWidgetState()")
    return now


def usb7_native_will():
    global layout
    connected()
    if STORY.startswith("usb7_prepare_"):
        Car.opening_ring = False
        check("the worker is opening the USB ring", until(lambda: Car.opening_ring, 1500))
    emit("notifyWillSetWidgetState()")
    advance(500)
    check("a pending USB layout transition defers the first display claim",
          not Car.says and not Car.get(Car.SCREEN + 0x1C) and not requests, (Car.says, requests))
    if STORY.endswith("_resume"):
        emit("notifyDidSetWidgetState()")
        check("a confirmed unchanged fullscreen layout permits playback",
              until(lambda: props["pictureHeight"] == 856, 4000) and not requests, props)
        return
    Car.said(3)
    Car.phone_takes()
    layout = LAYOUTS[7]
    emit("notifyDidSetWidgetState()")
    advance(500)
    check("native activation during Will prompts one request without an app display claim",
          len(requests) == 1 and not Car.says and not props["requested"] and
          Car.stream and picture_size() == Car.UNIT, (props, requests, Car.says))


usb7_prepare_will = usb7_prepare_resume = usb7_native_resume = usb7_native_will


def usb7_return(departed, dongle=False):
    advance(591 - (now - departed))
    check("one request precedes the observed layout 7 shutdown",
          len(requests) == 1 and departed <= requests[0] < departed + 400 and
          not props["requested"] and not props["pictureHeight"] and not Cluster.active() and
          picture_size() == Car.UNIT and Car.says == [3], (props, requests, Car.says))
    if dongle and STORY not in ("usb7_dongle_late", "usb7_owner_late", "usb7_dongle_silent"):
        check("the confirmed request follows the layout acknowledgement and precedes hiding the window",
              layout_events[-3:] == ["did", "request", "hide"], layout_events)
    if STORY.endswith("_shutdown"):
        host_quit()
        check("a pending request allows Qt to exit cleanly with Sensus still in control",
              until(lambda: gui not in threads, 1000) and exit_state.get("rc") == 0 and
              exit_state["stream"] and exit_state["status"] == 3 and exit_state["owner"] == 3 and
              len(requests) == 1 and Car.says == [3], exit_state)
        if diag_enabled:
            log = Path(real(HOME + r"data\handoff.txt")).read_text()
            release = "event=10 from=6 to=6 reason=0" if dongle else "event=10 from=6 to=3 reason=3"
            departure = "event=1 from=4 to=7 reason=0"
            check("release and layout 7 departure follow the recorded device order",
                  release in log and departure in log and (log.index(release) < log.index(departure)) == dongle and
                  re.search(r"event=12 from=0 to=\d+ reason=0\n", log), log)
            check("diagnostics capture the hidden geometry, request and normal event loop exit",
                  all(e in log for e in ("event=30 from=4 to=1", "event=31 from=4 to=7 reason=0",
                        "event=32 from=0 to=0 reason=7", "event=33 from=0 to=0 reason=7",
                        "event=34 from=0 to=0 reason=7", "event=35 from=1 to=0 reason=7",
                        "event=3 from=4 to=5 reason=0", "event=36 from=0 to=0 reason=0")), log)
            run = parse_diag_runs()[1][-1]
            frames = run["center_frames"]
            check("session history matches the device frame counts",
                  (frames["arrived"], frames["decoded"]) == ((4, 4) if dongle else (21, 0)), frames)
            if dongle:
                check("the confirmed handoff does not cancel the reconnect wait", "event=45 " not in log, log)
            if not dongle:
                check("the wired stream closes before any OMX feed",
                      run["center_timings_us"]["arrive_to_feed [ring_read -> omx_empty_buf]"]["n"] == 0)
        return
    if STORY in ("usb7_wired_input", "usb7_stale", "usb7_grant_home", "usb7_grant_hidden", "usb7_grant_cancel", "usb7_split_owner"):
        if STORY == "usb7_wired_input":
            Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        elif STORY == "usb7_stale":
            Car.said(6)
        elif STORY == "usb7_grant_cancel":
            press(2, 0)
        elif STORY == "usb7_split_owner":
            usb_partial_layout()
            Car.put(Car.SCREEN + 0x1C, 1)
        else:
            place(3 if STORY == "usb7_grant_home" else 2)
        advance(400)
        writes = len(Car.written)
        place(4)
        advance(1500)
        check("a stale layout 7 grant leaves the factory display alone",
              not props["requested"] and len(Car.written) == writes and len(requests) == 1, (props, requests))
        return
    if STORY == "usb7_split_grant":
        usb_partial_layout()
        advance(400)
        check("partial layout 4 keeps the layout 7 request pending",
              not props["requested"] and len(requests) == 1, (props, requests))
    writes = len(Car.written)
    place(4)
    if STORY in ("usb7_drain_unplug", "usb7_drain_stop", "usb7_drain_repeat", "usb7_drain_owner"):
        writes = len(Car.written)
        check("a grant during decoder shutdown waits before starting a new session",
              props["stopping"] and not props["requested"] and len(requests) == 1, (props, requests))
        if STORY == "usb7_drain_unplug":
            Car.unplug()
        elif STORY == "usb7_drain_stop":
            Car.stop()
        elif STORY == "usb7_drain_owner":
            Car.put(Car.SCREEN + 0x1C, 2)
        else:
            usb7_depart()
        advance(2000)
        check("the grant is rechecked after shutdown and cannot start another recovery",
              len(Car.written) == writes and not props["requested"] and len(requests) == 1, (props, requests))
        return
    check("a matching grant starts fullscreen video",
          until(lambda: props["pictureHeight"] == 856 and props["live"] == 2, 6500), (props, Car.says))
    if dongle:
        check("the grant adopts the existing native stream without another display claim",
              not props["reconnecting"] and Car.says == [3] and
              not any(a in (Car.ASK, Car.STATUS, Car.SCREEN + 0x1C, Car.STREAM) for a, _ in Car.written[writes:]),
              (props, Car.says, Car.written[writes:]))
    Car.said(3)
    usb7_depart()
    advance(6000)
    check("a second departure cannot repeat recovery", len(requests) == 1 and not props["requested"], requests)
    if dongle and diag_enabled:
        log = Path(real(HOME + r"data\handoff.txt")).read_text()
        check("native recovery rechecks layout after the grant and resumes within the original deadline",
              re.search(r"event=4 from=5 to=1 reason=0.*event=42 .*event=43 from=4 to=3 reason=1.*"
                        r"event=44 from=\d{1,4} to=856 reason=0", log, re.S) and "event=45 " not in log, log)


def usb7_wired():
    connected()
    Decoder.transition_delay = 1100
    deadline = now + 2500
    while len(Car.sent) < 21 and now < deadline:
        advance(5)
    Decoder.transition_delay = 0
    check("the wired stream reaches 21 arrivals while OMX is still opening",
          len(Car.sent) == 21 and not Decoder.given and not Decoder.made and props["requested"], props)
    Car.said(3)
    if STORY == "usb7_black":
        Car.stop()
    usb7_return(usb7_depart())


usb7_wired_input = usb7_wired_shutdown = usb7_black = usb7_stale = usb7_wired
usb7_grant_home = usb7_grant_hidden = usb7_grant_cancel = usb7_split_grant = usb7_wired
usb7_drain_unplug = usb7_drain_stop = usb7_drain_repeat = usb7_wired
usb7_drain_owner = usb7_split_owner = usb7_wired


def usb7_dongle():
    global layout
    connected()
    if STORY != "usb7_dongle_established":
        Car.first_burst = 4
    live()
    advance(4500 if STORY == "usb7_dongle_established" else 1800)
    Car.car_takes(0)
    check("the car takes ownership while iPlayView is still fullscreen",
          until(lambda: picture_size() == Car.UNIT, 500) and props["layoutState"] == 4 and
          not requests and Car.says == [3], props)
    released = now
    advance(3200 if STORY == "usb7_dongle_expired" else 2188)
    if STORY == "usb7_dongle_cancel":
        press(2, 0)
    writes = len(Car.written)
    if STORY == "usb7_dongle_late":
        departed = usb7_depart()
        advance(225)
        check("layout 7 alone does not request fullscreen", not requests, requests)
    if STORY == "usb7_owner_car":
        Car.grant_delay = 2000
    Car.said(3)
    if STORY.startswith("usb7_owner_"):
        Car.put(Car.SCREEN + 0x1C, {"usb7_owner_call": 2, "usb7_owner_lent": 1}.get(STORY, 0))
        if STORY == "usb7_owner_screen":
            Car.put(Car.SCREEN_PTR, 0)
        departed = usb7_depart()
        advance(200)
        check("a native page without a phone-owned screen cannot request fullscreen", not requests, requests)
        if STORY != "usb7_owner_car":
            Car.put(Car.SCREEN_PTR, Car.SCREEN)
            Car.put(Car.SCREEN + 0x1C, 3)
            Car.phone_takes()
        if STORY != "usb7_owner_late":
            advance(1000)
            check("protected and missing screens cancel recovery", not requests, requests)
            return
    else:
        if STORY in ("usb7_held_deadline", "usb7_held_repeat"):
            Car.picture_delay = 15000
        Car.phone_takes()
    if STORY == "usb7_dongle_silent":
        layout = LAYOUTS[7]
        departed = now
    elif STORY != "usb7_dongle_late" and not STORY.startswith("usb7_owner_"):
        departed = usb7_depart()
    if STORY in ("usb7_dongle_expired", "usb7_dongle_cancel", "usb7_dongle_established"):
        advance(6000)
        check("prior owner loss cannot revive cancelled, expired or established playback",
              not requests and len(Car.written) == writes and Car.stream, (props, requests))
        return
    if STORY.startswith("usb7_held_"):
        usb7_held_grant(released, writes)
    else:
        usb7_return(departed, True)


usb7_dongle_shutdown = usb7_dongle_late = usb7_dongle_expired = usb7_dongle_cancel = usb7_dongle_established = usb7_dongle
usb7_dongle_silent = usb7_owner_car = usb7_owner_call = usb7_owner_lent = usb7_owner_late = usb7_owner_screen = usb7_dongle
usb7_held_home = usb7_held_hidden = usb7_held_cancel = usb7_held_unplug = usb7_held_camera = usb7_dongle
usb7_held_call = usb7_held_stopped = usb7_held_owner = usb7_held_timeout = usb7_held_guard = usb7_dongle
usb7_held_input = usb7_held_client = usb7_held_settings = usb7_held_told = usb7_dongle
usb7_held_session = usb7_held_gl = usb7_held_transition = usb7_held_screen = usb7_dongle
usb7_held_deadline = usb7_held_split = usb7_held_recheck = usb7_held_repeat = usb7_dongle


def usb7_held_grant(released, writes):
    advance(600)
    check("the parked request leaves the native display and touch alone",
          now_is("requested", "pictureHeight", "reconnecting") == (0, 0, 0) and
          len(requests) == 1 and len(Car.written) == writes and Car.stream and not Cluster.active(),
          (props, requests, Car.written[writes:]))
    pointers = {
        "usb7_held_client": Car.CLIENT_PTR, "usb7_held_input": Car.INPUT_PTR, "usb7_held_screen": Car.SCREEN_PTR,
        "usb7_held_settings": Car.CLIENT + 0x3C, "usb7_held_told": Car.CLIENT + 0x2C,
        "usb7_held_transition": Car.INPUT_PTR,
    }
    if STORY in pointers:
        ptr = pointers[STORY]
        old = Car.get(ptr)
        Car.mem[old + 0x400:old + 0x600] = Car.mem[old:old + 0x200]
        if STORY == "usb7_held_transition":
            usb_partial_layout()
        Car.put(ptr, old + 0x400)
        advance(300)
        if STORY == "usb7_held_transition":
            Car.put(ptr, old)
    elif STORY == "usb7_held_session":
        Car.put(Car.SESSION, 3)
    elif STORY == "usb7_held_gl":
        lose_context()
        Direct.delay_render_until = now + 800
    elif STORY == "usb7_held_timeout":
        advance(4800)
    elif STORY == "usb7_held_guard":
        put(HOME + "data\\full-try")
    elif STORY in ("usb7_held_home", "usb7_held_hidden"):
        place(3 if STORY == "usb7_held_home" else 2)
    elif STORY == "usb7_held_cancel":
        press(2, 0)
    elif STORY == "usb7_held_unplug":
        Car.unplug()
    elif STORY in ("usb7_held_camera", "usb7_held_call"):
        Car.said(int(STORY == "usb7_held_call"))
    elif STORY == "usb7_held_stopped":
        Car.stop()
    elif STORY == "usb7_held_owner":
        Car.put(Car.SCREEN + 0x1C, 1)
    elif STORY == "usb7_held_split":
        usb_partial_layout()
        advance(500)
        check("a partial grant leaves playback off", not props["requested"] and len(Car.written) == writes, props)
    place(4)
    if STORY == "usb7_held_split":
        check("the completed grant adopts the stream once",
              until(lambda: props["pictureHeight"] == 856, 1000) and len(requests) == 1 and Car.says == [3], props)
        return
    if STORY == "usb7_held_gl":
        advance(100)
        check("the grant waits for graphics without touching native state", props["requested"] and len(Car.written) == writes)
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        advance(400)
        Car.put(Car.INPUT_PTR, Car.INPUT)
    if STORY == "usb7_held_recheck":
        Car.stop()
    if STORY in ("usb7_held_deadline", "usb7_held_repeat"):
        advance(450)
        check("the grant waits for real video", props["reconnecting"] and not props["pictureHeight"], props)
        if STORY == "usb7_held_repeat":
            usb7_depart()
        else:
            advance(9700 - (now - released))
            check("the original wait remains active before its deadline", props["reconnecting"], props)
        advance(900)
        check("a repeated departure or the original deadline ends the wait without another claim",
              not props["requested"] and not props["reconnecting"] and len(requests) == 1 and
              Car.says == [3] and Car.stream, (props, requests, Car.says))
        return
    advance(1500)
    check("a stale grant or guard failure cannot restart the display",
          not props["requested"] and not props["reconnecting"] and len(requests) == 1 and
          len(Car.written) == writes and Car.says == [3], (props, requests, Car.written[writes:], Car.says))


def usb_hold():
    global layout
    connected()
    Car.first_burst = 4
    live()
    advance(1800)
    check("the adapter sends four startup pictures about 61 ms apart",
          len(Car.sent) == Decoder.made == 4 and all(60 <= b - a <= 62 for a, b in zip(Car.sent_at, Car.sent_at[1:])))
    owner = Car.SCREEN + 0x1C
    Car.put(owner, 0)
    if STORY == "usb_hold_lag":
        def delayed_stop(address):
            if address == Car.STREAM:
                Car.on_read = None
                soon_done.append((now + 12, Car.stop))
        Car.on_read = delayed_stop
    elif STORY != "usb_hold_stuck":
        Car.stop()
    if STORY == "usb_hold_stuck":
        advance(1200)
        check("an unconfirmed release fails closed without reconnecting",
              now_is("live", "requested", "reconnecting") == (-6, 0, 0) and Car.stream and Car.says == [3], props)
        return
    check("the old session yields touch, display and cluster while retaining fullscreen intent",
          until(lambda: props["reconnecting"] and not props["pictureHeight"] and
                not Cluster.active() and picture_size() == Car.UNIT, 600) and
          now_is("requested", "stopping", "layoutState") == (1, 0, 4), props)
    released = now
    writes = len(Car.written)
    press(3, 1)
    press(9, 1)
    advance(6500 if STORY == "usb_hold_slow" else 900)
    check("waiting does not write, export, touch or ask for another display",
          now_is("requested", "reconnecting", "live", "pictureHeight") == (1, 1, 0, 0) and not requests and
          not Car.fingers and not usb_scans and len(Car.written) == writes and Car.says == [3], props)
    if STORY == "usb_hold_will":
        advance(1500 - (now - released))
        emit("notifyWillSetWidgetState()")
        Car.said(3)
        Car.phone_takes()
        advance(688)
        check("a replacement during Will stays untouched until the layout is known",
              len(Car.written) == writes and not requests and Car.says == [3])
        layout = LAYOUTS[7]
        emit("notifyDidSetWidgetState()")
        usb7_return(now, True)
        return
    if STORY.startswith("usb_hold_early_"):
        Car.picture_delay = 2000
        if STORY != "usb_hold_early_home":
            Car.put(owner, 3)
            Car.said(3)
        Car.phone_takes()
        advance(600)
        check("the native stream has started but no fresh picture is available",
              now_is("live", "reconnecting", "pictureHeight") == (1, 1, 0) and len(Car.sent) == 4, props)
        if STORY == "usb_hold_early_7":
            Car.picture_delay = 200
            usb7_return(usb7_depart(), True)
            return
        if STORY == "usb_hold_early_home":
            place(3)
        else:
            Car.put(Car.STATUS, int(STORY == "usb_hold_early_call"))
            Car.put(owner, 2)
        advance(1000)
        check("Home or a cover before the first picture leaves native playback untouched",
              now_is("live", "requested", "reconnecting", "pictureHeight") == (0, 0, 0, 0) and
              Car.stream and not requests and Car.says == [3] and
              not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
        return
    if STORY.startswith("usb_hold_recheck"):
        def drop_stream(address):
            if address == Car.STATUS:
                Car.on_read = None
                Car.mem[Car.STREAM] = 0
        Car.put(owner, 3)
        Car.mem[Car.STREAM] = 1
        Car.on_read = drop_stream
        advance(450)
        check("a transient stream flag clears before confirmation and the original wait continues",
              not Car.on_read and now_is("reconnecting", "requested", "pictureHeight") == (1, 1, 0) and
              len(Car.written) == writes and Car.says == [3], props)
    if STORY == "usb_hold_home":
        place(3)
    elif STORY == "usb_hold_hidden":
        place(2)
    elif STORY == "usb_hold_silent":
        layout = LAYOUTS[3]
    elif STORY == "usb_hold_cancel":
        press(2, 0)
    elif STORY == "usb_hold_unplug":
        Car.unplug()
    elif STORY in ("usb_hold_camera", "usb_hold_call"):
        Car.said(int(STORY == "usb_hold_call"))
    elif STORY in ("usb_hold_expired", "usb_hold_owner", "usb_hold_page", "usb_hold_empty", "usb_hold_recheck_expired"):
        if STORY == "usb_hold_owner":
            Car.mem[Car.STREAM] = 1
        elif STORY in ("usb_hold_page", "usb_hold_empty"):
            Car.put(Car.STATUS, 3)
            Car.put(owner, 3)
            Car.mem[Car.STREAM] = int(STORY == "usb_hold_empty")
        advance(9700 - (now - released))
        check("waiting remains active just before the original deadline",
              props["reconnecting"] and not props["pictureHeight"] and Car.says == [3], props)
        advance(700)
        check("missing video cannot extend the original deadline",
              not props["requested"] and not props["reconnecting"] and Car.says == [3], props)
        Car.mem[Car.STREAM] = 0
    elif STORY == "usb_hold_session":
        Car.put(Car.SESSION, 2)
        Car.put(Car.SCREEN_PTR, 0, 0)
        advance(500)
        check("session two can rebuild its display and input without triggering a claim",
              props["reconnecting"] and len(Car.written) == writes and Car.says == [3], props)
        Car.put(Car.SCREEN_PTR, Car.SCREEN, Car.INPUT)
        Car.put(Car.SESSION, 4)
        check("a new ready session receives one display request",
              until(lambda: props["pictureHeight"] == 856, 1100) and
              Car.says == [3, 3] and not requests and not props["reconnecting"], props)
        place(3)
        advance(1000)
        check("Home releases a restarted session", not Car.stream and not props["requested"])
        return
    else:
        if STORY == "usb_hold_repeat":
            Car.first_burst = 4
        if STORY == "usb_hold_key":
            Car.picture_delay = 0
            Car.put(owner, 3)
        if STORY == "usb_hold_cursor":
            Car.plays = False
            cursor = u32(Car.DATA + 8)
        Car.said(3)
        Car.phone_takes()
        if STORY == "usb_hold_cursor":
            advance(325)
            check("native adoption leaves the shared reader cursor and buffered pictures intact",
                  u32(Car.DATA + 8) == cursor and u32(Car.DATA + 12) > 0 and not Car.played)
            Car.plays = True
            Car.play()
        check("a fresh phone stream resumes before the recorded takeover without a second claim",
              until(lambda: props["pictureHeight"] == 856 and props["live"] == 2, 500) and
              Decoder.made > 4 and not props["reconnecting"] and not requests and Car.says == [3] and
              not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
        if STORY == "usb_hold_sustained":
            advance(5000)
            shown = drawn["n"]
            advance(1000)
            check("confirmed full-height playback keeps draining the ring after the native reader stalls",
                  shown >= 250 and drawn["n"] - shown >= 50 and not Car.lost and
                  now_is("live", "pictureHeight") == (2, 856) and Car.says == [3],
                  (shown, drawn["n"], Car.lost, Car.says))
        if STORY == "usb_hold_repeat":
            advance(4500)
            Car.car_takes(0)
            advance(900)
            check("a second short stream cannot rearm recovery",
                  not props["requested"] and not props["reconnecting"] and not requests and Car.says == [3], props)
        else:
            place(3)
            advance(1000)
            check("Home releases the replacement exactly once",
                  not props["requested"] and not requests and not Car.stream and
                  Car.says == [3, 6] and picture_size() == Car.UNIT and not Cluster.active(), props)
        if diag_enabled and STORY != "usb_hold_recheck":
            log = Path(real(HOME + r"data\handoff.txt")).read_text()
            check("hold, replacement, layout confirmation, adoption and fresh video occur once in order",
                  re.findall(r"event=(4\d) ", log) == ["40", "41", "42", "43", "44"] and
                  ("event=11 " in log) == (STORY == "usb_hold_lag"), log)
            if STORY == "usb_hold_key":
                check("the trace reports buffered video from the release position",
                      re.search(r"event=57 from=0 to=[1-9]\d* reason=1\n", log), log)
        return
    if STORY != "usb_hold_silent":
        advance(400)
    writes = len(Car.written)
    Car.put(Car.SESSION, 4)
    Car.said(3)
    Car.phone_takes()
    advance(1300)
    check("a cancelled, expired or displaced hold never takes over a later native stream",
          now_is("requested", "reconnecting", "pictureHeight") == (0, 0, 0) and
          not requests and len(Car.written) == writes and Car.says == [3] and Car.stream, (props, requests))


usb_hold_slow = usb_hold_lag = usb_hold_stuck = usb_hold_session = usb_hold_repeat = usb_hold
usb_hold_will = usb_hold_home = usb_hold_silent = usb_hold_hidden = usb_hold_camera = usb_hold_call = usb_hold
usb_hold_cancel = usb_hold_unplug = usb_hold_expired = usb_hold_owner = usb_hold_page = usb_hold_empty = usb_hold
usb_hold_key = usb_hold_cursor = usb_hold_sustained = usb_hold_recheck = usb_hold_recheck_expired = usb_hold
usb_hold_early_home = usb_hold_early_call = usb_hold_early_camera = usb_hold_early_7 = usb_hold


def usb_interruption(kind):
    if kind == "home":
        place(3)
    elif kind == "cancel":
        press(2, 0)
    elif kind == "unplug":
        Car.unplug()
    else:
        assert kind in ("camera", "call")
        Car.said(int(kind == "call"))


def usb_settle():
    if STORY == "usb_settle_preconnected":
        connected(first_size=False)
        check("a phone already connected before fullscreen needs no stabilization wait",
              Car.says == [3] and Car.size == (748, 480), Car.says)
        live((10, 244, 748, 480))
        return
    connected()
    Car.put(Car.SESSION, 4)
    ready = now
    advance(750)
    if STORY == "usb_settle_stage":
        Car.put(Car.SESSION, 3)
        advance(120)
        Car.put(Car.SESSION, 4)
        ready = now
    elif STORY == "usb_settle_input":
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        advance(120)
        Car.put(Car.INPUT_PTR, Car.INPUT)
        ready = now
    elif STORY != "usb_settle":
        if STORY == "usb_settle_lent":
            Car.put(Car.SCREEN + 0x1C, 1)
        else:
            usb_interruption(STORY.split("_")[-1])
        advance(1800)
        check("an interrupted connection cannot make a late request",
              not Car.says and not Car.asked_phone and not requests and not props["pictureHeight"], props)
        return
    advance(ready + 999 - now)
    check("a new stage four phone keeps full height without opening the display during stabilization",
          picture_size() == Car.OURS and told() == Car.OURS[:4] and not Car.says and not Car.asked_phone and
          not Car.get(Car.SCREEN + 0x1C) and "DIPOQUEUEMEM" not in files.values(), props)
    check("one request follows a full second of stable phone identity",
          until(lambda: Car.asked_phone, 150) and 1000 <= Car.asked_phone[0] - ready < 1150, Car.asked_phone)
    live()
    check("direct USB keeps full height and does not ask Sensus to reopen", Car.says == [3] and not requests)


usb_settle_stage = usb_settle_input = usb_settle_preconnected = usb_settle
usb_settle_home = usb_settle_cancel = usb_settle_camera = usb_settle_call = usb_settle_unplug = usb_settle_lent = usb_settle


def usb_after_bounce(kind, loss, writes):
    global layout
    owner = Car.SCREEN + 0x1C
    Car.grant_delay = 20000
    advance(loss + 949 - now)
    check("the four-picture adapter gets a longer quiet period", len(Car.written) == writes and Car.says == [3])
    check("the single retry still precedes the adapter takeover",
          until(lambda: len(Car.asked_phone) == 2, 350) and 950 <= Car.asked_phone[1] - loss < 1250,
          Car.asked_phone)
    advance(Car.asked_phone[1] + 50 - now)
    check("the retry acknowledges the request without a stream",
          not Car.stream and Car.get(owner) == 3 and Car.says == [3, 3] and Decoder.made == 4)
    writes = len(Car.written)
    Car.car_takes(0)
    if kind == "cursor_race":
        def enqueue_first_after_owner_snapshot(address):
            if address == Car.STATUS:
                Car.on_read = None
                Car.put(owner, 3)
                Car.stream, Car.mem[Car.STREAM], Car.player = True, 1, "waits"
                units = settings(748, 480) + [b"\x25" + b"\x44" * 200]
                payload = b"".join(struct.pack(">I", len(unit)) + unit for unit in units)
                assert Car.write(struct.pack("<Q", 0), payload) == 0
        Car.on_read = enqueue_first_after_owner_snapshot
        check("the native reader gets the replacement keyframe", until(lambda: Car.played == 1, 150))
        check("the replacement keyframe remains available to resume after polling the release",
              until(lambda: now_is("live", "pictureHeight") == (2, 480), 850), props)
        return
    if kind == "owner":
        def change_owner(address):
            if address == Car.CLIENT + 0x160:
                Car.on_read = None
                Car.put(owner, 3)
        Car.on_read = change_owner
    if kind == "will":
        emit("notifyWillSetWidgetState()")
    advance(loss + 1534 - now)
    check("an unstarted retry yields immediately and waits without touch or display ownership",
          now_is("live", "requested", "reconnecting", "pictureHeight") == (0, 1, 1, 0) and
          not Cluster.active() and Car.says == [3, 3] and not requests and not Car.stream and
          not any(a != Car.TOLD + 0x18 for a, _ in Car.written[writes:]), (props, Car.written[writes:]))
    if kind in ("owner", "will"):
        check("a changed owner or pending layout blocks even the size restore",
              Car.on_read is None and len(Car.written) == writes, Car.written[writes:])
        if kind == "will":
            place(4)
            advance(320)
            check("deferred cleanup restores stock after Will ends under the same idle car owner", told() == Car.UNIT[:4], told())
        return
    if kind == "hidden_identity":
        place(7)
        changed_input = Car.INPUT + 0x100
        Car.mem[changed_input:changed_input + 0x80] = Car.mem[Car.INPUT:Car.INPUT + 0x80]
        Car.put(Car.INPUT_PTR, changed_input)
        advance(320)
        Car.put(owner, 3)
        Car.said(3)
        Car.phone_takes()
        advance(120)
        check("a different DiPO input cannot trigger a layout 7 grant", not requests, requests)
        return
    check("the quiet car-owned display returns to stock size", picture_size() == Car.UNIT and told() == Car.UNIT[:4])
    writes = len(Car.written)
    if kind in ("home", "cancel", "camera", "call", "unplug", "session", "expired", "rival"):
        if kind == "session":
            Car.put(Car.SESSION, 2)
            Car.put(Car.INPUT_PTR, 0)
            advance(100)
            Car.put(Car.INPUT_PTR, Car.INPUT)
            Car.put(Car.SESSION, 4)
        elif kind == "expired":
            advance(loss + 9700 - now)
            check("the original hold is still running", props["reconnecting"], props)
        elif kind == "rival":
            running.append("Lysview.exe")
        else:
            usb_interruption(kind)
        advance(600)
        Car.put(Car.SESSION, 4)
        Car.put(owner, 3)
        Car.said(3)
        Car.phone_takes()
        advance(1700)
        check("an interrupted or expired retry cannot claim a later replacement",
              not props["requested"] and not requests and Car.stream and Car.says == [3, 3] and
              len(Car.written) == writes and Decoder.made == 4, (props, Car.written[writes:]))
        return
    Car.put(owner, 3)
    if kind == "early":
        Car.picture_delay = 715
        Car.phone_takes()
    advance(loss + 1611 - now)
    if kind != "resume":
        emit("notifyWillSetWidgetState()")
    advance(loss + 1699 - now)
    Car.picture_delay = {"resume": 0, "late": 700}.get(kind, 550)
    if kind == "stock":
        Car.size = told()[:2]
        check("the factory negotiates stock height from the restored offer", Car.size == Car.UNIT[:2], Car.size)
    if kind == "grant":
        Car.first_burst = 1
    if kind != "early":
        Car.phone_takes()
    if kind == "resume":
        check("a stream that returns in stable fullscreen is adopted without a new display request",
              until(lambda: now_is("live", "pictureHeight") == (2, 856), 500) and
              Car.says == [3, 3] and not requests and
              not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
        return
    advance(loss + 1883 - now)
    emit("notifyWillSetWidgetState()")
    advance(loss + 2216 - now)
    Car.said(3)
    advance(loss + 2255 - now)
    first = int(kind != "late")
    check("the native reader gets the very first replacement keyframe during Will",
          len(Car.sent) == 4 + first and Car.played == first and Decoder.made == 4 and len(Car.written) == writes,
          (len(Car.sent), Car.played, Decoder.made, Car.written[writes:]))
    layout = LAYOUTS[7]
    emit("notifyDidSetWidgetState()")
    advance(loss + 2852 - now)
    check("layout 7 requests one grant and leaves the replacement and its input intact",
          len(requests) == 1 and loss + 2255 <= requests[0] < loss + 2655 and
          not props["requested"] and not props["pictureHeight"] and len(Car.written) == writes and
          Car.stream and Car.says == [3, 3] and Decoder.made == 4, (props, Car.written[writes:]))
    if kind == "grant":
        place(4)
        check("a confirmed grant adopts the retained keyframe without another request",
              until(lambda: now_is("live", "pictureHeight") == (2, 856), 600) and Decoder.made == 5 and
              len(requests) == 1 and Car.says == [3, 3] and
              not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
        return
    if kind == "stock":
        check("the native player keeps reading its own size", Car.player in ("waits", "reads") and
              len(Car.sent) - 4 - Car.played < 2 and not Car.lost, (Car.player, len(Car.sent), Car.played))
    host_quit()
    check("host shutdown leaves the factory display running without a late stop",
          until(lambda: gui not in threads, 1200) and exit_state.get("rc") == 0 and
          exit_state["stream"] and exit_state["owner"] == exit_state["status"] == 3 and
          len(Car.written) == writes and Car.says == [3, 3] and len(requests) == 1, exit_state)
    if diag_enabled:
        log = Path(real(HOME + r"data\handoff.txt")).read_text()
        height = 480 if kind == "stock" else 856
        size = f"event=60 from=748 to={height} reason=1\n" if first else "event=60 from=0 to=0 reason=0\n"
        check("the trace separates an acknowledged retry, a silent return and passive data",
              re.findall(r"event=(55|58|59|44|60) ", log) == ["55", "58", "59", "60"] and
              re.search(r"event=59 from=\d+ to=0 reason=0\n", log) and
              re.search(r"event=57 from=2 to=\d+ reason=1\n", log) and
              ("event=57 from=2 to=0 reason=1\n" in log) == (not first) and
              log.index("event=57 from=2 ") < log.index(size), log)


def usb_retry():
    global layout
    kind = STORY.removeprefix("usb_retry_")
    if kind in ("short_resume", "short_grant"):
        kind = "short_silent"
    start(initial_state=4, wait_ms=19213)
    burst, claim_ms, quiet_ms = {
        "delayed": (4, 3400, 1898),
        "short_silent": (4, 3400, 1898),
        "early": (4, 2700, 1898),
        "recent": (4, 3400, 1400),
        "extra": (5, 3400, 1898),
    }.get(kind, (12 if kind == "long" else 4, 5237, None))
    if kind.startswith("bounce_"):
        Car.grant_delay = 200
        claim_ms, quiet_ms = 4777, 3427
    Car.first_burst = burst
    picture_delay = Car.picture_delay
    if quiet_ms:
        Car.picture_delay = claim_ms - quiet_ms - Car.grant_delay - (burst - 1) * 61
    Car.connect()
    Car.put(Car.SESSION, 4)
    if kind == "stock":
        Car.size = (748, 480)
    live((10, 244, 748, 480) if kind == "stock" else (10, 56, 748, 856))
    advance(Car.asked_phone[0] + claim_ms - now)
    quiet = now - Car.sent_at[-1]
    check("the initial adapter video has stalled before the car takes ownership",
          len(Car.sent) == Decoder.made == burst and
          (abs(quiet - quiet_ms) < 20 if quiet_ms else quiet > 3000),
          (Car.sent_at, quiet))
    Car.picture_delay = picture_delay
    loss = now
    owner = Car.SCREEN + 0x1C
    Car.put(owner, 0)
    if kind == "lag":
        def delayed_stop(address):
            if address == Car.STREAM:
                Car.on_read = None
                soon_done.append((now + 12, Car.stop))
        Car.on_read = delayed_stop
    else:
        Car.stop()
    advance(300)
    check("the first claim is fully released before any retry",
          props["reconnecting"] and not props["pictureHeight"] and not Cluster.active() and
          picture_size() == Car.UNIT and Car.says == [3] and not Car.stream, props)
    writes = len(Car.written)
    if kind.startswith("bounce_"):
        usb_after_bounce(kind.removeprefix("bounce_"), loss, writes)
        return
    if kind == "adopt":
        Car.said(3)
        Car.phone_takes()
        advance(1700)
        check("a native stream wins over the early retry and supplies the next picture",
              now_is("live", "pictureHeight") == (2, 856) and Car.says == [3] and not requests and
              not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
        return
    if kind.startswith(("race_", "ipc_")):
        checks = []
        ipc = kind.startswith("ipc_")

        def change():
            if kind.endswith("_owner"):
                Car.put(owner, 2)
            elif kind.endswith("_screen"):
                Car.put(Car.SCREEN_PTR, Car.SCREEN + 0x400)
            elif kind.endswith("_input"):
                Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
            else:
                Car.put(Car.SCREEN + 0x58, 0)

        def change_before_claim(address):
            if address != Car.STATUS or len(Car.written) == writes:
                return
            checks.append(now)
            if ipc and Car.mem[Car.ASK]:
                Car.on_read = None
                soon_done.append((now + 1, change))
            elif not ipc and len(checks) == 3:
                Car.on_read = None
                change()

        Car.on_read = change_before_claim
        advance(1800)
        check("a protected or replaced display cannot receive a retry through the IPC queue",
              Car.on_read is None and Car.says == [3] and not requests and len(Car.asked_phone) == 1 and
              (not kind.endswith("_owner") or Car.get(owner) == 2) and
              (ipc or not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:])),
              (checks, Car.says, Car.written[writes:]))
        if diag_enabled:
            log = Path(real(HOME + r"data\handoff.txt")).read_text()
            check("the trace distinguishes a refused retry from a new claim",
                  re.findall(r"event=(55|58|44) ", log) == ["55", "58"] and
                  re.search(r"event=58 from=\d+ to=0 reason=1\n", log), log)
        return
    if kind in ("home", "cancel", "camera", "call", "unplug"):
        usb_interruption(kind)
    elif kind == "will":
        emit("notifyWillSetWidgetState()")
    elif kind == "hidden":
        layout = LAYOUTS[3]
    elif kind == "partial":
        usb_partial_layout()
    elif kind == "owner":
        Car.put(owner, 1)
    elif kind == "rival":
        running.append("Lysview.exe")
    elif kind == "identity":
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        advance(100)
        Car.put(Car.INPUT_PTR, Car.INPUT)
    elif kind == "pending":
        Car.mem[Car.ASK] = 1
    elif kind == "menu":
        Car.put(Car.SCREEN + 0x58, 0)
    elif kind == "stale":
        def changed_before_resize(address):
            if address == Car.CLIENT + 0x160:
                Car.on_read = None
                Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        Car.on_read = changed_before_resize
    grant = kind in ("replay", "silent_grant", "current", "wrapped", "loading", "no_key")
    if not grant and kind not in ("usb_retry", "delayed", "short_silent", "lag", "repeat", "silent", "native", "released", "empty"):
        advance(1300)
        if kind == "will":
            emit("notifyDidSetWidgetState()")
        advance(1200)
        check("only a stable, safe, full-height adapter restart can retry",
              Car.says == [3] and not requests and len(Car.written) == writes and not Car.stream,
              (props, Car.says, Car.written[writes:]))
        if kind == "stale":
            check("the input changed between the safety check and resize", Car.on_read is None)
        if diag_enabled and kind in ("menu", "pending"):
            place(3)
            advance(400)
            log = Path(real(HOME + r"data\handoff.txt")).read_text()
            check("a pending display or protected menu blocks the retry once",
                  len(re.findall(r"event=56 from=\d+ to=4 reason=3\n", log)) == 1 and "event=55 " not in log, log)
        return
    if kind in ("repeat", "released", "loading", "no_key"):
        Car.first_burst = 4
    elif kind == "current":
        Car.first_burst = 100
    elif kind in ("silent", "silent_grant", "short_silent"):
        Car.phone_sends = False
    elif kind == "empty":
        Car.picture_delay = 20000
    advance(loss + 499 - now)
    check("a stopped display gets time to settle", len(Car.written) == writes and Car.says == [3])
    advance(loss + 1578 - now)
    check("the same session gets a single verified early request before the first Will",
          len(Car.asked_phone) == 2 and 500 <= Car.asked_phone[1] - loss < 1250 and
          Car.says == [3, 3] and not requests and props["layoutState"] == 4, (Car.asked_phone, props))
    if kind == "empty":
        advance(13000)
        check("an empty stream cannot extend the hold or trigger a third attempt",
              not props["requested"] and not Car.stream and not requests and Car.says == [3, 3, 6], props)
        return
    if kind not in ("silent", "silent_grant", "short_silent"):
        check("new full-height video arrives before the recorded takeover",
              now_is("live", "pictureHeight") == (2, 856) and Decoder.made > 4, props)
    if grant or kind in ("repeat", "silent", "short_silent", "native"):
        if kind == "short_silent":
            advance(loss + 1702 - now)
            check("the retry remains silent until the factory takeover",
                  not Car.stream and Decoder.made == 4 and not requests, props)
            Car.put(owner, 3)
            advance(loss + 1759 - now)
            writes = len(Car.written)
            emit("notifyWillSetWidgetState()")
            advance(loss + 1866 - now)
            Car.phone_sends = True
            if STORY in ("usb_retry_short_resume", "usb_retry_short_grant"):
                Car.first_burst = 1
                Car.picture_delay = 10
            Car.phone_takes()
            advance(loss + 2030 - now)
            emit("notifyWillSetWidgetState()")
            advance(loss + 2309 - now)
            check("Will protects the first factory frame even without an observed owner change",
                  Car.played == 1 and Decoder.made == 4 and len(Car.written) == writes,
                  (Car.played, Decoder.made, Car.written[writes:]))
            if STORY == "usb_retry_short_resume":
                emit("notifyDidSetWidgetState()")
                check("an unchanged fullscreen layout permits the same retry to play",
                      until(lambda: now_is("live", "pictureHeight") == (2, 856), 2500) and
                      Car.says == [3, 3] and not requests, props)
                return
            Car.said(3)
            advance(loss + 2419 - now)
        else:
            emit("notifyWillSetWidgetState()")
            if kind == "replay":
                Car.car_takes(0)
            advance(284)
            emit("notifyWillSetWidgetState()")
            advance(200)
            Car.phone_sends = True
            Car.said(3)
            Car.phone_takes()
            advance(248)
        takeover = now
        layout = LAYOUTS[7]
        emit("notifyDidSetWidgetState()")
        advance(loss + 2986 - now if kind == "short_silent" else 590)
        check("a forced layout 7 still gets one return request within the recorded shutdown window",
              len(requests) == 1 and takeover <= requests[0] < takeover + 390 and
              not props["requested"] and not props["pictureHeight"] and Car.stream and Car.says == [3, 3],
              (props, requests, Car.says))
        if kind == "short_silent":
            check("a factory handoff without a sampled car owner leaves both geometries and input alone",
                  len(Car.written) == writes, Car.written[writes:])
        if grant or STORY == "usb_retry_short_grant":
            advance(139)
            writes, made = len(Car.written), Decoder.made
            place(4)
            if kind in ("wrapped", "loading", "no_key"):
                advance(500)
                check("an overwritten or stalled retry key cannot revive the loading picture",
                      not props["pictureHeight"] and Decoder.made == made and len(Car.written) == writes, props)
                if kind == "no_key":
                    advance(7500)
                    check("an exhausted grant leaves the factory stream and input alone",
                          not props["requested"] and not props["reconnecting"] and Car.stream and
                          len(Car.written) == writes and Car.says == [3, 3], (props, Car.written[writes:]))
                    return
                units = settings(748, 856) + [b"\x25\xb8" + b"\xa5" * 800]
                assert not Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
            check("the grant adopts fresh video without another display claim",
                  until(lambda: props["pictureHeight"] == 856 and props["live"] == 2, 2000) and
                  Decoder.made > made and Car.says == [3, 3] and len(requests) == 1 and
                  not any(a in (Car.ASK, Car.STATUS, owner, Car.STREAM) for a, _ in Car.written[writes:]), props)
            return
        host_quit()
        check("the factory stream remains in control through a clean host exit",
              until(lambda: gui not in threads, 1200) and exit_state.get("rc") == 0 and
              exit_state["stream"] and exit_state["owner"] == exit_state["status"] == 3 and
              len(Car.asked_phone) == 2 and Car.says == [3, 3] and len(requests) == 1, exit_state)
        return
    if kind == "released":
        Car.car_takes(0)
        advance(5000)
        check("a second loading burst cannot start a third claim",
              not props["requested"] and not requests and Car.says == [3, 3], (props, Car.says))
        return
    advance(3000)
    check("continuous playback survives the fallback deadline", props["live"] == 2 and not requests)
    place(3)
    advance(1500)
    check("Home restores both sizes and stops the replacement exactly once",
          Car.says == [3, 3, 6] and not Car.stream and not props["requested"] and
          picture_size() == Car.UNIT and told() == Car.UNIT[:4], (Car.says, props))
    if diag_enabled:
        log = Path(real(HOME + r"data\handoff.txt")).read_text()
        check("the trace shows a confirmed release and a single accepted retry before fresh video",
              re.findall(r"event=(53|54|55|56|58|44) ", log) == ["53", "54", "55", "58", "44"] and
              re.search(r"event=54 from=4 to=\d+ reason=1\n", log) and
              re.search(r"event=58 from=\d+ to=1 reason=0\n", log) and log.index("event=12 ") < log.index("event=55 ") and
              ("event=11 " in log) == (kind == "lag"), log)


usb_retry_replay = usb_retry_silent_grant = usb_retry_current = usb_retry_wrapped = usb_retry_loading = usb_retry_no_key = usb_retry
usb_retry_lag = usb_retry_repeat = usb_retry_native = usb_retry_silent = usb_retry_released = usb_retry
usb_retry_delayed = usb_retry_short_silent = usb_retry_short_resume = usb_retry_short_grant = usb_retry_early = usb_retry_recent = usb_retry_extra = usb_retry
usb_retry_home = usb_retry_cancel = usb_retry_camera = usb_retry_call = usb_retry_unplug = usb_retry
usb_retry_will = usb_retry_hidden = usb_retry_partial = usb_retry_owner = usb_retry_rival = usb_retry
usb_retry_identity = usb_retry_pending = usb_retry_menu = usb_retry_stock = usb_retry_long = usb_retry
usb_retry_adopt = usb_retry_stale = usb_retry_empty = usb_retry
usb_retry_bounce_exit = usb_retry_bounce_stock = usb_retry_bounce_grant = usb_retry_bounce_resume = usb_retry
usb_retry_bounce_home = usb_retry_bounce_cancel = usb_retry_bounce_camera = usb_retry_bounce_call = usb_retry
usb_retry_bounce_unplug = usb_retry_bounce_rival = usb_retry_bounce_session = usb_retry_bounce_expired = usb_retry
usb_retry_bounce_owner = usb_retry_bounce_will = usb_retry_bounce_late = usb_retry_bounce_early = usb_retry
usb_retry_bounce_hidden_identity = usb_retry_bounce_cursor_race = usb_retry
usb_retry_race_owner = usb_retry_race_screen = usb_retry_race_input = usb_retry_race_menu = usb_retry
usb_retry_ipc_owner = usb_retry_ipc_screen = usb_retry_ipc_input = usb_retry_ipc_menu = usb_retry


def usb7_home():
    connected()
    if STORY == "usb7_established":
        live()
        advance(2200)
        Car.said(3)
    usb7_depart()
    if STORY == "usb7_home":
        place(3)
    elif STORY == "usb7_cancel":
        press(2, 0)
    elif STORY == "usb7_unplug":
        Car.unplug()
    elif STORY in ("usb7_camera", "usb7_call"):
        Car.said(int(STORY == "usb7_call"))
    advance(500 if STORY == "usb7_other" else 310)
    Car.said(3)
    Car.phone_takes()
    advance(6000)
    check("layout 7 cannot override an interruption, late page or deliberate handoff",
          not requests and not props["requested"], (props, requests))


usb7_camera = usb7_call = usb7_unplug = usb7_cancel = usb7_other = usb7_established = usb7_home


def full_rate():
    connected()
    Car.put(Car.CLIENT + 0x160, *Car.OURS[:5], 30)
    check("full-size settings at 30 fps are corrected to 60 fps",
          until(lambda: picture_size() == Car.OURS, 500), picture_size())


def autolaunch():
    start(before=Car.connect, initial_state=3, wait_ms=300)
    check("tile launch waits for initial settle before requesting full screen",
          not requests and props.get("launching") == 1, (requests, shows, props))
    advance(250)
    check("tile launch requests full screen automatically after settle",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400 and props.get("launching") == 1,
          (requests, shows, props))
    place(4)
    check("full-screen CarPlay starts automatically with zero clicks",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)
    advance(1200)
    check("driver display mirroring engages automatically on 12.3-inch cluster",
          Cluster.active() and len(Cluster.writes) >= 1, (Cluster.regs, len(Cluster.writes)))


def autolaunch_no_swap():
    start(before=Car.connect, wait_ms=250)
    Direct.withhold_swaps = int(STORY != "autolaunch_no_sync")
    if STORY == "autolaunch_stale_render":
        check("Qt captures tile state during scene synchronization", links["beforeSynchronizing()"][2] == 1)
        emit("beforeSynchronizing()")
    if STORY == "autolaunch_stale_swap":
        emit("afterRendering()")
        emit("directSwap")
    place(3)
    did = did_reports[-1]
    if STORY == "autolaunch_stale_render":
        deliver("afterRendering()")
        emit("frameSwapped()")
    if STORY == "autolaunch_stale_swap":
        advance(50)
        deliver("frameSwapped()")
        advance(450)
    else:
        advance(500)
    check("a previous tile swap cannot shorten a new transition", not requests, requests)
    if STORY == "autolaunch_late_swap":
        emit("frameSwapped()")
        advance(50)
        check("a fresh tile swap ends the extra wait", len(requests) == 1 and 500 <= requests[0] - did <= 550, requests)
        return
    if STORY == "autolaunch_lost_context":
        emit("sceneGraphInvalidated()")
        emit("frameSwapped()")
    advance(150)
    check("the fast path requires a swap and a validated ES 3 context", not requests, requests)
    advance(100)
    check("the fallback keeps the original startup window without taking over DiPO",
          len(requests) == 1 and 700 <= requests[0] - did <= 750 and not Car.written and not Car.says, requests)


autolaunch_stale_render = autolaunch_no_sync = autolaunch_no_swap
autolaunch_stale_swap = autolaunch_late_swap = autolaunch_lost_context = autolaunch_no_swap


def autolaunch_geometry_churn():
    global layout
    Direct.withhold_swaps = 20
    start(before=Car.connect, wait_ms=100)
    for i in range(9):
        layout = (*layout[:5], 500 + i, 3)
        advance(200)
    check("secondary position changes preserve the tile fallback and fullscreen retry",
          len(requests) == 2 and 700 <= requests[0] - shows[0] <= 750 and
          1000 <= requests[1] - requests[0] <= 1050, requests)


def autolaunch_retry():
    start(before=Car.connect, initial_state=3, wait_ms=900)
    check("first auto full-screen request fires after settle",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400 and props.get("launching") == 1,
          (requests, shows, props))
    advance(1050)
    check("dropped first full-screen request is retried automatically",
          len(requests) == 2 and requests[1] - requests[0] >= 1000 and props.get("launching") == 1, (requests, props))
    place(4)
    check("granting full screen on retry starts CarPlay automatically with zero clicks",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000) and props.get("launching") == 0, (requests, props))
    advance(1500)
    check("no extra full-screen requests are sent once full screen is granted", len(requests) == 2, requests)


def autolaunch_silent_hide():
    global layout
    start(before=Car.connect, initial_state=3, wait_ms=900)
    check("first request fires after settle",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400, (requests, shows))
    advance(350)
    layout = LAYOUTS[2]
    advance(500)
    check("silent hide before retry suppresses further requests and keeps CarPlay idle",
          len(requests) == 1 and props.get("layoutState") == 2 and props.get("launching") == 0 and
          not Car.written and not Car.says, (requests, props))
    place(3)
    advance(900)
    check("reopening after silent hide requests full screen once", len(requests) == 2, requests)
    advance(350)
    layout = LAYOUTS[4]
    advance(500)
    check("silent grant to full screen suppresses redundant retry and starts CarPlay",
          len(requests) == 2 and until(lambda: props.get("live") == 2 and "at" in drawn, 5000),
          (requests, props))


def autolaunch_slow_transition():
    start(before=Car.connect, initial_state=3, wait_ms=250)
    check("tile shows launching while waiting to settle", not requests and props.get("launching") == 1, (requests, props))
    emit("notifyWillSetWidgetState()")
    advance(3350)
    emit("notifyDidSetWidgetState()")
    did_at = did_reports[-1]
    advance(300)
    check("slow tile transition does not expire before first send",
          not requests and props.get("launching") == 1, (requests, did_reports, props))
    advance(250)
    check("first request fires cleanly after slow transition settles",
          len(requests) == 1 and 350 <= requests[0] - did_at <= 400 and props.get("launching") == 1,
          (requests, did_reports, props))
    advance(5200)
    check("full retry budget runs from the first actual send before timing out",
          len(requests) == 4 and all(b - a >= 1000 for a, b in zip(requests, requests[1:])) and
          props.get("launching") == 0 and not Car.written and not Car.says, (requests, props))


def autolaunch_slow_expand():
    start(before=Car.connect, initial_state=3, wait_ms=250)
    emit("notifyWillSetWidgetState()")
    advance(5250)
    emit("notifyDidSetWidgetState()")
    advance(300)
    check("slow transition exceeding 5 s without a send is not marked expired",
          not requests and props.get("launching") == 1, (requests, props))
    place(4)
    check("direct expansion before any request went out starts CarPlay instead of being treated as late",
          not requests and until(lambda: props.get("live") == 2 and "at" in drawn, 5000),
          (requests, props))


def manual_try_again_retry():
    put(HOME + "data\\full-try")
    start(before=Car.connect, initial_state=3, wait_ms=900)
    place(4)
    advance(1000)
    check("interrupted start enters error -5 without DiPO writes",
          not Car.written and now_is("live", "requested") == (-5, 0), props)
    place(3)
    advance(1000)
    requests.clear()
    check("returning to tile after error -5 stays idle without auto-requesting",
          not requests and now_is("live", "launching") == (-5, 0), (requests, props))
    emit("fullScreenAsked()")
    check("tapping tile Try again sends immediately",
          len(requests) == 1 and props.get("launching") == 1, (requests, props))
    advance(250)
    check("pre-existing error -5 does not clear an explicit tile Try again request",
          len(requests) == 1 and props.get("launching") == 1, (requests, props))
    advance(900)
    check("dropped explicit tile Try again request retries automatically",
          len(requests) == 2 and requests[1] - requests[0] >= 1000 and props.get("launching") == 1,
          (requests, props))
    place(4)
    advance(1000)
    check("granting full screen after tile Try again still blocks automatic playback until confirmed",
          len(requests) == 2 and now_is("live", "requested", "launching") == (-5, 0, 0) and
          not Car.written and not Car.says, (requests, props))
    press(2, 1)
    check("explicit Try again in full screen starts CarPlay",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)


def autolaunch_reopen_after_did():
    start(before=Car.connect, initial_state=3, wait_ms=250)
    check("mid-startup tile stays quiet before settle", not requests and props.get("launching") == 1, (requests, props))
    emit("notifyWillSetWidgetState()")
    advance(150)
    emit("notifyDidSetWidgetState()")
    did_at = did_reports[-1]
    advance(300)
    check("startup notifyDidSetWidgetState resets the tile settle window",
          not requests and props.get("launching") == 1, (requests, did_reports, props))
    advance(350)
    check("request fires only after reportDidSetWidgetStateCompleted and settle",
          len(requests) == 1 and 350 <= requests[0] - did_at <= 400, (requests, did_reports))
    place(4)
    check("full-screen CarPlay starts after settled startup request",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)
    place(3)
    check("Home stops CarPlay cleanly",
          until(lambda: now_is("live", "stopping", "requested", "size") == (0, 0, 0, 0), 4000), props)
    place(2)
    advance(400)
    requests.clear()
    before_show, before_did = len(shows), len(did_reports)
    place(3)
    check("reopen shows window and completes DID before any full-screen request",
          len(shows) == before_show + 1 and len(did_reports) == before_did + 1 and
          shows[-1] <= did_reports[-1] and not requests and props.get("launching") == 1,
          (shows, did_reports, requests, props))
    advance(300)
    check("reopen waits for tile settle after DID completion", not requests, requests)
    advance(350)
    check("reopen requests full screen after DID and settle",
          len(requests) == 1 and 350 <= requests[0] - did_reports[-1] <= 400, (requests, did_reports))
    place(4)
    check("reopen resumes full-screen CarPlay automatically",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)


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
    advance(800)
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
    start(initial_state=3, wait_ms=900)
    check("initial auto full-screen request sent after settle",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400 and props.get("launching") == 1,
          (requests, shows, props))
    advance(5200)
    check("unanswered full-screen request retries a bounded number of times then times out cleanly without DiPO writes",
          len(requests) == 4 and all(b - a >= 1000 for a, b in zip(requests, requests[1:])) and
          props.get("launching") == 0 and not Car.written and not Car.says, (requests, props))
    advance(2000)
    check("expired auto full-screen request does not keep retrying", len(requests) == 4, requests)


def manual_full_retry():
    autolaunch_timeout()
    Car.connect()
    advance(300)
    requests.clear()
    emit("fullScreenAsked()")
    check("manual Open full screen fires immediately",
          len(requests) == 1 and props.get("launching") == 1, (requests, props))
    advance(1100)
    check("unanswered manual Open full screen retries once a second",
          len(requests) == 2 and requests[1] - requests[0] >= 1000 and props.get("launching") == 1, (requests, props))
    place(4)
    check("granting full screen after manual retry starts CarPlay automatically",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)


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
    check("60 a second on the screen, in whole blocks for the decoder", drawn["n"] > 1100 and Decoder.ports[1][12:14] == [752, 864] and Direct.direct_draws == drawn["n"], (drawn["n"], Direct.direct_draws, Decoder.ports[1]))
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
    check("no USB scan or write on session end", not os.listdir(real("\\UH1")) and not usb_scans)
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


def check_cluster_crop(height):
    check(f"driver display mirrors the 748x{height} frame", Cluster.active(), Cluster.regs)
    buf = Cluster.buffers[Cluster.regs[0x1B6]]
    warm = (0xFF713D2A, 0xFF885542, 0xFF9F6C59, 0xFFB78370)
    cool = (0xFF314E7B, 0xFF486592, 0xFF607DA9, 0xFF7794C1)
    first, last = (warm, cool) if height == 480 else (cool, warm)
    for x, y, expected in ((0, 0, first), (638, 478, last)):
        pixels = tuple(u32(buf + ((y + dy) * 640 + x + dx) * 4) for dy in range(2) for dx in range(2))
        check(f"748x{height} 1:1 crop preserves 2x2 chroma at ({x}, {y})",
              pixels == expected, [hex(pixel) for pixel in pixels])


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
    check_cluster_crop(480)
    Car.unplug()
    advance(1500)
    check("the iPhone is pulled out: now the size is set", now_is("car", "size", "live") == (1, 2, 0) and picture_size() == Car.OURS and Decoder.freed == 1 and Car.says == [3], (props, Car.says))
    Car.connect()
    check("and comes back with the full size, shown at once", until(lambda: props["pictureHeight"] == 856, 6000) and drawn["at"] == place_of(10, 56, 748, 856), props)
    edge(748, 856)
    check_cluster_crop(856)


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
    handoff = STORY in ("camerapollmedia", "camerapollother")
    during_poll = handoff or STORY in ("camerapollhidden", "camerapolltile", "camerapollsize")
    if STORY == "camerasmall":
        connected(first_size=False)
        live((10, 244, 748, 480))
    else:
        connected()
        if STORY == "camerapollother":
            Car.said(2)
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
        elif handoff:
            writes = len(Car.written)
            target = 2 if STORY == "camerapollmedia" else 6

            def switch_status(a):
                if a == 0xD038C:
                    Car.poll_reads.append(a)
                elif Car.poll_reads and a == 0xC2ADC:
                    Car.on_read = None
                    check("playback starts on the other available status", Car.get(a) == (6 if target == 2 else 2), Car.get(a))
                    Car.said(target)
                    camera_on_read[0] = True

            Car.on_read = switch_status
        elif during_poll:
            writes = len(Car.written)
            camera_on_read[0] = True
        else:
            Car.menu(overlay)
        advance(600)
        if STORY == "camerapollsize":
            check("new resolution triggers a second size check and a status retry before repolling",
                  Car.poll_reads == [Car.CLIENT + 0x160, Car.CLIENT + 0x160, 0xC2ADC, 0xD038C], Car.poll_reads)
        if during_poll:
            check("camera takeover during the settings read pauses playback without writes",
                  not camera_on_read[0] and Car.get(0xC2ADC) == 0 and props["live"] == 3
                  and len(Car.written) == writes, (props, Car.written[writes:]))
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
    height = 480 if STORY in ("camerasmall", "camerapollsize") else 856
    before = displaced(3 if STORY in ("cameratile", "camerapolltile") else 2)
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
    reconfigurations = int(STORY == "camerapollsize")
    check("no stream restart, extra decoder teardown, repeated request or replayed touch",
          Car.says == [3] and len(Car.asked_phone) == 2 and Car.stream and Decoder.freed == reconfigurations
          and not Car.fingers and len(requests) == int(STORY != "cameragrant"), (props, Car.says, requests, Decoder.freed))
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
          and told() == Car.UNIT[:4] and Decoder.freed == reconfigurations + 1, (props, Decoder.freed))


cameratile = cameragrant = cameraquick = camerakey = cameraslowgrant = camerabounce = camerahidden
camerapollhidden = camerapolltile = camerapollsize = camerahidden
camerapollmedia = camerapollother = camerahidden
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
    check("unconfirmed display restoration retains the lease", owned_mutexes["CarPlayCoreOwner"] == 1, owned_mutexes)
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
    check("idle process loss releases the process and owner handles",
          "DiPO.exe" not in files.values() and owned_mutexes.get("CarPlayCoreOwner") == 0, owned_mutexes)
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
    connected_settling()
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
          until(lambda: len(requests) == 1, 1200), (requests, props))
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
        advance(800)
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
    expected_data = (["diag.txt"] if diag_enabled else []) + (["graphics.txt"] if graphics_enabled else []) + ["out"]
    if diag_enabled:
        expected_data.extend(["handoff.txt", "startup.txt"])
    check("no recovery markers remain", sorted(os.listdir(real(HOME + "data"))) == sorted(expected_data), os.listdir(real(HOME + "data")))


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
    connected_settling()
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
    check("cancel before acknowledgement leaves no phone request", not Car.says and not Car.asked_phone and not Car.stream)
    check("cancel during take() exits cleanly with no error", now_is("car", "live", "requested") == (2, 0, 0)
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4], props)
    live()


def pendingoverlap():
    Car.grant_delay = 12900
    connected()
    check("the first request is pending", until(lambda: len(Car.asked_phone) == 1, 2000))
    Car.grant_delay = 1000
    check("a second start was acknowledged before the first grant",
          until(lambda: len(Car.asked_phone) == 2, 14500) and not Car.stream)
    press(2, 0)
    advance(700)
    check("one grant cannot resolve two requests", Car.stream and Car.says == [3, 6, 3], Car.says)
    advance(1500)
    check("both callbacks preceded the stop and recovery remains uncertain",
          not Car.stream and not Car.asked_menu and Car.says == [3, 6, 3, 6] and Car.get(Car.SCREEN + 0x1C) == 0
          and now_is("live", "car", "stopping") == (-6, -1, 0), (props, Car.says))


def pendingexhausted():
    Car.phone_sends = False
    connected()
    check("two attempts went unanswered", until(lambda: len(Car.asked_phone) == 2, 20000))
    Car.grant_delay = 13500
    check("the last attempt is pending", until(lambda: len(Car.asked_phone) == 3, 14000))
    Car.phone_sends = True
    check("the page reports no picture after three attempts",
          until(lambda: props["live"] == -3, 13300) and Car.says == [3, 6] * 3 and not Car.stream)
    host_quit()
    advance(1600)
    check("exit cannot report success with an unresolved grant", exit_state.get("rc") == 1, exit_state)


def pendingreset():
    Car.grant_delay = 4500
    connected()
    check("Home interrupts an acknowledged start", until(lambda: Car.asked_phone, 2000) and not Car.stream)
    place(3)
    advance(2000)
    check("bounded cleanup exposes Restart before the grant",
          now_is("live", "canRestart", "stopping") == (-6, 1, 0) and Car.says == [3, 6] and not Car.stream, props)
    press(6, 1)
    advance(400)
    check("Restart clears the warning while still in tile", now_is("live", "requested", "layoutState") == (0, 0, 3), props)
    unplug = STORY == "pendingresetunplug"
    if unplug:
        Car.unplug()
        check("the disconnect was observed", until(lambda: props["car"] == 1, 800))
    host_quit()
    advance(400)
    check("only a confirmed disconnect clears the unanswered start on exit",
          exit_state.get("rc") == (0 if unplug else 1) and not Car.stream, exit_state)
    advance(2200)
    check("the delayed grant still runs for a connected phone", Car.stream == (not unplug) and Car.says == [3, 6])


pendingresetunplug = pendingreset


def pendingresetinput():
    gap = STORY == "pendingresetgap"
    Car.grant_delay = 15500 if gap else 4500
    connected()
    check("the start is outstanding", until(lambda: Car.asked_phone, 2000) and not Car.stream)
    if gap:
        check("Home falls between attempts", until(lambda: Car.says == [3, 6], 13000))
    place(3)
    before = len(Car.written)
    if STORY == "pendingresetread":
        Car.blocked_read, Car.failed_reads = 0xC2ADC, 1
    elif not gap:
        Car.put(0xD03AC, Car.INPUT + 0x100)
    advance(1800)
    check("the unreconciled grant permits Restart",
          now_is("live", "canRestart", "stopping") == (-6, 1, 0) and not Car.stream, props)
    press(6, 1)
    advance(400)
    check("Restart clears the warning without a second request",
          now_is("live", "requested", "layoutState") == (0, 0, 3) and len(Car.asked_phone) == 1, props)
    unplug = STORY == "pendingresetinputunplug"
    if unplug:
        Car.unplug()
        check("the disconnect was observed", until(lambda: props["car"] == 1, 800))
    host_quit()
    advance(400)
    check("Restart cannot certify an unverified start without a disconnect",
          exit_state.get("rc") == (0 if unplug else 1) and not Car.stream, exit_state)
    advance(2200)
    check("the delayed callback runs only while connected", Car.stream == (not unplug))
    check("no writes through an unverified claim",
          Car.says == ([3, 6] if gap else [3]) and not any(
              a in (0xD03B9, 0xC2ADC, Car.SCREEN + 0x1C) for a, _ in Car.written[before:]), Car.says)


pendingresetread = pendingresetinputunplug = pendingresetgap = pendingresetinput


def steadyreleased():
    connected()
    Car.put(0xC2ADC, 3)
    check("the app started playback on status 3", until(lambda: props["live"] == 2, 6000) and Car.stream)
    advance(300)
    Car.car_takes(0)
    if STORY == "steadychanged":
        Car.put(0xD0390, 3)
    elif STORY == "steadystream":
        Car.mem[0xD03ED] = 1
    before = len(Car.written)
    press(2, 0)
    advance(900)
    check("the released display stays untouched", Car.says == [3] and Car.get(0xC2ADC) == 3
          and not any(a in (0xD03B9, 0xC2ADC, Car.SCREEN + 0x1C) for a, _ in Car.written[before:]))
    expected = (0, 2, 0) if STORY == "steadyreleased" else (-6, -1, 0)
    check("a stopped stream and an unchanged session confirm release", now_is("live", "car", "stopping") == expected, props)


steadychanged = steadystream = steadyreleased


def steadyprevious():
    connected()
    Car.put(0xC2ADC, 3)
    check("our request began on status 3 and reached playback",
          until(lambda: props["live"] == 2, 6000) and len(Car.asked_phone) == 1)
    advance(300)
    press(2, 0)
    advance(350)
    check("Cancel promptly stops our established stream and restores status 3",
          Car.says == [3, 6] and not Car.stream and Car.get(Car.SCREEN + 0x1C) == 0
          and Car.get(0xC2ADC) == 3 and now_is("live", "stopping") == (0, 0), (props, Car.says))


def pendingdeadline():
    if STORY == "pendingdeadline":
        Car.grant_delay = 12500
    elif STORY == "pendinggap":
        Car.phone_sends = False
    elif STORY == "pendingecho":
        said = Car.said

        def interrupt(status):
            said(status)
            if status == 3 and Car.asked_phone:
                said(0)

        Car.said = interrupt
    connected()
    if STORY == "pendingprevious":
        Car.put(0xC2ADC, 3)
    check("the start is outstanding", until(lambda: Car.asked_phone, 5000) and not Car.stream)
    if STORY == "pendingdeadline":
        advance(11500)
    elif STORY == "pendinggap":
        check("the unanswered attempt has just been released", until(lambda: Car.says == [3, 6], 15000))
    before = len(Car.written)
    press(2, 0)
    if STORY in ("pendingdeadline", "pendingprevious"):
        advance(750 if STORY == "pendingdeadline" else 150)
        check("the handoff still waits for the grant", Car.says == [3] and picture_size() == Car.OURS, props)
        advance(1500)
        check("the grant was stopped and the original status restored",
              Car.says == [3, 6] and not Car.stream and not Car.asked_menu and Car.get(Car.SCREEN + 0x1C) == 0
              and Car.get(0xC2ADC) == (3 if STORY == "pendingprevious" else 6)
              and now_is("live", "requested", "stopping") == (0, 0, 0), (props, Car.says))
        return
    advance(2200)
    check("an unresolved or replaced start cannot report a clean handoff",
          now_is("live", "car", "stopping") == (-6, -1, 0), (props, Car.says))
    if STORY == "pendinggap":
        check("cancel prevents another attempt", Car.says == [3, 6])
        return
    check("no stop was sent against another claim", Car.says == [3] and Car.stream, Car.says)
    if STORY == "pendingqueue":
        check("the session changed at queue acquisition", Car.get(0xD0390) == 3)
        check("the abort leaves the menu status untouched",
              Car.get(0xC2ADC) == 6 and not any(a == 0xC2ADC for a, _ in Car.written[before:]))
    else:
        check("no request or status writes after takeover",
              not any(a in (0xD03B9, 0xC2ADC) for a, _ in Car.written[before:]))
        if STORY == "pendingrace":
            check("the input changed before release", Car.get(0xD03AC) != Car.INPUT)
        else:
            check("the camera keeps its display", Car.get(0xC2ADC) == 0 and Car.get(Car.SCREEN + 0x1C) == 2)


pendingprevious = pendingecho = pendingrace = pendingqueue = pendinggap = pendingdeadline


def pendingcancel():
    if STORY == "pendingtimeout":
        Car.phone_sends = False
    connected_settling()
    advance(400)
    check("DiPO has asked the phone but the stream has not started",
          len(Car.asked_phone) == 1 and not Car.stream and Car.get(0xC2ADC) == 6)
    if STORY == "pendingexit":
        host_quit()
    elif STORY == "pendinghome":
        place(3)
    else:
        press(2, 0)
    advance(100)
    check("cleanup stays pending until the phone responds",
          gui in threads if exiting else Car.says == [3] and picture_size() == Car.OURS, (props, exit_state))
    takeover = {"pendingfactory": 3, "pendingcamera": 0, "pendingcall": 1}.get(STORY)
    if takeover is not None:
        Car.said(takeover)
    elif STORY == "pendinginput":
        Car.put(0xD03AC, Car.INPUT + 0x100)
    advance(2000)
    if STORY == "pendingfactory":
        check("the factory page keeps its claim", Car.says == [3] and Car.get(0xC2ADC) == 3
              and Car.stream and props["live"] == 0, (props, Car.says))
        return
    if STORY == "pendingtimeout":
        check("a missing grant releases the screen and reports uncertain recovery",
              Car.says == [3, 6] and Car.get(Car.SCREEN + 0x1C) == 0
              and now_is("live", "car", "stopping") == (-6, -1, 0), (props, Car.says))
        return
    if STORY in ("pendingcamera", "pendingcall", "pendinginput"):
        check("cleanup cannot release a changed claim", Car.says == [3] and props["live"] == -6
              and Car.get(0xC2ADC) == (6 if takeover is None else takeover), (props, Car.says))
        return
    check("the late start is stopped before handing back the display",
          Car.says == [3, 6] and not Car.asked_menu and not Car.stream and Car.player == "none"
          and Car.get(Car.SCREEN + 0x1C) == 0 and picture_size() == Car.UNIT and told() == Car.UNIT[:4],
          (Car.says, Car.asked_menu, Car.player, props))
    if exiting:
        check("exit waits for a verified stop", exit_state.get("rc") == 0 and not exit_state["stream"]
              and exit_state["owner"] == 0, exit_state)
        return
    check("cleanup finished cleanly", now_is("live", "requested", "stopping") == (0, 0, 0), props)
    if STORY == "pendinghome":
        place(4)
    live()
    press(2, 0)
    advance(350)
    check("established playback stops promptly", not Car.stream and Car.player == "none"
          and now_is("live", "requested", "stopping") == (0, 0, 0), props)


pendinghome = pendingexit = pendingfactory = pendingcamera = pendingcall = pendinginput = pendingtimeout = pendingcancel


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


def unplugmidstop():
    connected_settling()
    if STORY == "unplugmidgrant":
        check("claim awaiting grant", until(lambda: Car.asked_phone, 1200) and not Car.stream)
    else:
        live()
    before = len(Car.written)

    def after_sample(addr):
        Car.on_read = None
        Car.unplug()
        if STORY == "unplugmidgrant":
            Car.put(Car.SCREEN_PTR, 0, 0)
        else:
            Car.put(Car.SCREEN + 0x1C, 3)
            soon_done.append((now + 50, lambda: Car.put(Car.SCREEN + 0x1C, 0)))

    def on_read(addr):
        if addr == Car.SESSION:
            Car.on_read = after_sample

    Car.on_read = on_read
    press(2, 0)
    advance(2200)
    check("unplug after connected release sample sends no stale stop",
          not Car.on_read and Car.says == [3] and not any(a in (Car.ASK, Car.STATUS) for a, _ in Car.written[before:]),
          (Car.says, Car.written[before:]))
    check("completed teardown during release returns to idle", now_is("live", "stopping") == (0, 0), props)
    if diag_enabled:
        check("mid-stop unplug is diagnosed", parse_diag_runs()[1][-1]["session"]["reason"] == "disconnected")


unplugmidgrant = unplugmidstop


def swapinputrect():
    connected()
    live()
    before = len(Car.written)
    thread = STORY == "swapthreadrect"
    address = Car.THREAD + 0xF0 if thread else Car.INPUT + 0xC

    def on_read(addr):
        if addr == address:
            Car.on_read = None
            if thread:
                Car.put(Car.INPUT + 8, Car.THREAD + 0x400)
            else:
                Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)

    Car.on_read = on_read
    press(2, 0)
    advance(2000)
    check("identity change during rectangle read prevents stale write",
          not Car.on_read and not any(a == address for a, _ in Car.written[before:]) and props["live"] == -6, props)
    if diag_enabled:
        check("replacement identity recorded",
              parse_diag_runs()[1][-1]["restore_failures"].get("thread_changed" if thread else "input_changed") == 1)


swapthreadrect = swapinputrect


def unplugcluster():
    connected()
    live()
    check("mirror active", until(Cluster.active, 1500))
    Cluster.restore_failures = 1000
    Car.unplug()
    advance(9500)
    check("failed cluster release blocks new playback", Cluster.reserved and
          now_is("live", "requested", "stopping") == (-6, 0, 0), props)
    if diag_enabled:
        run = parse_diag_runs()[1][-1]
        check("cluster timeout overrides unplug", run["session"]["reason"] == "restore_failed" and
              run["restore_failures"].get("cluster_timeout") == 1, run)


def unpluginput():
    connected_settling()
    if STORY == "unplugprevious":
        Car.put(Car.STATUS, 3)
    if STORY == "unplugpending":
        check("claim awaiting grant", until(lambda: Car.asked_phone, 1200) and not Car.stream)
    else:
        live()
    before = len(Car.written)
    if STORY != "unplugconnected":
        Car.unplug()
    if STORY not in ("unplugscreen", "unplugprevious"):
        Car.put(Car.INPUT_PTR, 0)
    if STORY in ("unplugscreen", "unplugboth", "unplugpending", "unplugstream"):
        Car.put(Car.SCREEN_PTR, 0)
    if STORY == "unplugowner":
        Car.put(Car.SCREEN + 0x1C, 3)
    elif STORY == "unplugstream":
        Car.mem[Car.STREAM] = 1
    elif STORY == "unplugread":
        Car.blocked_read, Car.failed_reads = Car.INPUT_PTR, 1000
    elif STORY == "unplugreplace":
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
    elif STORY == "unplugnewscreen":
        Car.put(Car.SCREEN_PTR, Car.SCREEN + 0x400)
    elif STORY == "unplugconnected":
        press(2, 0)
    advance(2200)
    failures = {
        "unplugowner": "display_owner", "unplugstream": "display_stream", "unplugread": "input_read",
        "unplugreplace": "input_changed", "unplugnewscreen": "display_identity",
        "unplugconnected": "disconnect_uncertain",
    }
    if STORY != "unplugconnected":
        forbidden = {Car.SCREEN + 0x1C, Car.SCREEN + 0x41C, Car.ASK, Car.STATUS}
        if STORY not in ("unplugscreen", "unplugprevious"):
            forbidden.update((Car.INPUT + 0xC, Car.THREAD + 0xF0, Car.INPUT + 0x40C))
        check("disconnect sends no stale stop or writes through vanished objects",
              Car.says == [3] and not any(a in forbidden for a, _ in Car.written[before:]),
              (Car.says, Car.written[before:]))
    if STORY in failures:
        check("unconfirmed recovery stays blocked",
              now_is("car", "live", "requested", "stopping") == (-1, -6, 0, 0) and
              owned_mutexes["CarPlayCoreOwner"] == 1, props)
        if diag_enabled:
            run = parse_diag_runs()[1][-1]
            check("report identifies the failed restoration",
                  run["session"]["reason"] == "restore_failed" and
                  run["restore_failures"].get(failures[STORY]) == 1, run)
        return
    check("confirmed teardown returns to USB wait without Home",
          now_is("car", "live", "requested", "stopping") == (1, 0, 1, 0) and
          not Direct.images and not Direct.syncs and not Cluster.reserved, props)
    if diag_enabled:
        check("report identifies a clean unplug", parse_diag_runs()[1][-1]["session"]["reason"] == "disconnected")
    Car.put(Car.SCREEN_PTR, Car.SCREEN, Car.INPUT)
    Car.put(Car.INPUT + 8, 0, 10, 424, 748, 480)
    Car.connect()
    check("a fresh phone connection plays and accepts touch",
          until(lambda: props["pictureHeight"] == 856, 6000) and tap(), props)
    place(3)
    advance(1000)
    check("Home restores factory geometry and ownership after reconnect",
          picture_size() == Car.UNIT and told() == Car.UNIT[:4] and not Car.stream and props["live"] == 0, props)


unplugscreen = unplugboth = unplugprevious = unplugpending = unpluginput
unplugowner = unplugstream = unplugread = unplugreplace = unplugnewscreen = unplugconnected = unpluginput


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


def check_clean_exit(freed=1):
    check("cleanup completed before main returned", gui not in threads and exit_state.get("rc") == 0
          and exit_state["size"] == Car.UNIT and exit_state["told"] == Car.UNIT[:4]
          and exit_state["freed"] == freed and exit_state["status"] == 6 and exit_state["queue"] == 0
          and exit_state["owner"] == 0 and not exit_state["stream"]
          and exit_state["cluster"] == Cluster.CARS and not exit_state["cluster_reserved"]
          and exit_state["areas"] == [(10, 424, 748, 480)] * 2, exit_state)


def clusterrestoreonce():
    connected()
    live()
    check("mirror owns the display before shutdown", until(Cluster.active, 1500), Cluster.regs)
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
    if STORY == "starttimeout":
        connected_settling()
    else:
        connected()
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


def interrupt_input(resize):
    if resize:
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
    else:
        press(2, 0)


def inputstop():
    connected()
    live()
    advance(600)
    comp, calls = Decoder.comp, []
    retry = STORY.startswith("retry")
    resize = STORY.endswith("resize")
    stuck = STORY == "inputstuck"

    def inject(b):
        if Decoder.comp != comp:
            assert u32(b + 0x40) == 0x10
            return 0
        calls.append((b, current))
        if stuck:
            return 0x80001011
        assert u32(b + 0x40) == 0
        return 0x80001011 if retry and len(calls) > 1 else 0

    Decoder.submit = inject
    if stuck:
        advance(600)
        check("a busy component still receives 500 retries before the next input",
              len(calls) > 501 and len(set(b for b, _ in calls[:501])) == 1
              and calls[501][0] != calls[0][0] and not Decoder.freed)
        return
    assert not Decoder.inputs
    for b in Decoder.buffers[0]:
        w32(b + 12, 32)
    Decoder.ready = now + 2500
    advance(50)
    worker = calls[0][1]
    check("a split frame stalls with distinct buffers owned by OMX",
          len(Decoder.inputs) == (1 if retry else 4) and
          (len(calls) > 10 if retry else len(calls) == 4 and worker.on))
    attempts = len(calls)
    worker.wake = now + (30 if retry else 500)
    interrupt_input(resize)
    advance(60)
    check("the old component closes promptly without further submissions",
          Decoder.freed == 1 and len(calls) == attempts, (Decoder.freed, attempts, len(calls)))
    Decoder.ready = now
    advance(600)
    if resize:
        check("replacement playback resumes", Decoder.comp != comp and now_is("live", "pictureHeight") == (2, 480), props)
    else:
        check("cancellation releases the pool without a decoder error", not Decoder.buffers[0] and props["live"] == 0, props)


inputresize = retrystop = retryresize = inputstuck = inputstop


def submitstop():
    connected()
    live()
    advance(600)
    comp, attempts, generation_candidates = Decoder.comp, [], set()
    assert not Decoder.inputs
    Decoder.ready = NEVER
    resize = STORY == "submitresize"
    stuck = STORY == "submitstuck"

    def inject(b):
        if Decoder.comp != comp:
            return 0
        attempts.append((current, b))
        if len(attempts) == 1:
            return 0
        if generation_candidates:
            pause("inside submission", NEVER)
            if resize:
                return 0
        return 0x80001011

    Decoder.submit = inject
    advance(50)
    worker = attempts[0][0]
    assert len(attempts) > 3 and len(Decoder.inputs) == 1
    prior = len(attempts)
    Decoder.preempt = worker

    def observe(_uc, _access, addr, size, _value, _):
        if current is Decoder.preempt and size == 4 and u32(addr) == 1:
            generation_candidates.add(addr)

    image_size = struct.unpack_from("<I", exe, opt + 56)[0]
    hook = uc.hook_add(UC_HOOK_MEM_READ, observe, begin=base, end=base + image_size - 1)
    uc.ctl_flush_tb()
    advance(2)
    uc.hook_del(hook)
    check("retry pauses after checking the stream",
          Decoder.preempt is None and worker.wake == NEVER and generation_candidates)
    interrupt_input(resize)
    advance(30)
    worker.wake = now
    advance(1)
    check("the reserved attempt enters OMX before the generation advances",
          len(attempts) == prior + 1 and attempts[-1] == attempts[1] and worker.wake == NEVER
          and not any(u32(addr) == 2 for addr in generation_candidates))
    if resize:
        notifications, draws = Decoder.notifications, drawn["n"]
        old_inputs, outputs = len(Decoder.inputs), len(Decoder.free_out)
        check("resize waits for a new picture", now_is("live", "pictureHeight") == (1, 0), props)
    Decoder.ready = now
    advance(20)
    check("callbacks run while submission is blocked",
          not Decoder.inputs and not pending and not Decoder.freed and worker.wake == NEVER)
    if resize:
        advance(60)
        check("old output stays out of the refill queue during resize",
              old_inputs and len(Decoder.free_out) == outputs - old_inputs and worker.wake == NEVER and not Decoder.freed)
        check("old output cannot publish or activate the replacement stream",
              Decoder.notifications == notifications and drawn["n"] == draws
              and now_is("live", "pictureHeight") == (1, 0), props)
    if stuck:
        advance(9000)
        check("a hung submission times out without freeing the component",
              now_is("live", "requested", "stopping") == (-6, 0, 0) and not Decoder.freed, props)
        host_quit()
        advance(2000)
        check("shutdown reports the timeout", exit_state.get("rc") == 1 and not exit_state["freed"], exit_state)
        return
    worker.wake = now
    advance(60)
    check("publication follows the call and prevents another retry",
          any(u32(addr) == 2 for addr in generation_candidates)
          and len(attempts) == prior + 1 and Decoder.freed == 1)
    advance(600)
    if resize:
        check("the new stream plays", Decoder.comp != comp and now_is("live", "pictureHeight") == (2, 480)
              and Decoder.notifications > notifications and drawn["n"] > draws and drawn.get("at") == place_of(10, 244, 748, 480), props)
    else:
        check("stop finishes normally", props["live"] == 0 and not Decoder.buffers[0], props)


submitresize = submitstuck = submitstop


def refillids():
    connected()
    live()
    sps, pps = settings(*Car.size)

    def parameter(pic, seq):
        fields = ue(pic) + ue(seq) + "".join(f"{v:08b}" for v in pps[1:])[2:]
        fields += "0" * (-len(fields) % 8)
        return b"\x28" + int(fields, 2).to_bytes(len(fields) // 8, "big")

    def send(*units, wait=150):
        assert not Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        advance(wait)

    def reject_once(b):
        Decoder.refill = None
        return 0x80001005

    key0 = b"\x25\xb8" + b"\x55" * 200
    key1 = b"\x25\xb4" + b"\x55" * 200
    pps1 = parameter(1, 0)
    send(sps, pps1)
    Decoder.refill = reject_once
    advance(150)
    draws = drawn["n"]
    send(key0)
    advance(3500)
    check("a bare IDR for an older PPS keeps the configured component drawing",
          not Decoder.freed and len(Decoder.free_out) < Decoder.ports[1][4] - 1 and drawn["n"] > draws + 150 and Car.says == [3])
    for reason, units in (
        ("unknown PPS", (sps, pps1, key0)),
        ("unknown SPS", (sps, parameter(1, 1), key1)),
        ("truncated slice", (sps, pps1, b"\x25\x01")),
        ("conflicting slice", (sps, pps1, key1, key0)),
    ):
        before = len(Decoder.given)
        send(*units)
        check(f"healthy outputs stay active on inline IDR rejection for {reason}",
              b"".join(b"\0\0\0\1" + u for u in units) in Decoder.given[before:]
              and not Decoder.freed and len(Decoder.free_out) < Decoder.ports[1][4] - 1)
    send(sps, wait=0)
    send(pps1, key0)
    check("a split pair must match the slice PPS", not Decoder.freed and len(Decoder.free_out) < Decoder.ports[1][4] - 1)
    send(sps, wait=0)
    send(pps1, key1)
    check("a matching nonzero PPS restores all outputs from split records",
          Decoder.freed == 1 and Decoder.configured and Car.says == [3]
          and len(Decoder.free_out) >= Decoder.ports[1][4] - 2)
    send(sps, pps1)
    Decoder.refill = reject_once
    advance(150)
    send(key1)
    check("a bare IDR can reuse a matching nonzero PPS",
          Decoder.freed == 2 and Decoder.configured and Car.says == [3]
          and len(Decoder.free_out) >= Decoder.ports[1][4] - 2)


def refillbare():
    connected()
    live()
    config = settings(*Car.size)
    key = b"\x25\xb8" + b"\x55" * 200
    start_code = b"\0\0\0\1"
    prefix = b"".join(start_code + u for u in config)
    bare = start_code + key

    def send(*units):
        assert not Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        advance(150)

    def reject_once(b):
        Decoder.refill = None
        return 0x80001005

    send(*config)
    check("standalone SPS and PPS are consumed by a delta picture",
          any(d.startswith(prefix + start_code + b"\x21") for d in Decoder.given))
    for n in range(6):
        Decoder.refill = reject_once
        advance(150)
        assert Decoder.refill is None
        draws = drawn["n"]
        send(key)
        check(f"bare IDR restores all outputs after hard rejection {n + 1}",
              Decoder.freed == n + 1 and Decoder.given.count(prefix + bare) == n + 1
              and len(Decoder.free_out) >= Decoder.ports[1][4] - 2
              and drawn["n"] > draws + 3 and Car.says == [3])
    for update in ((config[1] + b"\x80",), (config[0], config[1] + b"\x80", b"\x21\x80"),
                   (config[0], config[1] + b"\x55" * 1024)):
        send(*config)
        send(*update)
        Decoder.refill = reject_once
        advance(150)
        draws = drawn["n"]
        before = len(Decoder.given)
        send(key)
        pps = next(u for u in update if u[0] & 31 == 8)
        updated = start_code + config[0] + start_code + pps + bare
        check("a partial, inline or oversized update prevents reuse of the previous pair",
              any(d in (bare, updated) for d in Decoder.given[before:]) and Decoder.given.count(prefix + bare) == 6
              and drawn["n"] > draws + 3 and Car.says == [3])


def refill():
    connected()
    live()
    comp, draws = Decoder.comp, drawn["n"]
    calls, rejected, replacement = [], [], []

    def send(*units):
        assert not Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))

    key = b"\x25\xb8" + b"\x55" * 200
    config = settings(*Car.size)

    def inject(b):
        if comp != Decoder.comp:
            if STORY == "refillpermanent" and current is rejected[0]:
                replacement.append(b)
                return 0x80001011
            return 0
        calls.append(b)
        if STORY == "refill" and (len(calls) > 151 or len(calls) % 30 != 1):
            return 0
        if STORY in ("refillhard", "refillsplit") and rejected:
            return 0
        rejected.append(current)
        return 0x80001005 if STORY in ("refillhard", "refillsplit", "refillexhaust") else 0x80001011

    Decoder.refill = inject
    if STORY == "refill":
        advance(300)
        check("one rejected refill returns to the same pool", len(rejected) == 1 and len(calls) > 1
              and calls[0] == calls[1] and not Decoder.freed)
        advance(4000)
        check("six spaced rejections leave every output available and drawing", len(rejected) == 6
              and len(calls) > 151 and all(calls[i] == calls[i + 1] for i in range(0, 151, 30))
              and len(Decoder.free_out) >= Decoder.ports[1][4] - 3
              and drawn["n"] > draws + 180 and not Decoder.freed and Car.says == [3])
    elif STORY in ("refillhard", "refillsplit"):
        advance(3500)
        check("one hard rejection leaves remaining outputs drawing through the watchdog interval",
              len(rejected) == 1 and calls.count(calls[0]) == 1 and calls[0] not in Decoder.free_out
              and drawn["n"] > draws + 150 and not Decoder.freed and Car.says == [3])
        if STORY == "refillsplit":
            send(config[0])
            send(config[1] + b"\x80")
            send(key)
        else:
            send(*config, key)
        draws = drawn["n"]
        advance(500)
        check("a configured IDR restores the full pool and fresh pictures without cycling the display",
              Decoder.freed == 1 and Decoder.configured and len(Decoder.free_out) >= Decoder.ports[1][4] - 3
              and drawn["n"] > draws + 5 and Car.says == [3],
              (Decoder.freed, len(Decoder.free_out), Decoder.configured, drawn["n"] - draws, Car.says))
    elif STORY == "refillexhaust":
        check("exhausting all returnable outputs fails cleanly without reopening on deltas",
              until(lambda: props["live"] == -4, 2500) and len(calls) == len(set(calls)) == Decoder.ports[1][4] - 1
              and Decoder.freed == 1 and not Decoder.buffers[1], props)
    elif STORY == "refillpermanent":
        for _ in range(500):
            advance(.1)
            if len(calls) >= 4:
                break
        check("a transient rejection gets exactly three retries on the same buffer",
              len(calls) == 4 and len(set(calls)) == 1)
        send(*config, key)
        advance(50)
        send(*config, key)
        check("persistent rejection on the replacement decoder stops playback",
              until(lambda: props["live"] == -4, 2500) and Decoder.freed == 2 and not Decoder.buffers[1]
              and len(set(replacement)) == Decoder.ports[1][4] - 1
              and all(replacement.count(b) == 4 for b in replacement), (props, len(replacement), len(set(replacement))))
    else:
        for _ in range(500):
            advance(.1)
            if rejected:
                break
        assert rejected
        rejected[0].wake = now + 200
        if STORY == "refillstop":
            press(2, 0)
        else:
            units = settings(748, 480) + [b"\x25" + bytes(200)]
            Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        advance(100)
        check("a pending retry keeps its output alive", not Decoder.freed and calls[0] in Decoder.buffers[1])
        advance(800)
        check("teardown cancels the stale refill", Decoder.freed == 1 and len(calls) == 1)
        if STORY == "refillresize":
            check("the replacement pool serves the resized stream", len(Decoder.free_out) >= Decoder.ports[1][4] - 3
                  and now_is("live", "pictureHeight") == (2, 480), props)
        else:
            check("stop reclaims the rejected output", not Decoder.buffers[1] and props["live"] == 0)


refillhard = refillsplit = refillexhaust = refillpermanent = refillstop = refillresize = refill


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
    if diag_enabled:
        issue = {"lingeringowner": "display_owner", "lingeringstream": "display_stream", "streamread": "display_read"}
        check("connected handoff identifies the outstanding check",
              parse_diag_runs()[1][-1]["restore_failures"].get(issue[STORY]) == 1)


lingeringstream = streamread = lingeringowner


def ownerstop():
    connected()
    live()
    advance(300)
    Car.put(Car.SCREEN + 0x1C, 0)
    before = len(Car.written)
    press(2, 0)
    advance(100)
    check("an early owner release leaves the stream alone while waiting for confirmation",
          now_is("stopping", "requested") == (1, 0) and Car.stream and Car.says == [3], props)
    overlay = {"ownerstopcamera": 0, "ownerstopcall": 1, "ownerstoppopup": 5}.get(STORY)
    if overlay is not None:
        Car.said(overlay)
    elif STORY == "ownerstopread":
        Car.blocked_read, Car.failed_reads = Car.STREAM, 1
    else:
        if STORY == "ownerstopinput":
            Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
        elif STORY == "ownerstopscreen":
            Car.put(Car.SCREEN_PTR, Car.SCREEN + 0x400)
        elif STORY == "ownerstopsession":
            Car.put(Car.SESSION, 3)
        elif STORY == "ownerstoprenew":
            Car.put(Car.SCREEN + 0x1C, 3)
        Car.stop()
    advance(250)
    ok = STORY in ("ownerstop", "ownerstopcamera", "ownerstopcall")
    check("only a stopped stream on the same display confirms release",
          now_is("live", "car", "stopping") == ((0, 2, 0) if ok else (-6, -1, 0)), props)
    check("release sends no stop and never edits the owner, stream or menu",
          Car.says == [3] and Car.get(Car.STATUS) == (6 if overlay is None else overlay) and
          not any(a in (Car.ASK, Car.STATUS, Car.SCREEN + 0x1C, Car.STREAM) for a, _ in Car.written[before:]),
          (Car.says, Car.written[before:]))
    if diag_enabled:
        log = Path(real(HOME + r"data\handoff.txt")).read_text()
        outcome = {"ownerstopread": 9, "ownerstoprenew": 10, "ownerstoppopup": 11}.get(STORY, 0 if ok else 8)
        owner = Car.get(Car.SCREEN + 0x1C)
        check("diagnostics identify the menu, bounded wait and outcome",
              "event=10 from=6 to=6 reason=0\n" in log and
              re.search(rf"event=11 from=1\d\d to={owner} reason={outcome}\n", log) and
              re.search(rf"event=12 from=0 to=1\d\d reason={outcome}\n", log), log)


ownerstopinput = ownerstopscreen = ownerstopsession = ownerstopread = ownerstoprenew = ownerstop
ownerstopcamera = ownerstopcall = ownerstoppopup = ownerstop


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
    connected_settling()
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


def livecheck():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    for address in (Car.SCREEN + 0x1C, 0xD038C, Car.CLIENT + 0x2C, Car.CLIENT + 0x160,
                    Car.TOLD + 0x10, 0xD03AC, Car.INPUT + 8, Car.THREAD + 0xF0):
        frames = drawn["n"]
        Car.blocked_read, Car.failed_reads = address, 1
        advance(500)
        check("one missed read at %x keeps the original playback session" % address,
              not Car.failed_reads and now_is("car", "live", "requested", "pictureHeight") == (2, 2, 1, 856)
              and Car.stream and Car.says == [3] and drawn["n"] > frames and not Decoder.freed
              and len(Car.written) == before and picture_size() == Car.OURS and told() == Car.OURS[:4], props)
    press(2, 0)
    advance(1500)
    check("restoration survives interrupted observations", now_is("car", "live", "requested") == (2, 0, 0)
          and not Car.stream and picture_size() == Car.UNIT and told() == Car.UNIT[:4]
          and struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480), props)


def readstill():
    connected()
    live()
    advance(2000)
    frames = len(Car.sent)
    Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    advance(1000)
    check("a confirmed static picture does not wait for another frame", not Car.failed_reads
          and frames == len(Car.sent) and now_is("live", "pictureHeight") == (2, 856) and Car.says == [3], props)


def readstatus():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    for skip in range(4):
        def miss_status(address):
            nonlocal skip
            if address == 0xC2ADC:
                if not skip:
                    Car.on_read = None
                    Car.blocked_read, Car.failed_reads = address, 1
                skip -= 1

        Car.on_read = miss_status
        advance(500)
        check("one missed status guard preserves the static picture",
              not Car.on_read and not Car.failed_reads and len(Car.sent) == 10 and Car.says == [3]
              and len(Car.written) == before and now_is("car", "live", "requested", "pictureHeight") == (2, 2, 1, 856), props)


def readidle():
    connected()
    live()
    advance(2000)
    covered = STORY == "readcovered"
    finish = {"readfinish": Car.SCREEN + 0x1C, "readfinishgeometry": Car.TOLD + 0x10,
              "readfinishverify": Car.TOLD + 0x18}
    if covered:
        Car.said(0)
    else:
        def miss_finish(address):
            if address == 0xD038C:
                Car.on_read = None
                Car.blocked_read, Car.failed_reads = finish[STORY], 1

        if STORY in finish:
            Car.on_read = miss_finish
        press(2, 0)
    advance(1500)
    if STORY == "readfinishverify":
        check("a missed verification read after writing the size cannot be retried",
              not Car.on_read and not Car.failed_reads and now_is("car", "live", "requested", "canRestart") == (-1, -6, 0, 1)
              and Car.says == [3, 6], props)
        return
    if STORY in finish:
        check("a missed observation during finish still restores both sizes",
              not Car.on_read and not Car.failed_reads and picture_size() == Car.UNIT and told() == Car.UNIT[:4]
              and now_is("car", "live", "requested", "canRestart") == (2, 0, 0, 0) and Car.says == [3, 6], props)
        return
    before = len(Car.written)
    for address in (Car.SCREEN + 0x1C, Car.CLIENT + 0x2C, 0xD038C):
        Car.blocked_read, Car.failed_reads = address, 1
        advance(750)
        check("a missed attached read at %x preserves the link without reclaiming the display" % address,
              not Car.failed_reads and len(Car.written) == before and Car.says == ([3] if covered else [3, 6])
              and now_is("car", "live", "requested") == ((2, 3, 1) if covered else (2, 0, 0))
              and not props["pictureHeight"] and (not covered or props["covered"]), props)


readcovered = readfinish = readfinishgeometry = readfinishverify = readidle


def readclientrace():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    owner = Car.SCREEN + 0x1C

    def replace(address):
        if STORY == "readthreadrace":
            if address != Car.THREAD + 0xF0:
                return
            Car.put(Car.INPUT + 8, Car.THREAD + 0x400)
        elif Car.failed_reads or address != (0xC2ADC if STORY == "readownerrace" else owner):
            return
        elif STORY == "readclientrace":
            Car.put(0xD038C, Car.CLIENT + 0x400)
            Car.mem[Car.CLIENT + 0x400:Car.CLIENT + 0x600] = Car.mem[Car.CLIENT:Car.CLIENT + 0x200]
        elif STORY == "readsettingsrace":
            Car.put(Car.CLIENT + 0x3C, Car.CLIENT + 0x500)
        elif STORY == "readtoldrace":
            Car.put(Car.CLIENT + 0x2C, Car.TOLD + 0x400)
        else:
            Car.put(owner, 0)
        Car.put(Car.CLIENT + 0x160, *Car.UNIT)
        Car.on_read = None

    Car.blocked_read, Car.failed_reads = (Car.THREAD + 0xF0 if STORY == "readthreadrace" else owner), 1
    Car.on_read = replace
    advance(1000)
    check("recovery rejects a changed identity before any write or presentation",
          not Car.on_read and not Car.failed_reads and len(Car.written) == before and Car.says == [3]
          and now_is("car", "live", "requested", "pictureHeight") == (-1, -6, 0, 0), props)


readthreadrace = readsettingsrace = readtoldrace = readownerrace = readclientrace


def readnewclient():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    client = Car.CLIENT + 0x400
    late = STORY == "readlateclient"
    guards = 0

    def replace(address):
        nonlocal guards
        if late:
            if address != 0xC2ADC or Car.failed_reads:
                return
            guards += 1
            if guards != 4:
                return
        elif address != 0xD038C:
            return
        Car.on_read = None
        Car.put(0xD038C, client)
        Car.mem[client:client + 0x200] = Car.mem[Car.CLIENT:Car.CLIENT + 0x200]
        Car.put(client + 0x3C, client + 0x100)
        Car.put(client + 0x160, *Car.UNIT)
        if not late:
            Car.blocked_read, Car.failed_reads = client + 0x160, 1

    if late:
        Car.put(Car.CLIENT + 0x160, *Car.UNIT)
        Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    Car.on_read = replace
    advance(1000)
    check("neither client receives writes or the previous static picture after replacement",
          not Car.on_read and not Car.failed_reads and len(Car.sent) == 10 and len(Car.written) == before
          and Car.says == [3] and now_is("car", "live", "requested", "pictureHeight") == (-1, -6, 0, 0), props)


readlateclient = readnewclient


def readinputenable():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    enable = Car.INPUT + 0x38
    status = 0xC2ADC
    reads = 0
    target = {"readthreadsize": 4, "readstatusenable": 5, "readinputplace": 6, "readthreadplace": 7}.get(STORY, 8)

    def intercept(address):
        nonlocal reads
        if address != status:
            return
        reads += 1
        if reads != target:
            return
        Car.on_read = None
        if STORY == "readstatusenable":
            Car.blocked_read, Car.failed_reads = status, 1
        elif STORY == "readownerenable":
            Car.put(Car.SCREEN + 0x1C, 0)
        elif STORY in ("readinputenable", "readinputplace"):
            replacement = Car.INPUT + 0x400
            Car.mem[replacement:replacement + 0x40] = Car.mem[Car.INPUT:Car.INPUT + 0x40]
            Car.put(0xD03AC, replacement)
        else:
            Car.put(Car.INPUT + 8, Car.THREAD + 0x400)

    Car.put(enable, 0)
    if STORY == "readthreadsize":
        Car.put(Car.CLIENT + 0x160, *Car.UNIT)
    if STORY == "readthreadplace":
        Car.put(Car.THREAD + 0xF0, 10, 424, 748, 480)
    if STORY not in ("readenable", "readstatusenable"):
        Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    if STORY not in ("readenable", "readrecoverenable"):
        Car.on_read = intercept
    advance(1000)
    check("touch enable exercise consumed the configured observations", not Car.on_read and not Car.failed_reads)
    if STORY in ("readenable", "readrecoverenable", "readstatusenable"):
        check("the same input is enabled exactly once without interrupting playback",
              Car.get(enable) == 1 and Car.written[before:] == [(enable, 4)] and Car.says == [3]
              and now_is("car", "live", "requested", "pictureHeight") == (2, 2, 1, 856), props)
    else:
        check("late identity or owner changes block all writes and display release",
              Car.get(enable) == 0 and len(Car.written) == before and Car.says == [3]
              and now_is("car", "live", "requested", "pictureHeight") == (-1, -6, 0, 0), (props, Car.written[before:]))


readthreadenable = readstatusenable = readenable = readrecoverenable = readinputenable
readthreadsize = readthreadplace = readinputplace = readownerenable = readinputenable


def readcamerarace():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    owner = Car.SCREEN + 0x1C
    status = 0xC2ADC
    trigger, count, view = {
        "readcamerarace": (owner, 3, 0), "readcamerasize": (owner, 4, 0), "readcameratouch": (owner, 5, 0),
        "readcamerasizeguard": (status, 3, 0), "readcamerasyncguard": (status, 5, 0), "readcameratouchguard": (status, 6, 0),
        "readcameraenable": (status, 8, 0),
        "readcallrace": (owner, 3, 1), "readcalltouch": (owner, 5, 1),
        "readpopuprace": (owner, 3, 5), "readpopupsize": (owner, 4, 5), "readpopuptouch": (owner, 5, 5),
    }[STORY]
    reads = 0

    def cover(address):
        nonlocal reads
        if address == trigger:
            reads += 1
            if reads == count:
                Car.on_read = None
                Car.said(view)

    Car.blocked_read, Car.failed_reads = owner, 1
    if STORY == "readcameraenable":
        Car.put(Car.INPUT + 0x38, 0)
    Car.on_read = cover
    advance(1000)
    check("a system view arriving during confirmation keeps the request covered",
          not Car.on_read and not Car.failed_reads and len(Car.written) == before and Car.says == [3]
          and now_is("car", "live", "requested", "covered", "pictureHeight") == (2, 3, 1, 1, 0), props)
    if view == 1:
        return
    frames = drawn["n"]
    if view == 0:
        place(2)
        advance(600)
        check("hiding during camera cover retains the request without drawing or claiming the display",
              now_is("live", "requested", "covered") == (3, 1, 1) and not requests and drawn["n"] == frames
              and len(Car.written) == before, props)
        Car.car_takes(0)
    Car.menu(3)
    if view == 0:
        check("camera clear requests exactly one full-screen grant",
              until(lambda: requests, 1800) and len(requests) == 1 and props["requested"]
              and Car.says == [3] and len(Car.written) == before, props)
        place(4)
    check("fresh frames resume the covered session without a restart",
          until(lambda: props["live"] == 2 and drawn["n"] > frames, 2000) and not Decoder.freed
          and Car.says == [3] and len(requests) == int(view == 0), props)
    press(2, 0)
    advance(1500)
    check("stop after cover restores both geometries", now_is("car", "live", "requested") == (2, 0, 0)
          and picture_size() == Car.UNIT and told() == Car.UNIT[:4], props)


readcallrace = readcalltouch = readcamerasize = readcameratouch = readcamerarace
readcamerasizeguard = readcamerasyncguard = readcameratouchguard = readcameraenable = readcamerarace
readpopuprace = readpopupsize = readpopuptouch = readcamerarace


def readresize():
    connected()
    live()
    advance(750)
    check("a confirmed read cannot revive a frame from before resize",
          not Car.failed_reads and Decoder.freed == 1 and now_is("live", "pictureHeight") == (1, 0)
          and Car.says == [3], props)
    Decoder.deaf = False
    advance(250)
    check("the new picture activates the resized stream",
          now_is("live", "pictureHeight") == (2, 480) and drawn["at"] == place_of(10, 244, 748, 480), props)


def readowner():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    persistent = {"readowner": Car.SCREEN + 0x1C, "readglobals": 0xD038C,
                  "readsize": Car.CLIENT + 0x160, "readthread": Car.THREAD + 0xF0}
    Car.blocked_read = persistent.get(STORY, Car.TOLD + 0x10)
    Car.failed_reads = 1000 if STORY in persistent else 1
    advance(2500)
    check("the read failure was exercised", Car.failed_reads < (1000 if STORY in persistent else 1))
    if STORY == "readcamera":
        check("the camera keeps control during the recheck", now_is("car", "live", "requested", "covered") == (2, 3, 1, 1)
              and Car.get(0xC2ADC) == 0 and Car.says == [3] and len(Car.written) == before, props)
        return
    if STORY == "readtake":
        check("a confirmed handoff ends playback without reclaiming the display",
              now_is("car", "live", "requested", "pictureHeight") == (2, 0, 0, 0)
              and Car.get(Car.SCREEN + 0x1C) == 0 and Car.says == [3] and not Car.stream, props)
        return
    check("uncertain sessions cannot present or restart automatically",
          now_is("car", "live", "requested", "pictureHeight") == (-1, -6, 0, 0), props)
    if STORY == "readchanged":
        check("unknown geometry is preserved", picture_size()[:2] == (999, 888))
    elif STORY not in ("readsize", "readthread"):
        check("no writes through unverified ownership or identity", Car.says == [3] and len(Car.written) == before)


readglobals = readsize = readthread = readcamera = readtake = readchanged = readowner
readprocess = readinput = readscreen = readsession = readowner


def readverify():
    connected()
    advance(3500)
    check("a missed read after writing the thread rectangle still refuses playback",
          not Car.failed_reads and now_is("car", "requested", "pictureHeight") == (-1, 0, 0), props)


def waitingconnect():
    start()
    place(4)
    advance(600)
    samples = []
    word = Car.INPUT + 0x40

    def connect_during_read(addr):
        if addr == Car.CLIENT + 0x160:
            Car.on_read = sample
            Car.connect()
            Car.put(Car.STATUS, 2)
            soon_done.append((now + 20, lambda: Car.put(word, 1)))

    def sample(addr):
        if addr == word and not samples:
            samples.append(Car.get(word))

    Car.on_read = connect_during_read
    advance(2200)
    check("a status change during unchanged sizing triggers a retry before ownership changes",
          samples and samples[0] == 0 and Car.get(word) == 1, samples)
    check("a phone connecting mid-poll starts without waiting for the ownership timeout",
          props["live"] == 2 and props["pictureHeight"] == 856, props)


def waitingpoll():
    start()
    place(4)
    advance(600)
    reads = []
    Car.on_read = lambda addr: reads.append((addr, now))
    advance(1000)
    counts = Counter(addr for addr, _ in reads)
    check("waiting checks status before and after sizing without reading the display owner",
          counts[Car.CLIENT_PTR] == counts[Car.CLIENT + 0x160] == 25 and
          counts[Car.STATUS] == 50 and not counts[Car.SCREEN + 0x1C],
          counts)

    for offset in (39, 40, 41):
        last_poll = max(t for addr, t in reads if addr == Car.CLIENT_PTR)
        reads.clear()
        soon_done.append((last_poll + offset, lambda: Car.put(Car.SESSION, 2)))
        advance(last_poll + 81 - now)
        detected = [t - last_poll for addr, t in reads if addr == Car.INPUT + 0x40]
        check(f"connection at +{offset} ms reaches the ownership check on the first eligible poll",
              detected and detected[0] == (40 if offset <= 40 else 80) and not Car.says, detected)
        Car.unplug()
        advance(40)

    Car.on_read = None
    Car.put(Car.CLIENT + 0x160, *Car.UNIT)
    Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    advance(40)
    check("a pending resize still checks the display owner", not Car.failed_reads)
    advance(200)
    check("a missed owner read recovers before resizing", picture_size() == Car.OURS, props)
    before = len(Car.written)
    Car.put(Car.CLIENT + 0x160, *Car.UNIT)
    camera_on_read[0] = True
    advance(200)
    check("a camera takeover during a size read still blocks the pending resize",
          not camera_on_read[0] and len(Car.written) == before and props["covered"], props)
    Car.menu(6)
    advance(300)
    check("the next uncovered poll prepares full size again", picture_size() == Car.OURS)
    place(3)
    advance(200)
    check("Home restores stock size while disconnected", picture_size() == Car.UNIT and not props["requested"], props)


def inactivewait():
    def measure(state):
        Car.poll_reads.clear()
        Car.worker_waits.clear()
        advance(1000)
        polls, waits = Car.poll_reads, Car.worker_waits
        check(state + " keeps the 40 ms status cadence with one wait per poll",
              len(polls) == len(waits) == 25 and all(ms == 40 for _, ms, _ in waits),
              (len(polls), len(waits), waits[:3]))
        advance(Car.poll_worker.wake - now + 13)
        wake_at = now
        events[waits[-1][2]] = True
        advance(1)
        check(state + " wakes early and waits only until the original deadline",
              waits[-1][:2] == (wake_at, 27), waits[-1])

    start()
    place(4)
    advance(600)
    measure("waiting for a phone")
    press(2, 0)
    advance(1)
    check("cancel wakes the waiting worker immediately", picture_size() == Car.UNIT)
    press(2, 1)
    advance(200)
    Car.connect()
    live()
    Car.menu(0)
    advance(500)
    check("camera pauses and stops the stream", props["live"] == 3 and not Car.stream, props)
    measure("camera pause")
    Car.menu(6)
    check("camera return restores video", until(lambda: props["live"] == 2, 5000), props)
    Car.unplug()
    advance(100)
    Car.connect()
    check("rapid reconnect restores video", until(lambda: props["live"] == 2 and Car.stream, 6000), props)
    Car.menu(5)
    advance(450)
    check("popup keeps the stream running", props["live"] == 3 and Car.stream, props)
    Decoder.deaf = True
    Car.menu(3)
    Car.worker_waits.clear()
    advance(500)
    check("waiting for a fresh frame keeps the 4 ms fallback",
          props["live"] == 1 and Car.stream and Car.worker_waits and
          all(ms == 4 for _, ms, _ in Car.worker_waits), (props, Car.worker_waits[-3:]))
    Car.menu(0)
    advance(450)
    check("camera interrupts resume and stops the stream",
          now_is("live", "covered", "requested") == (3, 1, 1) and not Car.stream, props)
    measure("camera interrupting popup resume")
    Decoder.deaf = False
    before = drawn["n"]
    Car.menu(3)
    check("camera return after interrupted resume restores video and touch",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 2000) and tap(), props)


def cameratouch():
    connected()
    live()
    before = len(Car.written)
    Car.put(Car.INPUT + 0xC, 10, 424, 748, 480)
    camera_on_read[0] = True
    advance(600)
    check("a camera transition blocks a pending touch rectangle update",
          not camera_on_read[0] and len(Car.written) == before, Car.written[before:])
    check("transient status change during sizes() pauses instead of refusing",
          props["car"] == 2 and props["live"] == 3 and props["requested"] == 1, props)
    Car.menu(6)
    check("recovers cleanly after transient status race", until(lambda: props["live"] == 2, 5000), props)


def steadypoll():
    connected()
    live()
    advance(1400)
    before = len(Car.written)
    Car.poll_reads.clear()
    advance(2000)
    polls = Car.poll_reads.count(0xD038C)
    check("steady playback polls at the normal cadence with one status check before touch",
          45 <= polls <= 51 and Car.poll_reads == [0xD038C, 0xC2ADC, 0xC2ADC, 0xD03AC] * polls
          and len(Car.written) == before and props["live"] == 2, (polls, len(Car.poll_reads), props))
    Car.put(Car.TOLD + 0x10, 30)
    camera_on_read[0] = True
    advance(600)
    check("a camera transition blocks a pending rate correction",
          not camera_on_read[0] and props["live"] == 3 and Car.get(Car.TOLD + 0x10) == 30
          and len(Car.written) == before, props)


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
    check("driver display does not touch DTD1: before CarPlay is live and exposes no toggle properties",
          not Cluster.writes and not Cluster.opened_dtd and "cluster" not in props and "settingsOpen" not in props, props)
    live()
    advance(2800)
    check("active CarPlay mirrors 640x480 frames to driver display and clears plane.try",
          Cluster.active() and len(Cluster.writes) >= 30 and
          os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.try")),
          (len(Cluster.writes), hex(Cluster.regs[0x1B6])))
    buf = Cluster.buffers[Cluster.regs[0x1B6]]
    px = lambda x, y: struct.unpack_from("<I", uc.mem_read(buf + (y * 640 + x) * 4, 4), 0)[0]
    corners = (px(0, 0), px(1, 0), px(100, 200), px(638, 479), px(639, 479))
    check("NEON converter crops 1:1 640x480 with 38 px bottom trim",
          corners == (0xFFFFFFFF, 0xFF000000, 0xFF4B4B4B, 0xFF000000, 0xFFA8A8A8),
          [hex(x) for x in corners])
    for cmd in ((4, 0), (5, 0), (7, 44), (8, 1)):
        press(*cmd)
    advance(220)
    check("removed settings and cluster toggle commands are ignored and not exposed",
          "cluster" not in props and "settingsOpen" not in props and
          "clusterMode" not in props and "clusterTrim" not in props and
          not os.path.exists(real(HOME + "data\\cluster.cfg")) and Cluster.active(), props)
    Car.menu(0)
    advance(600)
    check("camera restores Sensus driver display addresses and frees buffers",
          Cluster.restored() and not os.path.exists(real(HOME + "data\\plane.own")),
          (hex(Cluster.regs[0x1B6]), hex(Cluster.regs[0x1B7]), Cluster.reserved))
    Car.menu(6)
    check("driver display resumes after camera clears", until(Cluster.active, 5000), Cluster.regs)


def cluster8():
    connected()
    live()
    advance(1000)
    check("8-inch driver display is skipped automatically without touching DTD1: registers",
          not Cluster.writes and not Cluster.opened_dtd and not Cluster.reserved and props.get("live") == 2, props)
    reads = len(cluster_kind_reads)
    advance(500)
    check("unsupported cluster worker exits without polling again", len(cluster_kind_reads) == reads, reads)
    place(3)
    advance(1000)
    place(2)
    advance(400)
    place(4)
    live()
    advance(600)
    check("confirmed 8-inch cluster does not poll again on a new playback session",
          len(cluster_kind_reads) == reads and not Cluster.opened_dtd and not Cluster.writes,
          (len(cluster_kind_reads), reads))


def clustercrop():
    Cluster.luma = [bytes(16 + (29 * x + 23 * y) % 211 for x in range(748)) for y in range(24)]
    Cluster.chroma = [bytes(48 + (73 * x + 13 * y) % 157 for x in range(748)) for y in range(12)]
    height = 480 if STORY == "clustercropstock" else 856
    connected(first_size=height == 856)
    live((10, 244 if height == 480 else 56, 748, height))
    check("the patterned frame reaches the mirror", until(lambda: bool(Cluster.flips), 1500))

    def pixel(x, y):
        value = (Cluster.luma[y][54 + x] - 16) * 149 // 2
        pair = 54 + (x & ~1)
        u, v = (c - 128 for c in Cluster.chroma[y // 2][pair:pair + 2])
        channels = (129 * u, -25 * u - 52 * v, 102 * v)
        return bytes(max(0, min(255, (value + delta + 32) >> 6)) for delta in channels) + b"\xff"

    top = max(0, height - 480 - 38)
    lines = [b"".join(pixel(x, y) for x in range(640)) for y in range(len(Cluster.luma))]
    expected = b"".join(lines[(top + r) % len(lines)] for r in range(480))
    advance(420)
    for buf in Cluster.buffers.values():
        check("mirror pixels match the 1:1 NV12 crop", uc.mem_read(buf, len(expected)) == expected)
        check("mirror stores stay within the mapped image",
              uc.mem_read(buf - 8, 8) == uc.mem_read(buf + len(expected), 8) == b"\xA5" * 8)

    def direct_path(i):
        if not direct_bgra_enabled or STORY == "clusterquery":
            return False
        if STORY == "clusteruncached" or (i == 1 and STORY in ("clusterstaged", "clustermixed")):
            return uncached_bgra
        return STORY != "clusterstaged"

    flips = Counter(first for first, _ in Cluster.writes)
    check("both mirror surfaces flip repeatedly", len(Cluster.buffers) == 2 and
          set(flips) == set(Cluster.buffers) and min(flips.values()) > 1, flips)
    total = 0
    for i, phys in enumerate(Cluster.buffers):
        eligible = direct_path(i)
        expected = 0 if eligible else 240 * flips[phys]
        total += expected
        copies = Cluster.row_copies[phys]
        check("surface %d has %d BGRA row-pair copies across %d flips" % (i, copies, flips[phys]),
              copies == expected, (copies, expected))
    check("total BGRA row-pair copies match the selected paths", sum(Cluster.row_copies.values()) == total,
          (Cluster.row_copies, total))
    if diag_enabled:
        place(3)
        advance(600)
        _, runs = parse_diag_runs()
        # A final flip can happen while the launcher regains control.
        staged, remainder = divmod(sum(Cluster.row_copies.values()), 240)
        check("reported direct and staged flips match observed row copies",
              not remainder and runs[-1]["cluster_bgra"] == {"direct": len(Cluster.flips) - staged, "staged": staged},
              runs[-1]["cluster_bgra"])
        for i in range(2):
            probe = runs[-1][f"cluster_buffer_{i}"]
            unaligned = STORY == "clusterstaged" and i == 0
            nocache = STORY == "clusteruncached" or (STORY in ("clusterstaged", "clustermixed") and i == 1)
            partial = STORY == "clusterquery" and i == 0
            check(f"buffer {i} reports its own direct eligibility and mapping without addresses", probe == {
                "probes": 1, "enabled": direct_bgra_enabled, "writable": 1,
                "direct": direct_path(i), "alignment_ok": not unaligned, "query_ok": not partial,
                "mapping_ok": STORY != "clusterquery", "protection_ok": not nocache or uncached_bgra, "mod16": 4 if unaligned else 0,
                "query_bytes": 24 if partial else 28, "available": 640 * 480 * 4, "state": 0x1000,
                "type": (0 if partial else 0x1000000) if STORY == "clusterquery" else 0x20000,
                "protect": 0x204 if nocache else 4,
            }, probe)


clustercropstock = clusterstaged = clustermixed = clusteruncached = clusterquery = clustercrop


def clustershortmap():
    connected()
    live()
    check("a short or unverified mapping is released before rendering",
          until(lambda: Cluster.next_phys > 0x82000000 and not Cluster.reserved, 1500)
          and not Cluster.writes and not Cluster.row_copies, (hex(Cluster.next_phys), Cluster.reserved))
    advance(300)
    check("mapping failure stops further mirror attempts", not Cluster.writes and not Cluster.reserved, Cluster.writes)
    if diag_enabled:
        place(3)
        advance(600)
        _, runs = parse_diag_runs()
        probe = runs[-1]["cluster_buffer_0"]
        check("failed queries and short mappings are distinguished from staged writes",
              not probe["writable"] and not probe["direct"] and not probe["mapping_ok"]
              and probe["query_ok"] == (STORY == "clustershortmap")
              and probe["available"] == (640 * 480 * 4 - 1 if STORY == "clustershortmap" else 0), probe)


clusterbadquery = clustershortmap


def clusterunknown():
    Cluster.kind = 0
    connected()
    live()
    advance(4100)
    reads = len(cluster_kind_reads)
    check("an unknown driver display never opens DTD1 while center CarPlay stays live",
          not Cluster.opened_dtd and not Cluster.writes and props.get("live") == 2 and reads == 301,
          (reads, props))
    Cluster.kind = 2
    advance(600)
    check("transient startup timeout does not spin-retry within the same playback session",
          len(cluster_kind_reads) == reads and not Cluster.opened_dtd and not Cluster.writes,
          (len(cluster_kind_reads), reads))
    place(3)
    advance(1000)
    place(2)
    advance(400)
    place(4)
    live()
    check("a new playback session retries after slow cluster configuration and starts mirroring",
          until(Cluster.active, 2000) and len(cluster_kind_reads) > reads and len(Cluster.writes) >= 1,
          (len(cluster_kind_reads), reads, Cluster.regs, len(Cluster.writes)))


def clusterdtdretry():
    bounded = STORY == "clusterdtdlimit"
    Cluster.dtd_open_failures = 10 if bounded else 1
    connected()
    live()
    advance(1000)
    check("initial DTD1: open failure leaves center CarPlay live without spin-retrying",
          Cluster.dtd_opens == 1 and not Cluster.writes and not Cluster.reserved and props.get("live") == 2,
          (Cluster.dtd_opens, props))
    sessions = 5 if bounded else 1
    for _ in range(sessions):
        place(3)
        advance(1000)
        place(4)
        live()
        advance(600)
    if bounded:
        check("persistent DTD1: open failures stop after the bounded retry budget",
              Cluster.dtd_opens == 4 and not Cluster.writes and not Cluster.reserved and props.get("live") == 2,
              (Cluster.dtd_opens, Cluster.writes))
    else:
        check("transient DTD1: open failure recovers on the next playback session",
              Cluster.dtd_opens == 2 and until(Cluster.active, 2000) and len(Cluster.writes) >= 1,
              (Cluster.dtd_opens, Cluster.regs, len(Cluster.writes)))


clusterdtdlimit = clusterdtdretry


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
    check("leftover plane.try holds driver display without touching DTD1: or cluster config",
          not Cluster.opened_dtd and not Cluster.writes and not Cluster.reserved and not cluster_kind_reads and
          os.path.exists(real(HOME + "data\\plane.try")), (cluster_kind_reads, props))
    host_quit()
    advance(3000)
    check_clean_exit()
    check("clean exit from a held session clears plane.try for the next launch",
          not os.path.exists(real(HOME + "data\\plane.try")))
    env = dict(os.environ, IPLAYVIEW_TEST_UNIT=UNIT, IPLAYVIEW_TEST_KEEP="1")
    ran = subprocess.run([sys.executable, __file__, "clusterheld_recover"], text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    check("second launch with the same data directory recovers driver display mirroring",
          ran.returncode == 0, ran.stdout)


def clusterheld_recover():
    check("second launch starts with plane.try cleared",
          not os.path.exists(real(HOME + "data\\plane.try")))
    connected()
    live()
    advance(2800)
    check("recovered launch mirrors 640x480 frames and clears plane.try after bring-up",
          Cluster.active() and len(Cluster.writes) >= 30 and
          os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.try")),
          (len(Cluster.writes), hex(Cluster.regs[0x1B6])))
    host_quit()
    advance(3000)
    check_clean_exit()


def clusteridentical():
    Cluster.motion = "static"
    connected()
    live()
    check("first crop reaches the display", until(Cluster.active, 500))
    advance(2500)
    count = len(Cluster.flips)
    copies = sum(Cluster.row_copies.values())
    advance(500)
    check("reused buffers with changing padding follow the selected crop policy",
          (count == len(Cluster.flips) == 30 and sum(Cluster.row_copies.values()) == copies
           if crop_enabled else len(Cluster.flips) > count)
          and Decoder.made > 150 and len(Cluster.sources) < Decoder.made and not Direct.overwrite_errors,
          (len(Cluster.flips), Decoder.made, Cluster.sources))

    def last_pixel():
        return u32(Cluster.buffers[Cluster.regs[0x1B6]] + 640 * 480 * 4 - 4)

    for plane, value in (("y", 160), ("u", 160), ("v", 160), ("y", 80)):
        before = last_pixel()
        setattr(Cluster, plane, value)
        advance(200)
        count += 1
        check("one changed %s sample at the crop edge reaches the display" % plane,
              (not crop_enabled or len(Cluster.flips) == count) and last_pixel() != before, (Cluster.flips, hex(last_pixel())))
    Cluster.regs[0x1B6], Cluster.regs[0x1B7] = Cluster.CARS
    check("an unchanged picture reclaims a displaced display", until(Cluster.active, 200))
    Cluster.regs[0x27D] = 0
    check("an unchanged picture restores plane order", until(lambda: Cluster.regs[0x27D] == 0x20, 200))
    before = last_pixel()
    Cluster.pause_flip = True
    check("the unchanged picture still checks ownership", until(lambda: Cluster.paused, 200))
    count = len(Cluster.flips)
    Cluster.sources.clear()
    check("all decoder buffers can be reused during a stalled register read",
          until(lambda: len(Cluster.sources) == len(Decoder.buffers[1]), 500), Cluster.sources)
    Car.menu(5)
    check("popup covers the picture during the register read",
          until(lambda: now_is("covered", "live") == (1, 3), 500), props)
    Car.menu(3)
    check("CarPlay resumes before the register read completes",
          until(lambda: now_is("covered", "live") == (0, 2), 500), props)
    Cluster.pause_flip = False
    check("the stale picture releases both surfaces without another flip",
          until(Cluster.restored, 500) and len(Cluster.flips) == count)
    check("the resumed picture repaints fresh surfaces", until(Cluster.active, 5000) and last_pixel() == before)
    Cluster.paused = False
    Cluster.pause_flip = True
    check("another register read stalls before camera takeover", until(lambda: Cluster.paused, 200))
    count = len(Cluster.flips)
    Car.menu(0)
    check("the camera takes over during the register read", until(lambda: props["live"] == 3, 500))
    Cluster.pause_flip = False
    check("camera releases both surfaces without another flip", until(Cluster.restored, 1000)
          and len(Cluster.flips) == count)
    Car.menu(6)
    check("an identical crop repaints fresh surfaces after camera takeover",
          until(Cluster.active, 5000) and last_pixel() == before and not Direct.overwrite_errors)


def clustercadence():
    global now
    now = 2**32 - 3600
    Cluster.delays = [8, 8, 16, 16, 60, 0, 150, 0, 0]
    connected()
    live()
    before = drawn["n"]
    advance(1000)
    flips = Cluster.flips
    intervals = [round(b - a) for a, b in zip(flips, flips[1:])]
    check("the frame budget spans tick counter rollover", flips and flips[0] < 2**32 < flips[-1], flips)
    check("conversion time is part of each 66 ms period",
          intervals[:4] == [74, 66, 74, 66], flips)
    check("a slow frame still leaves at least 20 ms before the next flip",
          len(intervals) > 5 and min(intervals) >= 20, intervals)
    check("a multi-period stall skips missed frames without a catch-up burst",
          intervals[4:9] == [110, 72, 216, 48, 66], intervals)
    check("center draws continue during mirror work", drawn["n"] - before >= 55, drawn)
    count = len(flips)
    Cluster.delays = [95] * 8
    advance(1250)
    gaps = [round(b - a) for a, b in zip(flips[count:], flips[count + 1:])]
    check("sustained 95 ms work skips exactly one tick per frame", gaps[:7] == [132] * 7, gaps)
    count = len(flips)
    Cluster.wait_late = 4
    advance(550)
    Cluster.wait_late = 0
    gaps = [round(b - a) for a, b in zip(flips[count:], flips[count + 1:])]
    check("late timer dispatch does not accumulate", gaps[:6] == [70] + [66] * 5, gaps)
    Decoder.deaf = True
    advance(250)
    count = len(flips)
    made = Decoder.made
    Decoder.deaf = False
    for _ in range(25):
        advance(1)
        if Decoder.made != made:
            break
    check("a new picture wakes the static mirror immediately",
          Decoder.made > made and len(flips) == count + 1, (now, flips))
    Car.menu(0)
    advance(50)
    check("camera detection restores the car before the pending deadline",
          now - flips[-1] < 66 and Cluster.writes[-1] == Cluster.CARS, Cluster.writes[-2:])
    advance(250)
    check("takeover during the frame wait restores the car without another flip",
          len(flips) == count + 1 and Cluster.writes[-1] == Cluster.CARS and not Cluster.reserved, Cluster.writes)
    Car.menu(6)
    check("mirroring resumes after takeover", until(lambda: len(flips) > count + 1, 5000))
    count = len(flips)
    press(2, 0)
    advance(2)
    check("stopping CarPlay interrupts the deadline wait",
          len(flips) == count and now - flips[-1] < 66 and Cluster.writes[-1] == Cluster.CARS, Cluster.writes[-2:])
    advance(100)
    check("stop releases the mirror buffers without another flip", len(flips) == count and not Cluster.reserved)


def clusterfallback():
    connected()
    live()
    advance(300)
    Decoder.deaf = True
    advance(150)
    worker = Cluster.worker
    advance(worker.wake - now)
    check("missing event keeps the 20 ms fallback", worker.waits_for is None and worker.wake - now == 20)
    count = len(Cluster.flips)
    Decoder.deaf = False
    advance(20)
    check("polling still picks up the next frame", len(Cluster.flips) == count + 1)


def clusteridle():
    connected()
    live()
    advance(300)
    flips = Cluster.flips

    def gaps(times):
        return [round(b - a, 2) for a, b in zip(times, times[1:])]

    def motion(delay):
        Cluster.delays = [delay] * 40
        advance(250)
        count, draws, wakes = len(flips), len(renders), Cluster.wakes
        advance(2000)
        Cluster.delays.clear()
        intervals = gaps(flips[count:])
        center = gaps(renders[draws:])
        print("motion", delay, "wait returns", Cluster.wakes - wakes, "flips", len(flips) - count,
              "intervals", Counter(intervals), "center draws", len(renders) - draws,
              "center p95", sorted(center)[(95 * len(center) - 1) // 100] if center else None)
        check("mirror skips missed deadlines and retains its budget",
              len(intervals) >= (14 if delay else 29) and set(intervals) == {132 if delay else 66}, intervals)
        check("center holds 60 fps throughout mirror work",
              len(center) == 119 and min(center) >= 12 and max(center) <= 21, center)

    motion(0)
    motion(95)
    advance(500)
    check("motion recovers without catch-up after overload", gaps(flips[-5:]) == [66] * 4, flips[-5:])

    first = []
    for idle in (2000, 7, 21, 54, 91):
        Decoder.deaf = True
        advance(132)
        count, wakes, made = len(flips), Cluster.wakes, Decoder.made
        draws = len(renders)
        advance(idle)
        check("no stale flip or draw during idle", len(flips) == count and len(renders) == draws, flips[-2:])
        if idle == 2000:
            print("idle wait returns", Cluster.wakes - wakes)
            if "--legacy-idle" in sys.argv:
                check("fixed polling wakes every 20 ms", Cluster.wakes - wakes == 100)
            else:
                check("idle wakeups stay within one per mirror period", 30 <= Cluster.wakes - wakes <= 31)
        Decoder.deaf = False
        for _ in range(25):
            advance(1)
            if Decoder.made != made:
                break
        check("first output wakes the idle worker", Decoder.made == made + 1 and len(flips) == count + 1)
        first.append(flips[-1] - outputs[-1])
        gray = ((1 + made % 200) * 149 + 64) >> 7
        check("first flip uses the new image",
              u32(Cluster.buffers[Cluster.regs[0x1B6]]) == 0xFF000000 + gray * 0x010101)
        advance(75)
        check("normal cadence resumes immediately", gaps(flips[-2:]) == [66], flips[-2:])
    print("first flip after output", first)
    check("no polling delay after idle", all(0 <= lag < 1 for lag in first), first)
    check("minimum spacing survives rapid transitions", min(gaps(flips)) >= 20, flips)
    Decoder.deaf = True
    advance(140)
    Cluster.worker.wake += 4
    advance(Cluster.worker.wake - now)
    count = len(flips)
    writes = len(Cluster.writes)

    def delay_recheck(address):
        if address == Car.blocked_read and not Car.failed_reads:
            Car.on_read = None
            check("owner recheck starts well before the idle timeout", Cluster.worker.wake - now > 15)
            pause("owner recheck", now + 8)

    Car.on_read = delay_recheck
    Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    advance(150)
    check("a delayed successful owner recheck keeps the same mirror surfaces",
          not Car.on_read and not Car.failed_reads and Cluster.active() and len(Cluster.writes) == writes
          and len(flips) == count, Cluster.writes[writes:])
    advance(Cluster.worker.wake - now)
    Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    Car.menu(0)
    advance(50)
    check("camera takeover crossed a failed owner read", not Car.failed_reads)
    check("camera interrupts the idle wait", Cluster.writes[-1] == Cluster.CARS, Cluster.writes[-2:])
    advance(100)
    check("camera releases both surfaces without another flip", Cluster.restored() and len(flips) == count)
    Decoder.deaf = False
    Car.menu(6)
    check("new frames restore the mirror after takeover", until(Cluster.active, 5000) and len(flips) > count)


def clusterfresh():
    Cluster.kind = 0
    connected()
    live()
    check("detection starts before the first flip", until(lambda: bool(cluster_kind_reads), 1000))
    if STORY == "clusterresize":
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        check("the new picture is active during detection",
              until(lambda: now_is("live", "pictureHeight") == (2, 480), 1000), props)
    advance(1800)
    Decoder.deaf = True
    advance(100)
    check("no flip before positive detection", not Cluster.opened_dtd and not Cluster.writes)
    check("the expected frames reached the decoder",
          Decoder.made == 1 if STORY == "clusterstatic" else Decoder.made > 90, Decoder.made)
    Cluster.kind = 2
    check("an additional frame is unnecessary after detection", until(lambda: bool(Cluster.writes), 500))
    pixel = u32(Cluster.buffers[Cluster.writes[0][0]])
    gray = (Decoder.made * 149 + 64) >> 7
    check("the first flip shows the latest decoded image",
          pixel == 0xFF000000 + gray * 0x010101, (hex(pixel), gray, Decoder.made))


clusterstatic = clusterresize = clusterfresh


def clusterblx():
    def before_call(_uc, at, size, reg):
        if Cluster.paused or arg(1) != 0x80000008 or uc.reg_read(reg) & ~1 != by_name.get("DeviceIoControl"):
            return
        phys = u32(arg(2) + 8)
        if phys not in Cluster.buffers:
            return
        assert props["pictureHeight"] == 856 and u32(Cluster.buffers[phys])
        Cluster.request = bytes(uc.mem_read(arg(2), arg(3)))
        Cluster.paused = True
        if STORY == "clustercamerablx":
            Car.menu(0)
            return pause("Retry", now + 200)
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        pause("Retry", NEVER, on=lambda: now_is("live", "pictureHeight") == (2, 480))

    image = uc.mem_read(base, struct.unpack_from("<I", exe, opt + 56)[0])
    for i, (op,) in enumerate(struct.iter_unpack("<H", image)):
        if op & 0xFF87 == 0x4780:
            reg = (op >> 3) & 15
            if reg <= 12:
                at = base + 2 * i
                uc.hook_add(UC_HOOK_CODE, before_call, UC_ARM_REG_R0 + reg, begin=at, end=at)
    Cluster.kind = 0
    connected()
    live()
    check("discovery starts before the first write", until(lambda: cluster_kind_reads, 1000))
    advance(250)
    Cluster.kind = 2
    if STORY == "clustercamerablx":
        check("the camera takes over promptly during preemption at the write instruction",
              until(lambda: Cluster.paused, 500) and until(lambda: now_is("live", "covered") == (3, 1), 100)
              and not Cluster.writes and not Decoder.freed, props)
        check("the delayed call completes during camera takeover",
              until(lambda: Cluster.writes, 500) and not Decoder.freed, props)
    else:
        check("the center resizes during preemption at the write instruction",
              until(lambda: Cluster.writes, 1000) and Cluster.paused and Decoder.freed == 1, props)
    check("the late call cannot display the retired frame", Cluster.retired)
    check("the obsolete plane is immediately restored", Cluster.writes[1:] == [Cluster.CARS], Cluster.writes)
    if STORY == "clustercamerablx":
        check("the camera keeps the display after restoration",
              until(lambda: not Cluster.reserved, 500) and len(Cluster.writes) == 2 and not Decoder.freed, props)
        Car.menu(3)
    check("the mirror resumes on the current generation",
          until(lambda: len(Cluster.writes) > 2 and Cluster.writes[-1][0] in Cluster.buffers, 1000))


clustercamerablx = clusterblx


def clustercommit():
    Cluster.kind = 0
    connected()
    live()
    check("discovery starts before the first write", until(lambda: cluster_kind_reads, 1000))
    Cluster.pause_flip = True
    Cluster.kind = 2
    check("the first flip is pending", until(lambda: Cluster.paused, 500) and not Cluster.writes)
    if STORY == "clustercovercommit":
        Car.menu(5)
        check("a popup covers the converted frame", until(lambda: now_is("live", "covered") == (3, 1), 500))
        Car.menu(3)
        check("the same decoder resumes before register validation finishes",
              until(lambda: now_is("live", "covered") == (2, 0), 500) and not Decoder.freed)
        Cluster.pause_flip = False
        advance(1)
        check("the pre-popup frame is rejected", not Cluster.writes, Cluster.writes)
        check("the mirror presents a new frame", until(lambda: Cluster.writes, 1000))
        return
    if STORY == "clusterprecommit":
        for height in (480, 856):
            units = settings(748, height) + [b"\x25" + bytes(200)]
            Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
            check("the center changes size during register validation",
                  until(lambda: now_is("live", "pictureHeight") == (2, height), 1000), props)
        Cluster.pause_flip = False
        advance(1)
        check("matching dimensions cannot authorize an old generation", Decoder.freed == 2 and not Cluster.writes)
        check("a fresh frame replaces the rejected submission", until(lambda: Cluster.writes, 1000))
        return
    if STORY == "clustercommitstop":
        place(3)
        advance(300)
        check("Home releases the decoder while the driver is stalled",
              Decoder.freed == 1 and now_is("requested", "stopping", "live") == (0, 0, 0)
              and picture_size() == Car.UNIT and not Cluster.writes, props)
        advance(8500)
        check("the stalled mirror does not trigger a decoder restore failure",
              now_is("live", "car") == (0, 2) and not Cluster.writes, props)
    else:
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        advance(60)
        check("the session processes the transition while the write is pending", props["live"] == 1, props)
        check("a short write keeps its generation until submission",
              Decoder.freed == 0 and Decoder.ports[1][13] == 864 and not Cluster.writes, (Decoder.freed, props))
        if STORY != "clustercommit":
            advance(175)
            check("the center display resizes independently of a stalled write",
                  now_is("requested", "live", "pictureHeight") == (1, 2, 480)
                  and Decoder.freed == 1 and not Cluster.writes, props)
    if STORY != "clustercommit":
        addr, request, phys = Cluster.pending
        buf = Cluster.buffers[phys]
        check("the stalled request stays intact while its private surface is cleared",
              bytes(uc.mem_read(addr, len(request))) == request and not any(uc.mem_read(buf, sizes[buf])))
    if STORY == "clustercommitstuck":
        host_quit()
        check("shutdown reports the stuck driver and releases both decoder generations",
              until(lambda: gui not in threads, 6000) and exit_state.get("rc") == 1
              and exit_state.get("freed") == 2, exit_state)
        return
    Cluster.pause_flip = False
    advance(1)
    check("the obsolete write is immediately followed by a restore",
          len(Cluster.writes) == 2 and Cluster.writes[0] != Cluster.CARS and Cluster.writes[1] == Cluster.CARS,
          Cluster.writes)
    if STORY == "clustercommitstop":
        check("the display is released and Home stays healthy",
              until(lambda: not Cluster.reserved, 500) and now_is("live", "car") == (0, 2), props)
    else:
        check("the new generation takes over after the flip",
              until(lambda: now_is("live", "pictureHeight") == (2, 480) and Decoder.freed == 1
                    and len(Cluster.writes) > 2 and Cluster.writes[-1] != Cluster.CARS, 1000), props)


clustercovercommit = clusterprecommit = clustercommitstop = clustercommitstuck = clustercommitlate = clustercommit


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
    check("mirroring starts after the camera clears", until(Cluster.active, 5000), Cluster.regs)


def bounded_frames(height, marker):
    rows = (height + 15) & ~15
    span = 768 * (rows + height // 2 - 1) + 748
    return [(marker, span, 0), (marker + 1, span - 1, 0), (marker + 2, span, 12)]


def frameburst():
    connected()
    full = 768 * 864 * 3 // 2
    Decoder.burst = [(81, full, 0), (92, full, 0)]
    if STORY == "frameburst":
        Decoder.burst += [(0, 0, 0), (0, 1, 0)]
    if STORY == "framebounds":
        Decoder.burst = bounded_frames(856, 92)[1:]
        check("truncated or offset frames are recycled", until(lambda: Decoder.deaf and len(Decoder.free_out) == Decoder.ports[1][4], 5000))
        advance(300)
        check("truncated or offset frames cannot activate playback", not Decoder.notifications and "at" not in drawn and
              now_is("live", "pictureHeight") == (1, 0), props)
        Decoder.burst = [(81, full, 0)] + bounded_frames(856, 92)
        Decoder.deaf = False
    check("the output burst returns unused buffers", until(lambda: Decoder.deaf and len(Decoder.free_out) == Decoder.ports[1][4] - 1, 5000))
    advance(300)
    check("only the newest complete frame reaches the screen",
          Decoder.notifications == 1 and Direct.last_drawn_addr
          and bytes(uc.mem_read(Direct.last_drawn_addr, 8)) == bytes([92]) * 8
          and now_is("live", "pictureHeight") == (2, 856), (props, drawn, Decoder.notifications))
    if STORY == "frameresize":
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        advance(400)
        check("the old image cannot activate a new size", Decoder.freed == 1 and
              now_is("live", "pictureHeight") == (1, 0), props)
        Decoder.burst = bounded_frames(480, 103) + [(0, 0, 0)]
        Decoder.deaf = False
        live((10, 244, 748, 480))
        check("one usable resized picture suffices", drawn["n"] == 2 and Direct.last_drawn_addr and
              bytes(uc.mem_read(Direct.last_drawn_addr, 8)) == bytes([103]) * 8, drawn)


framebounds = frameresize = frameburst


def frame_schedule():
    global updates
    connected()
    live()
    for delay in (50, 100, 220):
        advance(100)
        signals, renders_before = Decoder.notifications, drawn["n"]
        Direct.delay_render_until = now + delay
        advance(delay - 1)
        check(f"{delay} ms hold keeps one pending callback and one update",
              Decoder.notifications == signals + 1 and updates == 1 and drawn["n"] == renders_before,
              (Decoder.notifications - signals, updates, drawn["n"] - renders_before))
        advance(1)
        check("the next draw takes the newest decoded picture",
              drawn["n"] == renders_before + 1 and drawn["ages"][-1][1] == Decoder.made - 1, drawn["ages"][-1])

    advance(100)
    Direct.delay_render_until = now + 500
    before = drawn["n"]
    advance(80)
    Car.write = lambda *_: 20
    advance(40)
    final = Decoder.made
    check("one update is outstanding before simulating a lost request", updates == 1 and drawn["n"] == before)
    updates = 0
    Direct.delay_render_until = 0
    advance(150)
    check("no repeated requests while the renderer is briefly stalled", drawn["n"] == before, drawn["n"] - before)
    advance(100)
    check("one bounded retry presents the final still without another decoder notification",
          Decoder.made == final and drawn["n"] == before + 1 and drawn["ages"][-1][1] == final - 1,
          (Decoder.made, final, drawn["ages"][-1]))
    advance(800)
    check("a static image does not trigger a redraw loop", drawn["n"] == before + 1 and not updates)


def backlog_boundary():
    connected()
    live()
    write = Car.write
    Car.write = lambda *_: 20
    advance(100)

    def send(*units):
        assert not write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        return b"".join(b"\0\0\0\1" + u for u in units)

    idr = b"\x25\xb8" + b"k" * 100
    delta = b"\x21\x80" + b"p" * 100
    workers = []
    Decoder.submit = lambda _: workers.append(current) or 0
    for config, race in ((False, False), (True, False), (False, True)):
        Decoder.ready = NEVER
        for _ in Decoder.buffers[0]:
            send(delta)
        advance(50)
        assert len(Decoder.inputs) == len(Decoder.buffers[0])
        head = send(*settings(748, 856), delta) if config else send(delta)
        advance(50)
        key = send(idr)
        advance(50)
        Decoder.ready = now
        start = len(Decoder.given) + len(Decoder.inputs)
        if race:
            worker = workers[-1]
            Decoder.preempt = worker
            advance(50)
            assert Decoder.preempt is None and worker.wake == NEVER
            profile.fail_local = "queue"
            send(idr + b"z" * 70000)
            advance(50)
            assert not profile.fail_local
            worker.wake = now
            advance(150)
            check("the successor IDR survives a newer IDR allocation failure during delta retirement",
                  Decoder.given[start:] == [key])
            continue
        advance(150)
        check("a waiting delta preserves configuration" if config else "a waiting delta gives way to a bare IDR",
              Decoder.given[start:] == ([head, key] if config else [key]))

    pieces = []

    def record_piece(b):
        pieces.append(u32(b + 0x40))
        return 0

    Decoder.submit = record_piece
    for b in Decoder.buffers[0]:
        w32(b + 12, 128)
    Decoder.ready = NEVER
    start = len(Decoder.given)
    split = send(delta + b"p" * 500)
    advance(50)
    assert pieces == [0] * 4
    key = send(idr)
    advance(50)
    Decoder.ready = now
    advance(200)
    check("a partially submitted delta completes before the next IDR",
          b"".join(Decoder.given[start:]) == split + key and pieces == [0] * 4 + [16, 16])


def backlog():
    connected()
    live()
    advance(120)
    check("direct zero-copy renders without GL texture uploads",
          Direct.direct_draws > 3 and not Direct.frame_uploads, (Direct.direct_draws, Direct.frame_uploads))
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
    if STORY == "backlog_splitcfg":
        pps_b += b"\x80"
    cfg_prefix = b"\0\0\0\1" + sps_b + b"\0\0\0\1" + pps_b + b"\0\0\0\1\x25"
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


backlog_splitcfg_short = backlog_splitcfg


def splitcfg_reopen():
    connected()
    live()
    write = Car.write
    Car.write = lambda *_: 20
    advance(100)
    start = b"\0\0\0\1"
    sps, pps = settings(748, 856)
    idr = b"\x25\xb8" + b"\xaa" * 599
    aud, sei = b"\x09\xf0", b"\x06\x80"

    def send(*units, annex=False):
        assert not write(bytes(8), b"".join((start if annex else struct.pack(">I", len(u))) + u for u in units))

    def reopen(expected, *headers, annex=False):
        comp = Decoder.comp
        Decoder.reject_input = comp
        for _ in range(4):
            send(idr)
            advance(20)
        Decoder.reject_input = None
        send(*headers, idr, annex=annex)
        advance(100)
        check("a reopened decoder receives the current headers in order before the IDR",
              Decoder.comp != comp and Decoder.given[-1] == expected + start + idr, Decoder.given[-1][:50])

    cfg = start + sps + start + pps
    reopen(cfg)
    send(sps)
    send(aud)
    advance(100)
    pad = Car.RING - u32(Car.DATA + 4) - 20
    send(b"\x0c" + b"\xff" * (pad - 22) + b"\x80")
    advance(100)
    send(pps)
    check("the PPS length and payload straddle the ring boundary", u32(Car.DATA + 4) == 4)
    send(sei)
    send(idr)
    advance(100)
    check("split eight-byte PPS survives AUD and SEI in source order",
          Decoder.given[-1] == b"".join(start + n for n in (sps, aud, pps, sei, idr)))
    reopen(cfg)
    updated = pps + b"\x80"
    send(updated)
    send(idr)
    advance(100)
    reopen(start + sps + start + updated)
    send(sps, pps, idr)
    advance(100)
    reopen(cfg)
    for annex in (False, True):
        reopen(cfg, sps, annex=annex)
        reopen(cfg, pps, annex=annex)
        reopen(cfg, sps, pps, annex=annex)
        reopen(start + aud + cfg + start + sei, aud, sps, sei, annex=annex)
        reopen(start + aud + cfg + start + sei, aud, sei, annex=annex)


def pps_one(pps):
    fields = ue(1) + ue(0) + "".join(f"{v:08b}" for v in pps[1:])[2:].rstrip("0")
    fields += "0" * (-len(fields) % 8)
    return b"\x28" + int(fields, 2).to_bytes(len(fields) // 8, "big")


def splitcfg_prefix():
    connected()
    live()
    write = Car.write
    Car.write = lambda *_: 20
    advance(100)
    start = b"\0\0\0\1"
    sps, pps = settings(748, 856)
    pps1 = pps_one(pps)
    aud = b"\x09\xf0"
    sei = b"\x06\x05\x10" + bytes(range(1, 17)) + b"\x80"
    idr = b"\x25\xb8" + b"\xaa" * 599
    delta = b"\x21\x80" + b"\x55" * 599

    def send(*units, annex=False):
        assert not write(bytes(8), b"".join((start if annex else struct.pack(">I", len(u))) + u for u in units))

    def expect(reason, *units):
        before = len(Decoder.given)
        advance(100)
        check(reason, Decoder.given[before:] == [b"".join(start + u for u in units)], Decoder.given[-1][:60])

    def fail_inputs():
        comp = Decoder.comp
        Decoder.reject_input = comp
        for _ in range(4):
            send(idr)
            advance(20)
        Decoder.reject_input = None
        return comp

    for annex in (False, True):
        send(sei, annex=annex)
        send(delta)
        expect("a standalone SEI reaches its delta", sei, delta)
        send(delta)
        expect("the previous SEI is consumed once", delta)
        send(aud, sps, pps, sei, annex=annex)
        send(idr)
        expect("a combined prefix stays in access unit order", aud, sps, pps, sei, idr)
        comp = fail_inputs()
        send(sps, pps, pps1, annex=annex)
        send(idr)
        expect("the first IDR for PPS zero receives both PPS IDs", sps, pps, pps1, idr)
        check("the input failure replaced the decoder", comp != Decoder.comp)
        send(aud)
        send(sps)
        send(pps)
        send(pps1)
        send(sei)
        send(idr)
        expect("separate prefix records survive queue trimming", aud, sps, pps, pps1, sei, idr)
        comp = fail_inputs()
        send(aud, sei, idr, annex=annex)
        expect("a bare restart restores both PPS IDs without replaying metadata", aud, sps, pps, pps1, sei, idr)
        check("the bare restart used a new component", comp != Decoder.comp)
    second, _ = settings(748, 856, seq=1)
    send(sps, second, pps, pps1, idr)
    expect("inline parameter IDs arrive in order", sps, second, pps, pps1, idr)
    fail_inputs()
    send(idr)
    expect("a bare restart restores both SPS and PPS IDs", sps, second, pps, pps1, idr)
    small, _ = settings(748, 480)
    send(pps1)
    send(small, pps, idr)
    expect("resizing discards the previous pending PPS", small, pps, idr)
    fail_inputs()
    send(idr)
    expect("a reopened stream cannot reuse a PPS from the old size", small, pps, idr)


def backlog_repeated_sps():
    connected()
    live()
    advance(120)
    write = Car.write
    Car.write = lambda *_: 20
    start = b"\0\0\0\1"
    sps, pps = settings(748, 856)
    short = pps_one(pps)
    assert len(short) == 4

    def send(unit):
        assert not write(bytes(8), struct.pack(">I", len(unit)) + unit)

    for updated in (short, short + b"\x80"):
        Decoder.delay = 5000
        Decoder.ready = now + 5000
        for i in range(30):
            send(b"\x21" + bytes([i + 1]) * 600)
        advance(80)
        idr = b"\x25\xb4" + bytes([len(updated)]) * 600
        sei = b"\x06\x80"
        for u in (sei, b"\x21" + b"\x31" * 600, updated, sps, idr):
            send(u)
        advance(60)
        Decoder.delay = 0
        Decoder.ready = now
        advance(500)
        actual = [d for d in Decoder.given if d.endswith(start + idr)]
        check("a PPS update before a repeated SPS survives saturation",
              actual == [start + updated + start + sps + start + idr] and Car.lost == 0)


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


def backlog_recovery_trim():
    connected()
    live()
    advance(120)
    write = Car.write
    Car.write = lambda *_: 20
    start = b"\0\0\0\1"
    sps, pps = settings(748, 856)
    pps1 = pps_one(pps)
    updated = pps + b"\x80"
    scanning = STORY == "backlog_recovery_scan"

    def send(*units):
        assert not write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))

    def reject_once(_):
        Decoder.refill = None
        return 0x80001005

    for i, (discarded, inline, required, slice_header) in enumerate((
        ((pps1,), (sps, pps), pps, b"\x25\xb8"),
        ((updated, pps1), (sps,), updated, b"\x25\xb8"),
        ((pps1, pps), (sps,), pps1, b"\x25\xb4"),
        ((sps, pps1), (pps,), pps, b"\x25\xb8"),
    )):
        if i:
            send(b"\x21\x80" + b"\x76" * 600)
            advance(120)
        Decoder.refill = reject_once
        send(b"\x21\x80" + b"\x77" * 600)
        advance(120)
        check("one rejected output degrades the pool before saturation", Decoder.freed == i and len(Decoder.free_out) < Decoder.ports[1][4] - 1)
        Decoder.delay = 5000
        Decoder.ready = now + 5000
        for n in range(30 if scanning else 12):
            send(b"\x21\x80" + bytes([n + 1]) * 600)
        advance(70)
        delta = b"\x21\x40" + b"\x61" * 600
        if scanning:
            for unit in discarded:
                send(unit)
            send(delta)
        else:
            send(*discarded, delta)
        target = slice_header + bytes([250 - i]) * 600
        send(*inline, target)
        advance(60)
        Decoder.delay = 0
        Decoder.ready = now
        advance(450)
        observed = [d for d in Decoder.given if d.endswith(start + target)]
        check("only the referenced SPS and PPS reach the restarted component",
              observed == [start + sps + start + required + start + target] and
              Decoder.freed == i + 1 and len(Decoder.free_out) >= Decoder.ports[1][4] - 3 and Car.lost == 0,
              (i, [d[:50] for d in observed], Decoder.freed, len(Decoder.free_out)))


backlog_recovery_scan = backlog_recovery_trim


def backlog_configured_idrs():
    connected()
    live()
    advance(120)
    write = Car.write
    Car.write = lambda *_: 20
    start = b"\0\0\0\1"
    sps, pps = settings(748, 856)
    aud, sei = b"\x09\xf0", b"\x06\x80"

    def send(*units):
        assert not write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))

    for variant, headers in enumerate(((sps, pps), (sps,), (pps,))):
        Decoder.delay = 5000
        Decoder.ready = now + 5000
        for i in range(30):
            old = b"\x25\xb8" + bytes([i + 1]) * 600
            send(sps, pps, old)
        advance(80)
        updated = pps + b"\x80" if variant == 1 else pps
        if variant:
            for i in range(8):
                send(b"\x21" + bytes([i + 1]) * 600)
            advance(60)
            send(sps, updated, sei, b"\x21\x80" + b"\xfa" * 600)
        target = b"\x25\xb8" + bytes([254 - variant]) * 600
        send(aud, *headers, sei, target)
        advance(60)
        before = len(Decoder.given)
        released = now
        Decoder.delay = 25
        Decoder.ready = now
        expected = b"".join(start + n for n in (aud, sps, updated, sei, target))
        arrived = until(lambda: expected in Decoder.given[before:], 1500)
        check("configured backlog reaches the newest IDR with only the missing parameter sets",
              arrived and now - released < 300 and len(Decoder.given) - before <= 12 and
              all(b"\xfa" * 600 not in d for d in Decoder.given[before:]),
              (variant, now - released, len(Decoder.given) - before, Decoder.given[-1][:60]))
        Decoder.delay = 0
        advance(100)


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


def touchorder():
    global now
    connected()
    live()
    advance(300)
    point = (291 << 16) | 344

    def delivered(finger):
        check("only the new tap arrives once", Car.fingers == [finger] and
              Car.touches == [(1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()

    for age, delay, command in ((200, 3, 1), (1000, 2, 1), (22, 3, point)):
        Car.touch(9, (500, 300), (500, 300))
        advance(age)
        check("a system tap stays with the unit", not Car.fingers, Car.fingers)
        press(3, command)
        advance(delay)
        Car.touch(7, (300, 400), (300, 400))
        advance(600)
        delivered(7)

    for age, delay in ((22, 3), (22, 5), (22, 8), (10, 3), (6, 3)):
        Car.touch(9, (319, 400), (319, 400))
        advance(age)
        press(3, point)
        advance(delay)
        Car.touch(7, (300, 400), (300, 400))
        advance(500)
        delivered(7)

    Car.touch(9, (301, 400), (301, 400))
    advance(6)
    press(3, point)
    advance(3)
    Car.touch(7, (300, 400), (300, 400))
    advance(500)
    delivered(7)

    Car.touch(7, (300, 400), (300, 400))
    advance(22)
    press(3, (310 << 16) | 344)
    advance(16)
    delivered(7)

    for offset, delay in ((19, 1), (3, 5), (-8, 8)):
        Car.touch(3, (300, 400), (300, 400))
        advance(22)
        press(3, point)
        advance(delay)
        Car.touch(4, (300 + offset, 400), (300 + offset, 400))
        advance(500)
        delivered(3)

    for dx, dy, delay in ((0, 0, 5), (1, 0, 1), (1, 0, 5), (-1, 1, 8), (0, -2, 3), (2, 2, 9),
                          (0, 0, -5), (1, 0, -1), (1, 0, -5), (2, 0, -8), (0, -2, -3), (-2, 2, -9)):
        way = [(300 + dx + 10 * i, 400 + dy) for i in range(20)]
        Car.touch(8, (300, 400), (300, 400))
        if delay < 0:
            advance(22 + delay)
            Car.touch(6, *way)
            advance(-delay)
            press(3, point)
        else:
            advance(22)
            press(3, point)
            advance(delay)
            Car.touch(6, *way)
        advance(4)
        if delay < 0 and (dx or dy):
            check("a slightly offset pre-press down stays provisional", not Car.fingers and not Car.touches,
                  (dx, dy, delay, Car.fingers, Car.touches))
            advance(8)
            check("the newer swipe wins within the publication grace", Car.fingers == [6] and
                  Car.touches[:1] == [(1, 290 + dx, 344 + dy)], (dx, dy, delay, Car.fingers, Car.touches))
        else:
            check("a precise live swipe supersedes a buffered tap on the next poll",
                  Car.fingers == [6] and Car.touches == [(1, 290 + dx, 344 + dy)],
                  (dx, dy, delay, Car.fingers, Car.touches))
        advance(500)
        check("the swipe reaches the phone once without a preceding click", Car.fingers == [6] and
              Car.touches == [(int(i < len(way) - 1), x - 10, y - 56) for i, (x, y) in enumerate(way)],
              (dx, dy, delay, Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()

    for other in ((550, 590), (319, 400)):
        Car.touch(3, (300, 400), (300, 400))
        advance(11)
        Car.touch(4, other, other)
        advance(11)
        press(3, point)
        advance(500)
        delivered(3)

    Car.touch(3, (300, 400), (300, 400))
    advance(10)
    Car.touch(4, (319, 400), (319, 400))
    advance(10)
    Car.touch(4, (550, 590), (550, 590))
    advance(10)
    press(3, point)
    advance(500)
    delivered(3)

    Car.touch(5, (300, 400), (300, 400))
    advance(11)
    Car.touch(5, (550, 590), (550, 590))
    advance(11)
    press(3, point)
    advance(500)
    check("reused finger cannot replay an unrelated tap", not Car.fingers and not Car.touches,
          (Car.fingers, Car.touches))

    press(3, point)
    Car.touch(1, *[(300, 400)] * 4)
    advance(2)
    check("a matching down is forwarded immediately", Car.fingers == [1], Car.fingers)
    advance(25)
    press(3, (391 << 16) | 344)
    advance(5)
    Car.touch(2, (400, 400), (400, 400))
    advance(500)
    check("a press while the previous finger is named survives its release", Car.fingers == [1, 2] and
          Car.touches == [(1, 290, 344)] * 3 + [(0, 290, 344), (1, 390, 344), (0, 390, 344)],
          (Car.fingers, Car.touches))
    Car.fingers.clear()
    Car.touches.clear()

    Car.touch(8, (300, 400), (300, 400))
    advance(22)
    now += 65536
    press(3, point)
    advance(12)
    Car.touch(6, (300, 400), (300, 400))
    advance(500)
    delivered(6)

    Car.touch(2, (300, 400), (300, 400))
    advance(25)
    press(3, point)
    advance(8)
    check("a completed tap waits for late samples", not Car.fingers and not Car.touches,
          (Car.fingers, Car.touches))
    advance(4)
    delivered(2)
    press(3, point)
    advance(3)
    Car.touch(2, (300, 400), (300, 400))
    advance(30)
    delivered(2)

    now += 65536 - (int(now) & 0xffff) - 100
    Car.touch(4, (300, 400), (300, 400))
    advance(102)
    press(3, point)
    advance(3)
    Car.touch(6, (300, 400), (300, 400))
    advance(50)
    delivered(6)

    now += 65536 - (int(now) & 0xffff) - 2
    Car.touch(3, (300, 400), (300, 400))
    advance(3)
    press(3, point)
    advance(40)
    delivered(3)

    now += 65536 - (int(now) & 0xffff) - 5
    Car.touch(3, (300, 400), (300, 400))
    advance(15)
    press(3, point)
    advance(40)
    delivered(3)


def touchhistory():
    global now
    connected()
    live()
    advance(300)
    header = Car.THREAD + 0x108
    start, limit = Car.LIST, Car.LIST + 2000
    Car.blocked_read, Car.failed_reads = 0xD0390, 1
    check("a transient session read failure retries the same tap once", tap() and Car.fingers == [1],
          (Car.fingers, Car.touches))
    Car.fingers.clear()
    Car.touches.clear()

    Car.touch(6, *[(300, 500)] * 70)
    advance(800)
    Car.touch(7, (300, 400), (300, 400), (300, 400))
    advance(25)
    now += 65536 - 175
    advance(500)
    check("queued samples stay suppressed across a full timestamp cycle",
          Car.get(header + 4) == start + 73 * 20 and not Car.fingers and not Car.touches, Car.fingers)
    check("a new tap still arrives after the rollover", tap() and Car.fingers == [1])
    Car.fingers.clear()
    Car.touches.clear()

    Car.touch(6, (300, 400), (300, 400), (300, 400))
    advance(5)
    Car.touch(8, (500, 400), (500, 400))
    advance(16)
    press(3, (291 << 16) | 344)
    advance(500)
    check("an intact interleaved tap arrives from its first down", Car.fingers == [6] and
          Car.touches == [(1, 290, 344), (1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
    Car.fingers.clear()
    Car.touches.clear()

    def held_evicted_contact():
        Car.put(start, 6, int(now) & 0xffff, 1, 300, 400)
        Car.put(header + 4, start + 20)
        Car.touch(8, *[(500, 500)] * 70)
        advance(800)

    for reconnect in (False, True):
        held_evicted_contact()
        if reconnect:
            check("another tap drains the queue before unplug", tap() and Car.fingers == [1])
            session, device = Car.get(0xD0390), Car.get(0xD03AC)
            Car.unplug()
            advance(1200)
            check("unplug ends the old phone connection", props["car"] == 1 and props["live"] != 2, props)
            Car.connect()
            live()
            advance(300)
            check("the new connection reuses both session value and input",
                  (Car.get(0xD0390), Car.get(0xD03AC)) == (session, device))
        else:
            Car.blocked_read, Car.failed_reads = 0xD0390, 1
            Car.touch(1, (300, 400), (300, 400))
            advance(1)
            press(3, (291 << 16) | 344)
            advance(2)
            check("the exact tap is waiting for its dispatch retry", not Car.failed_reads and not Car.fingers)
            Car.touch(6, (300, 400))
            advance(500)
            check("retry forwards only the independent tap", Car.fingers == [1] and
                  Car.touches == [(1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()
        Car.touch(6, (300, 400), (300, 400))
        advance(3)
        press(3, (291 << 16) | 344)
        advance(500)
        check(f"fresh tap after {'reconnect' if reconnect else 'release during retry'}",
              Car.fingers == [6] and Car.touches == [(1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()

    for told, drain in ((False, False), (True, False), (False, True)):
        held_evicted_contact()
        if drain:
            check("another finger can drain the history while a held contact remains down",
                  tap() and Car.fingers == [1] and Car.get(header + 4) == start, Car.fingers)
            Car.fingers.clear()
            Car.touches.clear()
        Car.touch(6, (300, 400), (340, 400), (350, 400))
        advance(3)
        if told:
            press(3, (291 << 16) | 344)
        advance(500)
        check(f"an evicted down blocks the swipe suffix with told={told}, drain={drain}",
              not Car.fingers and not Car.touches, (Car.fingers, Car.touches))
        if drain:
            check("an independent tap drains the queued release", tap() and Car.fingers == [1], Car.fingers)
            Car.fingers.clear()
            Car.touches.clear()
        Car.touch(6, (300, 400), (300, 400))
        advance(3)
        press(3, (291 << 16) | 344)
        advance(500)
        check("a release ends suppression after the down leaves the window", Car.fingers == [6] and
              Car.touches == [(1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()

    Car.put(start, 6, int(now) & 0xffff, 1, 300, 400)
    Car.put(header + 4, start + 20)
    advance(50)
    check("a tap drains a still-held contact inside the window", tap() and Car.fingers == [1])
    Car.fingers.clear()
    Car.touches.clear()
    session = Car.get(0xD0390)
    Car.put(0xD0390, 3 if session == 4 else 4)
    advance(500)
    Car.touch(6, (300, 400), (300, 400))
    advance(3)
    press(3, (291 << 16) | 344)
    advance(500)
    check("a replacement session can reuse a finger without its old release", Car.fingers == [6] and
          Car.touches == [(1, 290, 344), (0, 290, 344)], (Car.fingers, Car.touches))
    Car.fingers.clear()
    Car.touches.clear()
    Car.put(0xD0390, session)
    advance(500)

    for count in (62, 64, 70):
        if count == 70:
            now += 65536 - (int(now) & 0xffff) - 850
        Car.touch(6, *[(300, 500)] * count)
        advance(1000)
        check(f"{count} stationary samples stay queued without replay",
              Car.get(header + 4) == start + count * 20 and not Car.fingers and not Car.touches)
        check(f"both taps arrive after {count} queued samples",
              tap() and tap(640, 350) and Car.fingers == [1, 1], (Car.fingers, Car.touches))
        Car.fingers.clear()
        Car.touches.clear()

    for i in range(70):
        Car.put(start + i * 20, 7, int(now) & 0xffff, int(i < 69), 300 + i, 400)
    Car.put(header + 4, start + 1400)
    advance(25)
    press(3, 1)
    advance(500)
    check("neither swipe fallback nor press forwards a truncated gesture", not Car.fingers and not Car.touches)
    check("a complete gesture after the truncated one still works", tap() and Car.fingers == [1])
    Car.fingers.clear()
    Car.touches.clear()

    Car.touch_reads.clear()
    for base, end, cap in ((start, start - 20, limit), (start, start + 41, limit),
                           (start, start + 40, start + 20), (start, start + 40, limit - 1),
                           (start + 1, start + 41, limit + 1), (0, start + 40, limit)):
        Car.put(base or start, 8, int(now) & 0xffff, 1, 300, 400, 8, int(now) & 0xffff, 0, 300, 400)
        Car.put(header, base, end, cap)
        press(3, 1)
        advance(500)
        check("malformed history cannot dispatch a tap", not Car.fingers and not Car.touches, (base, end, cap))
    check("invalid headers cause no history reads", not Car.touch_reads, Car.touch_reads)
    Car.put(header, start, start, limit)
    check("touch recovers after a valid header returns", tap())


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


def guardaud():
    connected()
    w32(Car.DATA + 4, Car.RING - 28, Car.RING - 28)
    live()
    advance(500)
    n = len(Decoder.given)
    check("full-height video with a wrapped SPS bypasses the native reader and reaches OMX intact",
          Car.played == Car.lost == 0 and n > 25 and Decoder.given == Car.sent[:n],
          (Car.played, Car.lost, n))


guardannex = guardedge = guardlimit = guardaud


def guardspslimit():
    guardaud()
    delays = sorted(t - sent for t, sent in zip(Decoder.submitted_at, Car.sent_at))
    check("SPS-first AVCC beyond the sparse header limit reaches OMX in the producer tick",
          len(delays) > 25 and delays[len(delays) * 95 // 100] == 0, delays)


def guardnulshort():
    connected()
    check("a one-byte zero AVCC unit preserves native playback",
          until(lambda: Car.played > 25, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


guardnulsparse = guardnulshort


def guardbadlimit():
    connected()
    check("a malformed visible header blocks SPS-first bypass at the sparse header limit",
          until(lambda: Car.played > 0, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


def guardoverlimit():
    connected()
    check("unresolved framing beyond the sparse header limit preserves native playback",
          until(lambda: Car.played > 25, 3000), Car.played)


def guard362():
    connected()
    live()
    advance(500)
    check("three-byte Annex B start codes retain full-height playback beside the AVCC length match",
          Car.played == Car.lost == 0 and len(Decoder.given) > 25,
          (Car.played, Car.lost, len(Decoder.given)))


guard364 = guard368 = guard362


def guardzero():
    connected()
    check("an invalid AVCC length ending at the snapshot boundary preserves native playback",
          until(lambda: Car.played > 25, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


guardoversize = guardzero


def guard363():
    connected()
    if STORY == "guardtailwrap":
        w32(Car.DATA + 4, Car.RING - 380, Car.RING - 380)
    check("exact AVCC framing without an AVCC SPS preserves native playback",
          until(lambda: Car.played > 25, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


guardtail = guardtailwrap = guard363


def guardbadannex():
    connected()
    check("a forbidden Annex B IDR header preserves the native reader",
          until(lambda: Car.played > 0, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


guardbadshort = guardbadannex


def guardstock():
    connected(first_size=False)
    live((10, 244, 748, 480))
    advance(500)
    check("the native reader still receives stock video after a leading AUD",
          Car.played > 25 and len(Car.sent) - Car.played < 2, (Car.played, len(Car.sent)))


def guardunknown():
    connected()
    Car.size = (752, 856)
    check("unsupported geometry passes through to the native reader", until(lambda: Car.played > 0, 3000))


def guardshort():
    connected()
    check("an incomplete SPS passes through to the native reader", until(lambda: Car.played > 0, 3000))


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


def lose_context():
    check("Qt invalidates on the render thread", links["sceneGraphInvalidated()"][2] == 1)
    if gl_calls is not None:
        gl_calls.clear()
    emit("sceneGraphInvalidated()")
    if gl_calls is not None:
        check("lost context teardown makes no GLES calls", not gl_calls, gl_calls)


def check_pipeline(lost):
    check("only rebuild the pipeline after context loss",
          gl_calls.count("glCreateProgram") == lost and "glBufferData" not in gl_calls)
    if lost:
        check("direct pipeline rebuilds with zero texture uploads",
              "glTexImage2D" not in gl_calls and "glTexSubImage2D" not in gl_calls, gl_calls)


def glhome():
    connected()
    live()
    advance(500)
    for lost in (False, True):
        gl_calls.clear()
        if STORY == "glcamera":
            Car.menu(0)
            advance(600)
            place(2)
            advance(1200)
            before = drawn["n"]
            if lost:
                lose_context()
            Car.menu(3)
            check("camera release requests full screen", until(lambda: requests, 1800))
        else:
            place(2 if lost else 3)
            advance(1200)
            before = drawn["n"]
            if lost:
                gl_calls.clear()
                place(3)
                advance(300)
        requests.clear()
        place(4)
        check("video resumes after hide", until(lambda: drawn["n"] > before, 5000), props)
        check_pipeline(lost)
        advance(500)


glcamera = glhome


def glwarmup():
    start()
    check("tile skips playback shaders", gl_calls.count("glLinkProgram") == 2 * graphics_enabled)
    gl_calls.clear()
    Direct.link_error = {"glwarmup_loss": 0x0507, "glwarmup_retry": 0x0502}.get(STORY, 0)
    place(4)
    advance(600)
    check("fullscreen prepares both byte orders without touching Qt bindings or video",
          gl_calls.count("glLinkProgram") == 2 and gl_calls.count("glDeleteShader") == 4
          and not any(n.startswith(("glBind", "glUse", "glUniform", "glDraw", "glViewport", "glRead",
                                    "glEnable", "glDisable", "glActive", "glGen", "glPixel")) for n in gl_calls)
          and not Direct.images and not Direct.syncs and not Direct.reads and not Direct.direct_draws, gl_calls)
    if STORY == "glwarmup_loss":
        check("context loss stops GL immediately", gl_calls[-1] == "glGetError" and "glDeleteProgram" not in gl_calls)
        lose_context()
        emit("afterRendering()")
        check("the replacement context rebuilds both programs", gl_calls.count("glLinkProgram") == 2)
    elif STORY == "glwarmup_retry":
        check("a partial failure releases both programs without cancelling the request",
              gl_calls.count("glDeleteProgram") == 2 and props["requested"])
    gl_calls.clear()
    for _ in range(3):
        emit("afterRendering()")
    check("no repeated GL work while waiting for the phone", not gl_calls, gl_calls)
    Car.connect()
    live()
    check("first video reuses prepared programs or retries failed preparation and verifies real pixels",
          gl_calls.count("glLinkProgram") == (2 if STORY == "glwarmup_retry" else 0)
          and Direct.reads >= 2 and Direct.direct_draws > 0 and not Direct.frame_uploads)


glwarmup_retry = glwarmup_loss = glwarmup


def glwarmup_full():
    start(initial_state=4)
    check("a direct fullscreen launch prepares both shaders before USB",
          props["requested"] and gl_calls.count("glLinkProgram") == 2 + 2 * graphics_enabled
          and not Direct.images and not Direct.syncs and not Direct.reads, gl_calls)


def glwarmup_cancel():
    start()
    gl_calls.clear()
    place(4)
    press(2, 0)
    advance(600)
    check("cancelling before the prompt renders skips preparation", not gl_calls and not props["requested"])
    press(2, 1)
    emit("notifyWillSetWidgetState()")
    emit("afterRendering()")
    check("a pending layout transition suppresses preparation", not gl_calls)
    emit("notifyDidSetWidgetState()")
    advance(600)
    check("a stable manual request prepares the shaders", gl_calls.count("glLinkProgram") == 2)


def glfirstdraw():
    Direct.delay_render_until = now + 5000
    start()
    place(4)
    Car.connect()
    advance(1200)
    check("requested playback waits for Qt before taking over DiPO",
          props["requested"] and not Car.written and not Car.says and picture_size() == Car.UNIT, props)
    Direct.delay_render_until = 0
    if STORY == "glfirstloss":
        Direct.gl_error = 0x507
        emit("afterRendering()")
        advance(600)
        check("a lost ES 3 context cannot authorize takeover", not Car.written and not Car.says and props["requested"], props)
        emit("sceneGraphInvalidated()")
    emit("afterRendering()")
    live((10, 244, 748, 480))


glfirstloss = glfirstdraw


def glrevalidate():
    connected()
    Direct.delay_render_until = now + 5000
    emit("sceneGraphInvalidated()")
    writes = len(Car.written)
    advance(1600)
    check("an active request cannot claim before replacement validation", len(Car.written) == writes and not Car.says, props)
    Direct.delay_render_until = 0
    emit("afterRendering()")
    live()


def glcontextwait():
    connected()
    live()
    lose_context()
    before = drawn["n"]
    gl_calls.clear()
    if STORY == "glqueryloss":
        Graphics.failed_query = 0x8919
    else:
        Direct.gl_error = 0x0507
    emit("afterRendering()")
    if STORY == "glqueryloss":
        check("no Qt restoration on a lost context", Graphics.failed_query is None and
              not any(n in gl_calls for n in ("glDisable", "glBindSampler", "glBindTexture", "glViewport")))
    check("context loss before importing suspends GL without closing playback",
          gl_calls[-1:] == ["glGetError"] and not Direct.images
          and drawn["n"] == before and props["live"] == 2 and Car.stream, (gl_calls, props))
    Car.fingers.clear()
    Car.touch(5, (200, 300), (200, 300))
    press(3, 1)
    advance(100)
    check("touch waits for the replacement context", not Car.fingers, Car.fingers)
    lose_context()
    check("a replacement context resumes playback after delayed invalidation",
          until(lambda: drawn["n"] > before, 1500) and props["live"] == 2, props)
    if drawn["n"] > before:
        check_pipeline(True)
        edge(748, 856)


glqueryloss = glcontextwait


def glvertices():
    connected()
    live()
    for sampler in (0, 45):
        lose_context()
        for unit in (0x84C0, 0x84C3):
            viewport = (3, 5, 800, 1024)
            drawn["last"] = viewport
            textures = {0x84C0: 41, 0x84C3: 43}
            frame_trace.unit, frame_trace.bindings = unit, textures.copy()
            caps = {0x0BE2, 0x0B71} if sampler else {0x0C11, 0x0B44, 0x0B90}
            Direct.caps, Direct.cur_prog = caps.copy(), 81
            Graphics.sampler = sampler
            gl_calls.clear()
            emit("afterRendering()")
            check("one triangle without touching Qt vertex state", gl_calls.count("glDrawArrays") == 1 and
                  not any("Vertex" in name or "Attrib" in name or "Buffer" in name for name in gl_calls), gl_calls)
            check("Qt retains its textures, sampler, program, viewport and enabled capabilities",
                  frame_trace.unit == unit and frame_trace.bindings == textures and Graphics.sampler == sampler and
                  Direct.cur_prog == 81 and drawn["last"] == viewport and Direct.caps == caps)
            check("frame uniform is reused for matching geometry", gl_calls.count("glUniform4i") == int(unit == 0x84C0))
            check("only switch texture units or unbind the sampler when needed",
                  gl_calls.count("glActiveTexture") == (2 if unit != 0x84C0 else 0)
                  and gl_calls.count("glBindSampler") == (2 if sampler else 0))
    lose_context()
    Car.fingers.clear()
    Car.touch(5, (200, 300), (200, 300))
    press(3, 1)
    emit("afterRendering()")
    check_pipeline(True)
    advance(100)
    check("touch is blocked until the static picture is redrawn", not Car.fingers, Car.fingers)
    edge(748, 856)


def es2():
    Direct.delay_render_until = now + 5000
    start()
    place(4)
    Car.connect()
    press(2, 1)
    advance(1200)
    check("no takeover before the first render", not gl_calls and not Car.written and not Car.says)
    Direct.delay_render_until = 0
    emit("afterRendering()")
    advance(500)
    check("ES 2 refuses playback before touching factory CarPlay",
          now_is("car", "requested") == (-1, 0) and not Car.written and not Car.says and not Direct.images, props)
    check("ES 2 never enters an ES 3 probe or a fallback renderer", set(gl_calls) <= {"glGetString", "glGetError"}, gl_calls)
    if graphics_enabled:
        raw = Path(real(HOME + "data\\graphics.txt")).read_text()
        check("unsupported version is reported", "GL_VERSION=OpenGL ES 2.0" in raw and "playback=disabled" in raw and raw.endswith("report_complete=1\n"))


def popupshort():
    connected()
    live()
    advance(1200)
    check("cluster mirroring is active before popup", until(Cluster.active, 2000), Cluster.regs)
    Car.menu(5)
    check("popup pauses center and cluster without DiPO calls",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3 and Cluster.restored(), 600)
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
          tap() and until(Cluster.active, 1500), (Car.touches, Cluster.regs))
    place(3)
    advance(1200)
    check("Home after popup resume restores normal launcher and sizing",
          now_is("requested", "live", "size") == (0, 0, 0) and picture_size() == Car.UNIT and
          told() == Car.UNIT[:4] and Decoder.freed == 1, props)


def popupwrap():
    connected()
    live()
    advance(1200)
    check("cluster mirroring is active before long popup", until(Cluster.active, 2000), Cluster.regs)
    Car.menu(5)
    check("popup enters covered state",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3 and Cluster.restored(), 600), props)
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


def reorder_partial():
    connected()
    live()
    check("a transient allocation failure completes Idle and retries with stock ordering",
          Decoder.allocation_failures == 1 and Decoder.freed == 1 and Decoder.reorder_sets == [0] and Decoder.reorder == 1,
          (Decoder.allocation_failures, Decoder.freed, Decoder.reorder_sets, Decoder.reorder))


def reorder_partial_stuck():
    connected()
    advance(6000)
    check("unconfirmed Idle leaves partial allocations untouched and stops playback",
          now_is("live", "car", "requested") == (-6, -1, 0) and Decoder.allocation_failures == 2 and
          not Decoder.freed and [len(Decoder.buffers[i]) for i in (0, 1)] == [4, 2],
          (props, Decoder.allocation_failures, Decoder.freed, Decoder.buffers))


def reorder_short_output():
    connected()
    check("unusable unsorted NV12 callbacks cannot publish a picture",
          until(lambda: Car.says == [3, 6], 6000) and Decoder.made > 20 and not drawn.get("n", 0),
          (Decoder.made, drawn, Car.says))
    check("the next display claim recovers with complete stock output",
          until(lambda: props["live"] == 2 and Direct.direct_draws > 5, 6000) and
          Decoder.reorder == 1 and Decoder.reorder_sets == [0] and Decoder.ports[1][4] == 8 and Car.says == [3, 6, 3],
          (Decoder.reorder, Decoder.reorder_sets, Decoder.ports[1][4], Direct.direct_draws, Car.says, props))


reorder_offset_output = reorder_short_output


def late_unsorted_executing():
    connected()
    check("late Executing callback safely unwinds and retries in stock mode",
          until(lambda: Decoder.freed == 1 and Decoder.reorder == 1, 5000) and
          until(lambda: props["live"] == 2, 7000) and Decoder.reorder_sets == [0],
          (props, Decoder.reorder, Decoder.reorder_sets, Decoder.freed, Decoder.state))


def config_only():
    connected()
    live()
    advance(300)
    feeder = Car.write
    before_given = len(Decoder.given)

    def write_config(*records):
        cfg = [unit + b"\x80" for unit in settings(*Car.size)]
        return feeder(records[0], b"".join(struct.pack(">I", len(unit)) + unit for unit in cfg))
    Car.write = write_config
    retry = until(lambda: props["live"] == 1 and len(Car.says) > 1, 4200)
    check("configuration alone triggers a display retry without new video",
          retry and len(Decoder.given) == before_given and Car.says == [3, 6], (len(Decoder.given), Car.says))
    Car.write = feeder
    recovered = until(lambda: props["live"] == 2 and Decoder.freed >= 1, 10000)
    check("a timeout with no additional frames submitted to OMX preserves low-latency mode",
          recovered and Decoder.reorder == 0 and Decoder.reorder_sets == [0, 0],
          (props, Decoder.reorder, Decoder.reorder_sets, Decoder.freed, len(Decoder.given) - before_given, Car.says))


def home_during_open_retry():
    connected()
    check("unsorted open fails before user leaves full screen",
          until(lambda: getattr(Decoder, "failed_fill", False), 5000))
    place(3)
    advance(5000)
    check("stop closes the failed unsorted handle and cancels the queued stock open",
          now_is("requested", "live", "car") == (0, 0, 2) and Decoder.freed == 1 and Decoder.use == "",
          (props, Decoder.freed, Decoder.use, Decoder.reorder, Decoder.state))


def short_unsorted_stream():
    connected()
    check("the first claim sends only twelve pictures before the timeout",
          until(lambda: Car.says == [3, 6], 15000) and len(Decoder.given) == 12,
          (Car.says, len(Decoder.given)))
    recovered = until(lambda: props["live"] == 2, 5000)
    check("first-picture timeout after a short burst of real inputs retries with stock OMX",
          recovered and Decoder.reorder == 1 and Decoder.freed >= 1,
          (props, Decoder.reorder, Decoder.reorder_sets, Decoder.freed, len(Decoder.given), Car.says))


def unsorted_input_error():
    connected()
    check("unsorted OMX accepts eight pictures without output and closes after four rejections",
          until(lambda: Decoder.freed == 1, 5000) and len(Decoder.given) == 8 and
          Decoder.made == 0 and Car.says == [3],
          (Decoder.freed, len(Decoder.given), Decoder.made, Car.says))
    check("the first-picture timeout still selects stock ordering after internal close",
          until(lambda: props["live"] == 2, 16000) and Decoder.reorder == 1 and
          Decoder.reorder_sets == [0] and Car.says == [3, 6, 3],
          (props, Decoder.reorder, Decoder.reorder_sets, Car.says))


def reorder_off():
    connected()
    live()
    advance(500)
    check("Renesas OMX reordering is disabled on the output port",
          Decoder.reorder == 0 and Decoder.reorder_sets == [0] and drawn["n"] > 10,
          (Decoder.reorder, Decoder.reorder_sets, drawn["n"]))


def reorder_open_fail():
    connected()
    live()
    advance(500)
    check("decoder retries with stock reordering after an unsorted open failure",
          Decoder.reorder == 1 and Decoder.reorder_sets == [0] and Decoder.freed == 1 and drawn["n"] > 10,
          (Decoder.reorder, Decoder.reorder_sets, Decoder.freed, drawn["n"]))


def reorder_stall_fallback():
    connected()
    check("stalled unsorted decoder falls back to stock reordering and recovers",
          until(lambda: props["live"] == 2 and drawn["n"] > 5, 12000),
          (props, Decoder.reorder, Decoder.reorder_sets, drawn["n"]))
    check("fallback latched sorted mode on reopen",
          Decoder.reorder == 1 and Decoder.reorder_sets == [0] and Decoder.freed >= 1,
          (Decoder.reorder, Decoder.reorder_sets, Decoder.freed))


def reorder_unsupported():
    connected()
    live()
    advance(500)
    check("unsupported reorder index is ignored cleanly",
          Decoder.reorder == 1 and not Decoder.reorder_sets and Decoder.freed == 0 and drawn["n"] > 10,
          (Decoder.reorder, Decoder.reorder_sets, Decoder.freed, drawn["n"]))


direct_no_egl = start
direct_no_sampler = direct_no_finish = direct_no_destroy = direct_no_fence = graphics if graphics_enabled else start


def direct_no_display():
    connected_settling()
    advance(2000)
    check("missing current EGL display closes playback cleanly without leaking images",
          not Direct.images and not Direct.textures and not Direct.syncs and not Direct.direct_draws
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1, props)
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_display_loss():
    connected()
    live()
    check("four direct buffers are imported before display lookup fails",
          until(lambda: len(Direct.images) >= 4, 1000) and len(Direct.images) < Decoder.ports[1][4],
          (len(Direct.images), Decoder.ports[1][4]))
    Direct.no_display = True
    advance(2000)
    check("EGL_NO_DISPLAY on a later cache miss destroys prior images using their retained display and closes cleanly",
          not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_import_loss():
    connected()
    advance(6000)
    check("context loss during readback retains the attached output without further draws",
          Direct.reads == 1 and Direct.images and Direct.textures and Direct.pending_gpu
          and not Decoder.freed and props["live"] == -6, props)
    host_quit()
    advance(3000)
    check("unconfirmed GPU completion blocks reuse and reports failure",
          exit_state.get("rc") == 1 and not Decoder.freed, exit_state)


def direct_probe_loss():
    start()
    Direct.gl_error = 0x0502
    place(4)
    advance(600)
    check("a prior GL error defers compilation to the first video frame",
          props["requested"] and gl_calls.count("glLinkProgram") == 2 * graphics_enabled)
    Car.connect()
    check("initial GL setup loses the context", until(lambda: Direct.context_losses, 3000))
    advance(300)
    check("the suspended probe leaves no GPU work or imported siblings",
          not Direct.images and not Direct.textures and not Direct.pending_gpu and not Direct.reads
          and gl_calls[-1:] == ["glGetError"] and props["live"] == 2, gl_calls[-5:])
    lose_context()
    check("a replacement context probes and renders direct video",
          until(lambda: Direct.direct_draws > 10, 1800) and Direct.reads >= 2 and "glVertexAttribPointer" not in gl_calls, props)
    host_quit()
    lose_context()
    advance(5000)
    check_clean_exit()


def direct_partial():
    connected()
    live()
    advance(800)
    if STORY == "direct_partial":
        check("one transient unsorted allocation failure recovers in sorted mode with zero-copy buffers",
              Decoder.allocation_failures == Decoder.freed == 1 and Decoder.ports[1][4] == 8
              and Decoder.reorder_sets == [0] and Decoder.reorder == 1
              and Direct.direct_draws > 20 and props["live"] == 2,
              (Decoder.reorder_sets, Decoder.freed, Direct.direct_draws, props))
    else:
        check("one transient sorted allocation failure retries in place and plays zero-copy with eight buffers",
              Decoder.allocation_failures == 1 and Decoder.freed == 0 and Decoder.ports[1][4] == 8
              and not Decoder.reorder_sets and Decoder.reorder == 1
              and Direct.direct_draws > 20 and props["live"] == 2,
              (Decoder.allocation_failures, Decoder.freed, Decoder.ports[1][4], Direct.direct_draws, props))
        host_quit()
        advance(3000)
        check_clean_exit()


direct_partial_no_reorder = direct_partial


def direct_context():
    connected()
    live()
    check("direct rendering starts before scene invalidation", until(lambda: Direct.direct_draws > 10, 800))
    reads, draws = Direct.reads, Direct.direct_draws
    lose_context()
    check("scene invalidation releases cached EGLImages with zero GLES calls", not Direct.images and not Direct.textures)
    check("the new context reuses the learned byte order and resumes direct video without re-probing",
          until(lambda: Direct.direct_draws > draws + 10, 1000) and Direct.reads == reads
          and Direct.finishes == 0 and 0 < len(Direct.images) <= Decoder.ports[1][4],
          (Direct.reads, reads, Direct.finishes, len(Direct.images)))
    place(3)
    check("leaving after context recreation releases cached images and restores Qt's vertex layout",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.pending_gpu and not Direct.images and not Direct.textures
          and "glVertexAttribPointer" not in gl_calls, (Decoder.freed, Direct.images, Direct.textures))


def direct_no_preservation():
    connected_settling()
    advance(2000)
    check("rejected preservation closes playback cleanly without an unpreserved retry",
          Direct.rejected_imports == 1 and not Direct.reads and not Direct.direct_draws
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1, props)
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_draw_failure():
    connected()
    live()
    check("direct rendering starts before the fault", until(lambda: Direct.direct_draws > 10, 800))
    Direct.draw_failure = True
    before = Direct.direct_draws
    advance(1500)
    check("one failed direct draw drains GPU work and closes playback cleanly",
          Direct.draw_errors == 1 and Direct.direct_draws == before
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1, props)
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_draw_host_error():
    connected()
    live()
    check("direct rendering warms the cache", until(lambda: Direct.direct_draws >= 12 and len(Direct.images) >= Decoder.ports[1][4], 1500))
    before = Direct.direct_draws
    drawn["host_error"] = 0x0502
    emit("afterRendering()")
    emit("frameSwapped()")
    advance(1500)
    check("a stale Qt GL error on a cache hit does not disable zero-copy",
          Direct.direct_draws > before + 50 and props["live"] == 2,
          (Direct.direct_draws, before, props))
    place(3)
    check("clean Home teardown after host error",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.images and not Direct.textures and not Direct.syncs)
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_alloc_idle():
    connected_settling()
    advance(1600)
    check("a confirmed Idle transition frees the component cleanly after partial allocation",
          Decoder.freed == 1 and not Direct.direct_draws and props["live"] == -4, props)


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
    live()
    check("direct rendering starts with cached images before teardown", until(lambda: Direct.direct_draws > 10, 1500))
    press(2, 0)
    advance(4000)
    check("a failed EGLImage release retains OMX storage and stops playback",
          Direct.images and not Direct.textures and not Decoder.freed and props["live"] == -6, props)
    host_quit()
    advance(3000)
    check("failed release reaches main without hanging", exit_state.get("rc") == 1 and not Decoder.freed, exit_state)


def direct_teardown_host_error():
    connected()
    live()
    check("direct rendering starts before host-error teardown", until(lambda: Direct.direct_draws > 10, 1500))
    drawn["host_error"] = 0x0502
    press(2, 0)
    check("a pre-existing Qt GL error does not fail direct teardown",
          until(lambda: Decoder.freed == 1 and now_is("live", "stopping", "requested") == (0, 0, 0), 4000)
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu,
          (Decoder.freed, props, Direct.images, Direct.textures, Direct.syncs))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_ambiguous():
    connected_settling()
    check("neutral alternating luma defers both matching byte orders without glFinish",
          until(lambda: Direct.reads >= 4, 1500) and not Direct.direct_draws and Direct.finishes == 0,
          (Direct.reads, Direct.direct_draws, Direct.finishes))
    Direct.ambiguous = False
    check("informative colour selects RGBA", until(lambda: Direct.direct_draws > 20, 1500) and props["live"] == 2)


def direct_ambiguous_timeout():
    connected_settling()
    advance(4500)
    check("persistently ambiguous frames fail cleanly within the probe budget and release the display",
          Direct.direct_draws == 0 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.reads, Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_probe_stripe():
    connected()
    live()
    advance(2000)
    check("rotating probe rows finds a narrow stripe off row 16n+3 and draws zero-copy",
          Direct.direct_draws > 80 and Direct.finishes == 0 and props["live"] == 2,
          (Direct.reads, Direct.direct_draws, Direct.finishes, props))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_import_failure():
    connected()
    live()
    check("direct rendering starts before all buffers are cached",
          until(lambda: Direct.direct_draws >= 1 and len(Direct.images) < Decoder.ports[1][4], 800),
          (Direct.direct_draws, len(Direct.images), Decoder.ports[1][4]))
    Direct.import_failure = True
    advance(1500)
    check("a later failed import tears down cached images and closes playback cleanly",
          not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_hidden():
    connected()
    live()
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    before, imports_before = Direct.direct_draws, Direct.imports
    for _ in range(5):
        emit("afterRendering()")
    check("repeated draws of a single frame reuse cached textures without glFinish",
          Direct.direct_draws == before + 5 and Direct.imports == imports_before and Direct.finishes == 0
          and len(Direct.images) == len(Direct.textures) > 0,
          (Direct.direct_draws, before, Direct.imports, imports_before, Direct.finishes))
    Direct.gpu_delay = 160
    emit("afterRendering()")
    place(2)
    advance(120)
    check("slow hidden teardown waits instead of destroying EGLImages while GPU work is pending",
          Decoder.freed == 0 and Direct.images and Direct.textures and Direct.pending_gpu,
          (Decoder.freed, len(Direct.images), len(Direct.textures), len(Direct.pending_gpu)))
    lose_context()
    check("scene invalidation while hidden releases EGLImages and frees OMX cleanly",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.images and not Direct.textures
          and not Direct.syncs and not Direct.pending_gpu,
          (Decoder.freed, Direct.images, Direct.textures, Direct.syncs, Direct.pending_gpu))
    Direct.gpu_delay = 80
    place(4)
    check("direct playback resumes after hidden invalidation",
          until(lambda: Direct.direct_draws > before + 40, 5000), (Direct.direct_draws, before))
    host_quit()
    lose_context()
    advance(5000)
    check("clean exit after scene invalidation releases the second generation",
          exit_state.get("rc") == 0 and Decoder.freed == 2 and not Direct.images and not Direct.textures
          and not Direct.syncs and not Direct.pending_gpu,
          (exit_state, Decoder.freed, Direct.images, Direct.textures, Direct.syncs))


def direct_hidden_stalled():
    connected()
    live()
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    Direct.gpu_delay = 160
    emit("afterRendering()")
    place(2)
    advance(2000)
    check("hiding without render or scene invalidation retains OMX storage and reports failure",
          Decoder.freed == 0 and Direct.images and Direct.textures and props["live"] == -6,
          (Decoder.freed, len(Direct.images), len(Direct.textures), props))
    host_quit()
    advance(3000)
    check("retained hidden shutdown is bounded and reports failure",
          exit_state.get("rc") == 1 and Decoder.freed == 0, exit_state)


def direct_delayed_swap():
    connected()
    live()
    check("direct rendering warms up", until(lambda: Direct.direct_draws >= 15 and len(Direct.images) >= Decoder.ports[1][4], 1500))
    Direct.withhold_swaps = 3
    before = Direct.direct_draws
    advance(200)
    check("withholding consecutive swaps keeps buffers pinned until GPU completion without overwriting",
          Direct.direct_draws >= before + 3 and not Direct.overwrite_errors and Direct.finishes == 0,
          (Direct.direct_draws, before, Direct.overwrite_errors, Direct.finishes))
    # Redraw the same frame after one swap, then advance with another swap withheld so the refreshed fence still gates reuse.
    emit("frameSwapped()")
    emit("afterRendering()")
    Direct.withhold_swaps = 2
    advance(200)
    for _ in range(4):
        emit("afterRendering()")
    advance(1000)
    check("direct playback stays healthy after delayed swaps and redraws",
          Direct.direct_draws > before + 40 and Direct.frame_uploads == 0 and not Direct.overwrite_errors
          and Direct.finishes == 0 and props["live"] == 2,
          (Direct.direct_draws, Direct.frame_uploads, Direct.overwrite_errors, Direct.finishes, props))
    place(3)
    check("Home teardown after delayed swaps releases all images and fences cleanly",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.images and not Direct.textures
          and not Direct.syncs and not Direct.pending_gpu and Direct.finishes == 1,
          (Decoder.freed, Direct.images, Direct.textures, Direct.syncs, Direct.finishes))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_probe_sync_failure():
    connected_settling()
    advance(2000)
    check("failing eglCreateSyncKHR during probe releases probe cache with one teardown glFinish and closes cleanly",
          Direct.reads >= 1 and Direct.direct_draws == 0 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.reads, Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_probe_wait_failure():
    connected_settling()
    advance(2000)
    check("failing eglClientWaitSyncKHR during probe closes cleanly before any direct draw",
          Direct.reads >= 1 and Direct.direct_draws == 0 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.reads, Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_probe_destroy_sync_once():
    connected_settling()
    advance(2000)
    check("one-shot eglDestroySyncKHR failure during probe retries after glFinish and closes cleanly",
          Direct.reads >= 1 and Direct.direct_draws == 0 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.reads, Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_probe_destroy_sync_stuck():
    connected()
    advance(3500)
    check("persistent eglDestroySyncKHR failure during probe keeps the fatal release path and retains OMX storage",
          Direct.reads >= 1 and Direct.direct_draws == 0 and Direct.finishes >= 1
          and Direct.syncs and not Direct.textures and not Decoder.freed and props["live"] == -6,
          (Direct.reads, Direct.direct_draws, Direct.finishes, Direct.syncs, Direct.textures, Decoder.freed, props))
    host_quit()
    advance(3000)
    check("stuck probe fence release reaches main without hanging", exit_state.get("rc") == 1 and not Decoder.freed, exit_state)


def direct_sync_failure():
    connected()
    live()
    check("direct rendering starts before fence creation fails", until(lambda: Direct.direct_draws > 10, 800))
    Direct.sync_failure = True
    before = Direct.direct_draws
    advance(1500)
    check("mid-session eglCreateSyncKHR failure drains once and closes playback cleanly",
          Direct.direct_draws == before + 1 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.direct_draws, before, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_delayed_release():
    connected()
    live()
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    Direct.delay_render_until = now + 300
    press(2, 0)
    advance(260)
    check("delayed visible render keeps OMX storage alive instead of timing out early",
          Decoder.freed == 0 and Direct.images and Direct.textures and Direct.finishes == 0,
          (Decoder.freed, len(Direct.images), len(Direct.textures), Direct.finishes))
    check("once visible rendering resumes, render-thread release frees OMX cleanly",
          until(lambda: Decoder.freed == 1 and now_is("live", "stopping", "requested") == (0, 0, 0), 2000)
          and not Direct.images and not Direct.textures and not Direct.syncs and Direct.finishes == 1,
          (Decoder.freed, props, Direct.images, Direct.textures, Direct.syncs, Direct.finishes))
    press(2, 1)
    live()
    check("second generation starts", until(lambda: Direct.direct_draws > 30, 1500))
    Direct.delay_render_until = now + 5000
    press(2, 0)
    advance(2000)
    check("stalled visible render past timeout retains OMX storage and reports failure",
          Decoder.freed == 1 and Direct.images and Direct.textures and props["live"] == -6,
          (Decoder.freed, len(Direct.images), len(Direct.textures), props))
    host_quit()
    advance(3000)
    check("stalled release exits boundedly with failure",
          exit_state.get("rc") == 1 and Decoder.freed == 1, exit_state)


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
          Direct.direct_draws > 110 and Direct.frame_uploads == 0 and Direct.memcpy_after_direct == 0,
          (Direct.direct_draws, Direct.frame_uploads, Direct.memcpy_after_direct))
    check("direct buffers are imported once and retained without per-frame glFinish",
          0 < Direct.imports <= Decoder.ports[1][4] and Direct.destroys == 0 and Direct.finishes == 0
          and len(Direct.images) == len(Direct.textures) == Direct.imports,
          (Direct.imports, Decoder.ports[1][4], Direct.destroys, Direct.finishes, len(Direct.images), len(Direct.textures)))
    check("zero-copy writes no direct marker files",
          not ({"direct.good", "direct.try", "direct.try2", "direct.bad"} & data_files()), data_files())
    check("OMX never overwrites a direct buffer still on screen", not Direct.overwrite_errors, Direct.overwrite_errors)
    check("driver display cluster mirrors cleanly from direct OMX buffers",
          Cluster.active() and len(Cluster.writes) >= 2, (Cluster.regs, len(Cluster.writes)))
    place(3)
    check("Home cleanly releases EGLImages with one teardown glFinish before freeing OMX buffers",
          until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000) and
          Decoder.freed == 1 and not Direct.images and not Direct.textures and Direct.finishes == 1,
          (props, Decoder.freed, Direct.images, Direct.textures, Direct.finishes))
    place(4)
    live()
    before_draws = Direct.direct_draws
    advance(1500)
    check("reopening re-engages direct mode cleanly",
          Direct.direct_draws > before_draws + 50, Direct.direct_draws - before_draws)
    Car.menu(0)
    advance(800)
    Car.menu(3)
    advance(1500)
    check("camera takeover and return keeps direct zero-copy healthy",
          props.get("live") == 2 and not Direct.overwrite_errors, (props, Direct.overwrite_errors))
    host_quit()
    lose_context()
    advance(5000)
    check("clean exit destroys all EGLImages and writes no direct markers",
          exit_state.get("rc") == 0 and not Direct.images and not Direct.textures and not Direct.syncs
          and not ({"direct.good", "direct.try", "direct.try2", "direct.bad"} & data_files()),
          (exit_state, Direct.images, Direct.textures, Direct.syncs, data_files()))


def direct_rgba():
    connected()
    live()
    advance(2500)
    check("FBO self-test selects rgba byte order and activates direct mode",
          Direct.direct_draws > 100 and Direct.frame_uploads == 0,
          (Direct.direct_draws, Direct.frame_uploads))


def direct_bad_pixels():
    connected_settling()
    advance(2000)
    check("FBO self-test rejects corrupted EGLImage output and closes playback cleanly",
          Direct.direct_draws == 0 and not Direct.images and not Direct.textures and not Direct.syncs
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.direct_draws, Direct.images, Decoder.freed, props))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_few_bufs():
    connected_settling()
    advance(2000)
    check("OMX rejecting extra output buffers fails decoder open cleanly",
          Direct.direct_draws == 0 and Decoder.freed == 1 and props["live"] == -4,
          (Decoder.ports[1][4], Decoder.freed, Direct.direct_draws, props))


def direct_open_fail():
    connected_settling()
    advance(2000)
    check("OMX failing open with extra buffers fails decoder open cleanly",
          Decoder.freed == 2 and Direct.direct_draws == 0 and props["live"] == -4,
          (Decoder.ports[1][4], Decoder.freed, Direct.direct_draws, props))


def direct_small():
    connected(first_size=False)
    live((10, 56 + 188, 748, 480))
    advance(1500)
    check("direct zero-copy works for stock 748x480 stream",
          Direct.direct_draws > 50 and Direct.frame_uploads == 0 and not Direct.overwrite_errors,
          (Direct.direct_draws, Direct.frame_uploads, Direct.overwrite_errors))
    Car.unplug()
    advance(1200)
    Car.connect()
    live((10, 56, 748, 856))
    before_draws = Direct.direct_draws
    advance(1500)
    check("reconnecting at 748x856 releases old EGLImages and re-activates direct mode",
          Direct.direct_draws > before_draws + 50 and not Direct.overwrite_errors,
          (Direct.direct_draws - before_draws, Direct.overwrite_errors))


def direct_cluster_crop():
    connected()
    live()
    advance(2000)
    check("direct rendering is active with the mirror on", Direct.direct_draws > 80, Direct.direct_draws)
    before = len(Cluster.flips)
    advance(500)
    check("the fixed mirror keeps flipping from direct OMX frames",
          len(Cluster.flips) - before >= 6 and not Direct.overwrite_errors, Direct.overwrite_errors)
    Car.menu(0)
    advance(500)
    check("pausing playback releases both mirror surfaces", Cluster.restored(), Cluster.regs)
    Car.menu(6)
    check("the mirror restarts on a direct frame", until(Cluster.active, 5000))


def build_0f5d5c05():
    connected()
    live()
    advance(1500)
    check("second DiPO.exe build 0F5D5C05 streams full screen and accepts touch",
          now_is("car", "size", "live") == (2, 2, 2) and drawn["n"] > 60 and tap(),
          (props, drawn["n"]))
    place(3)
    check("0F5D5C05 restores cleanly on Home",
          until(lambda: now_is("live", "stopping", "requested", "size") == (0, 0, 0, 0), 4000) and
          Car.get(Car.STATUS) == 6 and Decoder.freed == 1,
          (props, Car.get(Car.STATUS), Decoder.freed))
    host_quit()
    advance(3000)
    check("0F5D5C05 exits cleanly and releases owner mutex",
          exit_state.get("rc") == 0 and owned_mutexes.get("CarPlayCoreOwner", 0) == 0,
          (exit_state, owned_mutexes))


def wrongplaces():
    start()
    place(4)
    advance(600)
    check("build missing a referenced global address is rejected without writes",
          now_is("car", "size", "live") == (-2, 0, 0) and not Car.written and not Car.says and
          owned_mutexes.get("CarPlayCoreOwner", 0) == 0,
          (props, Car.written, Car.says, owned_mutexes))


def rival_mutex():
    owned_mutexes["CarPlayCoreOwner"] = 1
    start()
    place(4)
    advance(800)
    check("existing CarPlayCoreOwner mutex reports rival without touching DiPO.exe",
          now_is("car", "size", "live") == (-3, 0, 0) and not Car.written and not Car.says and not requests,
          (props, Car.written, Car.says, requests))
    refs = list(files.values()).count("coredll.dll")
    advance(9000)
    check("mutex retries keep the rival blocked without accumulating coredll references",
          props["car"] == -3 and "DiPO.exe" not in files.values() and not requests and
          list(files.values()).count("coredll.dll") == refs and owned_mutexes["CarPlayCoreOwner"] == 1, props)
    owned_mutexes["CarPlayCoreOwner"] = 0
    check("releasing rival mutex allows automatic attachment",
          until(lambda: props.get("car") == 1, 3500) and owned_mutexes.get("CarPlayCoreOwner", 0) == 1,
          (props, owned_mutexes))
    press(2, 1)
    check("activating sets full size before iPhone connects", until(lambda: props.get("size") == 2, 1000), props)
    Car.connect()
    live()
    check("CarPlay runs cleanly after rival exits", tap())


def first_poll_loss():
    Car.blocked_read, Car.failed_reads = Car.CLIENT_PTR, 1
    start(initial_state=2)
    check("a failed first poll leaves no owner or process handle",
          props["car"] == 0 and not Car.written and "DiPO.exe" not in files.values() and
          owned_mutexes.get("CarPlayCoreOwner") == 0, (props, owned_mutexes))
    check("the next attachment acquires ownership again",
          until(lambda: props["car"] == 1, 3000) and owned_mutexes["CarPlayCoreOwner"] == 1, props)


def rival_lookup():
    owned_mutexes["CarPlayCoreOwner"] = 1
    start()
    check("a missing dynamic SetLastError lookup cannot bypass the owner mutex",
          props["car"] == -3 and not requests and "DiPO.exe" not in files.values(), props)


def rival_gone():
    owned_mutexes["CarPlayCoreOwner"] = 1
    start()
    check("a held mutex blocks attachment", props["car"] == -3, props)
    owned_mutexes["CarPlayCoreOwner"] = 0
    running.remove("DiPO.exe")
    advance(2500)
    check("losing both processes clears the rival message", props["car"] == 0, props)
    running.append("Lysview.exe")
    advance(2500)
    check("a running rival is reported even without DiPO", props["car"] == -3, props)


def rival_activation():
    start(initial_state=2)
    check("attached before rival starts", props["car"] == 1 and not Car.written, props)
    running.append("Lysview.exe")
    place(4)
    advance(500)
    check("activation rechecks for a rival before resizing",
          now_is("car", "size", "live", "requested") == (-3, 0, 0, 0) and not Car.written and
          not Car.says and owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.written))


def rival_claim():
    start(initial_state=4)
    check("waiting at full size", picture_size() == Car.OURS, props)
    running.append("Lysview.exe")
    Car.connect()
    advance(1700)
    check("a rival starting before phone connection prevents a display claim",
          props["car"] == -3 and not Car.says and picture_size() == Car.UNIT, (props, Car.says))


def rival_live():
    connected()
    live()
    scans = len(process_scans)
    advance(4300)
    check("steady playback checks for rivals at two second intervals",
          2 <= len(process_scans) - scans <= 3 and
          all(b - a >= 2000 for a, b in zip(process_scans[scans:], process_scans[scans + 1:])), process_scans)
    scans = len(process_scans)
    Car.release_delay = 450
    running.append("Lysview.exe")
    check("ownership is maintained through display restoration",
          until(lambda: props["stopping"], 2500) and props["car"] != -3 and
          owned_mutexes["CarPlayCoreOwner"] == 1, (props, owned_mutexes))
    check("the rival message replaces live playback after controlled shutdown",
          until(lambda: props["car"] == -3, 2500) and
          now_is("size", "live", "requested", "stopping") == (0, 0, 0, 0) and
          picture_size() == Car.UNIT and told() == Car.UNIT[:4] and not Car.stream and Decoder.freed == 1 and
          owned_mutexes["CarPlayCoreOwner"] == 0 and len(process_scans) == scans + 1, (props, process_scans))
    running.remove("Lysview.exe")
    check("ownership is reacquired after rival exit",
          until(lambda: props["car"] == 2, 3500) and owned_mutexes["CarPlayCoreOwner"] == 1, props)
    live()
    check("playback and touch recover", tap())


def rival_poll_read():
    connected()
    live()
    check("playback spans a fresh process scan", until(lambda: now - process_scans[-1] < 100, 2300), process_scans)
    restoring = STORY in ("rival_restore_read", "rival_stop_read")

    def miss(address):
        if restoring and Car.says != [3, 6]:
            return
        if address != (Car.TOLD + 0x10 if restoring else Car.CLIENT_PTR):
            return
        Car.on_read = None
        Car.blocked_read, Car.failed_reads = address, 1
        if STORY == "rival_changed_pid":
            running.insert(2, "replacement.exe")
        elif STORY == "rival_changed_input":
            Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)

    before = len(Car.written)
    Car.on_read = miss
    running.append("Lysview.exe")
    if STORY == "rival_stop_read":
        press(2, 0)
    if STORY in ("rival_changed_pid", "rival_changed_input"):
        check("a changed process or input still prevents rollback through stale state",
              until(lambda: now_is("car", "live", "requested", "stopping") == (-1, -6, 0, 0), 1000) and
              not Car.on_read and not Car.failed_reads and len(Car.written) == before and Car.says == [3] and
              owned_mutexes["CarPlayCoreOwner"] == 1, (props, Car.written[before:]))
        return
    check("a verified retry yields promptly after a missed read",
          until(lambda: props["car"] == -3, 3100 if STORY == "rival_restore_read" else 1100) and
          not Car.on_read and not Car.failed_reads and now_is("size", "live", "requested") == (0, 0, 0) and
          picture_size() == Car.UNIT and told() == Car.UNIT[:4] and not Car.stream and
          owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says, owned_mutexes))
    writes = len(Car.written)
    press(2, 1)
    advance(2300)
    check("the rival keeps control through another discovery interval",
          props["car"] == -3 and len(Car.written) == writes and Car.says == [3, 6] and
          owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says))
    running.remove("Lysview.exe")
    check("the same process reconnects without automatically reclaiming the display",
          until(lambda: props["car"] == 2, 3000) and owned_mutexes["CarPlayCoreOwner"] == 1 and
          not props["requested"] and Car.says == [3, 6], props)


rival_restore_read = rival_stop_read = rival_changed_pid = rival_changed_input = rival_poll_read


def loss_drain():
    connected()
    live()
    Decoder.transition_delay = 4000 if STORY == "loss_drain_failed" else 1500
    press(2, 0)
    check("display restoration precedes decoder shutdown",
          until(lambda: props["stopping"] and picture_size() == Car.UNIT and not Car.stream, 1000)
          and not Decoder.freed and not owner_handoffs, props)
    Car.lives = False
    running.remove("DiPO.exe")
    advance(500)
    check("loss during decoder shutdown keeps the lease", not Decoder.freed and not owner_handoffs, props)
    if STORY == "loss_drain_failed":
        advance(5000)
        check("failed decoder shutdown preserves ownership after loss",
              now_is("car", "live", "stopping") == (-1, -6, 0) and not owner_handoffs and
              owned_mutexes["CarPlayCoreOwner"] == 1, (props, owned_mutexes))
        return
    advance(2500)
    check("successful drain releases ownership without reopening stale IPC",
          Decoder.freed == 1 and now_is("car", "size", "live", "stopping") == (-1, 0, 0, 0) and
          owned_mutexes["CarPlayCoreOwner"] == 0, (props, owned_mutexes))


loss_drain_failed = loss_drain


def rival_camera():
    connected()
    live()
    Car.menu(0)
    check("camera covers playback", until(lambda: now_is("covered", "live") == (1, 3), 500), props)
    place(2)
    baseline = len(activations)
    running.append("Lysview.exe")
    check("camera stays covered during handoff",
          until(lambda: props["car"] == -3, 3500) and props["covered"], props)
    writes = len(Car.written)
    place(3)
    advance(400)
    check("tile layout cannot activate the launcher over the camera",
          Car.get(Car.STATUS) == 0 and len(activations) == baseline and props["covered"], props)
    Car.menu(6)
    check("camera dismissal updates cover without resuming or writing",
          until(lambda: not props["covered"], 700) and props["car"] == -3 and len(Car.written) == writes, props)


def rival_popup():
    connected()
    live()
    Car.menu(5)
    check("popup covers playback", until(lambda: now_is("covered", "live") == (1, 3), 500), props)
    check("popup spans a periodic check", until(lambda: now - process_scans[-1] < 100, 2200), process_scans)
    running.append("Lysview.exe")
    Car.put(Car.SCREEN + 0x1C, 0)
    Car.menu(3)
    before, frames, scans = len(Car.written), drawn["n"], len(process_scans)
    advance(360)
    check("one resume check blocks ownership writes and new frames",
          len(process_scans) == scans + 1 and drawn["n"] == frames and
          (Car.SCREEN + 0x1C, 4) not in Car.written[before:], (process_scans, Car.written[before:]))


def rival_late_grant():
    connected()
    live()
    Car.menu(5)
    check("popup covers playback", until(lambda: now_is("covered", "live") == (1, 3), 500), props)
    check("popup spans a periodic check", until(lambda: now - process_scans[-1] < 100, 2200), process_scans)
    Car.put(Car.SCREEN + 0x1C, 0)
    Car.menu(3)
    Car.event(lambda: Car.put(Car.INPUT + 0x38, 0))
    before = len(Car.written)
    paused_scans = len(process_scans)
    check("popup clears while input is withheld",
          until(lambda: not props["covered"] and len(process_scans) == paused_scans + 1, 200), (props, process_scans))
    scans = len(process_scans)
    advance(60)
    check("waiting for input does not poll the process list",
          len(process_scans) == scans and not Car.get(Car.INPUT + 0x38), process_scans)
    running.append("Lysview.exe")
    Car.put(Car.INPUT + 0x38, 1)
    frames, menus = drawn["n"], len(Car.asked_menu)
    advance(50)
    check("a delayed input grant rechecks ownership before resuming",
          len(process_scans) == scans + 1 and Car.get(Car.SCREEN + 0x1C) == 0, process_scans)
    advance(300)
    check("the phone can take ownership without iPlayView reclaiming or drawing",
          len(Car.asked_menu) == menus + 1 and props["car"] == -3 and drawn["n"] == frames and
          (Car.SCREEN + 0x1C, 4) not in Car.written[before:], (props, Car.written[before:]))


def rival_idle_camera():
    start(initial_state=2)
    check("attached before playback", props["car"] == 1 and not Car.written, props)
    running.append("Lysview.exe")
    check("idle handoff releases the lease",
          until(lambda: props["car"] == -3, 3000) and owned_mutexes["CarPlayCoreOwner"] == 0, props)
    baseline = len(activations)
    Car.menu(0)
    advance(300)
    place(3)
    advance(400)
    check("a camera starting after handoff blocks tile activation",
          props["covered"] and len(activations) == baseline and not Car.written, props)
    Car.menu(6)
    check("the idle observer tracks camera dismissal without writes",
          until(lambda: not props["covered"], 700) and props["car"] == -3 and not Car.written, props)


def rival_idle_restart():
    used = STORY == "rival_used_restart"
    if used:
        connected()
        live()
    else:
        start(initial_state=2)
        Car.menu(0)
        check("idle observer sees the camera", until(lambda: props.get("covered"), 500), props)
    running.append("Lysview.exe")
    check("rival handoff retains the verified observer",
          until(lambda: props["car"] == -3, 3000) and "DiPO.exe" in files.values(), props)
    old = next(h for h, name in files.items() if name == "DiPO.exe")
    writes = len(Car.written)
    Car.lives = False
    running.remove("DiPO.exe")
    advance(300)
    running.remove("Lysview.exe")
    running.append("DiPO.exe")
    Car.ID = 0x100 + running.index("DiPO.exe")
    Car.lives = True
    Car.begin()
    if used:
        check("a replacement process cannot reuse prior IPC",
              until(lambda: props["car"] == -1, 3500) and "DiPO.exe" not in files.values() and
              owned_mutexes["CarPlayCoreOwner"] == 0 and len(Car.written) == writes, props)
    else:
        check("an idle observer reconnects to the replacement without writing",
              until(lambda: props["car"] == 1 and not props["covered"], 3500) and old not in files and
              "DiPO.exe" in files.values() and owned_mutexes["CarPlayCoreOwner"] == 1 and not Car.written, props)


rival_used_restart = rival_idle_restart


def rival_cluster():
    connected()
    live()
    check("driver display mirror is active", until(Cluster.active, 1000), Cluster.regs)
    Cluster.restore_failures = {"rival_cluster_retry": 15, "rival_cluster_stuck": 1000}.get(STORY, 0)
    running.append("Lysview.exe")
    if STORY == "rival_cluster_stuck":
        advance(12000)
        check("failed mirror cleanup ends the drain and retains ownership",
              now_is("car", "live", "stopping", "canRestart") == (-1, -6, 0, 0) and
              not owner_handoffs and owned_mutexes["CarPlayCoreOwner"] == 1, (props, owner_handoffs))
    else:
        check("handoff waits for both driver display registers and both surface releases",
              until(lambda: props["car"] == -3, 3500) and owner_handoffs == [(Cluster.CARS, set())],
              (props, owner_handoffs))


rival_cluster_retry = rival_cluster_stuck = rival_cluster


def rival_restore():
    connected()
    live()
    Car.blocked_write = Car.TOLD + 0x18
    running.append("Lysview.exe")
    advance(4000)
    check("a failed restore retains ownership and recovery controls",
          now_is("car", "live", "canRestart") == (-1, -6, 1) and
          owned_mutexes["CarPlayCoreOwner"] == 1, (props, owned_mutexes))


def rival_process():
    running.append("Lysview.exe")
    start()
    place(4)
    advance(800)
    check("running rival process reports rival without touching DiPO.exe",
          now_is("car", "size", "live") == (-3, 0, 0) and not Car.written and not Car.says and not requests,
          (props, Car.written, Car.says, requests))
    running.remove("Lysview.exe")
    check("rival process exit allows automatic attachment",
          until(lambda: props.get("car") == 1, 3500), props)
    press(2, 1)
    check("activating sets full size before iPhone connects", until(lambda: props.get("size") == 2, 1000), props)
    Car.connect()
    live()
    check("CarPlay runs cleanly after rival process exits", tap())


def connecting3():
    connected()
    advance(1200)
    check("iPlayView waits while iPhone is still connecting (session 3) without calling DiPO",
          Car.get(0xD0390) == 3 and props.get("live") == 1 and not Car.says, (props, Car.says))
    check("CarPlay starts cleanly once session reaches 4",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000) and not Car.asked_menu,
          (props, Car.asked_menu))


def lateword():
    connected()
    advance(1100)
    check("iPlayView writes sentinel 3 to input+0x40 and waits for the phone's first word",
          Car.get(0xD0390) == 4 and Car.get(Car.INPUT + 0x40) == 3 and props.get("live") == 1 and not Car.says,
          (Car.get(Car.INPUT + 0x40), props, Car.says))
    check("once DiPO writes input+0x40, CarPlay starts cleanly without factory page switch",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000) and not Car.asked_menu,
          (props, Car.asked_menu))
    Car.unplug()
    advance(1200)
    Car.connect()
    advance(700)
    check("sentinel re-armed on reconnect", Car.get(Car.INPUT + 0x40) == 3, Car.get(Car.INPUT + 0x40))
    press(2, 0)
    advance(700)
    check("cancelling while waiting cleans up sentinel at input+0x40",
          Car.get(Car.INPUT + 0x40) == 0 and not props.get("requested"),
          (Car.get(Car.INPUT + 0x40), props))


def slowconnect():
    connected()
    advance(6000)
    check("session 4 has its own wait for the first phone word",
          Car.get(0xD0390) == 4 and Car.get(Car.INPUT + 0x40) == 3 and not Car.says, (props, Car.says))
    check("the delayed word starts playback", until(lambda: props["live"] == 2, 3000), props)


def wordstale():
    connected_settling()
    advance(1600)
    check("a completed handshake keeps its first word and starts promptly",
          Car.get(Car.INPUT + 0x40) == 0 and (Car.INPUT + 0x40, 4) not in Car.written and props["live"] == 2,
          (Car.get(Car.INPUT + 0x40), props))


def wordread():
    connected()
    advance(250)
    Car.blocked_read, Car.failed_reads = Car.INPUT + 0x40, 1
    check("a failed read cannot stand in for the phone's response",
          until(lambda: not Car.failed_reads, 1300) and Car.get(Car.INPUT + 0x40) == 3 and not Car.says, (props, Car.says))
    check("a real response starts playback", until(lambda: props["live"] == 2, 2000), props)


def wordtimeout():
    connected()
    addr = Car.INPUT + 0x40
    Car.put(addr, 2)
    advance(600)
    check("the connect marker was installed", Car.get(addr) == 3, Car.get(addr))
    if STORY == "wordtimeout":
        advance(4500)
        check("the cap allows five seconds for the phone", not Car.says, Car.says)
        check("the cap lets playback start with the marker outstanding",
              until(lambda: props["live"] == 2, 1000) and Car.get(addr) == 3, props)
    elif STORY == "wordunplug":
        Car.unplug()
        advance(600)
        check("disconnect restores the word on the same input", Car.get(addr) == 2, Car.get(addr))
    elif STORY in ("wordretry", "wordblocked"):
        Car.blocked_write = addr
    elif STORY == "wordreplaced":
        Car.put(0xD03AC, Car.INPUT + 0x400)
        Car.put(addr + 0x400, 3)
    elif STORY == "wordchanged":
        Car.put(addr, 1)
    press(2, 0)
    if STORY == "wordretry":
        advance(100)
        Car.blocked_write = None
    advance(1600)
    if STORY == "wordblocked":
        check("persistent cleanup failure is reported", props["live"] == -6 and Car.get(addr) == 3, props)
    elif STORY == "wordreplaced":
        check("cleanup leaves both replaced and replacement input alone",
              Car.get(addr) == Car.get(addr + 0x400) == 3, (Car.get(addr), Car.get(addr + 0x400)))
    else:
        check("cancellation restores only an unchanged marker",
              Car.get(addr) == (1 if STORY == "wordchanged" else 2) and now_is("requested", "live") == (0, 0),
              (Car.get(addr), props))


wordretry = wordblocked = wordunplug = wordchanged = wordreplaced = wordtimeout


def wordzero():
    if STORY == "wordzero":
        connected_settling()
    else:
        connected()
    addr = Car.INPUT + 0x40
    if STORY != "wordzero":
        Car.put(addr, 2)
        advance(1100)
        check("an unchanged nonzero word delays the claim", not Car.says and Car.get(addr) == 2, props)
        if STORY == "wordnonzero":
            Car.put(addr, 1)
        elif STORY == "wordcancel":
            press(2, 0)
            advance(600)
            check("cancelling preserves the word", not props["requested"] and Car.get(addr) == 2, props)
        else:
            advance(4000)
            check("the full stage four wait is respected", not Car.says, Car.says)
    if STORY != "wordcancel":
        check("startup proceeds promptly after the wait", until(lambda: props["live"] == 2, 1300), props)
    if STORY == "wordnonzero":
        check("the new nonzero phone word is preserved", Car.get(addr) == 1, Car.get(addr))
    check("default startup never writes the ownership word",
          all(not (a <= addr < a + size) for a, size in Car.written), Car.written)


wordnonzero = wordunchanged = wordcancel = wordzero


def wordinstall():
    connected()
    addr = Car.INPUT + 0x40
    Car.put(addr, 2)
    if STORY == "wordcleanup":
        advance(600)
        check("marker is present before cancellation", Car.get(addr) == 3)
        Car.word_handoff = 2
        press(2, 0)
    else:
        Car.word_handoff = 1
    advance(1100)
    check("a phone update during validation survives", not Car.word_handoff and Car.get(addr) == 1,
          (Car.word_handoff, Car.get(addr), props))


wordcleanup = wordinstall


def ownerbounce():
    Car.camera_on_echo = True
    connected()
    advance(1800)
    check("the camera returns between status reads",
          not Car.camera_on_echo and Car.get(0xC2ADC) == Car.get(Car.SCREEN + 0x58) == 3, props)
    check("the in-place return resumes without another claim",
          until(lambda: props["live"] == 2, 6000) and Car.says == [3], (props, Car.says))


def claimbounce():
    Car.camera_on_status_restore = True
    connected()
    advance(1800)
    if STORY == "claimmedia":
        check("the camera cleared to media before correction", Car.correction_transition == (2, 0), props)
    else:
        check("a camera return during correction keeps CarPlay available",
              not Car.camera_on_status_restore and Car.get(Car.SCREEN + 0x58) == Car.get(0xC2ADC) == 3, props)
    check("a competing transition allows playback to resume",
          until(lambda: props["live"] == 2, 5000) and props["requested"], (props, Car.says))


claimmedia = claimbounce


def ownerfirst():
    Car.camera_on_echo = True
    connected()
    advance(1800)
    check("the owner can precede the camera menu without losing the request",
          now_is("requested", "covered", "live") == (1, 1, 3) and Car.get(0xC2ADC) == 0 and Car.says == [3],
          (props, Car.says))
    Car.menu(3 if STORY == "ownerreturn" else 6)
    check("the pending request resumes when the camera clears", until(lambda: props["live"] == 2, 5000), props)


ownerreturn = ownerfirst


def callclaim():
    Car.camera_on_status_restore = True
    connected()
    advance(1800)
    check("a call during claim keeps its actual menu status",
          not Car.camera_on_status_restore and Car.get(Car.SCREEN + 0x58) == Car.get(0xC2ADC) == 1 and
          now_is("requested", "covered", "live") == (1, 1, 3), (props, Car.get(0xC2ADC)))


def callagain():
    connected()
    live()
    Car.menu(1)
    advance(300)
    if STORY == "callloan":
        Car.put(Car.SCREEN + 0x1C, 1)
    Car.menu_on_reclaim = 1
    Car.menu(3)
    advance(150)
    check("a renewed call wins during the owner write",
          Car.get(0xC2ADC) == 1 and Car.get(Car.SCREEN + 0x1C) == 2 and now_is("covered", "live") == (1, 3),
          (Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C), props))


callloan = callagain


def calltomedia():
    connected()
    live()
    Car.menu(1)
    advance(300)
    menu = {"calltomedia": 2, "calltoother": 6, "calltooff": 4, "calltocamera": 0}[STORY]
    Car.menu_on_reclaim = menu
    Car.menu(3)
    advance(125)
    check("the new menu keeps its stock owner during call return",
          Car.menu_on_reclaim is None and Car.get(0xC2ADC) == Car.get(Car.SCREEN + 0x58) == menu and
          Car.get(Car.SCREEN + 0x1C) == (2 if menu == 0 else 0) and props["requested"],
          (Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C), props))
    if menu in (0, 4):
        check("the camera or blank screen remains covered", now_is("covered", "live") == (1, 3), props)
        Car.menu(3)
    check("the pending request resumes when permitted", until(lambda: props["live"] == 2, 5000), props)


calltoother = calltooff = calltocamera = calltomedia


def callmediaunread():
    connected()
    live()
    Car.menu(1)
    advance(300)
    camera = STORY == "callcamerafallback"
    menu, owner = (0, 2) if camera else (2, 0)
    Car.blocked_read = Car.SCREEN + 0x58
    Car.failed_reads = 1 if STORY == "callmediaunread" else 1000
    Car.menu_on_reclaim = menu
    Car.menu(3)
    advance(125)
    check("the new menu interrupts reclaim and the screen read fails",
          Car.menu_on_reclaim is None and Car.failed_reads == (0 if STORY == "callmediaunread" else 998) and
          Car.get(0xC2ADC) == Car.get(Car.SCREEN + 0x58) == menu, (Car.failed_reads, props))
    if STORY == "callmenulost":
        check("unavailable menu and status stop the request without guessing the owner",
              until(lambda: now_is("requested", "live") == (0, -6), 500) and
              Car.status_failures and Car.get(Car.SCREEN + 0x1C) == 3, (Car.status_failures, props))
        return
    check("the active menu has its stock owner after rollback",
          Car.get(Car.SCREEN + 0x1C) == owner and props["requested"], (Car.get(Car.SCREEN + 0x1C), props))
    press(2, 0)
    advance(100)
    check("cancellation preserves the active menu and owner",
          Car.get(0xC2ADC) == menu and Car.get(Car.SCREEN + 0x1C) == owner and not props["requested"], props)


callmediafallback = callmenulost = callcamerafallback = callmediaunread


def rival_reply():
    connected_settling()
    Car.grant_delay = 900
    writes = []

    def interrupt(address):
        if address != Car.INPUT_PTR or Car.says != [3] or Car.get(0xC2ADC) != 3:
            return
        Car.on_read = None
        Car.blocked_read, Car.failed_reads = address, 1
        writes.append(len(Car.written))
        running.append("Lysview.exe")
        if STORY == "rival_reply_pid":
            running.insert(2, "replacement.exe")
        elif STORY == "rival_reply_owner":
            Car.car_takes(0)
        elif STORY == "rival_reply_session":
            Car.put(0xD0390, 3)

    Car.on_read = interrupt
    advance(650)
    check("the rival arrives after the reply and before the grant",
          writes and not Car.failed_reads and not Car.stream and Car.says == [3], (props, Car.says))
    if STORY != "rival_reply":
        check("a changed process, owner or session prevents all subsequent writes",
              now_is("car", "live", "requested") == (-1, -6, 0) and len(Car.written) == writes[0] and
              owned_mutexes["CarPlayCoreOwner"] == 1 and not Decoder.given and not drawn.get("n"),
              (props, Car.written[writes[0]:]))
        return
    check("the verified claim waits for the grant before releasing ownership",
          not props["requested"] and Car.get(0xC2ADC) == 6 and picture_size() == Car.OURS and
          owned_mutexes["CarPlayCoreOwner"] == 1, props)
    check("the rival gets a clean stop without playback",
          until(lambda: props["car"] == -3, 1800) and now_is("live", "requested", "size") == (0, 0, 0) and
          not Decoder.given and not drawn.get("n") and Car.says == [3, 6] and not Car.stream and
          Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(0xC2ADC) == 6 and picture_size() == Car.UNIT and
          told() == Car.UNIT[:4] and owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says))
    running.remove("Lysview.exe")
    check("the same process reconnects without a new display request",
          until(lambda: props["car"] == 2, 3000) and owned_mutexes["CarPlayCoreOwner"] == 1 and
          not props["requested"] and Car.says == [3, 6], props)


rival_reply_pid = rival_reply_owner = rival_reply_session = rival_reply


def claimreadlost():
    connected()

    def interrupt(address):
        if address != 0xD03AC or Car.says != [3] or Car.get(0xC2ADC) != 3:
            return
        Car.on_read = None
        Car.blocked_read, Car.failed_reads = address, 2 if STORY == "claimreadlost" else 1
        if STORY == "claimreadowner":
            Car.car_takes(0)
        elif STORY == "claimreadinput":
            Car.put(0xD03AC, Car.INPUT + 0x400)
        elif STORY == "claimreadscreen":
            Car.put(0xD03A8, Car.SCREEN + 0x400)
        elif STORY == "claimreadunplug":
            Car.unplug()

    Car.on_read = interrupt
    advance(1800)
    check("the missed identity read interrupted the pending claim", not Car.on_read and not Car.failed_reads, props)
    check("an unverified claim never restores the old menu or starts playback",
          Car.says == [3] and (0xC2ADC, 4) not in Car.written and not props["requested"] and not drawn.get("n"),
          (Car.says, Car.written, props))


claimreadowner = claimreadinput = claimreadscreen = claimreadunplug = claimreadlost


def callownerknown():
    connected()
    live()
    Car.menu(1)
    advance(300)
    if STORY == "callownerknown":
        Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x58, 2
    Car.menu_on_reclaim = 2
    Car.menu(3)
    advance(125)
    check("media takes over during call return", Car.menu_on_reclaim is None and Car.get(0xC2ADC) == 2, props)
    if STORY == "callownerscreen":
        check("a replaced screen ends rollback before the input read",
              Car.get(0xD03A8) != Car.SCREEN and Car.get(Car.SCREEN + 0x1C) == 3 and Car.failed_reads == 1, props)
        Car.put(0xD03A8, Car.SCREEN)
        Car.car_takes(0)
    else:
        check("stock ownership needs no rollback menu or input reads",
              Car.get(Car.SCREEN + 0x1C) == 0 and Car.failed_reads == (2 if STORY == "callownerknown" else 1),
              (Car.failed_reads, props))
    check("the completed handoff allows playback to resume",
          until(lambda: props["live"] == 2, 5000) and props["requested"], (Car.failed_reads, props))
    if STORY == "callownerinput":
        check("the first later input read really failed", not Car.failed_reads, Car.failed_reads)


callownerinput = callownerscreen = callownerknown


def sametime():
    Car.camera_on_status_restore = True
    connected()
    advance(1800)
    check("simultaneous camera takeover during claim restores camera status and pauses cleanly",
          not Car.camera_on_status_restore and Car.get(0xC2ADC) == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and
          props.get("covered") == 1 and props.get("live") == 3,
          (Car.camera_on_status_restore, Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C), props))
    Car.menu(6)
    check("CarPlay resumes once the simultaneous camera clears",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)


def callreturn():
    connected()
    live()
    advance(1000)
    Car.menu(1)
    advance(1500)
    before = drawn["n"]
    check("in-place phone call pauses CarPlay with owner=2",
          Car.get(0xC2ADC) == 1 and Car.get(Car.SCREEN + 0x1C) == 2 and props.get("live") == 3,
          (Car.get(0xC2ADC), Car.get(Car.SCREEN + 0x1C), props))
    if STORY == "glreclaim":
        Direct.delay_render_until = now + 5000
        lose_context()
    Car.menu(3)
    if STORY == "glreclaim":
        writes = len(Car.written)
        advance(400)
        check("return from a call waits for replacement validation",
              len(Car.written) == writes and Car.get(Car.SCREEN + 0x1C) == 2 and Car.says == [3], props)
        Direct.delay_render_until = 0
        emit("afterRendering()")
    check("returning from a call to SAID_CARPLAY reclaims ownership before DiPO asks the menu",
          until(lambda: props.get("live") == 2 and drawn["n"] > before + 5, 2000) and
          not Car.asked_menu and Car.says == [3] and Car.get(Car.SCREEN + 0x1C) == 3,
          (props, Car.asked_menu, Car.says, Car.get(Car.SCREEN + 0x1C)))


glreclaim = callreturn


EXPECTED_CENTER_LABELS = [
    "arrive_interval [ring_read_prev -> ring_read]",
    "arrive_to_feed [ring_read -> omx_empty_buf]",
    "feed_to_decode [omx_empty_buf -> omx_fill_done]",
    "arrive_to_decode [ring_read -> omx_fill_done]",
    "decode_interval [omx_fill_done_prev -> omx_fill_done]",
    "decode_to_draw [omx_fill_done -> gl_draw_submit]",
    "arrive_to_draw [ring_read -> gl_draw_submit]",
    "draw_call [gl_draw_enter -> gl_draw_exit]",
    "draw_interval [gl_draw_submit_prev -> gl_draw_submit]",
    "callback_wait [frame_ready_post -> on_frame]",
    "render_wait [window_update -> after_rendering]",
    "decode_to_enter [omx_fill_done -> gl_draw_enter]",
    "first_draw_call [gl_draw_enter -> gl_draw_exit]",
    "steady_draw_call [gl_draw_enter -> gl_draw_exit]",
]

EXPECTED_CLUSTER_LABELS = [
    "mirror_convert [mirror_nv12_start -> mirror_nv12_end]",
    "mirror_flip_work [mirror_nv12_start -> dtd_flip_done]",
    "mirror_decode_to_flip [omx_fill_done -> dtd_flip_done]",
    "mirror_arrive_to_flip [ring_read -> dtd_flip_done]",
    "mirror_flip_interval [dtd_flip_done_prev -> dtd_flip_done]",
]


def parse_diag_runs():
    path = real(HOME + "data\\diag.txt")
    raw = open(path, "rb").read()
    text = raw.decode("ascii")
    runs = []
    cur = None
    section = None
    for line in text.splitlines():
        if line.startswith("=== iPlayView diag ") and line.endswith(" ==="):
            cur = {"header": line, "center_timings_us": {}, "cluster_timings_us": {}}
            runs.append(cur)
            section = None
            continue
        assert cur is not None, "unexpected line before header: " + line
        if line == "center_timings_us:":
            section = "center_timings_us"
        elif line == "cluster_timings_us:":
            section = "cluster_timings_us"
        elif line.startswith("  ") and section:
            label, _, rest = line[2:].partition(": ")
            fields = {}
            for tok in rest.split():
                k, _, v = tok.partition("=")
                fields[k] = None if v == "-" else int(v)
            cur[section][label] = fields
        elif line.startswith("session: "):
            section = None
            m = re.match(
                r"^session: reason=(\S+) duration_ms=(\d+) size=(\d+x\d+) mirror=(.+?) clock=(\S+) freq_hz=(\d+)$",
                line,
            )
            assert m, "bad session line: " + line
            cur["session"] = {
                "reason": m.group(1),
                "duration_ms": int(m.group(2)),
                "size": m.group(3),
                "mirror": m.group(4),
                "clock": m.group(5),
                "freq_hz": int(m.group(6)),
            }
        else:
            section = None
            key, _, rest = line.partition(": ")
            cur[key] = {k: int(v) for k, v in (tok.split("=", 1) for tok in rest.split())}
    return raw, runs


def check_diag_run_schema(run, label):
    check(label + ": BGRA paths account for every mirror flip",
          run["cluster_bgra"]["direct"] + run["cluster_bgra"]["staged"] == run["cluster_frames"]["flips"])
    check(label + ": all center timing boundaries are clearly labeled",
          list(run["center_timings_us"]) == EXPECTED_CENTER_LABELS, list(run["center_timings_us"]))
    check(label + ": all cluster timing boundaries are clearly labeled",
          list(run["cluster_timings_us"]) == EXPECTED_CLUSTER_LABELS, list(run["cluster_timings_us"]))
    gl = run["gl_superseded"]
    check(label + ": GL supersessions are attributed to one wait stage",
          gl["callback_pending"] + gl["render_pending"] + gl["other"] == run["center_superseded"]["gl"]
          and gl["before_first_draw"] <= run["center_superseded"]["gl"], gl)
    for group in ("center_timings_us", "cluster_timings_us"):
        for metric, st in run[group].items():
            if st["n"] == 0:
                ok = st["p50"] is None and st["p95"] is None and st["min"] is None and st["max"] is None
            else:
                ok = (st["min"] is not None and st["p50"] is not None and st["p95"] is not None and st["max"] is not None
                      and st["min"] <= st["p50"] <= st["p95"] <= st["max"])
            check(f"{label}: valid quantiles for {metric}", ok, st)


def diag_usb_poll():
    connected()
    Car.first_burst = 4
    live()
    advance(1800)
    Car.car_takes(0)
    check("the short opening switches to reconnecting", until(lambda: props["reconnecting"], 800))
    Car.put(Car.SESSION, 2)
    Car.put(Car.SCREEN_PTR, 0, 0)
    advance(200)
    Car.put(Car.SCREEN_PTR, Car.SCREEN, Car.INPUT)
    advance(200)
    place(3)
    host_quit()
    advance(1500)
    log = Path(real(HOME + r"data\handoff.txt")).read_text()
    sources = re.findall(r"event=50 from=(\d+) to=(\d+) reason=(\d+)", log)
    owners = re.findall(r"event=51 from=(\d+) to=(\d+) reason=(\d+)", log)
    waits = re.findall(r"tick_ms=(\d+) event=53 from=4 to=1000 reason=0", log)
    claims = re.findall(r"tick_ms=(\d+) event=39 ", log)
    check("the trace shows one initial display claim after the settling period",
          len(waits) == len(claims) == 1 and 1000 <= int(claims[0]) - int(waits[0]) < 1200, log)
    check("the USB trace records stream start and stop without per-poll repeats",
          ("4", "6", "1") in sources and ("4", "6", "0") in sources[sources.index(("4", "6", "1")) + 1:] and
          len(sources) < 10 and all(a != b for a, b in zip(sources, sources[1:])), sources)
    check("the trace distinguishes absent screens and changing identities from car ownership",
          ("3", "1", "1") in owners and ("4294967295", "0", "1") in owners and
          log.count("event=52 from=0 to=1 reason=1") == 2, log)


def diag_export_handoff_retry():
    history = b"handoff vprevious launch=10 tick_ms=20 event=1 from=4 to=2 reason=0\n"
    primary = HOME + r"data\handoff.txt"
    pending = HOME + r"data\handoff.next.txt"
    put(primary, b"handoff")
    put(pending, history + b"handoff_complete=1\n")
    put(r"\UH12\keep", b"test")
    start()
    place(4)
    advance(600)
    press(9, 1)
    advance(400)
    report = Path(real(r"\UH12\iPlayView-performance.txt")).read_bytes()
    check("an interrupted replacement restores the last complete handoff trace",
          history in report and b"handoff_complete" not in report)
    check("repeated short writes preserve the complete recovery copy",
          Path(real(primary)).read_bytes() == b"handoff" and
          Path(real(pending)).read_bytes() == history + b"handoff_complete=1\n")


def diag_export():
    startup = HOME + r"data\startup.txt"
    prior = b"=== iPlayView startup vprevious ===\ntick_ms=300 stage=show\n"
    history = b"handoff vprevious launch=10 tick_ms=20 event=1 from=4 to=2 reason=0\n"
    put(HOME + r"data\handoff.txt", history * ((8192 - 16) // len(history)) + b"handoff vpartial")
    put(HOME + r"data\handoff.next.txt", b"handoff vincomplete\nhandoff_comp")
    put(startup, prior + b"tick_ms=303 stage=inter")
    for mount in ("UH", "UH0other", "UH12", "UH13"):
        put("\\" + mount + "\\keep", b"test")
    put(r"\UH1", b"regular file")
    out = Path(real(r"\UH12\iPlayView-performance.txt"))
    start()
    press(9, 1)
    advance(400)
    check("no USB scan on launch or tile command", not usb_scans and not out.exists())
    check("no synthetic GPU tests before playback",
          not any(Graphics.calls[n] for n in ("glReadPixels", "glCreateShader", "glGenVertexArrays", "glGetStringi",
                                            "eglQueryString", "glFenceSync", "eglCreateSyncKHR")), Graphics.calls)
    check("preceding startup milestones survive an incomplete last write",
          Path(real(HOME + r"data\startup.prev.txt")).read_bytes() == prior)
    place(4)
    advance(600)
    check("fullscreen links playback programs without a synthetic draw",
          Graphics.calls["glLinkProgram"] == 2 and not Graphics.calls["glDrawArrays"]
          and not Graphics.calls["glReadPixels"] and not Graphics.calls["eglCreateSyncKHR"])
    log = Path(real(startup)).read_bytes()
    check("startup I/O failures exercised", not startup_faults, startup_faults)
    check("durable launch milestones before first phone",
          all(log.count(b"stage=" + stage + b"\n") == 1 for stage in
              (b"launch", b"discovery", b"qt", b"shell", b"cluster", b"qml", b"show", b"worker", b"event_loop",
               b"first_swap", b"fullscreen_request", b"fullscreen")), log)
    press(9, 1)
    press(9, 1)
    check("export starts asynchronously", props["reportStatus"] == 1 and not out.exists())
    advance(400)
    if STORY == "diag_export_error":
        check("write failure is visible", props["reportStatus"] == 5 and not out.exists())
        return
    check("one tap exports startup evidence before any playback",
          props["reportStatus"] == 2 and len(usb_scans) == 1 and prior in out.read_bytes() and
          log in out.read_bytes() and out.read_bytes().endswith(b"report_complete=1\n") and
          not Path(real(r"\UH13\iPlayView-performance.txt")).exists())
    original = out.read_bytes()
    check("the report records one successful fullscreen shader preparation",
          len(re.findall(rb" event=20 from=0 to=\d+ reason=1\n", original)) == 1)
    check("earlier handoffs survive launch and incomplete trailing writes",
          history in original and b"handoff vpartial" not in original and b"handoff vincomplete" not in original)
    Car.connect()
    live()
    press(9, 1)
    advance(400)
    Car.unplug()
    advance(1000)
    check("active command and session end leave the stick alone",
          len(usb_scans) == 1 and out.read_bytes() == original and Path(real(startup)).read_bytes() == log)
    press(9, 1)
    advance(400)
    check("fresh manual export includes completed session and startup milestones",
          props["reportStatus"] == 2 and len(usb_scans) == 2 and b"reason=disconnected" in out.read_bytes()
          and log in out.read_bytes() and prior in out.read_bytes() and len(out.read_bytes()) < 27 * 1024)
    report = out.read_bytes()
    check("session state precedes the first display claim in the manual export",
          0 <= report.find(b" event=38 ") < report.find(b" event=39 "))
    for mount in ("UH12", "UH13"):
        os.rename(real("\\" + mount), real("\\removed" + mount))
    press(9, 1)
    advance(400)
    check("missing drive is visible", props["reportStatus"] == 3 and len(usb_scans) == 3)
    host_quit()
    advance(2000)
    check("shutdown recorded once without scanning for USB", len(usb_scans) == 3 and
          Path(real(startup)).read_bytes().endswith(b"stage=exit\n"))


diag_export_retry = diag_export_error = diag_export


def diag_matched_runs():
    marker = real(HOME + "data\\diag.nomirror")
    put(HOME + "data\\diag.nomirror", b"1")
    connected()
    live()
    advance(2000)
    check("no diag.txt file writes occur during active playback (mirror off)", not diag_writes, diag_writes)
    check("starting with diag.nomirror skips cluster hardware", not Cluster.opened_dtd and not Cluster.writes)
    place(3)
    advance(600)
    check("exactly one diag.txt write occurs when mirror-off run ends", len(diag_writes) == 1, diag_writes)

    os.remove(marker)
    place(4)
    live()
    Cluster.delays = [3] * 100
    advance(2000)
    check("no diag.txt file writes occur during active playback (mirror on)", len(diag_writes) == 1, diag_writes)
    check("removing diag.nomirror enables mirroring in the next run", Cluster.opened_dtd and bool(Cluster.flips))
    place(3)
    advance(600)
    check("second diag.txt write occurs when mirror-on run ends", len(diag_writes) == 2, diag_writes)

    raw, runs = parse_diag_runs()
    check("diag.txt stays strictly bounded and contains no H.264 start codes",
          len(raw) <= 16384 and b"\x00\x00\x00\x01" not in raw and len(runs) == 2, (len(raw), len(runs)))
    off_run, on_run = runs
    check_diag_run_schema(on_run, "mirror=on")
    check_diag_run_schema(off_run, "mirror=off")
    check("mirror=on run reports 748x856 QPC timings, flips, and zero failures",
          on_run["session"]["mirror"] == "on" and on_run["session"]["clock"] == "qpc"
          and on_run["session"]["freq_hz"] == 1_000_000 and on_run["session"]["size"] == "748x856"
          and on_run["center_frames"]["arrived"] >= 120
          and on_run["center_frames"]["arrived"] == on_run["center_frames"]["decoded"] == on_run["center_frames"]["drawn"]
          and on_run["center_frames"]["redraws"] == 0
          and on_run["center_superseded"]["total"] == 0
          and on_run["center_failures"]["total"] == 0
          and on_run["cluster_frames"]["flips"] >= 25
          and on_run["cluster_frames"]["superseded"] > 0
          and on_run["cluster_frames"]["failures"] == 0
          and on_run["cluster_frames"]["open_failures"] == 0,
          on_run)
    arrive_int = on_run["center_timings_us"]["arrive_interval [ring_read_prev -> ring_read]"]
    flip_work = on_run["cluster_timings_us"]["mirror_flip_work [mirror_nv12_start -> dtd_flip_done]"]
    conv_only = on_run["cluster_timings_us"]["mirror_convert [mirror_nv12_start -> mirror_nv12_end]"]
    flip_int = on_run["cluster_timings_us"]["mirror_flip_interval [dtd_flip_done_prev -> dtd_flip_done]"]
    check("mirror=on timing quantiles reflect 60 fps arrival, 3 ms flip work, and 66 ms cluster cadence",
          all(st["n"] for st in (arrive_int, flip_work, conv_only, flip_int))
          and 15000 <= arrive_int["p50"] <= 18000 and flip_work["p50"] >= 2800
          and conv_only["p95"] < flip_work["p50"] and flip_int["p50"] >= 55000,
          (arrive_int, flip_work, conv_only, flip_int))
    check("mirror=off run reports matching center counts with zero cluster activity",
          off_run["session"]["mirror"] == "off (diag)" and off_run["session"]["size"] == "748x856"
          and off_run["center_frames"]["arrived"] >= 120
          and off_run["center_frames"]["arrived"] == off_run["center_frames"]["decoded"] == off_run["center_frames"]["drawn"]
          and off_run["center_superseded"]["total"] == 0
          and off_run["center_failures"]["total"] == 0
          and off_run["cluster_frames"] == {"flips": 0, "superseded": 0, "cancelled": 0, "failures": 0, "open_failures": 0}
          and all(st["n"] == 0 for st in off_run["cluster_timings_us"].values()),
          off_run)
    put(HOME + "data\\diag.nomirror", b"1")
    writes_before = len(Cluster.writes)
    place(4)
    live()
    advance(500)
    place(3)
    advance(600)
    _, runs = parse_diag_runs()
    check("restoring diag.nomirror disables flips again while center playback continues",
          len(diag_writes) == len(runs) == 3 and len(Cluster.writes) == writes_before
          and runs[-1]["session"]["mirror"] == "off (diag)" and runs[-1]["center_frames"]["drawn"] >= 30,
          (diag_writes, len(Cluster.writes), writes_before, runs[-1]))
    print("diag_summary " + json.dumps({"on": on_run, "off": off_run}))


def diag_cluster8():
    connected()
    live()
    advance(2000)
    check("no diag.txt writes during 8-inch playback", not diag_writes, diag_writes)
    place(3)
    advance(600)
    raw, runs = parse_diag_runs()
    check("8-inch run writes one report without touching DTD1:",
          not Cluster.opened_dtd and len(diag_writes) == 1 and len(runs) == 1 and len(raw) <= 16384,
          (Cluster.opened_dtd, diag_writes, len(runs)))
    run = runs[0]
    check_diag_run_schema(run, "8-inch")
    check("8-inch run reports mirror=off (cluster) with full center timings and zero cluster failures",
          run["session"]["mirror"] == "off (cluster)"
          and run["center_frames"]["drawn"] >= 120
          and run["center_failures"]["total"] == 0
          and run["cluster_frames"] == {"flips": 0, "superseded": 0, "cancelled": 0, "failures": 0, "open_failures": 0},
          run)


def diag_superseded_vs_failures():
    connected()
    live()
    Direct.callback_delay = 75
    advance(300)
    Direct.callback_delay = .03
    advance(100)
    Direct.delay_render_until = now + 220
    advance(220)
    Direct.delay_render_until = 0
    advance(120)

    Direct.delay_render_until = now + 450
    advance(200)
    Direct.callback_delay = 75
    advance(250)
    Direct.callback_delay = .03
    Direct.delay_render_until = 0
    advance(120)

    full = 768 * 864 * 3 // 2
    Decoder.burst = [(0, full, 0), (0, full, 0), (0, full, 0)]
    advance(200)
    Decoder.deaf = False
    advance(120)

    Decoder.delay = 80
    advance(2600)
    Decoder.delay = 0
    advance(300)
    place(3)
    advance(600)

    _, runs1 = parse_diag_runs()
    sup = runs1[0]["center_superseded"]
    fails1 = runs1[0]["center_failures"]
    waits = runs1[0]["gl_superseded"]
    stats = runs1[0]["center_timings_us"]
    check("delayed callbacks and delayed rendering attribute supersessions separately",
          waits["callback_pending"] > 0 and waits["render_pending"] > 0 and
          stats["callback_wait [frame_ready_post -> on_frame]"]["max"] >= 75000 and
          stats["render_wait [window_update -> after_rendering]"]["max"] >= 200000, waits)
    check("the watchdog drops abandoned waits before timing the next update",
          stats["render_wait [window_update -> after_rendering]"]["max"] < 300000, stats["render_wait [window_update -> after_rendering]"])
    check("first draw is separated from steady fresh draws and decoder callback wait",
          stats["first_draw_call [gl_draw_enter -> gl_draw_exit]"]["n"] == 1 and
          stats["steady_draw_call [gl_draw_enter -> gl_draw_exit]"]["n"] == runs1[0]["center_frames"]["drawn"] - 1 and
          stats["decode_to_enter [omx_fill_done -> gl_draw_enter]"]["n"] == runs1[0]["center_frames"]["drawn"])
    check("superseded frames are counted across ring, decoder queue, batch, and GL with zero failures",
          sup["ring"] > 0 and sup["dec_queue"] > 0 and sup["dec_batch"] > 0 and sup["gl"] > 0
          and sup["total"] == sup["ring"] + sup["dec_queue"] + sup["dec_batch"] + sup["gl"]
          and fails1["total"] == 0,
          (sup, fails1))

    place(4)
    live()
    advance(100)
    Car.write(struct.pack("<Q", 0), b"\x00\x00\x00\x03\x80\x00\x00")
    advance(60)
    pending.append((u32(Decoder.cb), (Decoder.comp, 0, 1, 0x80001001, 0, 0)))
    advance(60)
    refill_hits = [0]

    def fail_refill_once(_buf):
        if refill_hits[0] == 0:
            refill_hits[0] = 1
            return 1
        return 0

    Decoder.refill = fail_refill_once
    advance(120)
    Decoder.refill = None
    Decoder.burst = [(0, 1, 0), (0, full, 0)]
    advance(120)
    Decoder.deaf = False
    advance(60)
    Car.write(struct.pack("<Q", 0), b"")
    advance(120)
    until(lambda: props.get("live") == 2 and props.get("pictureHeight") == 856, 5000)
    Direct.draw_failure = True
    until(lambda: len(diag_writes) >= 2, 3000)

    _, runs2 = parse_diag_runs()
    check("failure run appended cleanly as run 2", len(runs2) == 2, len(runs2))
    f2 = runs2[1]["center_failures"]
    expected_total = sum(v for k, v in f2.items() if k != "total")
    check("failures are counted separately by category and summed in total",
          f2["ring_invalid"] >= 1 and f2["ring_lost"] >= 1 and f2["dec_omx_err"] >= 1
          and f2["dec_refill"] >= 1 and f2["dec_incomplete"] >= 1 and f2["gl_draw"] >= 1
          and f2["total"] == expected_total,
          f2)


def diag_covered_and_redraw():
    connected()
    live()
    Decoder.delay = 45
    advance(100)
    Car.menu(0)
    advance(1500)
    Decoder.delay = 0
    Car.menu(6)
    check("playback resumes after camera cover", until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)
    advance(300)
    Car.phone_sends = False
    advance(120)
    emit("afterRendering()")
    emit("afterRendering()")
    place(3)
    advance(600)

    _, runs = parse_diag_runs()
    run = runs[0]
    check_diag_run_schema(run, "covered-redraw")
    frames, skipped = run["center_frames"], run["center_skipped"]
    superseded = run["center_superseded"]
    check("VCL before SPS counts as arrived and output completed under camera cover counts as decoded",
          skipped["wait_sps"] > 0 and skipped["covered"] > 0
          and frames["arrived"] == frames["decoded"] + skipped["wait_sps"]
          and superseded["total"] == superseded["gl"] <= 1
          and frames["decoded"] == Decoder.made == frames["drawn"] + skipped["covered"] + superseded["gl"],
          (frames, skipped, superseded, Decoder.made))
    draw_int = run["center_timings_us"]["draw_interval [gl_draw_submit_prev -> gl_draw_submit]"]
    arrive_draw = run["center_timings_us"]["arrive_to_draw [ring_read -> gl_draw_submit]"]
    check("repeat redraws are separated from fresh draws and camera pause does not distort intervals",
          run["center_frames"]["redraws"] >= 2 and run["center_failures"]["total"] == 0
          and draw_int["max"] < 500_000 and arrive_draw["max"] < 100_000,
          (run["center_frames"], run["center_skipped"], draw_int, arrive_draw))


def diag_bounded_log():
    seed = ""
    for i in range(1, 13):
        seed += f"=== iPlayView diag v0.0.0 run={i} ===\nsession: reason=idle duration_ms=100 size=748x856 mirror=on clock=qpc freq_hz=1000000\n"
        seed += "x" * 1180 + "\n"
    put(HOME + "data\\diag.txt", seed.encode("ascii"))
    connected()
    for _ in range(3):
        if layout[-1] != 4:
            place(4)
        live()
        advance(250)
        place(3)
        advance(600)
    raw = open(real(HOME + "data\\diag.txt"), "rb").read()
    text = raw.decode("ascii")
    headers = [ln for ln in text.splitlines() if ln.startswith("=== iPlayView diag ")]
    check("diag.txt stays within 16 KiB, prunes oldest runs cleanly, and retains latest runs",
          len(raw) <= 16384 and text.startswith("=== iPlayView diag ")
          and len(headers) >= 3
          and [h.split()[-2] for h in headers[-3:]] == ["run=1", "run=2", "run=3"]
          and all("v0.0.0" not in h for h in headers[-3:])
          and "v0.0.0 run=1 ===" not in text,
          (len(raw), headers))


def diag_tick_fallback():
    connected()
    live()
    advance(600)
    place(3)
    advance(600)
    _, runs = parse_diag_runs()
    run = runs[0]
    check_diag_run_schema(run, "tick-fallback")
    arrive_int = run["center_timings_us"]["arrive_interval [ring_read_prev -> ring_read]"]
    check("GetTickCount fallback reports clock=tick freq_hz=1000 and accurate ms timings",
          run["session"]["clock"] == "tick" and run["session"]["freq_hz"] == 1000
          and run["center_frames"]["drawn"] >= 30 and run["center_failures"]["total"] == 0
          and 15000 <= arrive_int["p50"] <= 18000,
          (run["session"], run["center_frames"], arrive_int))


def diag_qpc_non1mhz():
    global qpc_fail_until
    connected()
    live()
    advance(200)
    qpc_fail_until = now + 90
    advance(400)
    place(3)
    advance(600)
    _, runs = parse_diag_runs()
    run = runs[0]
    check_diag_run_schema(run, "qpc-24mhz")
    arrive_int = run["center_timings_us"]["arrive_interval [ring_read_prev -> ring_read]"]
    check("24 MHz QPC converts ticks to exact us and ms without 64-bit helper calls",
          run["session"]["clock"] == "qpc" and run["session"]["freq_hz"] == 24_000_000
          and 400 <= run["session"]["duration_ms"] <= 3000
          and run["center_frames"]["drawn"] >= 30 and run["center_failures"]["total"] == 0
          and 15000 <= arrive_int["p50"] <= 18000,
          (run["session"], run["center_frames"], arrive_int))
    check("failed QPC samples do not mix milliseconds into QPC timings",
          arrive_int["max"] < 30000 and arrive_int["n"] < run["center_frames"]["arrived"] - 1,
          (arrive_int, run["center_frames"]["arrived"]))


def diag_build_nomirror():
    connected()
    live()
    advance(1000)
    place(3)
    advance(600)
    _, runs = parse_diag_runs()
    run = runs[0]
    check_diag_run_schema(run, "build-nomirror")
    check("IPLAYVIEW_DIAG_NO_MIRROR=1 skips cluster thread and DTD1 on 12.3-inch units",
          not Cluster.opened_dtd and not Cluster.writes and not cluster_kind_reads
          and "-perf-nomirror run=" in run["header"] and not any(k.startswith("cluster_buffer_") for k in run)
          and run["session"]["mirror"] == "off (diag)"
          and run["center_frames"]["drawn"] >= 60
          and run["cluster_frames"] == {"flips": 0, "superseded": 0, "cancelled": 0, "failures": 0, "open_failures": 0},
          (Cluster.opened_dtd, Cluster.writes, cluster_kind_reads, run))


def allocations():
    connected()
    mirror = 2 if Cluster.kind == 2 else 0
    retained = None
    for session in range(1, 4):
        if session > 1:
            Car.connect()
        live()
        advance(1000)
        if session == 1:
            check("renderer probes byte order once with a readback and RGBA texture",
                  profile.created["readback"] == 1 and profile.created["texture"] == 1 + 5 * graphics_enabled, profile.created)
        else:
            check("no repeated ring, queue or probe allocations",
                  not any(profile.created[k] for k in ("ring", "queue", "readback", "texture")), profile.created)
        expected = 0x70800 + 8192 + 24 * 65536 + 4 * 524288 + 8 * 768 * 864 * 3 // 2
        expected += mirror * 640 * 480 * 4 + profile.sizes()["other"]
        check("peak requested storage matches the warmed video pools",
              profile.peak == sum(profile.live.values()) == expected, profile.peak)
        warm = profile.report(session, "startup")
        check("full decoder pools, warmed queue and expected mirror surfaces",
              warm["input"] == 4 and warm["output"] == 8 and warm["queue"] == 24 and warm["ring"] == 1
              and warm["mirror"] == mirror and Cluster.active() == bool(mirror)
              and 0 < warm["image"] <= 8 and not warm["readback"] and not warm["texture"], warm)
        sent, made, shown = len(Car.sent), Decoder.made, drawn["n"]
        advance(2000)
        check("120 frames at full capacity with one fence per draw and no other tracked resources created",
              (len(Car.sent) - sent, Decoder.made - made, drawn["n"] - shown) == (120, 120, 120)
              and profile.created == {"fence": 120} and len(Direct.syncs) <= 8, profile.created)
        profile.report(session, "playback")
        if session == 2:
            lose_context()
            check("scene graph invalidation releases imports and fences before decoding resumes",
                  not Direct.images and not Direct.syncs and not Direct.textures and not Direct.pending_gpu
                  and len(Decoder.buffers[1]) == 8)
            before = drawn["n"]
            advance(500)
            check("replacement context resumes direct rendering", Direct.images and drawn["n"] >= before + 29)
            profile.report(session, "rebuild")
        if session < 3:
            Car.unplug()
        else:
            place(3)
        advance(1500)
        stopped = profile.report(session, "stopped")
        check("only warmed slots, ring and shell objects remain",
              stopped == {"ring": 1, "queue": 24, "other": 4} and Decoder.freed == session
              and not any(Decoder.buffers.values()) and not Direct.textures and Cluster.restored(), stopped)
        cpu = profile.live.copy()
        if retained is None:
            retained = cpu
        else:
            check("no growth of retained CPU buffers across reconnects", cpu == retained)
    lose_context()
    check("no GL storage remains after final context loss",
          profile.report(3, "invalidated") == {"queue": 24, "ring": 1, "other": 4})


def allocations8():
    Cluster.kind = 1
    allocations()
    check("8-inch playback never opens DTD1", not Cluster.opened_dtd)


def allocation_failures():
    profile.fail_local = "readback"
    connected()
    advance(3000)
    check("failed renderer readback allocation releases OMX and imported resources",
          not profile.fail_local and Decoder.freed == 1 and not Direct.images and not Direct.syncs
          and not Direct.textures and Cluster.restored(), (props, profile.live))


def allocation_recovery():
    profile.fail_local = "ring"
    connected()
    advance(1800)
    check("failed ring setup leaves only the four app objects and never starts the decoder",
          not profile.fail_local and props["live"] == -1 and not Decoder.use
          and profile.counts() == {"other": 4}, (props, profile.live))

    Cluster.fail_second_pixmap = True
    live()
    check("failed second pixmap releases the first",
          until(lambda: not Cluster.fail_second_pixmap and Cluster.restored(), 1500)
          and not profile.counts()["mirror"] and profile.created["mirror"] == 1, profile.live)
    advance(500)
    before = drawn["n"]
    profile.fail_local = "queue"
    large = b"\x21" + b"\x33" * 70000
    Car.write(struct.pack("<Q", 0), struct.pack(">I", len(large)) + large)
    advance(1000)
    check("failed queue growth drops the large packet and recovers full capacity",
          not profile.fail_local and all(large not in packet for packet in Decoder.given)
          and drawn["n"] >= before + 59 and profile.counts()["queue"] == 24
          and not Decoder.freed, (props, profile.live))
    place(3)
    advance(1500)
    check("clean stop after allocation failures", Decoder.freed == 1 and Cluster.restored()
          and profile.counts() == {"ring": 1, "queue": 24, "other": 4}, profile.live)

    place(4)
    live()
    check("mirror allocation retries on the next playback session",
          until(Cluster.active, 2000) and profile.counts()["mirror"] == 2, props)
    size = sum(profile.live.values())
    Car.write(struct.pack("<Q", 0), struct.pack(">I", len(large)) + large)
    advance(1000)
    check("a successful retry grows one slot by 64 KiB and feeds the large packet",
          any(large in packet for packet in Decoder.given) and sum(profile.live.values()) == size + 65536,
          profile.live)
    place(3)
    advance(1500)
    check("the larger slot is retained and both mirror surfaces released",
          Decoder.freed == 2 and Cluster.restored() and profile.counts()["queue"] == 24
          and sum(n == 131072 for n in profile.live.values()) == 1, profile.live)


def frame_delay():
    connected()
    live()
    advance(1000)
    write = Car.write
    Car.write = lambda *_: 20

    def send(seq):
        key = seq % 30 == 0
        units = settings(748, 856) if key else []
        units.append((b"\x25\xb8" if key else b"\x21\x80") + struct.pack(">H", len(Car.sent)) + b"\xa5" * 800)
        assert not write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
        Car.sent.append(b"".join(b"\0\0\0\1" + u for u in units))
        Car.sent_at.append(now)

    def percentiles(samples):
        values = sorted(samples)
        return [round(values[(len(values) * p - 1) // 100], 2) for p in (50, 95)]

    limits = {
        "steady": (5, 5, 21, 0),
        "burst": (5, 5, 72, 90),
        "fences": (115, 170, 40, 8),
        "backlog": (450, 700, 81, 94),
    }
    for mode, (median, p95, gap, skipped) in limits.items():
        outputs.clear()
        renders.clear()
        Decoder.submitted_at.clear()
        first = len(Car.sent)
        initial = len(Cluster.flips)
        Decoder.delay = 80 if mode == "backlog" else 0
        Direct.gpu_delay = 150 if mode == "fences" else 80
        Direct.withhold_swaps = 200 if mode == "fences" else 0
        width = 4 if mode == "burst" else 1
        for seq in range(120):
            soon_done.append((now + (seq // width * width) * 1000 / 60, lambda i=seq: send(i)))
        advance(2000)
        Decoder.delay = 0
        advance(500)
        ready = dict(outputs)
        shown = dict(renders)
        received = Car.sent_at
        fed = dict(zip(ready, Decoder.submitted_at, strict=True))
        check(mode + " keeps decoded dependencies and draws in order",
              len(outputs) == len(ready) and len(renders) == len(shown)
              and list(ready) == sorted(ready) and list(shown) == sorted(shown)
              and all(i == prev + 1 or (i - first) % 30 == 0 for prev, i in zip([first - 1] + list(ready), ready))
              and first + 119 in shown and all(received[i] <= fed[i] <= ready[i] <= shown[i] for i in shown))
        check(mode + " runs in the requested mirror mode", (len(Cluster.flips) > initial) == (Cluster.kind == 2))
        if mode == "burst":
            check("each burst draws its newest picture", list(shown) == list(range(first + 3, first + 120, 4)))
        times = list(shown.values())
        stats = dict(ring_feed=percentiles(fed[i] - received[i] for i in shown),
                     feed_out=percentiles(ready[i] - fed[i] for i in shown),
                     out_draw=percentiles(shown[i] - ready[i] for i in shown),
                     age=percentiles(shown[i] - received[i] for i in shown),
                     gap=percentiles(b - a for a, b in zip(times, times[1:])),
                     skipped=120 - len(shown), decoded=len(ready))
        print(mode, json.dumps(stats))
        check(mode + " stays within frame age, draw interval and skip limits",
              stats["age"][0] <= median and stats["age"][1] <= p95 and stats["gap"][1] <= gap
              and stats["skipped"] <= skipped and stats["out_draw"][1] < 1, stats)
    place(3)
    check("delayed playback releases all direct buffers", until(lambda: Decoder.freed == 1, 3000)
          and not Direct.syncs and not Direct.pending_gpu and not Direct.images and not Car.lost)


frame_delay8 = frame_delay


def speed():
    def on_block(_uc, _at, size, _):
        work["code"] += size

    def on_write(_uc, _kind, _at, size, _value, _):
        work["written"] += size

    def measure(name, ms):
        for k in work:
            work[k] = 0
        outputs.clear()
        renders.clear()
        flips.clear()
        start_at, first, made, drawn0 = now, len(Car.sent), Decoder.made, drawn.get("n", 0)
        advance(ms)
        got = dict(
            work,
            seconds=ms / 1000,
            start=start_at,
            first=first,
            size=Car.size,
            sent=Car.sent_at[first:],
            came=len(Car.sent) - first,
            decoded=Decoder.made - made,
            drawn=drawn.get("n", 0) - drawn0,
            outputs=outputs,
            renders=renders,
            kind=Cluster.kind,
            mirroring=Cluster.active(),
            buffers=list(Cluster.buffers),
            flips=flips,
            cluster_writes=len(flips),
        )
        print("count", name, json.dumps(got))

    image_size = (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF
    uc.hook_add(UC_HOOK_BLOCK, on_block, begin=base, end=base + image_size - 1)
    uc.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=HEAP, end=HEAP + HEAP_SIZE - 1)
    start(initial_state=3, wait_ms=600)
    place(4)
    advance(1500)
    if STORY == "speed":
        measure("waiting", 4000)
    Car.connect()
    live()
    advance(2500)
    if STORY == "clustercost":
        for motion in ("static", "map", "scroll"):
            Cluster.motion = motion
            for key in work:
                work[key] = 0
            samples, writes, copies = Cluster.samples, len(Cluster.flips), sum(Cluster.row_copies.values())
            made, shown = Decoder.made, drawn["n"]
            advance(2000)
            samples = Cluster.samples - samples
            pairs = sum(Cluster.row_copies.values()) - copies
            check("120 new center frames during " + motion,
                  Decoder.made - made == drawn["n"] - shown == 120 and not Direct.overwrite_errors)
            flips_now = len(Cluster.flips) - writes
            check("each staged conversion yields a flip during " + motion,
                  samples >= 30 and pairs == flips_now * 240, (samples, pairs, flips_now))
            if crop_enabled and motion != "scroll":
                check("duplicate crops skip work during " + motion,
                      0 < flips_now < samples if motion == "map" else flips_now == 0, flips_now)
            else:
                check("every sample reaches the cluster during " + motion, flips_now == samples, flips_now)
            print(motion, dict(samples=samples, conversions=pairs // 240, flips=flips_now,
                               code=work["code"], written=work["written"], staged=samples * 644 * 720), flush=True)
        return
    measure("full view (8-inch cluster)" if STORY == "speed8" else "full view", 2000)
    place(3)
    advance(2000)
    place(2)
    advance(1000)
    if STORY == "speed":
        measure("hidden", 4000)
    else:
        check("8-inch speed benchmark never touched DTD1:", not Cluster.opened_dtd and not Cluster.writes)
    check("speed benchmark ran cached zero-copy playback and released cleanly",
          Direct.direct_draws > 200 and Direct.frame_uploads == 0 and Direct.memcpy_after_direct == 0
          and 0 < Direct.imports <= Decoder.ports[1][4] and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs,
          (Direct.direct_draws, Direct.frame_uploads, Direct.memcpy_after_direct,
           Direct.imports, Decoder.ports[1][4], Direct.finishes, Direct.images, Direct.textures, Direct.syncs))


clustercost = speed8 = speed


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
