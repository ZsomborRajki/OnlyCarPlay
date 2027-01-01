#!/usr/bin/env python3
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from frame_trace import FrameTrace
from work_profile import Functions, WorkProfile

OUT = Path(__file__).resolve().parents[1] / "build" / "onlycarplay"

STORIES = [
    "boot_wait", "full_rate",
    "reopen_context", "reopen_fence", "reopen_cluster", "reopen_bar", "reopen_camera", "reopen_home",
    "reopen_garbled", "reopen_hangs", "reopen_refused", "reopen_full_disk",
    "resumed_there", "resumed_later", "resumed_unanswered", "resumed_unplaced", "resumed_tile",
    "resumed_camera", "resumed_message", "resumed_reversing", "resumed_reversing_again",
    "resumed_by_hand", "resumed_home", "resumed_touched",
    "resumed_guard", "resumed_guard_tile", "resumed_guard_full", "resumed_read_only_full", "resumed_even_tick", "resumed_clean_exit", "resumed_read_only",
    "surface_stale", "surface_black",
    "boot_phone", "boot_empty", "boot_rival", "boot_replaced",
    "boot_camera", "boot_worker_failed", "boot_touch_failed", "boot_never", "boot_probe_failed",
    "usb_preconnected_wired", "usb_preconnected_gap",
    "usb_native_transition", "usb_native_after", "usb_native_stream",
    "usb_native_home", "usb_native_camera", "usb_native_rival",
    "usb_native_expired", "usb_native_changed", "usb_native_staged", "usb_native_silent",
    "usb_settle", "usb_settle_stage", "usb_settle_input", "usb_settle_preconnected",
    "usb_settle_camera", "usb_settle_lent",
    "usb_early_manual", "usb_early_stock", "usb_early_second_word",
    "usb_reassert", "usb_reassert_camera", "usb_reassert_menu",
    "usb_early_partial",
    "usb_early_shutdown", "usb_early_gl",
    "usb_early_race", "usb_early_blocked", "usb_early_empty_menu", "usb_early_camera_menu",
    "usb_spontaneous_during_claim", "usb_spontaneous_during_yield",
    "usb_gap", "usb_gap_spontaneous", "usb_gap_repeat",
    "usb_gap_delayed_stop",
    "usb_gap_will",
    "usb_gap_timeout", "usb_gap_shutdown", "usb_gap_camera",
    "usb_gap_lent", "usb_gap_stable",
    "usb_gap_screen", "usb_gap_client", "usb_gap_settings", "usb_gap_told", "usb_gap_session",
    "usb_gap_owner_race", "usb_gap_no_key", "usb_gap_touch",
    "adapter_home", "adapter_camera", "adapter_camera_home", "adapter_return", "adapter_icon", "adapter_leave_quit", "adapter_leave_camera", "adapter_leave_ring", "adapter_late", "adapter_call", "allocations", "allocations8", "allocation_recovery",
    "autolaunch_late_grant", "autolaunch_late_swap", "autolaunch_lost_context",
    "autolaunch_geometry_churn",
    "autolaunch_retry", "autolaunch_reopen_after_did", "manual_full_retry",
    "autolaunch_silent_hide", "autolaunch_slow_transition", "autolaunch_slow_expand",
    "autolaunch", "autolaunch_full", "autolaunch_reopen", "autolaunch_expand", "autolaunch_timeout",
    "show", "loan", "collapse", "small", "menu", "jam", "silent", "nothing",
    "gone_full", "gone_often", "gone_refused", "stale", "other", "closed", "refused", "back", "busy", "leave", "own",
    "reconnect", "reconnect_adapter", "reconnect_lost", "reconnect_leaves", "reconnect_late", "reconnect_small", "reconnect_page", "reconnect_new_dipo", "reconnect_exception", "reconnect_crash", "reconnect_unplug", "reconnect_replug", "reconnect_camera", "reconnect_call", "reconnect_covered",
    "reconnect_in_a_call", "reconnect_closed", "reconnect_killed", "reconnect_restarted", "reconnect_unknown", "reconnect_state", "reconnect_button",
    "reconnect_silent", "reconnect_full", "reconnect_reopened", "reconnect_same_place", "reconnect_key", "reconnect_led", "reconnect_dipo",
    "sound_missed", "sound_answered", "sound_radio", "sound_other_waits", "sound_unplug", "sound_closed", "sound_refused", "sound_restart", "sound_new_dipo", "sound_update",
    "icon", "icon_address", "icon_twice", "icon_nothing", "icon_closed",
    "menu_passes", "menu_reversing", "menu_other_handler", "menu_other_end", "menu_other_button", "menu_other_view", "menu_other_page", "menu_other_says", "menu_other_first", "menu_other_piece", "menu_unseen",
    "menu_unread_page", "menu_unread_chart", "menu_unread_opens", "menu_unread_says", "menu_unread_number",
    "menu_2021", "menu_2021_reversing", "menu_2021_killed", "menu_2021_other_button", "menu_2021_other_page",
    "menu_lost_piece", "menu_lost_lead", "menu_no_room", "menu_no_mark", "menu_arrived", "menu_replaced", "menu_restart", "menu_killed", "menu_ends", "menu_breaks", "menu_late", "menu_starting", "menu_closing",
    "slow", "slow_off", "slow_car_first", "slow_not", "slow_nothing", "slow_kept", "slow_refused", "slow_locked", "slow_full", "slow_late", "slow_covered", "slow_menu_ends", "slow_closing", "menu_2021_slow",
    "touchorder",
    "touchhistory",
    "library",
    "pinch", "pinch_lift", "pinch_history", "pinch_edges", "pinch_after", "pinch_cover", "pinch_pulled", "pinch_fallback",
    "pinch_stock", "pinch_other", "pinch_no_write", "pinch_half",
    "setup_room", "setup_hook", "setup_left", "setup_never", "setup_relaunch", "pinch_exit", "pinch_replaced",
    "pinch_update_1_3_0", "pinch_update_1_4_0", "pinch_update_1_5_0_ended", "pinch_update_1_5_1", "pinch_update_1_5_1_ended", "pinch_update_1_7_1", "pinch_update_1_7_1_ended", "faster", "clock", "swipes", "broken", "early", "early_camera", "early_adapter", "early_rival", "early_other", "early_init", "early_killed", "layout", "home_waiting", "blocked", "badsize", "noivi", "noqml", "nogl", "nocommand", "noguard",
    "nosettings", "restorefail", "remove", "touchfail", "touchrestore", "handoff",
    "lostexit", "idleloss", "replaced", "exitwaiting", "exit_moments", "quietcamera", "unaccepted", "noshader",
    "pendinghome", "pendingexit", "pendingfactory", "pendingcamera", "pendinginput", "pendingtimeout",
    "pendingresetinputunplug", "pendingresetgap",
    "pendingresetunplug", "steadyreleased", "steadychanged",
    "pendingoverlap", "pendingexhausted", "steadyprevious",
    "unheard_home", "unheard_full", "unheard_zero", "unheard_first", "unheard_exit", "crossing_home", "crossing_full",
    "pendingprevious", "pendingecho", "pendingrace", "pendingqueue", "pendinggap",
    "cameratake", "cameragive", "homerace", "unplugthread", "abandoned", "slowexit",
    "call_left", "call_left_asked", "call_left_rival", "call_left_ended", "call_left_unknown", "call_slow",
    "steadypoll", "camerapollsize",
    "camerapollmedia",
    "guardretry", "cameratouch",
    "readidle", "readfinish", "readstatus", "readclientrace", "readthreadrace",
    "readsettingsrace", "readtoldrace", "readownerrace",
    "readnewclient", "readlateclient", "readcallrace", "readfinishverify",
    "readcamerasyncguard",
    "readcalltouch", "readcameraenable",
    "readinputenable", "readenable", "readrecoverenable",
    "readthreadplace", "readinputplace", "readownerenable",
    "inactivewait", "waitingpoll", "waitingconnect", "picturewait", "hiddenidle", "hiddenreplug",
    "livecheck", "readstill", "readresize", "readowner", "readsize", "readthread",
    "readcamera", "readtake", "readchanged", "readprocess", "readscreen", "readsession", "readverify",
    "popuprelease", "camerarelease", "pausedstop", "pendingpopup",
    "lingeringowner", "streamread", "statuswrite",
    "ownerstop", "ownerstopinput", "ownerstopscreen", "ownerstopread",
    "ownerstopcamera", "ownerstopcall", "ownerstoppopup",
    "latecamera", "latehome", "queuedcamera",
    "queuedhomereturn", "queuedaudioreturn",
    "cameragrant",
    "cameraunplug", "cameraagain",
    "cameraquick", "cameraread",
    "camerahome", "cameratwice", "camerasmall",
    "camerasilent", "cameraidle", "cameraearly", "launch_covered", "phone_left", "phone_left_slow", "phone_left_camera", "other_app", "left_unanswered_home", "home_in_pause", "black_page_stock", "black_page_other", "black_page_again",
    "camera_dismiss_adapter", "camera_dismiss_stock",
    "camera_hold_quit",
    "camera_hold_camera", "camera_hold_other",
    "camera_grant_ipc", "camera_grant_media",
    "camera_grant_session", "camera_grant_home",
    "camera_home_other", "camera_home_retry", "camera_home_twice",
    "camera_home_late", "camera_idle_launcher", "camera_idle_stock", "camera_idle_unknown",
    "camera_then_home", "camera_home_popup", "camera_home_linger", "camera_loan_flap", "camera_loan_unread", "camera_idle_watched",
    "camera_other_app", "camera_in_place", "camera_call",
    "camera_loan_exit_word", "camera_loan_exit_unread", "camera_loan_unplug", "camera_loan_unplug_home", "camera_loan_rival", "camera_loan_lost",
    "camera_loan_busy", "camera_loan_key", "camera_loan_start", "camera_loan_kept", "camera_loan_unplug_unread",
    "message_playing", "message_connecting", "message_waiting", "message_home", "message_left", "message_goes_on", "message_unplug", "message_ends",
    "camera_unheard", "camera_unheard_exit", "camera_replug_home", "camera_leftover", "camera_clock",
    "missingtouch",
    "touchread", "lostthread", "sessionread", "newinput",
    "unplugmidstop", "unplugmidgrant", "unplugcluster", "swapinputrect", "swapthreadrect",
    "unplugpending",
    "unplugstream", "unplugread", "unplugreplace", "unplugnewscreen", "unplugconnected",
    "framebounds", "frameresize", "frame_delay8", "frame_schedule",
    "submitstop", "submitresize", "submitstuck",
    "inputresize", "retrystop", "retryresize", "inputstuck",
    "decoderretry", "pictureretry", "eventretry", "workretry", "omxretry",
    "refill", "refillsplit", "refillbare", "refillids", "refillexhaust", "refillpermanent", "refillstop", "refillresize",
    "clusterrestoreonce", "clusterrestorefails",
    "cluster_fault", "cluster_fault_throw", "cluster_fault_idle", "cluster_fault_moments", "cluster_fault_exit",
    "cluster_fault_crash", "cluster_fault_crash_small", "cluster_fault_stuck",
    "map_source", "map_call", "map_unplug", "map_gone", "map_gone_unseen", "map_silent", "map_lost_junk", "map_lost_middle", "map_lost_deaf", "map_lost_camera", "map_lost_often", "map_overrun", "map_restart", "map_restart_killed", "map_restart_stale", "map_left_refused", "map_left_killed", "map_left_version", "map_left_unnoted", "map_left_foreign", "map_sockets", "map_tries", "map_drops", "map_slow", "map_late", "map_rests", "map_rests_deaf", "map_leftover", "map_update_1_4_0", "map_update_1_5_0", "map_early_crash", "map_early_crash_seen", "map_swapped", "map_display_late", "map_crash", "map_crash_twice", "map_key_mark", "map_absent", "map_early", "map_bar", "map_bar_restart", "map_adapter", "map_adapter_short", "map_adapter_shortmap", "map_library", "map_restore_retry", "map_allocation", "map_room", "map_room_ring", "map_room_last",
    "map_update_1_5_1", "map_update_1_7_1",
    "map_race", "map_cadence", "map_order", "map_load",
    "song", "song_street", "song_other_calls", "song_between", "song_unread", "song_directions", "song_map_gone", "song_unplug", "song_fault", "song_crash", "song_crash_asked",
    "song_killed", "song_killed_asked", "song_killed_restart", "song_killed_directions", "song_held",
    "song_other_table", "song_other_draw", "song_other_code", "song_busy", "song_locked", "song_no_answer", "song_late_answer", "song_new_dipo", "song_titles",
    "song_followed", "song_back", "song_just_before", "song_held_asked", "song_first", "song_first_street", "song_odd", "song_state_2", "song_state_3", "song_slow", "song_taken", "song_late_gone", "song_exit_asked", "song_killed_way", "song_five",
    "slowdecoder", "decodertimeout",
    "autolaunch_direct_hide",
    "starttimeout", "bufferfail", "handlefail", "deinitfail", "reopen", "redraw",
    "memory", "clusterbounds", "clusterbadquery",
    "cluster", "cluster8", "factory_repair_late", "factory_repair_dtd",
    "clusterrepair_mixed", "clusterrepair_failed", "clusterrepair_limit", "clusterrepair_held", "clusterhandoff", "clusterheld",
    "backlog", "backlog_wrap", "backlog_nokey", "backlog_boundary", "backlog_adapter",
    "backlog_splitcfg_short", "backlog_recovery_trim",
    "splitcfg_reopen", "splitcfg_prefix", "backlog_repeated_sps",
    "backlog_splitcfg_multi_idr", "backlog_inline_cfg_trim", "backlog_configured_idrs", "backlog_slow_copy",
    "clusterunknown", "clusterdtdretry", "clusterdtdlimit",
    "slowrelease", "restore_tile", "restore_camera", "lateuiimport", "fastersteady", "es2", "renderloop_absent",
    "guardstock", "guardunknown", "guardshort",
    "guardoversize", "guardedge", "guard364", "guard368",
    "guardspslimit", "guardbadlimit", "guardnulshort",
    "guardoverlimit", "guardtailwrap", "guardbadannex",
    "popupshort", "popupwrap", "popupstop", "popupcamera", "popupunplug", "popupguard",
    "popupunread",
    "glcamera",
    "glfirstloss", "glrevalidate", "glreclaim", "usb_firstdraw", "glqueryloss",
    "glvertices", "glwarmup_full", "glwarmup_retry", "glwarmup_loss", "glwarmup_home",
    "reorder_off", "reorder_open_fail", "reorder_stall_fallback", "reorder_unsupported",
    "reorder_partial", "reorder_partial_stuck",
    "unsorted_input_error", "reorder_short_output", "reorder_offset_output",
    "late_unsorted_executing", "config_only", "home_during_open_retry", "short_unsorted_stream",
    "wrongplaces", "rival_mutex", "rival_process",
    "loss_drain", "loss_drain_failed", "rival_camera", "rival_popup", "rival_cluster", "rival_cluster_stuck",
    "rival_late_grant", "rival_idle_camera", "rival_idle_restart", "rival_used_restart",
    "rival_poll_read", "rival_stop_read", "rival_changed_pid", "rival_changed_input",
    "first_poll_loss", "rival_lookup", "rival_gone", "rival_asked", "rival_activation", "rival_claim", "rival_live", "rival_restore",
    "connecting3", "sametime",
    "wordzero", "wordnonzero", "wordunchanged", "wordhome",
    "calltooff", "calltocamera",
    "rival_reply", "rival_reply_pid", "rival_reply_session",
    "claimreadlost", "claimreadowner",
    "ownerbounce", "claimbounce", "claimmedia", "callloan", "wordupdate", "wordstale", "callclaim", "ownerreturn",
]

DIRECT_STORIES = [
    "direct", "direct_few_bufs", "direct_open_fail",
    "direct_small",
    "direct_no_sampler", "direct_no_finish", "direct_no_display", "direct_display_loss", "direct_context",
    "direct_hidden", "direct_hidden_stalled", "direct_delayed_return",
    "direct_stuck_return", "direct_delayed_swap", "direct_waited_for",
    "direct_first_sync_failure", "direct_wait_failure",
    "direct_destroy_sync_once", "direct_destroy_sync_stuck",
    "direct_sync_failure", "direct_delayed_release",
    "direct_first_loss", "direct_draw_loss", "direct_partial", "direct_partial_no_reorder",
    "direct_draw_failure", "direct_draw_host_error", "direct_no_egl", "direct_no_destroy", "direct_no_preservation",
    "direct_alloc_idle", "direct_alloc_pending", "direct_destroy_failure", "direct_teardown_host_error",
    "direct_import_failure",
]

STORIES.extend(DIRECT_STORIES)

MISSING_RENDERER = {
    "direct_no_sampler": "glBindSampler", "direct_no_finish": "glFinish", "direct_no_destroy": "eglDestroyImageKHR",
}

INTERNAL_STORIES = {"speed", "speed8", "meter", "reconnect_meter", "camera_meter"}

if len(sys.argv) < 2 or (sys.argv[1] not in STORIES and sys.argv[1] not in INTERNAL_STORIES):
    with ThreadPoolExecutor(min(len(STORIES), os.cpu_count() or 1)) as pool:
        flags = sys.argv[1:]
        done = list(pool.map(lambda s: subprocess.run([sys.executable, __file__, s] + flags, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT), STORIES))
    print("".join(d.stdout for d in done), end="")
    sys.exit("FAILED" if any(d.returncode for d in done) else 0)

from unicorn import Uc, UcError, UC_ARCH_ARM, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_WRITE, UC_MODE_THUMB, UC_PROT_ALL, UC_PROT_NONE
from unicorn.arm_const import *

STORY, VERBOSE = sys.argv[1], "-v" in sys.argv
PKG = str(OUT / "pkg")
UNIT = os.environ.get("ONLYCARPLAY_TEST_UNIT") or str(OUT / "test" / sys.argv[1])
HOME = "\\HDD3\\Qt\\0x000000E5\\"
EXE = "OnlyCarPlay.exe"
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

image = bytes(uc.mem_read(base, struct.unpack_from("<I", exe, opt + 56)[0]))
now, stop, in_call, ended = 1000.0, None, 0, None
gui, threads, current, stacks, born, pending = None, [], None, list(range(32)), [], []


class Thread:
    def __init__(self, fn, args, name):
        self.name, self.wake, self.on, self.then, self.waits_for = name, now, None, None, None
        self.observe_reads, self.handle, self.foreign, self.wakes = None, 0, False, 0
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


def protect_app(allowed):
    uc.mem_protect(base, (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF, allowed)


def run(t, result=None):
    global current, stop
    work["wakes"] += not t.foreign
    t.wakes += 1
    if work_profile and not t.foreign:
        work_profile.wakes[t] += 1
    current, stop = t, None
    uc.context_restore(t.ctx)
    if result is not None:
        uc.reg_write(R[0], result & 0xFFFFFFFF)
    if t.observe_reads:
        image_size = struct.unpack_from("<I", exe, opt + 56)[0]
        hook = uc.hook_add(UC_HOOK_MEM_READ, t.observe_reads, begin=base, end=base + image_size - 1)
        uc.ctl_flush_tb()
    if t.foreign:
        protect_app(UC_PROT_NONE)
        Sound.code(True)
    try:
        uc.emu_start(t.pc, BACK)
    except UcError as e:
        print("CRASH in", t.name, e, "pc %x lr %x sp %x" % tuple(uc.reg_read(r) for r in (UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP)))
        raise
    finally:
        if t.foreign:
            protect_app(UC_PROT_ALL)
            Sound.code(False)
        if t.observe_reads:
            uc.hook_del(hook)
            uc.ctl_flush_tb()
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
        events[t.handle] = True
        return "ended"
    t.pc = uc.reg_read(UC_ARM_REG_PC) | 1 if stop == "Retry" else uc.reg_read(UC_ARM_REG_LR)
    t.ctx = uc.context_save()
    if stop != "Wait":
        t.waits_for = None
    return stop


def resume(t):
    then, t.on, t.then = t.then, None, None
    return run(t, then() if then else None)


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
owned_mutexes, views = {}, []
owner_handoffs = []
process_scans = []
work = dict.fromkeys(("wakes", "calls", "gl", "copied", "looks", "redraws", "code"), 0)
work_profile = WorkProfile(uc.mem_read) if STORY in ("speed", "speed8") else None
trace_timing = STORY in ("speed", "speed8", "frame_delay8")
track_frames = trace_timing or STORY in ("frame_schedule", "backlog", "backlog_wrap", "backlog_splitcfg_short", "backlog_nokey")
outputs, renders, flips = [], [], []
frame_trace = FrameTrace()
frame_trace.unit = 0x84C1
guard_works = [False]
thread_fails = [1, 2, 3] if STORY in ("boot_worker_failed", "boot_touch_failed") else []
guard_fails = [1 if STORY == "guardretry" else 0]
camera_on_read = [False]
exiting, exit_state = 0, {}
activations = []
shows = []
qt_env, render_loops = {}, []
did_reports = []
layout_events = []
touch_import_available = STORY != "missingtouch"
props, links, timers, drawn, updates, tiles = {}, {}, {}, {}, 0, []
layout = (0, 0, 0, 0, 0, 0, 0)
cluster_kind_reads = []
running = ["DIMManager.exe", "QtArbiter.exe", "DiPO.exe", EXE, "HMIManager.exe"]
ENDED = "a DiPO.exe that has ended"
MAY_WRITE = re.compile(
    r"\\HDD3\\Qt\\0x000000E5\\data(?:\\(?:start-try|surface|plane\.(?:try|own|fix)|map\.(?:try|key|off)|reconnect\.try|menu\.try|slow-camera|song\.own))?",
    re.I,
)


class Graphics:
    failed_query = None
    sampler = 0


class Direct:
    no_display = STORY == "direct_no_display"
    next_id, next_tex, next_img, next_sync = 5, 11, 0xE6000001, 0xE7000001
    cur_prog = 0
    uniforms = {}
    caps = set()
    images, textures, syncs = {}, {}, {}
    seen, direct_draws, memcpy_after_direct = [], 0, 0
    overwrite_errors = []
    pending_gpu = {}
    last_drawn_addr = None
    in_render = False
    return_delay, returning = 0, None
    gpu_delay = 80
    withhold_swaps = 0
    delay_render_until = 0
    callback_delay = .03
    imports = destroys = finishes = swap_seq = 0
    import_failure = False
    few_bufs = STORY == "direct_few_bufs"
    sync_failure = STORY == "direct_first_sync_failure"
    wait_failure = STORY == "direct_wait_failure"
    destroy_sync_failures = {"direct_destroy_sync_once": 1, "direct_destroy_sync_stuck": -1}.get(STORY, 0)
    draw_failure = False
    gl_error = link_error = draw_errors = rejected_imports = context_losses = longest_wait = 0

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
        for addr, (deadline, retire_swap) in cls.syncs[handle][1].items():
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


class Cluster:
    CARS = (0x81000000, 0x81200000)
    regs = {0x1B6: CARS[0], 0x1B7: CARS[1], 0x27D: 0x20}
    kind = 1 if STORY in ("cluster8", "speed8", "frame_delay8") else 2
    surfaces, buffers, reserved, writes, next_phys = {}, {}, set(), [], 0x82000000
    try_writes = surface_opens = 0
    opened_dtd = False
    dtd_opens, dtd_open_failures = 0, 0
    fail_second_pixmap = False
    restore_failures = 0
    allocations = {}
    pause_flip = False
    paused = False
    delays, flips = [], []
    @classmethod
    def active(cls):
        return cls.regs[0x1B6] in cls.buffers and cls.regs[0x1B6] == cls.regs[0x1B7]

    @classmethod
    def restored(cls):
        return (cls.regs[0x1B6], cls.regs[0x1B7]) == cls.CARS and not cls.reserved


class Arbiter:
    there = STORY.startswith("reopen_")
    hangs, refuses = STORY == "reopen_hangs", STORY == "reopen_refused"
    names, closed, opened, kept = {}, [], [], False


class Decoder:
    submitted_at = []
    notifications = 0
    comp, cb, state, ports, buffers, inputs, free_out, given, made, freed, delay, deaf, ready = 0, 0, 1, {}, {0: [], 1: []}, [], [], [], 0, 0, 0, False, 0
    use = ""
    failing = {"decoderretry": "decoder", "pictureretry": "pictures", "eventretry": "first event",
               "workretry": "work event", "omxretry": "handle", "bufferfail": "free",
               "handlefail": "release", "deinitfail": "deinit", "allocation_recovery": "ring event"}.get(STORY)
    starts = {"decoder": 0, "pictures": 0}
    submit = preempt = None
    copy_ms = 0
    event_count = 0
    transition_delay = 0
    refill = None
    burst = []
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
if STORY.startswith("allocation") or STORY in ("backlog_boundary", "frame_delay8"):
    from allocation_profile import AllocationProfile
    profile = AllocationProfile()

gl_calls = [] if STORY.startswith("glwarmup") or STORY in (
    "glcamera", "glqueryloss", "es2", "glvertices", "direct_context", "direct_first_loss"
) else None


def on_call(_uc, at, _size, _):
    global updates, last_error
    n = names[(at - STUBS) // 4]
    if gl_calls is not None and n.startswith("gl"):
        gl_calls.append(n)
    r = 0
    if n not in ("EnterCriticalSection", "LeaveCriticalSection"):
        work["calls"] += 1
    if work_profile:
        work_profile.calls[current, n] += 1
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
    elif n == "GetTickCount":
        if Map.slowed is not None and Map.slowed is current:
            Map.slowed = None
            return pause("the map's decoder is slow", now + Map.slow, then=lambda: int(now) & 0xFFFFFFFF)
        r = int(now) & (0xFFFFFFFE if STORY.endswith("_even_tick") else 0xFFFFFFFF)
    elif n == "LocalAlloc":
        r = 0 if profile and profile.reject_local(arg(1)) else alloc(arg(1))
    elif n == "LocalFree":
        spare.setdefault(sizes.pop(arg(0)), []).append(arg(0))
    elif n == "memcpy":
        dst, src, count = arg(0), arg(1), arg(2)
        work["copied"] += count
        if work_profile:
            work_profile.copies[current, "system", uc.reg_read(UC_ARM_REG_LR), count] += 1
        if Decoder.copy_ms and any(u32(b + 8) == dst for b in Decoder.buffers[0]):
            return pause("slow copy", now + Decoder.copy_ms, then=lambda: uc.mem_write(dst, bytes(uc.mem_read(src, count))) or dst)
        uc.mem_write(dst, bytes(uc.mem_read(src, count)))
        if Direct.direct_draws > 0 and count == 748:
            Direct.memcpy_after_direct += 1
        return
    elif n == "Sleep":
        return pause("Sleep", now + max(1, arg(0)))
    elif n == "CreateEventW":
        fail = bool(arg(3)) and wstr(arg(3)) == "DIPOQUEUEEVENT" and Decoder.fail_once("ring event")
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
        if files[arg(0)] == Drive.BELL:
            assert Drive.LOCK not in held
            soon_done.append((now + 2, Drive.serve))
        if files[arg(0)] in Dim.BELLS:
            Dim.touched += 1
            Dim.rung(files[arg(0)])
    elif n in ("CreateProcessW", "TerminateProcess"):
        raise AssertionError("unexpected process control")
    elif n == "WaitForSingleObject":
        e, ms = arg(0), arg(1)
        if files[e] in ("HMIManager.exe", Menu.ENDED):
            return pause("Wait", NEVER if ms == 0xFFFFFFFF else now + ms, lambda: files[e] == Menu.ENDED, lambda: 0 if files[e] == Menu.ENDED else 258)
        if files[e] in ("DiPO.exe", ENDED):
            assert not ms
            uc.reg_write(R[0], 0 if files[e] == ENDED else 258)
            return
        if STORY == "pendingqueue" and files[e] == "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_07" and Car.stream and Car.says == [3]:
            Car.put(0xD0390, 3)
        if files[e] == "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_07" and Car.locked:
            def ours():
                held.append(files[e])
                return 0x80 if STORY == "abandoned" else 0
            return pause("Wait", now + ms, lambda: not Car.locked, lambda: 258 if Car.locked else ours())
        Dim.touched += files[e] == Dim.LOCK
        if files[e] == Dim.LOCK and Dim.comes_between:
            Dim.comes_between, comes = None, Dim.comes_between
            comes()
        if files[e] == Dim.LOCK and Dim.locked:
            Dim.refused.append(now)
            return pause("Wait", now + ms, then=lambda: 258)
        if files[e] == Drive.LOCK and Drive.locked:
            Drive.refused.append((now, ms))
            return pause("Wait", now + ms, then=lambda: 258)
        if files[e][:5] == "mutex":
            held.append(files[e])
            uc.reg_write(R[0], 0x80 if STORY == "abandoned" else 0)
            return

        def end():
            if events.get(e):
                events[e] = False
                return 0
            return 258
        if STORY in ("inactivewait", "picturewait") and current is Car.poll_worker:
            Car.worker_waits.append((now, ms, e))
        current.waits_for = files[e]
        return pause("Wait", NEVER if ms == 0xFFFFFFFF else now + ms, lambda: events.get(e), end)
    elif n == "GetLastError":
        r = last_error
    elif n == "SetLastError":
        last_error = arg(0)
    elif n == "GetModuleFileNameW":
        wput(arg(1), HOME + "app\\" + EXE)
        r = len(HOME) + 4 + len(EXE)
    elif n == "CreateFileMappingW":
        r = handle(wstr(arg(5)))
        last_error = 183 if files[r] in Car.shared else 0
    elif n == "MapViewOfFile":
        r = Car.shared[files[arg(0)]]
        views.append(r)
        if STORY == "usb_early_race" and files[arg(0)] == "DIPOQUEUEMEM":
            Car.opening_ring = True
            return pause("ring preparation", now + 100, then=lambda: r)
    elif n == "UnmapViewOfFile":
        views.remove(arg(0))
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
                if w and name.endswith("plane.try"):
                    Cluster.try_writes += 1
                if STORY.startswith("resumed_read_only") and name.endswith("start-try") or STORY == "menu_no_mark" and name.endswith("menu.try") or STORY == "slow_refused" and name.endswith("slow-camera"):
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
            if reg == 0x1B6 and Cluster.flips and Cluster.delays:
                delay = Cluster.delays.pop(0)
                if delay:
                    return pause("cluster work", now + delay, then=lambda: 1)
            r = 1
        elif code == 0x80000008:
            assert u32(arg(2)) == 2
            r1, v1, r2, v2 = u32(arg(2) + 4), u32(arg(2) + 8), u32(arg(2) + 16), u32(arg(2) + 20)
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
                    Map.drawn.append(Library.given - 1)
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
                    blk_n = addr - base_a + 640 * 480 * 4 - (STORY == "map_adapter_shortmap")
                    if STORY == "clusterbadquery":
                        r = 0
                        break
                    protect |= 0x200
                w32(out, base_a, base_a, 0x04, blk_n, 0x1000, protect, kind)
                break
    elif n == "ReadFile":
        d = files[arg(0)].read(arg(2))
        uc.mem_write(arg(1), d)
        w32(arg(3), len(d))
        r = 1
    elif n == "WriteFile":
        data = bytes(uc.mem_read(arg(1), arg(2)))
        if STORY == "reopen_full_disk" and files[arg(0)].name.endswith("start-try"):
            data = b""
        files[arg(0)].write(data)
        w32(arg(3), len(data))
        r = 1
    elif n == "GetFileSize":
        f = files[arg(0)]
        if f.writable():
            f.flush()
        r = os.fstat(f.fileno()).st_size
    elif n == "FlushFileBuffers":
        files[arg(0)].flush()
        r = 1
    elif n in ("CloseHandle", "CloseToolhelp32Snapshot"):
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
    elif n in ("DeleteFileW", "CreateDirectoryW"):
        p = changes(wstr(arg(0)))
        try:
            os.remove(p) if n[0] == "D" else os.mkdir(p)
            r = 1
        except OSError:
            pass
    elif n == "GetFileAttributesW":
        p = real(wstr(arg(0)))
        r = 0xFFFFFFFF if not os.path.exists(p) else 0x10 if os.path.isdir(p) else 0x80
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
        if thread_fails and arg(1) == {"boot_worker_failed": 128 * 1024}.get(STORY, 0):
            thread_fails.pop()
        elif STORY == "noguard" and not guard_works[0] and "DIPOQUEUEMEM" in files.values():
            pass
        elif guard_fails[0] and "DIPOQUEUEMEM" in files.values():
            guard_fails[0] -= 1
        elif worker and Decoder.fail_once(worker):
            pass
        else:
            if worker:
                Decoder.starts[worker] += 1
            r = handle("thread")
            events[r] = False
            born.append((arg(2), arg(3), r))
            arg(5) and w32(arg(5), 0x500)
    elif n == "AddVectoredExceptionHandler":
        Car.on_fault = arg(1)
        r = 1
    elif n == "CeSetThreadPriority":
        r = 1
    elif n == "LoadLibraryW":
        dll = wstr(arg(0))
        allowed_dlls = ("coredll.dll", "toolhelp.dll", "ipilib.dll", "iviextension.dll", "libglesv2.dll", "libegl.dll", "libomxr_core.dll", "nstandardlib.dll", "graphicslib.dll", "appsettinglib.dll", "ws2.dll", "qt5core.dll")
        assert dll.lower() in allowed_dlls, dll
        if not (STORY == "noivi" and dll == "IVIExtension.dll" or STORY == "nogl" and dll == "libGLESv2.dll"
                or STORY == "direct_no_egl" and dll.lower() == "libegl.dll"):
            r = handle(dll)
    elif n == "GetProcAddressW":
        symbol = wstr(arg(1))
        if symbol == "glBindSampler":
            r = 0
        elif symbol == MISSING_RENDERER.get(STORY) or "IPI_QtArbiter" in symbol and not Arbiter.there or STORY == "renderloop_absent" and symbol.startswith("?qputenv@"):
            r = 0
        elif touch_import_available or not symbol.startswith("?NotifyTouchEvent"):
            r = stub(symbol)
        if STORY == "rival_lookup" and symbol == "SetLastError":
            r = 0
    elif n == "?Open@NPrimarySurface@@QAAHHH@Z":
        Cluster.surface_opens += 1
        w32(arg(0) + 8, 2)
        w32(arg(0) + 32, Cluster.CARS[0], Cluster.CARS[1])
        r = 1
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
        if STORY == "clusterbounds":
            base_a = alloc(size + 48)
            buf = (base_a + 31) & ~15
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
            w32(a + 8, {"DIMManager.exe": Dim.ID, "HMIManager.exe": Menu.ID}.get(have[i][1], 0x100 + have[i][0]))
            wput(a + 36, have[i][1])
    elif n == "OpenProcess" and arg(2) == Dim.ID:
        r = handle("DIMManager.exe")
    elif n == "ReadProcessMemory" and files.get(arg(0)) == "DIMManager.exe":
        uc.mem_write(arg(2), Dim.read(arg(1), arg(3)))
        w32(arg(4), arg(3))
        r = 1
    elif n == "OpenProcess" and arg(2) == Menu.ID:
        r = handle("HMIManager.exe")
    elif n in ("ReadProcessMemory", "WriteProcessMemory") and files.get(arg(0)) in ("HMIManager.exe", Menu.ENDED):
        r = files[arg(0)] != Menu.ENDED and Menu.reached(n[0] == "W", arg(1), arg(2), arg(3))
        w32(arg(4), arg(3) * r)
    elif n in ("VirtualAllocEx", "FlushInstructionCache") and files.get(arg(0)) in ("HMIManager.exe", Menu.ENDED):
        r = Menu.allocate(arg(2), arg(3), arg(4)) if n[0] == "V" else Menu.flushed.append((arg(1), arg(2))) or 1
    elif n in Menu.CALLS:
        r = Menu.CALLS[n]()
    elif n == "OpenProcess":
        assert arg(2) == Car.ID
        r = 0 if STORY == "closed" else handle("DiPO.exe")
        last_error = 5
    elif n in ("ReadProcessMemory", "WriteProcessMemory") and files.get(arg(0)) == ENDED:
        last_error = 6
    elif n == "ReadProcessMemory" and arg(0) == Library.SELF:
        data = Library.look(arg(1), arg(3))
        if data is not None:
            uc.mem_write(arg(2), data)
            r = 1
    elif n == "WriteProcessMemory" and arg(0) == Library.SELF:
        assert (arg(1), arg(3)) == (Car.CLIENT + 0x160, 16), "the injected code writes to %x" % arg(1)
        Car.mem[arg(1):arg(1) + 16] = uc.mem_read(arg(2), 16)
        r = 1
    elif n in Library.CALLS:
        r = Library.CALLS[n]()
        if r is None:
            return
    elif n == "ReadProcessMemory" and Library.LIB <= arg(1):
        work["looks"] += 1
        assert files[arg(0)] == "DiPO.exe"
        if Car.lives and Library.there and arg(1) + arg(3) <= Library.END and not (Library.hides and Library.hides(arg(1))):
            uc.mem_write(arg(2), bytes(uc.mem_read(arg(1), arg(3))))
            if arg(3) > 64 and arg(1) >= Library.ROOM + 0x10000:
                Map.reads += 1
                Map.slowed = current if Map.slow else None
            w32(arg(4), arg(3))
            r = 1
    elif n == "WriteProcessMemory" and Library.LIB <= arg(1):
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        assert Library.may_write(a, size), "it writes to %x, %d bytes" % (a, size)
        if Car.lives and STORY != "refused" and not (Library.refuses and Library.refuses(a)):
            uc.mem_write(a, bytes(uc.mem_read(arg(2), size)))
            w32(arg(4), size)
            r = 1
    elif n == "ReadProcessMemory":
        work["looks"] += 1
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        if STORY in ("inactivewait", "picturewait") and a == 0xD038C:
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
            Car.word_handoff = False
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
        if a == Car.blocked_read and Car.failed_reads:
            Car.failed_reads -= 1
            if STORY == "readcamera":
                Car.said(0)
            elif STORY == "readtake":
                Car.car_takes(0)
            elif STORY == "readscreen":
                Car.moves(0xD03A8)
            elif STORY == "readsession":
                Car.put(0xD0390, 3)
            elif STORY == "readchanged":
                Car.put(Car.CLIENT + 0x160, 999, 888)
            elif STORY == "readprocess":
                Car.ends()
                Car.starts()
        elif Car.lives and Car.LOW <= a and a + size <= Car.HIGH:
            uc.mem_write(arg(2), bytes(Car.mem[a:a + size]))
            w32(arg(4), size)
            r = 1
    elif n == "WriteProcessMemory":
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        assert a >= 0xC0000 or a == Car.KEY_PTR, "it writes into the code: %x" % a
        if Car.lives and STORY != "refused" and a != Car.blocked_write:
            if Car.camera_on_status_restore and a == 0xC2ADC and size == 4 and u32(arg(2)) == 6:
                Car.camera_on_status_restore = False
                Car.said(1 if STORY == "callclaim" else 0)
            if STORY == "claimbounce" and a == 0xC2ADC and size == 4 and u32(arg(2)) == 0:
                Car.said(3)
            Car.mem[a:a + size] = uc.mem_read(arg(2), size)
            if a == Sound.SLOT:
                assert size == 4 and Library.ROOM <= u32(arg(2)) < Library.END
            else:
                Car.written.append((a, size))
            if STORY == "readverify" and a == Car.THREAD + 0xF0:
                Car.blocked_read, Car.failed_reads = a, 1
            w32(arg(4), size)
            r = 1
    elif n == "?NotifyTouchEvent@IPI_DiPO@@SA?AW4IPI_RESULT@@EPAKK@Z":
        assert Car.interface, "IPILib without its object"
        assert arg(0) == 1, "only single-finger touches should be sent"
        Car.name_finger(arg(0), u32(arg(1)), arg(2))
    elif n == "??1NString@@UAA@XZ":
        del Arbiter.names[arg(0)]
    elif n.startswith("?PostChartEventInt@UI_ServiceUtility@"):
        assert current.foreign, "only DiPO.exe tells the car's menu"
        Library.posts.append((Arbiter.names[arg(0) + 8], Arbiter.names[arg(1)], arg(2), arg(3)))
        soon_done.append((now + 5, lambda number=arg(2): Menu.camera_says(number)))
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
        if STORY in ("guardspslimit", "frame_delay8"):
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
    elif n.startswith("?setSamples@"):
        props["samples"] = arg(1)
    elif n.startswith("?rootObject"):
        r = 0 if STORY == "noqml" else 0x7000F000
    elif n.startswith("?connect@"):
        signal = cstr(arg(2))[1:]
        ok = not (STORY == "nocommand" and signal == "touched(int)")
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
        Decoder.notifications += 1
        soon_done.append((now + Direct.callback_delay, lambda: emit("frameReady()")))
    elif n.startswith("?show@QWindow"):
        shows.append(now)
    elif n.startswith("?requestActivate@QWindow"):
        activations.append(now)
    elif n == "?hide@QWindow@@QAAXXZ":
        layout_events.append("hide")
        if STORY not in ("direct_hidden", "direct_hidden_stalled") and "sceneGraphInvalidated()" in links:
            soon_done.append((now + .03, lambda: emit("sceneGraphInvalidated()")))
    elif n.startswith("?reportDidSetWidgetStateCompleted"):
        layout_events.append("did")
        did_reports.append(now)
    elif n.startswith("?requestFullScreenView"):
        layout_events.append("request")
        requests.append(now)
        marked.append(start_mark())
    elif n.startswith("?update@"):
        updates += 1
        work["redraws"] += 1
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
    elif n.startswith("??0QGuiApplication@") and Car.delay_qt:
        return pause("qt", NEVER)
    elif n == "?qputenv@@YA_NPBDABVQByteArray@@@Z":
        value = u32(arg(1))
        qt_env[cstr(arg(0))] = bytes(uc.mem_read(value + i32(value + 12), u32(value + 4) + 1))
        r = 1
    elif n == "??0NString@@QAA@PB_W@Z":
        Arbiter.names[arg(0)] = wstr(arg(1))
        r = arg(0)
    elif n.startswith("?RequestDeactivateQtApplication@"):
        assert Arbiter.names.pop(arg(0)) == "0x000000E5"
        Arbiter.closed.append(now)
        if Arbiter.hangs:
            return pause("QtArbiter", NEVER)
        r = int(Arbiter.refuses)
        if not r:
            soon_done.append((now + 300, host_quit))
    elif n.startswith("?RequestActivateQtApplication@"):
        assert Arbiter.names.pop(arg(0)) == "0x000000E5" and not arg(1)
        Arbiter.opened.append(now)
        Arbiter.kept = len(Arbiter.closed) == len(Arbiter.opened)
    elif n.startswith("??0"):
        if n.startswith("??0QQuickView@"):
            render_loops.append(qt_env.get("QSG_RENDER_LOOP"))
        r = arg(0)
    elif n == "eglGetCurrentContext":
        assert Direct.in_render
        r = 0xE620
    elif n == "glGetString":
        assert Direct.in_render and arg(0) == 0x1F02
        r = alloc(32)
        uc.mem_write(r, b"OpenGL ES 2.0\0" if STORY == "es2" else b"OpenGL ES 3.0\0")
    elif n in ("glGetShaderiv", "glGetProgramiv"):
        w32(arg(2), int(STORY != "noshader"))
    elif n == "glGetIntegerv" and arg(0) == Graphics.failed_query:
        Direct.gl_error = 0x507
        Graphics.failed_query = None
    elif n == "glGetIntegerv":
        w32(arg(1), *{
            0x8919: (Graphics.sampler,),
            0x0BA2: drawn.get("last", (0, 0, 768, 1024)),
            0x8B8D: (Direct.cur_prog,),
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
    elif n == "glCreateShader" or n == "glCreateProgram":
        r = Direct.next_id
        Direct.next_id += 1
    elif n == "glShaderSource":
        src = cstr(u32(arg(2)))
        assert src.startswith("#version 300 es\n")
        assert "gl_VertexID" in src or src.count("texelFetch(") == src.count(".bgra;") == 2 and "ivec2(gl_FragCoord.xy)" in src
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
            info = Direct.textures.pop(u32(arg(1) + 4 * i), None)
            if info:
                assert Direct.in_render and not Direct.is_gpu_pending(info[0])
    elif n == "glFinish":
        assert Direct.in_render
        Direct.finishes += 1
        Direct.pending_gpu.clear()
    elif n == "eglGetCurrentDisplay":
        assert Direct.in_render
        r = 0 if Direct.no_display else 0xE610
    elif n == "eglGetProcAddress":
        name = cstr(arg(0))
        if name != MISSING_RENDERER.get(STORY):
            r = stub(name)
    elif n == "eglCreateSyncKHR":
        r = 0 if Direct.sync_failure and Direct.images else Direct.create_sync(arg(0))
    elif n == "eglClientWaitSyncKHR":
        assert arg(0) == 0xE610 and arg(1) in Direct.syncs
        Direct.longest_wait = max(Direct.longest_wait, arg(3) | arg(4) << 32)
        r = 0 if Direct.wait_failure else (0x30F6 if Direct.is_sync_signaled(arg(1)) and (arg(3) or STORY != "direct_waited_for") else 0x30F5)
    elif n == "eglDestroySyncKHR":
        assert arg(0) == 0xE610 and arg(1) in Direct.syncs
        if Direct.destroy_sync_failures:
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
        if Direct.link_error:
            Direct.gl_error, Direct.link_error = Direct.link_error, 0
        if STORY == "direct_first_loss" and Car.phone() and not Direct.context_losses:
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
    elif n == "glViewport":
        drawn["last"] = tuple(arg(i) for i in range(4))
    elif n == "glDrawArrays":
        assert (arg(0), arg(1), arg(2)) == (4, 0, 3)
        texture = frame_trace.sampled()
        assert not Direct.caps and texture == drawn["bind"] and not Graphics.sampler
        if Direct.draw_failure and texture in Direct.textures:
            Direct.pending_gpu[Direct.textures[texture][0]] = (now + 80, None)
            Direct.gl_error = 0x0505
            Direct.draw_errors += 1
        else:
            drawn["at"] = drawn["last"]
            drawn["n"] = drawn.get("n", 0) + 1
            drawn["when"] = now
            addr, pitch, total = Direct.textures[texture]
            x, y, width, height = drawn["at"]
            assert Direct.uniforms[Direct.cur_prog] == (x, y + height - 1, width, height)
            assert width <= pitch and height <= total * 2 // 3
            Direct.pending_gpu[addr] = (now + Direct.gpu_delay, Direct.swap_seq + 2)
            Direct.last_drawn_addr = addr
            Direct.direct_draws += 1
            Direct.seen.append(addr)
            if STORY == "direct_draw_loss":
                Direct.gl_error, Direct.pending_gpu[addr] = 0x0507, (NEVER, None)
            if track_frames:
                seq = struct.unpack_from("<I", uc.mem_read(addr, 8), 4)[0]
                if trace_timing:
                    renders.append((seq, now))
                elif seq is not None and seq < len(Car.sent_at):
                    drawn.setdefault("ages", []).append((now, seq, now - Car.sent_at[seq]))
    if profile:
        profile.record(n, r, arg, u32)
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
    SUM = 0x4971FD1F
    KEY_PTR = 0xBF138
    AWAY = 0xC2AD8
    STATUS = 0xC2ADC
    CLIENT_PTR = 0xD038C
    SESSION = 0xD0390
    ASK_KIND = 0xD0398
    SCREEN_PTR = 0xD03A8
    INPUT_PTR = 0xD03AC
    ASK = 0xD03B9
    ASK_NOT = 0xD03BC
    STREAM = 0xD03ED
    menu_on_return = None
    correction_read = False
    correction_transition = None
    word_handoff = False
    camera_on_echo = False
    camera_on_status_restore = False
    on_read = None
    LOW, HIGH, ID, RING = 0x10000, 0x300000, 0x102, 0x70800
    CLIENT, SCREEN, INPUT, THREAD, LIST, TOLD = 0x200000, 0x201000, 0x202000, 0x203000, 0x204000, 0x205000
    UNIT, OURS = (748, 480, 134, 86, 8, 60), (748, 856, 134, 153, 8, 60)
    mem, lives, written, says, asked_menu, asked_phone, fingers, sent, sent_at, lost = bytearray(HIGH), True, [], [], [], [], [], [], [], 0
    wrapped_key = key_next = False
    signalled, woken, locked, waits, todo, busy, slow = False, False, False, False, [], 0, 0
    answers, plays, phone_sends, stream, size, touches = True, True, True, False, None, []
    release_delay = 0
    grant_delay = 300
    load_delay, turn = 0, None
    first_burst = 0
    kept, heavy = 0, 1
    picture_delay = 200
    interface, event_set, player, played = 0, False, "none", 0
    shared = {"UI_FUNCDB_SHAREDINFO_MEMORY": SHARED, "UI_FUNCDB_QUEUE_FUNCTION_07": SHARED + 0x8000, "DIPOQUEUEMEM": SHARED + 0x20000,
              "UI_FUNCDB_QUEUE_FUNCTION_14": SHARED + 0x98000, "UI_FUNCDB_QUEUE_EVENT": SHARED + 0xB0000}
    LISTED, QUEUE, DATA = SHARED + 4, SHARED + 0x8000, SHARED + 0x20000
    normalized = []
    at, keeps_passed = {}, False

    def get(a): return struct.unpack_from("<I", Car.mem, a)[0]
    def put(a, *v): struct.pack_into("<%dI" % len(v), Car.mem, a, *v)

    def word(): return Car.get(Car.SCREEN + 0x58)

    def wrote(since):
        left, note, i = Car.written[since:], [(Car.INPUT + 0x38, 4), (Car.STATUS, 4)], 0
        while i < len(left):
            if left[i:i + 2] == note:
                del left[i:i + 2]
            else:
                i += 1
        return left

    def begin():
        c, total = Car, 0x811C9DC5
        places = [c.STATUS, c.CLIENT_PTR, c.SESSION, c.ASK_KIND, c.SCREEN_PTR, c.INPUT_PTR, c.ASK, c.ASK_NOT, c.STREAM]
        if STORY == "wrongplaces":
            places[5] = 0
        c.put(0x1E000, *places)
        for off in range(0x1E000, 0x38000 - 4, 4):
            total = ((total ^ c.get(off)) * 0x01000193) & 0xFFFFFFFF
        c.put(0x38000 - 4, total ^ (c.SUM * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF) if STORY != "other" else 1)
        c.put(c.AWAY, 1, 6)
        for a, name in ((0xC18A4, "??1NString@@UAA@XZ"), (0xC1948, "??0NString@@QAA@PB_W@Z"),
                        (0xC1B20, "?PostChartEventInt@UI_ServiceUtility@@QAAXABVNString@@HW4UI_FUNCDB_EVENTTYPE@@@Z")):
            c.put(a, stub(name))
        c.put(Sound.SLOT, stub("?Wait@NWaitObject@@QBAHK@Z"))
        c.put(0xD03A4, Sound.IS)
        c.put(Sound.IS + 0x44, 2, 0, 0)
        c.put(c.SCREEN + 0x58, 6)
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
        w32(c.LISTED + 0x80, 16)
        for i in range(16):
            wput(c.LISTED + 0x88 + 128 * i, "DIPO" if i == 7 else "PROGRAM%d" % i)
            wput(c.LISTED + 0x1488 + 128 * i, "EVHANDLER_EVNAME_%d" % i)
            w32(c.LISTED + 0x2888 + 4 * i, {7: c.ID, 14: Dim.ID}.get(i, 0x200 + i))
        w32(c.QUEUE, 0x10410, 0x10400, 12, 12, 0)
        w32(c.DATA, 0x11435612, 0x70700, 0x70700, 0, 2)

    def connect(session=4):
        c = Car
        if not c.get(c.CLIENT + 0x2C):
            w, h, wm, hm, _, rate = struct.unpack_from("<6I", c.mem, c.CLIENT + 0x160)
            c.put(c.TOLD + 0xC, 8, rate, 0, w, h, wm, hm)
            c.put(c.CLIENT + 0x2C, c.TOLD)
        c.size = struct.unpack_from("<2I", c.mem, c.TOLD + 0x18)
        c.put(c.AWAY, 0)
        if Map.on:
            Library.connect()
        c.put(c.SESSION, 2)
        if STORY == "connecting3":
            soon_done.append((now + 300, lambda: c.put(c.SESSION, 3)))
            soon_done.append((now + 1800, lambda: (c.put(c.SESSION, 4), c.put(c.INPUT + 0x40, 0))))
        elif STORY == "waitingconnect" or (STORY.startswith("word") and STORY != "wordzero"):
            soon_done.append((now + 300, lambda: c.put(c.SESSION, 4)))
        else:
            soon_done.append((now + 300, lambda: (c.put(c.SESSION, session), c.put(c.INPUT + 0x40, 0))))

    def unplug(session=1):
        if Map.on:
            Library.unplug()
        Car.put(Car.AWAY, 1)
        Car.put(Car.SESSION, session)
        Car.put(Car.SCREEN + 0x1C, 0)
        Car.stop()

    def moves(pointer):
        old = Car.get(pointer)
        Car.mem[old + 0x400:old + 0x600] = Car.mem[old:old + 0x200]
        Car.put(pointer, old + 0x400)

    def ends():
        Car.lives = False
        running.remove("DiPO.exe")
        files.update({h: ENDED for h, f in files.items() if f == "DiPO.exe"})
        threads[:] = [t for t in threads if not t.foreign]
        Car.stream, Car.player, Car.at, Car.todo = False, "none", {}, []

    def starts():
        ring = bytes(uc.mem_read(Car.DATA, 24)) if "DIPOQUEUEMEM" in files.values() else None
        running.append("DiPO.exe")
        Car.ID = 0x100 + len(running) - 1
        Car.lives = True
        Car.unplug()
        Car.begin()
        if ring:
            uc.mem_write(Car.DATA, ring)
        if Library.there:
            uc.mem_write(Library.ROOM, bytes(Library.END - Library.ROOM))
            Library.room_at = Library.ROOM
            w32(Library.LIB + Library.at["left"], 0)
            Library.server()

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
        if u32(q + 16) and u32(q + 20) == 2:
            assert [u32(q + 4 * i) for i in (2, 3, 4, 6, 7)] == [12, 0, 1, 2, 2]
            c.todo.append(lambda: c.key(4, 0))
            c.answer()
            return
        if u32(q + 16):
            assert u32(q + 16) == 1 and (u32(q + 8), u32(q + 12), u32(q + 20)) == (8, 0, 0), "another function: %s" % [u32(q + 4 * i) for i in range(7)]
            v = u32(q + 24)
            c.says.append(v)
            slow, c.slow = c.slow, 0
            c.todo += [lambda: setattr(c, "busy", now + slow), lambda: c.said(v)]
            if v == 6 and c.menu_on_return is not None:
                c.todo.append(lambda word=c.menu_on_return: c.said(word))
                c.menu_on_return = None
            c.answer()
            return
        c.woken = False
        while c.todo and now >= c.busy:
            c.todo.pop(0)()
        c.woken = bool(c.todo)

    def hum():
        Car.woken = True
        soon_done.append((now + 700, Car.hum))

    def answer():
        w32(Car.QUEUE + 8, 0, 0)
        w32(Car.QUEUE + 16, 4)
        Car.locked = True
        soon_done.append((now + 2, Car.answered))

    def key(button, state):
        if Car.phone():
            Library.enter(Car.get(Car.KEY_PTR), (Car.CLIENT, button, state))

    def answered():
        Car.signalled = Car.locked = False
        Car.waits = True

    def event(what):
        Car.todo.append(what)
        Car.woken = True

    def menu(v):
        Car.waits = False
        w32(Car.QUEUE + 20, 0x1E0000, v)
        Car.event(lambda: Car.said(v))

    def said(v):
        c, before = Car, Car.get(Car.STATUS)
        if v != before:
            owner, popup = c.get(c.SCREEN + 0x1C), c.get(c.SCREEN + 0x58) == 3 and v == 5
            if popup:
                pass
            elif v in (2, 6):
                c.car_takes(0)
            elif v in (4, 5):
                c.car_takes(1)
            elif v in (0, 1):
                c.car_takes(2)
            elif v == 3 and owner != 3:
                c.put(c.SCREEN + 0x1C, 0)
                c.mem[c.ASK] = 1
            if not popup:
                c.put(c.SCREEN + 0x58, v)
            c.put(c.STATUS, v)
        if not c.phone():
            return
        c.put((c.get(c.INPUT_PTR) or c.INPUT) + 0x38, int(v == 3))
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
        if c.get(c.SCREEN + 0x1C) in (0, 1):
            c.asked_menu.append(True)
            c.put(c.SCREEN + 0x1C, 3)
        if c.load_delay:
            soon_done.append((now + c.load_delay, lambda turn=c.turn: c.turn is turn and c.phone() and c.phone_streams()))
        else:
            c.phone_streams()

    def phone_streams():
        c = Car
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
            n = sent[0]
            sent[0] += 1
            key = (not n) or c.key_next or (STORY == "backlog" and n % 30 == 0) or (STORY in ("backlog_wrap", "backlog_splitcfg_short") and n % 210 == 0)
            c.key_next = False
            if STORY == "readresize" and n == 10:
                c.size = (748, 480)
                c.blocked_read, c.failed_reads = c.SCREEN + 0x1C, 1
                Decoder.deaf = True
                key = True
            if STORY == "backlog_splitcfg_short" and key:
                sps_u, pps_u = settings(*c.size)
                idr_u = b"\x25" + bytes([1 + (len(c.sent) * 7 + i) % 255 for i in range(200)]) * 150 + b"\7" * (n % 4)
                if n % 420 == 0:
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
                units = (settings(*c.size) if key else []) + [(b"\x25" if key else b"\x21") + bytes([1 + (len(c.sent) * 7 + i) % 255 for i in range(200)]) * ((n % 7 * 9 + 1 if not key else 150) * c.heavy) + b"\7" * (n % 4)]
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
                if key and STORY in ("guardstock", "guardoversize", "guardedge"):
                    units.insert(0, b"\x09\xf0")
                if key and STORY == "guardnulshort":
                    units.insert(0, b"\x09\xf0")
                    units[-1] = units[-1][:190 if STORY == "guardnulshort" else 300]
                    units.append(b"\0")
                if key and STORY in ("guardoverlimit", "guardspslimit", "guardbadlimit"):
                    if STORY == "guardoverlimit":
                        units.insert(0, b"\x09\xf0")
                    units.extend([b"\x0c\x80"] * 9)
                    if STORY == "guardbadlimit":
                        units[-2] = b"\0"
                if key and STORY in ("guardoversize", "guardedge"):
                    filler = 252 - sum(4 + len(u) for u in units[:-1]) - 4
                    units.insert(-1, b"\x0c" + b"\xff" * (filler - 2) + b"\x80")
                if key and STORY in ("guard364", "guard368", "guardtailwrap"):
                    tail = b"\0\0\0\1\x0a" if STORY == "guardtailwrap" else b""
                    size = 363 if tail else int(STORY[-3:])
                    units[0] = b"\x67" + units[0][1:]
                    units[-1] = units[-1][:size - 9 - sum(map(len, units[:-1]))]
                    payload = b"".join(b"\0\0\1" + u for u in units) + tail
                elif STORY == "guardbadannex":
                    if key:
                        size = 300
                        units[-1] = b"\xa5" + units[-1][1:size]
                    payload = b"".join(b"\0\0\0\1" + u for u in units)
                else:
                    payload = b"".join(struct.pack(">I", len(u)) + u for u in units)
                if key and STORY == "guardoversize":
                    size = len(payload) - 256 + 1
                    payload = payload[:252] + struct.pack(">I", size) + payload[256:]
                if key and STORY == "guardshort":
                    payload = struct.pack(">I", len(units[0]) + 1) + units[0]
                wait = c.write(struct.pack("<Q", 0), payload)
                if not wait:
                    if key and Decoder.delay and u32(c.DATA + 4) < before_put:
                        c.wrapped_key = True
                    c.sent.append(b"".join(b"\0\0\0\1" + u for u in units))
                    c.sent_at.append(now)
            interval = 61 if c.first_burst else 1.8 if n < c.kept else 1000 / c.get(c.TOLD + 0x10)
            if STORY == "readresize" and n == 9:
                interval += 2
            soon_done.append((now + (wait or interval), picture))
        soon_done.append((now + c.picture_delay, picture))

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
        if Library.listens:
            soon_done.append((now + .2, lambda: Library.finger(down, x, y)))

    def touch(finger, *points):
        c, t = Car, Car.THREAD

        def one(x, y, down):
            ax, ay, w, h = struct.unpack_from("<4I", c.mem, t + 0xF0)
            if not (ax <= x <= ax + w and ay <= y <= ay + h):
                x, y, down = ax, ay, 0
            c.at[finger] = down, x, y
            passed = c.get(t + 0x100) == finger
            if passed:
                c.record(down, x - ax, y - ay)
                if not down:
                    c.put(t + 0x100, 0)
            if not passed or c.keeps_passed:
                end = c.get(t + 0x10C)
                c.put(end, finger, int(now) & 0xFFFF, down, x, y)
                end += 20
                first = c.get(t + 0x108)
                if Library.there and end - first > 60 * 20:
                    end -= 20
                    c.mem[first:end] = c.mem[first + 20:end + 20]
                c.put(t + 0x10C, end)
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


class Library:
    LIB, ROOM, END, SELF = 0x300000, 0x400000, 0x800000, 0x42
    SERVER, SESSION, TOUCH, CONN = LIB + 0xA9000, LIB + 0xAA000, LIB + 0xAB000, LIB + 0xAB800
    OWN = bytes(range(1, 72))
    KNOB = b"a knob"
    STREAMS = {"streams": [{"type": 110}, {"type": 111, "streamConnectionID": 0x1122334455667788}]}
    NOT_CODE = {
        "client", "asked", "asks", "answers", "own_screen", "dict_keys", "dict_values", "list_values", "setup_from", "setup_caller", "left", "yes",
    }
    there = listens = False
    refuses = hides = None
    room_at, room, rooms, maps = ROOM, 1 << 31, 0, 0
    at, names, word = {}, {}, {}
    things, count = {}, 0
    went_on = []
    reports, sizes = [], []
    passed = []
    told, answer = {}, {}
    packets, commands = [], []
    given = taken = 0
    conn, shut = 0x5000, {0xFFFFFFFF}
    alive = sealed = False
    offers = sends = True
    phones = 0
    answers = "map"
    ended = 0
    keys, calls = [], []
    posts = []
    comes, ends_in, session = True, 300, 4

    class Data(bytes):
        handle = 0

    @classmethod
    def begin(cls, known=True):
        uc.mem_map(cls.LIB, cls.END - cls.LIB)
        uc.mem_map(Car.CLIENT, 0x8000)
        cls.there = True
        into, header, inside = ((OUT.parents[1] / "src" / f).read_text() for f in ("into.c", "inside.h", "inside.c"))
        cls.at = {k.lower(): int(v, 16) for k, v in re.findall(r"LIB_(\w+) = (0x\w+)", header)}
        cls.names = {v: k for k, v in cls.at.items() if k not in cls.NOT_CODE}
        cls.word = {int(v, 16): re.sub("_(.)", lambda m: m[1].upper(), k.lower()).replace("Fps", "FPS").replace("nId", "nID")
                    for k, v in re.findall(r"KEY_(\w+) = (0x\w+)", inside)}
        uc.mem_write(cls.LIB + cls.at["own_screen"], cls.OWN)
        for a in cls.names:
            w32(cls.LIB + a, 0xE12FFF1E)
        w32(cls.LIB + cls.at["setup_from"], 0xE51FF004, BACK | 1)
        w32(cls.LIB + cls.at["yes"], cls.new(True))
        words = [int(a, 16) + 4 * k for a, n in re.findall(r"\{ (0x\w+), (\d+) \}", into) for k in range(int(n))]
        total = 0x811C9DC5
        for a in words[:-1]:
            total = (total ^ u32(cls.LIB + a)) * 0x01000193 & 0xFFFFFFFF
        want = int(re.search(r"CODE_SUM = (0x\w+)", into)[1], 16)
        w32(cls.LIB + words[-1], total ^ (want * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF) if known else 5)
        part = (OUT.parents[1] / "src" / "reconnect.c").read_text()
        words = [int(a, 16) + 4 * k for a, n in re.findall(r"\{ (0x\w+), (\d+) \}", part) for k in range(int(n))]
        total = 0x811C9DC5
        for a in words[:-1]:
            total = (total ^ u32(cls.LIB + a)) * 0x01000193 & 0xFFFFFFFF
        w32(cls.LIB + words[-1], total ^ (int(re.search(r"CODE_SUM = (0x\w+)", part)[1], 16) * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF))
        Car.put(Car.KEY_PTR, cls.LIB + cls.at["button"])
        Car.put(0xD0574, Car.CLIENT + 0x7000)
        Car.put(Car.CLIENT + 0x7000, Car.CLIENT + 0x7100)
        uc.hook_add(UC_HOOK_CODE, cls.called, begin=cls.LIB, end=cls.LIB + 0x7FFFF)

    @classmethod
    def server(cls):
        cls.listens = False
        w32(cls.LIB + cls.at["client"], Car.CLIENT)
        Car.put(Car.CLIENT, cls.SERVER)
        Car.put(Car.CLIENT + 0x30, cls.TOUCH)
        w32(cls.SERVER + 0x1C, cls.LIB + cls.at["copy"], 0, cls.LIB + cls.at["session"])

    @classmethod
    def hooked(cls):
        return all(u32(cls.SERVER + at) >= cls.ROOM for at in (0x1C, 0x24))

    @classmethod
    def may_write(cls, a, size):
        return a >= cls.ROOM or (a, size) in ((cls.SERVER + 0x1C, 4), (cls.SERVER + 0x24, 4), (cls.LIB + cls.at["left"], 4))

    @classmethod
    def look(cls, a, size):
        if Car.LOW <= a and a + size <= Car.HIGH:
            return bytes(Car.mem[a:a + size])
        if cls.LIB <= a and a + size <= cls.END or STACKS <= a < STACKS + 32 * STACK:
            return bytes(uc.mem_read(a, size))
        return None


    @classmethod
    def new(cls, value):
        cls.count += 1
        handle = 0x7A000000 + 16 * cls.count
        cls.things[handle] = [value, 1]
        if isinstance(value, cls.Data):
            value.handle = handle
        return handle

    @classmethod
    def value(cls, h):
        return cls.things[h][0] if h in cls.things else cls.word[h - cls.LIB]

    @classmethod
    def absent(cls, h):
        return not h or h - cls.LIB in cls.word

    @classmethod
    def called(cls, _uc, at, _size, _):
        n = cls.names.get(at - cls.LIB)
        if not n:
            return
        r, a = 0, [arg(i) for i in range(7)]

        def thing(h):
            return cls.things[h][0]

        if n == "dict_new":
            r = cls.new({})
        elif n == "list_new":
            r = cls.new([])
        elif n == "text_new":
            assert a[2] == 0x08000100
            r = cls.new(cstr(a[1]))
        elif n == "text_length":
            r = len(thing(a[0])) if a[0] and isinstance(thing(a[0]), str) else 0
        elif n == "release":
            if cls.absent(a[0]) or a[0] == u32(cls.LIB + cls.at["yes"]):
                return
            cls.things[a[0]][1] -= 1
            assert cls.things[a[0]][1] >= 0, "released once too often: %s" % cls.things[a[0]]
        elif n == "dict_set":
            thing(a[0])[cls.value(a[1])] = cls.value(a[2])
        elif n == "dict_set_number":
            thing(a[0])[cls.value(a[1])] = a[2] | a[3] << 32
        elif n == "dict_get":
            v = thing(a[0]).get(cls.value(a[1]))
            r = 0 if v is None else v.handle if isinstance(v, cls.Data) else 1
        elif n == "dict_number":
            v = thing(a[0]).get(cls.value(a[1]))
            uc.reg_write(R[1], (v or 0) >> 32)
            r = (v or 0) & 0xFFFFFFFF
        elif n in ("dict_typed", "list_typed"):
            v = thing(a[0]).get(cls.value(a[1])) if n == "dict_typed" else thing(a[0])[a[1]]
            r = cls.new(v) if v is not None else 0
        elif n == "list_add":
            thing(a[0]).append(cls.value(a[1]))
        elif n == "list_count":
            r = len(thing(a[0])) if a[0] else 0
        elif n == "data_new":
            r = cls.new(cls.Data(uc.mem_read(a[1], a[2])))
        elif n == "data_at":
            r = cls.LIB + 0xAC000
            uc.mem_write(r, bytes(thing(a[0])))
        elif n == "data_bytes":
            r = len(thing(a[0]))
        elif n == "event":
            assert a[:3] == [cls.TOUCH, 2, 0] and a[5] == cls.SESSION
            cls.reports.append(bytes(uc.mem_read(a[3], a[4])))
            cls.sizes.append(picture_size()[:2])
        elif n == "add_stream":
            thing(a[0]).setdefault("streams", []).append(cls.value(a[1]))
        elif n == "listen":
            cls.conn += 2
            w32(a[4], 7011)
            w32(a[6], cls.conn - 1)
            cls.alive = False
        elif n == "key_new":
            assert a[1:3] == [0x55667788, 0x11223344] and a[5] == 32
            uc.mem_write(a[6], b"K" * 32)
        elif n == "key_old":
            uc.mem_write(a[4], b"K" * 16)
            uc.mem_write(a[5], b"I" * 16)
        elif n == "chacha_begin":
            assert bytes(uc.mem_read(a[1], 32)) == b"K" * 32
            nonce = struct.unpack("<Q", uc.mem_read(a[2], 8))[0]
            assert nonce == cls.taken, "picture %d opened with the number of %d" % (cls.taken, nonce)
            cls.taken += 1
        elif n == "chacha_also":
            assert a[2] == 128
        elif n in ("chacha_run", "aes_run"):
            uc.mem_write(a[3], bytes(x ^ 0x5A for x in uc.mem_read(a[1], a[2])))
            r = a[2] if n == "chacha_run" else 0
        elif n == "chacha_end":
            w32(a[3], 0 if bytes(uc.mem_read(a[2], 16)) == b"S" * 16 else 9)
        elif n == "send_command":
            cls.commands.append(dict(thing(a[1])))
            cls.asked(cls.commands[-1])
        elif n == "session":
            w32(cls.SESSION + 0x3C, cls.LIB + cls.at["request_ui"])
            w32(cls.SESSION + 0x48, cls.LIB + cls.at["setup"])
            cls.went_on.append((n, a[:3]))
        elif n in ("copy", "setup", "request_ui"):
            cls.went_on.append((n, a[:3]))
        elif n == "button":
            cls.keys.append(tuple(a[1:3]))
        elif n in ("stop", "start"):
            assert a[0] == Car.CLIENT
            r = cls.stop() if n == "stop" else cls.start()
        else:
            assert n in ("list_type", "dict_type", "aes_begin", "aes_end"), n
        uc.reg_write(R[0], r & 0xFFFFFFFF)

    @classmethod
    def enter(cls, fn, args, stack=None, r9=0):
        global current
        assert u32(fn), "nothing is there"
        uc.mem_write(Car.CLIENT, bytes(Car.mem[Car.CLIENT:Car.CLIENT + 0x8000]))
        t = Thread(fn, args, "the library")
        t.foreign = True
        uc.context_restore(t.ctx)
        sp = uc.reg_read(UC_ARM_REG_SP) - 0x400
        for place_, v in (stack or {}).items():
            w32(sp + place_, v)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, cls.LIB + cls.at["setup_from"])
        uc.reg_write(UC_ARM_REG_R9, r9)
        uc.reg_write(UC_ARM_REG_CPSR, uc.reg_read(UC_ARM_REG_CPSR) & ~0x20)
        t.pc, t.ctx = fn, uc.context_save()
        before = current
        how = run(t)
        while how != "ended":
            while t.wake > now and not t.on():
                other = next((x for x in threads if x.foreign and (x.wake <= now or (x.on and x.on()))), None)
                assert other, "it waits in the library: " + how
                resume(other)
            how = resume(t)
        current = before


    @classmethod
    def hello(cls, paired=1):
        cls.went_on.clear()
        w32(cls.SESSION + 0x310, paired)
        cls.enter(u32(cls.SERVER + 0x24), (cls.SERVER, cls.SESSION, 3))
        assert cls.went_on == [("session", [cls.SERVER, cls.SESSION, 3])], cls.went_on
        w32(cls.TOUCH + 0x3C, cls.LIB + cls.at["event"], cls.SESSION)
        cls.sealed, cls.listens = bool(paired), True

    @classmethod
    def info(cls):
        knob, own = cls.Data(cls.KNOB), cls.Data(cls.OWN)
        cls.new(knob)
        cls.new(own)
        answer = cls.new({"displays": [{"uuid": "the middle screen"}],
                          "hidDevices": [{"hidDescriptor": knob}, {"hidDescriptor": own}]})
        cls.went_on.clear()
        asked, at = cls.LIB + cls.at["asked"], 0x58
        w32(cls.CONN + 8, cls.SESSION)
        cls.enter(u32(cls.SERVER + 0x1C), (1, asked, 3, 4), {
            at + 4: answer, at + 16: 0, at + 4 * 8: cls.LIB + cls.at["asks"],
            at + 4 * 89: cls.CONN, at + 4 * 94: cls.LIB + cls.at["answers"],
        })
        assert cls.went_on == [("copy", [1, asked, 3])], "the library's own does not go on as it was: %s" % cls.went_on
        cls.told = cls.things[answer][0]
        knob, screen = [bytes(d["hidDescriptor"]) for d in cls.told["hidDevices"]]
        assert knob == cls.KNOB
        cls.told["screen"] = screen
        return cls.told

    @classmethod
    def setup(cls, request):
        answer, q = cls.new({}), cls.new(request)
        cls.went_on.clear()
        at = 0x8C
        cls.enter(u32(cls.SESSION + 0x48), (cls.SESSION, 2, 3),
                  {at + 4 * 8: cls.LIB + cls.at["setup_caller"], at + 36 + 16: answer}, r9=q)
        assert cls.went_on == [("setup", [cls.SESSION, 2, 3])], cls.went_on
        return cls.things[answer][0]

    @classmethod
    def tap_icon(cls, address=None):
        cls.went_on.clear()
        cls.enter(u32(cls.SESSION + 0x3C), (cls.SESSION, 0 if address is None else cls.new(address), 0x77))
        return cls.went_on

    @classmethod
    def finger(cls, down, x, y):
        if not cls.listens:
            return
        w, h = picture_size()[:2]
        at = cls.LIB + 0xAD000
        left, top = struct.unpack_from("<2I", Car.mem, Car.THREAD + 0xF0)
        cls.passed.append((now, (down, x, y), {f: (d, a - left, b - top) for f, (d, a, b) in Car.at.items()}))
        uc.mem_write(at, struct.pack("<B2H", down, x * 32767 // w, y * 32767 // h))
        cls.enter(u32(cls.TOUCH + 0x3C), (cls.TOUCH, 2, 0, at), {0: 5, 4: cls.SESSION})

    @classmethod
    def forget(cls):
        cls.reports.clear()
        cls.sizes.clear()
        cls.passed.clear()

    @classmethod
    def heard(cls):
        out = []
        for b, (w, h) in zip(cls.reports, cls.sizes, strict=True):
            if len(b) == 5:
                fingers = [(0, *struct.unpack("<B2H", b))]
            else:
                fingers = list(struct.iter_unpack("<2B2H", b))
                assert [f[0] for f in fingers] == [0, 1], b
            out.append([(down, round(x * w / 32767), round(y * h / 32767)) for _, down, x, y in fingers])
        return out

    @classmethod
    def connect(cls, paired=1, pictures=NEVER):
        cls.hello(paired)
        cls.info()
        cls.features = cls.setup({"sourceVersion": "1"})
        cls.phones += 1
        screens = [d for d in cls.told["displays"] if d.get("uuid") != "the middle screen"]
        if cls.offers:
            cls.open_map(screens, pictures)

    @classmethod
    def open_map(cls, screens, pictures=NEVER):
        cls.answer = cls.setup(cls.STREAMS)
        cls.packets, cls.taken, cls.given, phone = [], 0, 0, cls.phones
        if not screens:
            return
        cls.alive = True
        units = [u for u in re.split(b"\0\0\0?\1", (Map.data / "map.h264").read_bytes()) if u]
        sps, pps = (next(u for u in units if u[0] & 31 == kind) for kind in (7, 8))
        frames = [u for u in units if u[0] & 31 in (1, 5)]
        cls.settings = (b"\1" + sps[1:4] + b"\xFF\xE1" + struct.pack(">H", len(sps)) + sps +
                        b"\1" + struct.pack(">H", len(pps)) + pps)
        cls.send(1, cls.settings)

        def picture():
            if not cls.alive or phone != cls.phones:
                return
            if cls.given == len(frames) and pictures == NEVER:
                cls.given = 0
            if not cls.sends or cls.given >= pictures:
                soon_done.append((now + 50, picture))
                return
            frame = frames[cls.given]
            cls.given += 1
            cls.send(0, struct.pack(">I", len(frame)) + frame)
            soon_done.append((now + 1000 / screens[0]["maxFPS"], picture))
        soon_done.append((now + 100, picture))

    @classmethod
    def runs(cls, state=2):
        cls.ended = handle("thread")
        events[cls.ended] = False
        Car.put(Car.CLIENT + 4, cls.SESSION)
        Car.put(Car.CLIENT + 0x50, cls.ended)
        Car.put(Car.CLIENT + 0x68, state)

    @classmethod
    def stop(cls):
        assert current.name == "the library", "only the car's own thread may end a session"
        cls.calls.append(("stop", now))
        assert Car.get(Car.CLIENT + 0x68) == 2
        Car.put(Car.CLIENT + 0x68, 3)
        soon_done.append((now + cls.ends_in, cls.stopped))
        return 0

    @classmethod
    def stopped(cls, session=0):
        if Car.get(Car.SESSION) > 1:
            Car.put(Car.SESSION, session or 2)
            Car.put(Car.SCREEN + 0x1C, 0)
            Car.stop()
        cls.phones += 1
        cls.listens = cls.alive = False
        for a in (0, 0x2C, 0x68):
            Car.put(Car.CLIENT + a, 0)
        w32(cls.LIB + cls.at["client"], 0)
        events[cls.ended] = True

    @classmethod
    def start(cls):
        if Car.get(Car.CLIENT + 0x68) == 1 or u32(cls.LIB + cls.at["client"]):
            return 0xB
        cls.calls.append(("start", now))
        events[cls.ended] = False
        cls.server()
        w, h, wm, hm, _, rate = struct.unpack_from("<6I", Car.mem, Car.CLIENT + 0x160)
        Car.put(Car.TOLD + 0xC, 8, rate, 0, w, h, wm, hm)
        Car.put(Car.CLIENT + 0x2C, Car.TOLD)
        Car.put(Car.CLIENT + 0x68, 2)
        turn = cls.phones

        def comes():
            if turn != cls.phones or Car.get(Car.AWAY):
                return
            if cls.comes:
                Car.connect(cls.session)
            else:
                cls.stopped(5)
        soon_done.append((now + (1700 if cls.comes else 10000), comes))
        return 0

    @classmethod
    def plug(cls):
        Car.put(Car.AWAY, 0)
        Car.put(Car.SESSION, 2)
        cls.start()

    @classmethod
    def unplug(cls):
        if cls.ended:
            return cls.stopped()
        cls.phones += 1
        cls.listens = False
        soon_done.append((now + 100, cls.server))

    @classmethod
    def send(cls, kind, data):
        if kind == 0:
            data = bytes(x ^ 0x5A for x in data) + (b"S" * 16 if cls.sealed else b"")
        cls.packets.append(struct.pack("<IB", len(data), kind) + b"\0" * 123 + data)

    @classmethod
    def asked(cls, command):
        if command["type"] != "forceKeyFrame" or cls.answers == "nothing":
            return
        if cls.answers == "map" and command.get("params", {}).get("uuid") == cls.told["displays"][-1]["uuid"]:
            cls.given = 0


    @classmethod
    def accept(cls):
        listener = arg(0)
        pause("accept", NEVER, lambda: cls.alive or listener in cls.shut, lambda: cls.conn if cls.alive else 0xFFFFFFFF)

    @classmethod
    def select(cls):
        conn = u32(arg(1) + 4)
        assert u32(arg(1)) == 1 and (conn in cls.shut or conn <= cls.conn)

        def ready():
            return conn in cls.shut or conn == cls.conn and (cls.packets or not cls.alive)
        pause("select", now + 200, ready, lambda: int(bool(ready())))

    @classmethod
    def recv(cls):
        conn, to, n = arg(0), arg(1), arg(2)

        def ready():
            return conn in cls.shut or conn != cls.conn or cls.packets or not cls.alive

        def take():
            if conn in cls.shut or conn != cls.conn or not cls.packets:
                return 0
            data, cls.packets[0] = cls.packets[0][:n], cls.packets[0][n:]
            uc.mem_write(to, data)
            if not cls.packets[0]:
                cls.packets.pop(0)
            return len(data)
        pause("recv", NEVER, ready, take)

    @classmethod
    def closesocket(cls):
        assert arg(0) not in cls.shut, "socket %x is closed twice" % arg(0)
        cls.shut.add(arg(0))
        return 0

    @classmethod
    def allocate(cls):
        assert files[arg(0)] == "DiPO.exe" and arg(3) == 0x3000 and arg(4) == 0x40
        if arg(2) == 0x180000:
            cls.maps += 1
        else:
            cls.rooms += 1
        if arg(2) > cls.room:
            return 0
        r = cls.room_at
        cls.room_at += arg(2) + 0xFFFF & ~0xFFFF
        assert cls.there and cls.room_at <= cls.END
        return r

    CALLS = {}


def adds_up(count, to):
    words, total = [i * 0x9E3779B1 & 0xFFFFFFFF for i in range(count - 1)], 0x811C9DC5
    for w in words:
        total = (total ^ w) * 0x01000193 & 0xFFFFFFFF
    return struct.pack("<%dI" % count, *words, total ^ (to * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF))


class Menu:
    ID, ROOM, ENDED, THIS, EVENT = 0x06B40012, 0x2C000000, "an HMIManager.exe that has ended", 0x1D2A0000, 0x1D2B0000
    NUMBER, READS, SAYS, BUTTON, VIEW, WHOLE, AFTER, ENDS, PAGE, PAGES, CHART, OPENS, HANDLER_SUM, BUTTON_SUM = (
        0x28F8B58, 0x28F8B48, 0x28F8A2C, 0x3F5FB8, 0x3F6D70, 0x11FFAF8, 0x11FFC84, 0x120078C, 0x20B3034, 0x20B3010, 0x209280C, 0x2318054, 0x15B36CE5, 0x4F0180C9
    ) if STORY.startswith("menu_2021") else (
        0x28A9B58, 0x28A9B48, 0x28A9A44, 0x3DCECC, 0x3DDC84, 0x11D2414, 0x11D25A0, 0x11D30A8, 0x2070454, 0x2070430, 0x205979C, 0x22D3844, 0x3B84F0A8, 0x8291BCA3)
    HANDLER, OTHER = AFTER - 0x20, WHOLE & ~0xFFF
    SUMS = {WHOLE: (101, HANDLER_SUM), ENDS: (24, 0xE9F4A4E9), BUTTON: (120, BUTTON_SUM), VIEW: (120, 0x5AC0F8A7),
            WHOLE + 0x280: (7, 0x4B897F12), WHOLE + 0x714: (11, 0xF52B8D9D)}
    TABLE = {WHOLE + 0x330: (PAGE, PAGES, READS), WHOLE + 0x12C0: (CHART,), WHOLE + 0x1344: (OPENS,), WHOLE + 0x12C8: (SAYS,), WHOLE + 0x348: (NUMBER,)}
    unknown = 0
    CARS, STRANGE, UNBOUND = stub("the number of an event"), 0x2D000009, 0x289F1A2
    SIZE, rooms, page, camera, number = 128, 0, 5, 1, 0
    slot, opens, has_room, lost = CARS, True, True, {}
    unread = ()
    looks, looked_at, written, flushed, did = 0, 0, [], [], []

    @classmethod
    def begin(cls):
        for at in {a & ~0xFFF for a in (cls.NUMBER, cls.READS, cls.SAYS, cls.BUTTON, cls.HANDLER, cls.ENDS, cls.OTHER)}:
            if not (Library.there and Library.LIB <= at < Library.END):
                uc.mem_map(at, 0x1000)
        uc.mem_map(cls.ROOM, 0x10000)
        cls.starts()
        w32(cls.READS, stub("a number of the menu"))
        w32(cls.SAYS, stub("the menu tells its parts"))
        w32(cls.BUTTON, 0xE51FF004, stub("the menu's camera button"))
        w32(cls.HANDLER, 0xE92D4FF0, 0xE1A08000, 0xE1A09001, 0xE1A04002, 0xE59F301C, 0xE1A00009, 0xE5933000, 0xE12FFF33,
            0xE1540000, 0x1A0002BF, 0xE59F3008, 0xE12FFF33, 0xEA0002BC, cls.NUMBER, stub("the menu opens the camera itself"))
        w32(cls.ENDS, 0xE8BD8FF0)
        w32(cls.OTHER, 0xE92D4010, 0xE59F3008, 0xE5933000, 0xE12FFF33, 0xE8BD8010, cls.NUMBER)

    @classmethod
    def starts(cls):
        w32(cls.NUMBER, cls.slot)

    @classmethod
    def ends(cls):
        running.remove("HMIManager.exe")
        files.update({h: cls.ENDED for h, f in files.items() if f == "HMIManager.exe"})

    @classmethod
    def led(cls):
        return u32(cls.NUMBER) != cls.CARS

    @classmethod
    def reached(cls, writes, a, mine, n):
        assert not current.foreign and current is not gui or exiting
        assert any(o and o[0] is current for o in locks.values()), "the menu is touched without the lock"
        room = cls.ROOM <= a < a + n <= cls.ROOM + cls.SIZE * cls.rooms
        if writes:
            assert room or (a, n) == (cls.NUMBER, 4), "it writes to %x of the menu" % a
            said, arrives = cls.lost.get(a, (1, 1))
            if arrives:
                assert room or u32(mine) == cls.CARS or (u32(mine) - 9, cls.SIZE) in cls.flushed, "led to code that may not be in memory yet"
                cls.written.append(a)
                uc.mem_write(a, bytes(uc.mem_read(mine, n)))
            return said
        if a < 0x10000 or a in Drive.PLACES:
            return Drive.reads(a, mine, n)
        cls.looks, cls.looked_at = cls.looks + 1, now
        assert not cls.unknown or not u32(cls.unknown), "the page is told of an unknown menu while it is still looked at"
        if a in cls.unread:
            return 0
        if a in cls.TABLE:
            assert n == 4 * len(cls.TABLE[a])
            w32(mine, *cls.TABLE[a])
            return 1
        if a in (0x11D2414, 0x11FFAF8) and a != cls.WHOLE:
            assert n == 404
            uc.mem_write(mine, bytes(n))
            return 1
        if a in cls.SUMS:
            assert n == 4 * cls.SUMS[a][0]
            uc.mem_write(mine, adds_up(*cls.SUMS[a]))
            return 1
        if a in (cls.STRANGE - 9, cls.UNBOUND - 9):
            uc.mem_write(mine, bytes(n))
            return 1
        assert room or (a, n) == (cls.NUMBER, 4), "%x of the menu is read, %d bytes" % (a, n)
        uc.mem_write(mine, bytes(uc.mem_read(a, n)))
        return 1

    @classmethod
    def allocate(cls, n, kind, protect):
        assert (n, kind, protect) == (cls.SIZE, 0x3000, 0x40)
        cls.rooms += cls.has_room
        return cls.ROOM + cls.SIZE * (cls.rooms - 1) if cls.has_room else 0

    @classmethod
    def runs(cls, at, *args):
        global current
        before = current
        t = Thread(at, args, "the car's menu")
        t.foreign = True
        uc.context_restore(t.ctx)
        uc.reg_write(UC_ARM_REG_CPSR, uc.reg_read(UC_ARM_REG_CPSR) & ~0x20)
        t.ctx = uc.context_save()
        assert run(t) == "ended"
        current = before
        return uc.reg_read(R[0])

    @classmethod
    def camera_says(cls, number):
        if "HMIManager.exe" in running:
            cls.number = number
            cls.runs(cls.HANDLER, cls.THIS, cls.EVENT, cls.camera)

    @classmethod
    def other_reads(cls, number):
        cls.number = number
        return cls.runs(cls.OTHER, cls.EVENT)

    def number_of_event():
        assert current.foreign and arg(0) == Menu.EVENT
        return Menu.number

    def number_of_menu():
        assert current.foreign and (arg(0), arg(1), arg(2)) == (Menu.THIS, Menu.PAGE, Menu.PAGES)
        return Menu.page

    def tells_parts():
        assert current.foreign and (arg(0), arg(1)) == (Menu.CHART, Menu.OPENS)
        Menu.did.append("tells its parts")
        return 1

    def shows_camera():
        if Menu.opens:
            soon_done.append((now + 400, lambda: Car.menu(0)))
        return 1

    def camera_button():
        assert current.foreign and arg(0) == Menu.THIS and uc.reg_read(UC_ARM_REG_LR) == Menu.ENDS
        Menu.did.append("camera button")
        return Menu.shows_camera()

    def opens_itself():
        Menu.did.append("opens it itself")
        return Menu.shows_camera()

    CALLS = {
        "the number of an event": number_of_event, "a number of the menu": number_of_menu, "the menu tells its parts": tells_parts,
        "the menu's camera button": camera_button, "the menu opens the camera itself": opens_itself
    }


class Drive:
    LIMITS, SERVICE, LIMITS_AT, SERVICE_AT, AT = 0x2A3EC74, 0x2A3EEF0, 0x1D300000, 0x1D310000, 0x1D320000
    PLACES = {LIMITS: 4, LIMITS_AT: 8, SERVICE: 4, SERVICE_AT + 8: 4, AT: 0x80}
    QUEUE, LOCK, BELL = SHARED + 0xB0000, "mutex UI_FUNCDB_QUEUE_SYNC_EVENT", "event UI_FUNCDB_CLIENT_EVENTWAIT_NAME"
    D, R, N = 4, 2, 3
    speed, gear, there, limits, kind = -1, 0, True, (22000, 25000), 0x28337EC
    looked, asked, refused, locked, reopens = [], [], [], False, None

    @classmethod
    def begin(cls):
        w32(cls.QUEUE, 0x40010, 0x40000, 0, 0, 0)

    @classmethod
    def reads(cls, a, mine, n):
        assert a < 0x10000 or n == cls.PLACES[a], "%d bytes at %x of the menu" % (n, a)
        assert os.path.exists(real(HOME + "data\\slow-camera")) and props["live"], "the speed is read for nothing"
        cls.looked.append(now)
        if a < 0x10000:
            return 0
        w32(mine, *{cls.LIMITS: (cls.LIMITS_AT * cls.there,), cls.LIMITS_AT: cls.limits, cls.SERVICE: (cls.SERVICE_AT * cls.there,),
                    cls.SERVICE_AT + 8: (cls.AT,), cls.AT: (cls.kind, *[0] * 29, cls.speed & 0xFFFFFFFF, cls.gear)}[a])
        return 1

    @classmethod
    def serve(cls):
        room, put_, got, state = struct.unpack("<4I", uc.mem_read(cls.QUEUE + 4, 16))
        assert cls.LOCK not in held and room == 0x40000 and not got and put_ <= room and put_ % 4 == 0
        words, at = struct.unpack("<%dI" % (put_ // 4), uc.mem_read(cls.QUEUE + 20, put_)), 0
        assert state == (put_ > 0)

        def text():
            nonlocal at
            n, at = words[at], at + 1
            raw, at = struct.pack("<%dI" % ((n + 1) // 2), *words[at:at + (n + 1) // 2]), at + (n + 1) // 2
            return raw[:2 * n].decode("utf-16le")
        while at < len(words):
            name = text(), text()
            kind, number = words[at + 1:at + 3]
            assert words[at] == 0 and kind == 1
            at += 3
            if name == ("Car", "other"):
                continue
            assert name == ("Camera", "ActivateStatus")
            cls.asked.append((now, number))
            Menu.camera_says(number)
        w32(cls.QUEUE + 8, 0, 0, 0)

    @classmethod
    def at(cls, kmh, gear=D):
        was, cls.speed, cls.gear = cls.speed, int(kmh * 1000), gear
        if cls.reopens and was > 22000 >= cls.speed:
            Menu.camera_says(1)


class Dim:
    ID, QUEUE, LOCK = 0xD14, SHARED + 0x98000, "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_14"
    BELLS = ("event UI_FUNCDB_SERVER_FUNCWAIT_14", "event EVHANDLER_EVNAME_14")
    TABLE = [0x17204, 0x17338, 0x174F0, 0x17624, 0x17764, 0x178A4, 0x17A50, 0x168DC, 0x16920, 0x16964,
             0x169A4, 0x169EC, 0x16A94, 0x17D14, 0x17090, 0x170B8, 0x170FC, 0x1713C, 0x1717C, 0x171BC, 0, 0]
    CODE = {(0x17764, 0x178A4): 0xDE8C749F, (0x34EE4, 0x350C4): 0x063A2CF1}
    mem, reads = {}, []
    locked, refused, touched = False, [], 0
    answers, unanswered, slow, reading, comes_between, ends = True, 0, 2, 3, None, 4
    asked = calling = False
    shows, drawn, signs = {}, [], set()
    last, before, waited = None, 0, []

    @classmethod
    def begin(cls):
        cls.mem = {0xBE878 + 4 * i: v for i, v in enumerate(cls.TABLE)}
        for (start_, end), want in cls.CODE.items():
            total = 0x811C9DC5
            for a in range(start_, end - 4, 4):
                cls.mem[a] = a * 0x9E3779B1 & 0xFFFFFFFF
                total = (total ^ cls.mem[a]) * 0x01000193 & 0xFFFFFFFF
            cls.mem[end - 4] = total ^ (want * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF)
        w32(cls.QUEUE, 0x10410, 0x10400, 24, 24, 0, 3, 1, 2, 3, 4, 5)
        cls.shows = {0: cls.look(cls.message(["Position", "---"]))}

    @classmethod
    def read(cls, a, n):
        cls.reads.append((a, n))
        cls.looked = now
        return struct.pack("<%dI" % (n // 4), *[cls.mem[a + 4 * i] for i in range(n // 4)])

    @staticmethod
    def message(texts, act=0, gone=0, kinds=(1, 1, 0x25, 0), aligns=3, trims=2, cross=-1):
        rows = [[i + 1 for i in range(len(kinds))], kinds, [aligns] * len(kinds), [trims] * len(kinds), [], [len(t) for t in texts]]
        words = [act, gone, len(kinds)]
        for row in rows:
            words += [*row, *[0] * (16 - len(row))]
        for t in [*texts, *[""] * (16 - len(texts))]:
            units = [*struct.unpack("<%dH" % (len(t.encode("utf-16le")) // 2), t.encode("utf-16le")), 0]
            words += [len(units) - 1] + [units[i] | units[i + 1] << 16 for i in range(0, len(units) - 1, 2)]
        return [w & 0xFFFFFFFF for w in words + [7, cross, 9, 10, 0]]

    @staticmethod
    def look(words):
        many, rows, at, texts = words[2], [words[3 + 16 * k:19 + 16 * k] for k in range(6)], 99, []
        for i in range(16):
            n = words[at]
            assert n < 0x32000
            raw = struct.pack("<%dI" % ((n + 1) // 2), *words[at + 1:at + 1 + (n + 1) // 2])
            texts.append(raw[:2 * rows[5][i]].decode("utf-16le"))
            at += 1 + (n + 1) // 2
        assert at + 5 == len(words), (at, len(words))
        return [(texts[i], rows[1][i], rows[2][i], rows[3][i]) for i in range(many)]

    @classmethod
    def rung(cls, bell=None):
        assert not bell or cls.LOCK in held or u32(cls.QUEUE + 16) != 1, "a call without the lock"
        if not cls.asked and u32(cls.QUEUE + 16) == 1:
            cls.asked = True
            soon_done.append((now + cls.slow, cls.serve))

    @classmethod
    def serve(cls):
        q = cls.QUEUE
        cls.asked = False
        if not cls.answers:
            cls.unanswered += 1
        if not cls.answers or u32(q + 16) != 1:
            return
        assert cls.LOCK not in held
        put_, got = u32(q + 8), u32(q + 12)
        assert not got and put_ % 4 == 0 and put_ <= 0x10400
        words = struct.unpack("<%dI" % (put_ // 4), uc.mem_read(q + 20, put_))
        if words[0] & 0xFFFF == 4:
            assert words[0] == 0xE0004 and words[1] and words[5]
            answer = [*words[2:5], *words[6:]]
            seen, kinds, cross = cls.look(answer), answer[19:35], answer[-4]
            assert seen and answer[2] < 16
            if kinds[3] in (5, 0xFF) or cross == 0xFFFFFFFF or cross in cls.signs:
                cls.shows.pop(answer[1], None)
                cls.shows[answer[0]] = seen
                cls.drawn.append((now, [t for t, *_ in seen], cls.calling))
        else:
            assert cls.calling, "a function that is not ours: %x" % words[0]
            answer = words[1:2] if words[0] & 0xFFFF == 13 else words[1:]
        w32(q + 8, 4 * len(answer), 0)
        w32(q + 20, *answer)
        w32(q + 16, 4 if cls.calling else cls.ends)

    @classmethod
    def hmi(cls, words, since=None):
        q, since = cls.QUEUE, since or now
        if u32(q + 16) or cls.calling or cls.locked:
            assert now - since < 3000, "the menu gave its call up"
            soon_done.append((now + 2, lambda: cls.hmi(words, since)))
            return
        cls.waited.append(now - since)
        cls.calling = True
        w32(q + 8, 0, 0)
        w32(q + 20, *words)
        w32(q + 8, 4 * len(words))
        w32(q + 16, 1)
        cls.rung()

        def takes():
            if u32(q + 16) != 4:
                soon_done.append((now + 1, takes))
                return
            answer = [0 for _ in words] if words[0] & 0xFFFF != 4 else [*words[2:5], *words[6:]]
            n = u32(q + 8)
            w32(q + 16, 0)

            def reads_():
                if words[0] & 0xFFFF == 4:
                    assert list(struct.unpack("<%dI" % (n // 4), uc.mem_read(q + 20, n))) == answer, "the menu's answer was changed"
                w32(q + 12, n)
                cls.calling = False
            soon_done.append((now + cls.reading, reads_))
        soon_done.append((now + 1, takes))

    @classmethod
    def writes(cls, texts, act=0, **how):
        words = cls.message(texts, act, cls.before, **how)
        cls.before, cls.last = act, words
        cls.hmi([0xE0004, 1, *words[:3], 1, *words[3:]])

    @classmethod
    def street(cls, name, **how):
        cls.writes(["Position", name, "sign", ""], **how)

    @classmethod
    def directions(cls, *texts):
        cls.writes([*texts, "arrow"], 1, kinds=(1,) * len(texts) + (0,))

    @classmethod
    def line(cls):
        return {act: [t for t, *_ in seen] for act, seen in cls.shows.items()}


class Song:
    MANAGER, DATA, TEXTS = Car.CLIENT + 0x7000, Car.CLIENT + 0x7100, 0x210000
    count = 0

    @classmethod
    def text(cls, at, text):
        old = Car.get(at + 4)
        if old:
            Car.mem[old:old + 0x20] = b"\xDD" * 0x20
        cls.count += 1
        to = cls.TEXTS + cls.count % 64 * 0x800
        raw = text.encode("utf-16le")
        Car.put(to, 0, 0, len(raw) // 2)
        Car.mem[to + 12:to + 12 + len(raw)] = raw
        Car.put(at, 0x51234, to)

    @classmethod
    def next(cls, title, artist="", plays=1, ours=True):
        Car.put(0xD0574, cls.MANAGER)
        Car.put(cls.MANAGER, cls.DATA)
        Car.put(cls.MANAGER + 8, 1)
        number = (Car.get(cls.MANAGER + 12) + 1) % 5
        Car.put(cls.MANAGER + 12, number)
        place_ = cls.DATA + 0x2C + 0x30 * number
        Car.put(place_ + 4, 1)
        for at, text in ((8, title), (0x10, artist), (0x18, "Album"), (0x20, "Composer")):
            cls.text(place_ + at, text)
        cls.plays(plays)
        cls.ours(ours)

    @classmethod
    def plays(cls, how):
        Car.put(cls.MANAGER + 0x20, how)

    @classmethod
    def ours(cls, how):
        Car.mem[cls.MANAGER + 0x2D] = how


class Sound:
    SLOT, IS, WAIT, WAITS_FROM, CARPLAY, RADIO = 0xC1958, 0x20A000, 0x20B000, 0x18C0C, 0x5D, 0x11
    there = signalled = waits = False
    asked, apps = 0, {}
    told, goes, spans = [], [], []

    @classmethod
    def code(cls, there):
        if not cls.there:
            return
        for at, words in ((0x21DF4, (0xE51FF004, stub("the source is"))), (0x21BB8, (0xE51FF004, stub("the sound starts"))),
                          (cls.WAITS_FROM, (0xE59FE004, 0xE59FF004, 0, BACK | 1, stub("the sound goes on")))):
            if there:
                uc.mem_protect(at & ~0xFFF, 0x1000, UC_PROT_ALL)
                cls.apps[at] = bytes(uc.mem_read(at, 4 * len(words)))
                w32(at, *words)
            else:
                uc.mem_write(at, cls.apps[at])
        uc.ctl_flush_tb()

    @classmethod
    def wait(cls):
        cls.spans.append(arg(1))
        its = arg(0) == cls.WAIT

        def end():
            got = its and cls.signalled
            cls.signalled &= not got
            return int(got)
        pause("sound", now + arg(1), lambda: its and cls.signalled, end)

    @classmethod
    def source(cls, zone, source):
        assert zone == 1
        Car.put(cls.IS + 0x44, 1 if source == cls.CARPLAY else 2)
        Car.put(cls.IS + 0x4C, source)

    @classmethod
    def starts(cls, zone, source):
        assert (zone, source) == (1, cls.CARPLAY)
        if cls.waits:
            cls.signalled = True
        else:
            Car.put(cls.IS + 0x44, 1)

    @classmethod
    def says(cls, what):
        assert current.foreign
        cls.told.append((what.__name__, round(now - cls.asked)))
        what(arg(1), arg(2))
        return 0

    @classmethod
    def went_on(cls):
        cls.goes.append((round(now - cls.asked), arg(0)))
        cls.waits = False

    @classmethod
    def play(cls, *car):
        cls.there, cls.waits, cls.signalled, cls.asked = True, True, False, now
        for after, what, source in car:
            soon_done.append((now + after, lambda what=what, source=source: what(1, source)))
        cls.enter(cls.WAIT, 15000, cls.WAITS_FROM)

    @classmethod
    def enter(cls, what, ms, lr):
        t = Thread(Car.get(cls.SLOT), (what, ms), "the sound")
        uc.context_restore(t.ctx)
        uc.reg_write(UC_ARM_REG_LR, lr)
        t.ctx, t.foreign = uc.context_save(), True
        threads.append(t)

    @classmethod
    def heard(cls):
        was = cls.goes[:], cls.told[:], cls.spans[:]
        for seen in (cls.goes, cls.told, cls.spans):
            seen.clear()
        return was

    @classmethod
    def same(cls, wanted):
        got = cls.heard()
        return got == wanted, got


Library.CALLS.update({
    "?Wait@NWaitObject@@QBAHK@Z": Sound.wait, "the source is": lambda: Sound.says(Sound.source),
    "the sound starts": lambda: Sound.says(Sound.starts), "the sound goes on": Sound.went_on,
    "accept": Library.accept, "select": Library.select, "recv": Library.recv, "closesocket": Library.closesocket,
    "ioctlsocket": lambda: 0, "VirtualAllocEx": Library.allocate, "FlushInstructionCache": lambda: 1,
})


class Map:
    data = Path(__file__).parent
    on = False
    reads, slow, slowed = 0, 0, None
    drawn = []
    block = Library.ROOM

    @classmethod
    def install(cls):
        cls.on = True
        if not Library.there:
            Library.begin()
            Library.server()

    @staticmethod
    def offered():
        return len(Library.told.get("displays", ())) == 2

    @classmethod
    def word(cls, name):
        hook = u32(Library.SERVER + 0x1C)
        if hook >= Library.ROOM:
            cls.block = u32(hook + 8)
        words = ("magic input lib pinch on key_wanted placed left top width height by_x by_y "
                 "infos came ended put start settings_bytes room ring").split()
        return cls.block + 4 * words.index(name)

    @staticmethod
    def asks():
        return [c for c in Library.commands if c["type"] == "forceKeyFrame"]

    @staticmethod
    def lose():
        at = Map.word("put")
        w32(at, u32(at) + 0x200000)

    @staticmethod
    def flips(ms):
        before = len(Cluster.flips)
        advance(ms)
        return len(Cluster.flips) - before

    @staticmethod
    def mark(name):
        path = real(HOME + "data\\map." + name)
        return Path(path).read_bytes().decode() if os.path.exists(path) else None

    @classmethod
    def check_image(cls):
        def place_():
            return cls.drawn[-1] % (100 * math.pi)
        assert Cluster.active() and until(lambda: place_() < 98, 20000)
        pixels = uc.mem_read(Cluster.buffers[Cluster.regs[0x1B6]], 640 * 480 * 4)
        check("the map has clear borders above and below", not any(pixels[:40*2560]) and not any(pixels[424*2560:]))
        lines = [list(map(int, line.split())) for line in (cls.data / "map.txt").read_text().splitlines()]
        n = int(place_())
        expected = [a + (b - a) * (place_() - n) for a, b in zip(lines[n], lines[n + 1])]
        measured = []
        for y in range(40, 424, 32):
            for x in range(0, 640, 40):
                offsets = ((row * 640 + col) * 4 for row in range(y, y + 32, 4) for col in range(x, x + 40, 4))
                measured.append(sum(29*pixels[i] + 150*pixels[i+1] + 77*pixels[i+2] for i in offsets) / (80 * 256))
        error = max(abs(a - b) for a, b in zip(expected, measured, strict=True))
        check("map luminance matches the independent FFmpeg fixture", error < 5, error)


uc.hook_add(UC_HOOK_CODE, on_call, begin=STUBS, end=STUBS + 0xEFFF)


def can_decode(d_):
    return d_.state == 3 and len(d_.inputs) >= max(1, len(d_.burst)) and d_.free_out and now >= d_.ready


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
    receiver, slot = links[signal][:2]
    meta = call(u32(u32(receiver)), receiver)
    strings, data = u32(meta + 4), u32(meta + 8)
    text = lambda i: bytes(uc.mem_read(strings + 16 * i + i32(strings + 16 * i + 12), i32(strings + 16 * i + 4))).decode()
    ids = {text(u32(data + 4 * (u32(data + 20) + 5 * i))) + "()": i for i in range(u32(data + 16))}
    w32(SCRATCH, 0, *[SCRATCH + 64 + 4 * i for i in range(len(values))])
    if values:
        w32(SCRATCH + 64, *values)
    Direct.in_render = signal == "afterRendering()"
    if signal == "sceneGraphInvalidated()":
        Direct.textures.clear()
        Direct.pending_gpu.clear()
    call(u32(meta + 12), receiver, 0, ids[slot], SCRATCH)
    Direct.in_render = False
    if signal == "frameSwapped()":
        Direct.swap_seq += 1
        Direct.prune_gpu()


beside = None


def advance(ms):
    global now, updates
    end = now + ms
    while True:
        if beside:
            beside.step()
        decode(Decoder)
        Car.round()
        for x in sorted((x for x in soon_done if x[0] <= now), key=lambda x: x[0]):
            soon_done.remove(x)
            x[1]()
        while pending:
            fn, a = pending.pop(0)
            threads.append(Thread(fn, a, "callback"))
        while born:
            fn, a, h = born.pop(0)
            threads.append(Thread(fn, (a,), "thread at %x" % fn))
            threads[-1].handle, threads[-1].foreign = h, Library.ROOM <= fn < Library.END
        ran = False
        for t in list(threads):
            if t in threads and (t.wake <= now or (t.on and t.on())):
                resume(t)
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
        soon += [Decoder.ready] * (Decoder.ready > now) + [now] * bool(can_decode(Decoder))
        soon += [Direct.delay_render_until] * (Direct.delay_render_until > now)
        now = max(now + .01, min(soon + ([beside.wakes()] if beside else [])))


def until(what, ms=20000):
    end = now + ms
    while now < end and not what():
        advance(50)
    return bool(what())


LAYOUTS = {
    0: (0, 0, 0, 0, 0, 0, 0),
    2: (0, 0, 0, 0, 0, 0, 2),
    3: (8, 320, 748, 576, 8, 499, 3),
    4: (10, 56, 748, 856, 10, 56, 4),
    7: (0, 0, 0, 0, 0, 0, 7),
}


def place(state, takes=100):
    global layout
    layout = LAYOUTS[state]
    emit("notifyWillSetWidgetState()")
    advance(takes)
    emit("notifyDidSetWidgetState()")


requests = []
marked = []
fails = []
start_mark = lambda: os.path.exists(real(HOME + "data\\start-try"))


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(detail)))
    if not ok:
        fails.append(what)


def start(before=lambda: None, initial_state=3, wait_ms=600, during_qt=None, again=False, by_unit=False):
    global gui, layout
    os.makedirs(real("\\HDD7\\Qt"), exist_ok=True)
    for old in ("SD2#APL#DiPO.exe", "programs.txt", "copy-0001.log"):
        put(HOME + "data\\out\\" + old, b"old")
    layout = LAYOUTS[initial_state]
    cmd = alloc(256)
    wput(cmd, '0x00000004 0x000000E5 "" "" %d:3:1:0:0x0a:2' % by_unit)
    if not again:
        Car.begin()
        Dim.begin()
        Drive.begin()
        if Library.there:
            Library.server()
    if STORY.startswith(("cluster", "map_", "song", "rival_cluster", "reconnect")) or STORY in (
        "reopen_cluster", "boot_worker_failed", "boot_touch_failed", "autolaunch", "speed", "speed8", "meter", "popupshort", "popupwrap", "unplugcluster",
        "frame_delay8"
    ):
        Map.install()
    before()
    if not again:
        Menu.begin()
    failed = STORY in ("noivi", "nogl", "noqml", "nocommand", "direct_no_egl") or STORY in MISSING_RENDERER
    Car.delay_qt = failed or during_qt is not None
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


def relaunch(killed=False, **how):
    global exiting
    if killed:
        stacks.append(gui.place)
    else:
        if not exiting:
            host_quit()
            advance(4000)
        assert exit_state.get("rc") == 0, exit_state
    for t in [t for t in threads if not t.foreign]:
        threads.remove(t)
        stacks.append(t.place)
    exiting = 0
    for h in [h for h, f in files.items() if f != "thread"]:
        del files[h]
    views.clear()
    if Decoder.use:
        soon_done.clear()
        pending.clear()
        Decoder.use, Decoder.state, Decoder.transition_delay = "", 1, 0
        Decoder.buffers, Decoder.inputs, Decoder.free_out = {0: [], 1: []}, [], []
    for left in (Direct.images, Direct.textures, Direct.syncs, Direct.pending_gpu, Cluster.surfaces, Cluster.buffers, Cluster.reserved):
        left.clear()
    Direct.wait_failure = Direct.gl_error = Direct.draw_failure = Cluster.restore_failures = 0
    Arbiter.kept = False
    for state in (exit_state, locks, owned_mutexes, timers, links, props, drawn, tiles, requests, marked, shows):
        state.clear()
    uc.mem_write(base, image)
    uc.ctl_flush_tb()
    start(again=True, **how)


press = lambda at=1: emit("touched(int)", at)
now_is = lambda *ks: tuple(props.get(n) for n in ks)
place_of = lambda x, y, w, h: (x, 1024 - y - h, w, h)
picture_size = lambda: struct.unpack_from("<6I", Car.mem, Car.CLIENT + 0x160)
told = lambda: struct.unpack_from("<4I", Car.mem, Car.TOLD + 0x18)


def sizes_right():
    client = Car.get(Car.CLIENT_PTR)
    ours = "rc" not in exit_state and props.get("car") != -3 and not props.get("fault")
    there = Car.get(Car.SESSION) > 2 and Car.size[1] == 480
    return ((not Car.get(client + 0x2C) or
             struct.unpack_from("<4I", Car.mem, Car.get(client + 0x2C) + 0x18) == (Car.OURS if ours else Car.UNIT)[:4]) and
            struct.unpack_from("<6I", Car.mem, Car.get(client + 0x3C) + 0x60) == (Car.OURS if ours and not there else Car.UNIT))


def apart():
    return [(hex(a), n) for a, n in Car.written if not (Car.CLIENT + 0x160 <= a < Car.CLIENT + 0x178 or Car.TOLD + 0x10 <= a < Car.TOLD + 0x28)]


def connected(first_size=True):
    start(before=(lambda: None) if first_size else Car.connect, initial_state=3, wait_ms=900)
    check("launching in tile automatically requests full screen without resizing DiPO",
          len(requests) == 1 and shows and 350 <= requests[0] - shows[0] <= 400 and
          not apart() and not Car.says and sizes_right(),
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
    if layout != LAYOUTS[4]:
        place(4)
    check("the page says that it asks", until(lambda: props["live"] == 1, 1500), props)
    check("the picture comes, in its place", until(lambda: "at" in drawn, 5000) and drawn["at"] == place_of(*where) and now_is("live", "pictureHeight") == (2, where[3]), (drawn, props))


def boot_phone():
    reads = []
    Car.on_read = lambda addr: reads.append((addr, Car.get(Car.SESSION)))

    def during_qt():
        advance(500)
        advance(9500)
        sessions = [value for addr, value in reads if addr == Car.SESSION]
        check("the worker observes the current connection during a slow Qt launch",
              sessions and sessions[-1] == (1 if STORY == "boot_empty" else 4), sessions)
        check("only code verification and phone discovery run before Qt finishes",
              all(0x1E000 <= addr < 0x38000 or addr == Car.SESSION for addr, _ in reads) and
              len(process_scans) == 1 and len(threads) == 1)
        reads.clear()
        if STORY == "boot_rival":
            running.append("Lysview.exe")
        elif STORY == "boot_replaced":
            running.insert(2, "replacement.exe")
            Car.ID += 1
            Car.put(0x1E000, 0)
        elif STORY == "boot_camera":
            Car.put(Car.STATUS, 0)

    start(before=Car.connect if STORY != "boot_empty" else lambda: None,
          initial_state=4, during_qt=during_qt)
    if STORY in ("boot_rival", "boot_replaced"):
        expected = {"boot_rival": -3, "boot_replaced": -2}[STORY]
        check("a changed process or competing owner drops the early handle",
              props["car"] == expected and not props["requested"] and not Car.says and not Car.written and
              "DiPO.exe" not in files.values() and not owned_mutexes.get("CarPlayCoreOwner"), props)
        return
    check("setup rechecks current state without repeating code verification",
          any(addr == Car.CLIENT_PTR for addr, _ in reads) and not any(addr == 0x1E000 for addr, _ in reads))
    if STORY == "boot_camera":
        check("the current camera or call blocks activation", props["covered"] and not props["requested"] and
              not apart() and not Car.says and not requests, props)
    elif STORY == "boot_empty":
        check("an absent phone waits at the full size without a display claim",
              now_is("car", "size", "requested") == (1, 2, 1) and not Car.says, props)
    else:
        check("an early phone starts without a tap", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


boot_empty = boot_rival = boot_replaced = boot_camera = boot_phone


def boot_worker_failed():
    start(initial_state=4, wait_ms=100)
    check("nothing is touched while a thread cannot be started", props["car"] == 0 and not props["requested"] and
          "CarPlayCoreOwner" not in owned_mutexes and not Car.written and not Car.says, props)
    check("it is tried again", until(lambda: not thread_fails, 2000))
    comes_back("a thread that could not be started", 9000, plug=True)
    check("and so is the map", until(Cluster.active, 3000))


boot_touch_failed = boot_worker_failed


def boot_never():
    thread_fails.extend([4] * 100)
    start(initial_state=4)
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


def resumed(phone=True, wait_ms=1000, **how):
    how = dict(initial_state=2, by_unit=True, wait_ms=wait_ms) | how
    start(before=Car.connect if phone else lambda: None, **how)


def asks_once(within, what="the bar asks once for full screen, with the mark on the disk"):
    came = until(lambda: requests, within)
    advance(8000)
    check(what, came and len(requests) == 1 and marked == [True], (requests, marked, props))


def plays_in_full():
    place(4)
    check("CarPlay opens in full screen without a tap", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def stays_out(what, ms=20000):
    advance(ms)
    check(what, not requests and not props["requested"] and not Car.says and not apart(), (requests, props))


def resumed_there():
    resumed()
    check("the unit gets time to show its home screen first", not requests and not start_mark(), requests)
    check("full screen is asked for with the mark on the disk", until(lambda: requests, 3000) and marked == [True], marked)
    plays_in_full()
    advance(5000)
    check("with one request", len(requests) == 1, requests)


def resumed_later():
    resumed(phone=False)
    stays_out("without an iPhone the bar stays as it is", 300000)
    check("and nothing is marked", not start_mark())
    Car.connect()
    check("an iPhone that comes later opens full screen", until(lambda: requests, 2000) and marked == [True], marked)
    plays_in_full()
    advance(5000)
    check("with one request", len(requests) == 1, requests)


def resumed_unanswered():
    resumed()
    asks_once(3000)
    advance(100000)
    check("the mark stays while a crash would still be a bad start", start_mark())
    advance(20000)
    check("and goes when it has run well", not start_mark() and len(requests) == 1, requests)
    Car.unplug()
    advance(3000)
    Car.connect()
    advance(5000)
    check("another iPhone connection does not ask again", len(requests) == 1, requests)
    place(3)
    check("a tap on the bar opens it as before", until(lambda: len(requests) == 2, 1500), requests)
    plays_in_full()


def resumed_unplaced():
    resumed(initial_state=0, wait_ms=2000)
    check("nothing is asked before the app has a place", not requests and not start_mark(), requests)
    place(2)
    asks_once(3000)
    plays_in_full()


def resumed_tile():
    resumed(initial_state=3)
    check("an open tile asks as before, with the mark on the disk", len(requests) == 1 and marked == [True], marked)
    plays_in_full()


def resumed_camera():
    word = {"resumed_camera": 0, "resumed_message": 5}[STORY]
    start(before=lambda: (Car.connect(), Car.put(Car.STATUS, word)), initial_state=2, by_unit=True)
    stays_out("nothing is asked while the car has the screen")
    check("and nothing is marked", props["covered"] and not start_mark(), props)
    Car.said(6)
    over = now
    asks_once(3000)
    check("only when the car is done with the screen", requests[0] - over >= 500, (requests, over))
    plays_in_full()


resumed_message = resumed_camera


def resumed_reversing():
    resumed(phone=False)
    for word, ms in ((0, 6000), (6, 400), (0, 5000), (6, 300), (0, 4000)):
        Car.menu(word)
        advance(ms)
        if word:
            check("a short stop between two gears is not the end", not requests, requests)
        elif not Car.phone():
            Car.connect()
    place(7)
    advance(500)
    check("the camera moves the app without ending the wait", not requests and props["covered"], (requests, props))
    place(2)
    Car.menu(6)
    asks_once(3000)
    plays_in_full()


def resumed_reversing_again():
    resumed(phone=False)
    Car.menu(0)
    advance(3000)
    Car.connect()
    for ms in (450, 500, 550, 600):
        advance(3000)
        Car.menu(6)
        advance(ms)
        Car.menu(0)
        advance(1000)
        check("the camera keeps the screen when it comes back after %d ms" % ms, not requests and not start_mark(), requests)
    Car.menu(6)
    asks_once(3000)
    plays_in_full()


def resumed_by_hand():
    start(before=Car.connect, initial_state=2)
    stays_out("opened by hand, the bar asks for nothing")
    place(3)
    check("and its tile opens as before, without a mark", until(lambda: requests, 1500) and marked == [False], marked)
    plays_in_full()


def resumed_home():
    resumed()
    until(lambda: requests, 3000)
    plays_in_full()
    place(3)
    advance(5000)
    place(2)
    advance(20000)
    check("after Home the bar does not ask again", len(requests) == 1 and not props["requested"], (requests, props))


def resumed_touched():
    resumed(phone=False)
    place(3)
    advance(300)
    place(2)
    requests.clear()
    Car.connect()
    stays_out("once the driver has done something the bar is quiet")
    check("and nothing is marked", not start_mark())



def resumed_guard():
    resumed()
    until(lambda: requests, 3000)
    plays_in_full()
    for _ in range(2):
        for _ in range(2):
            relaunch(killed=True, initial_state=2, by_unit=True)
            check("the start after a bad one tries again by itself", until(lambda: requests, 3000) and marked == [True], marked)
        relaunch(killed=True, initial_state=2, by_unit=True)
        advance(20000)
        check("the start after three bad ones asks for nothing", not requests and not start_mark(), (requests, props))
        place(3)
        check("and opens by hand as before", until(lambda: requests, 1500) and marked == [False], marked)
        place(2)
        relaunch(killed=True, initial_state=2, by_unit=True)
        check("the one after that tries again", until(lambda: requests, 3000) and marked == [True], marked)



def resumed_guard_tile():
    put(HOME + "data\\start-try", b"3")
    resumed(initial_state=3, wait_ms=20000)
    check("an open tile is quiet after three bad starts, too", not requests and not start_mark(), requests)
    emit("fullScreenAsked()")
    check("its button works", len(requests) == 1 and marked == [False], marked)
    plays_in_full()


def resumed_guard_full():
    put(HOME + "data\\start-try", b"3")
    resumed(initial_state=4, wait_ms=20000)
    stays_out("a full view is quiet after three bad starts, too", 90000)
    comes_back("the quiet time", 20000)
    check("with the mark on the disk", start_mark())
    relaunch(killed=True, initial_state=4, by_unit=True)
    advance(110000)
    check("another bad start is followed by a quiet one again", not props["requested"] and not requests, props)
    comes_back("the second quiet time", 30000)
    advance(121000)
    check("two good minutes clear the mark", not start_mark() and props["live"] == 2, props)


def resumed_even_tick():
    resumed()
    asks_once(3000)
    check("the mark stays after the request", start_mark())


def resumed_clean_exit():
    resumed()
    until(lambda: requests, 3000)
    plays_in_full()
    relaunch(initial_state=2, by_unit=True)
    check("a proper end is not a bad start", not start_mark() and until(lambda: requests, 3000) and marked == [True], marked)


def resumed_read_only():
    resumed()
    stays_out("without a mark on the disk nothing is asked", 130000)
    place(3)
    check("and the tile opens as before", until(lambda: requests, 1500), requests)
    plays_in_full()



def resumed_read_only_full():
    resumed(initial_state=4)
    stays_out("without a mark on the disk a full view waits", 110000)
    comes_back("the wait", 20000)


def surface_killed():
    put(HOME + "data\\plain-try")
    start()
    check("a start that ended before its first picture does not make the next one heavier", shows and "samples" not in props, props)
    marks = lambda: {f.name: f.stat().st_mtime_ns for f in Path(real(HOME + "data")).iterdir() if f.is_file()}
    known = marks()
    for _ in range(3):
        Direct.withhold_swaps = 10 ** 9
        relaunch(killed=True)
        check("nor do more of them once a picture has come", shows and "samples" not in props, props)
    Direct.withhold_swaps = 0
    relaunch(killed=True)
    check("and the disk is written once, not at each start", marks() == known, (known, marks()))


surface_stale = surface_killed


def surface_fails():
    Direct.withhold_swaps = 10 ** 9
    for n in range(2):
        if n:
            relaunch(initial_state=3, by_unit=True)
        else:
            resumed(initial_state=3)
        check("start %d asks for full screen without a picture" % (n + 1), until(lambda: requests, 3000) and shows and "samples" not in props, (requests, props))
        place(2)
        advance(8000)
        place(4)
        advance(8000)
    Direct.withhold_swaps = 0
    for _ in range(3):
        relaunch(initial_state=3, by_unit=True)
        check("after two such starts the surface with 8 samples stays, and the app still opens by itself",
              props.get("samples") == 8 and until(lambda: requests, 3000), (requests, props))
        place(4)
        advance(121000)


surface_black = surface_fails


def usb_preconnected_wired():
    connected(False)
    check("the preconnected phone starts in fullscreen", until(lambda: props["live"] == 2, 4500), props)
    advance(3000)
    check("wired playback stays live with one request and no native takeover",
          props["live"] == 2 and Decoder.made > 100 and len(Car.asked_phone) == 1 and
          not Car.asked_menu and not requests, (props, Decoder.made, Car.asked_phone, Car.asked_menu, requests))


def usb_preconnected_gap():
    owner = Car.SCREEN + 0x1C
    Car.first_burst = 4
    start(before=Car.connect, initial_state=2, wait_ms=2500)
    check("the hidden app leaves the connected adapter alone",
          Car.get(Car.SESSION) == 4 and Car.get(owner) == 0 and not apart() and not requests, props)
    place(4)
    check("full view starts the adapter splash", until(lambda: props["live"] == 2, 4500), props)
    advance(600)
    check("the first request decoded only the splash",
          len(Car.sent) == Decoder.made == 4 and len(Car.asked_phone) == 1, (Car.sent_at, Decoder.made))
    Car.car_takes(0)
    Car.phone_sends = False
    advance(1534)
    check("the app holds the gap without asking again",
          props["requested"] and props["reconnecting"] and Car.get(owner) == 3 and not Car.stream and
          len(Car.asked_phone) == 1 and not requests, (props, Car.get(owner), Car.asked_phone, requests))
    Car.phone_sends = True
    Car.phone_takes()
    advance(2000)
    check("the phone stream is adopted without a factory trigger or another request",
          props["live"] == 2 and Decoder.made > 4 and len(Car.asked_phone) == 1 and
          not Car.asked_menu and not requests, (props, Decoder.made, Car.asked_phone, Car.asked_menu, requests))


def usb_native_first():
    global layout
    kind = STORY.removeprefix("usb_native_")
    connected()
    owner = Car.SCREEN + 0x1C
    if kind == "transition":
        Car.put(Car.SESSION, 3)
        advance(120)
        check("the temporary owner precedes session four", Car.get(owner) == 3)
        Car.put(Car.SESSION, 4)
        Car.put(Car.INPUT + 0x40, 0)
    else:
        advance(350)
    check("the app holds only the temporary owner before the native menu opens",
          Car.get(Car.SESSION) == 4 and Car.get(owner) == 3 and not Car.asked_phone and not Car.says, props)
    Car.mem[Car.ASK_NOT] = 0
    if kind == "after":
        place(7)
    Car.said(3)
    if kind == "stream":
        Car.phone_takes()
    elif kind == "changed":
        advance(100)
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
    elif kind == "silent":
        Car.answers = False
    elif kind == "staged":
        def camera_after_stage(address):
            if Car.get(Car.STATUS) == 6:
                Car.on_read = None
                Car.said(0)
        Car.on_read = camera_after_stage
    if kind in ("home", "camera", "rival"):
        usb_interruption(kind)
        if kind in ("camera", "rival"):
            place(7)
    elif kind == "expired":
        emit("notifyWillSetWidgetState()")
        advance(1700)
        check("the native handback waits for the destination layout", not Car.says and not Car.asked_phone)
        layout = LAYOUTS[7]
        emit("notifyDidSetWidgetState()")
    elif kind != "after":
        place(7)
    advance(2500)
    black = kind not in ("home", "camera", "staged")
    check("the app lets go without a hidden claim, and asks for the screen where the page is black",
          not props["requested"] and not Decoder.given and len(requests) in ((1, 2, 3) if black else (0,)) and
          sizes_right() and
          not any(a in (Car.ASK, Car.ASK_KIND, Car.ASK_NOT) for a, _ in Car.written), (requests, props))
    if kind in ("transition", "after", "stream"):
        check("the native page receives exactly one stream without restarting an existing one",
              Car.stream and Car.get(Car.STATUS) == 3 and Car.get(owner) == 3 and
              len(Car.asked_phone) == int(kind != "stream") and Car.says == ([3] if kind == "transition" else []),
              (Car.stream, Car.get(Car.STATUS), Car.get(owner), Car.asked_phone, Car.says))
    else:
        check("an interrupted or unanswered handback preserves the current screen",
              not Car.stream and not Car.says and not Car.asked_phone and
              not Car.on_read and Car.get(Car.STATUS) == {"camera": 0, "staged": 0}.get(kind, 3),
              (Car.stream, Car.says, Car.asked_phone, Car.get(Car.STATUS)))


usb_native_transition = usb_native_after = usb_native_stream = usb_native_first
usb_native_home = usb_native_camera = usb_native_rival = usb_native_first
usb_native_expired = usb_native_changed = usb_native_staged = usb_native_silent = usb_native_first


def usb_interruption(kind):
    global layout
    if kind == "partial":
        layout = (10, 56, 748, 480, 10, 56, 4)
        emit("notifyDidSetWidgetState()")
    elif kind == "will":
        emit("notifyWillSetWidgetState()")
    elif kind == "shutdown":
        host_quit()
    elif kind == "home":
        place(3, 0)
    elif kind == "gl":
        Direct.delay_render_until = now + 20000
        emit("sceneGraphInvalidated()")
    elif kind == "rival":
        running.append("Lysview.exe")
    elif kind == "lent":
        Car.put(Car.SCREEN + 0x1C, 1)
    else:
        Car.said(0)


def usb_spontaneous():
    before = len(Car.asked_menu)
    Car.phone_takes()
    if len(Car.asked_menu) != before:
        place(7)
        Car.said(3)
        return False
    return True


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
        kind = STORY.split("_")[-1]
        usb_interruption(kind)
        advance(1800)
        check("an interrupted connection cannot make a late request",
              not Car.says and not Car.asked_phone and not requests and not props["pictureHeight"] and
              Car.get(Car.SCREEN + 0x1C) == (2 if kind in ("camera", "call") else int(kind == "lent")), props)
        return
    if STORY in ("usb_settle_stage", "usb_settle_input"):
        advance(1800)
        check("an identity change invalidates the request even if the original identity reappears",
              not Car.says and not Car.asked_phone and not requests and not props["requested"], props)
        return
    advance(ready + 999 - now)
    check("a new stage four phone keeps full height without opening the display during stabilization",
          picture_size() == Car.OURS and told() == Car.OURS[:4] and not Car.says and not Car.asked_phone and
          Car.get(Car.SCREEN + 0x1C) == 3 and "DIPOQUEUEMEM" in files.values(), props)
    check("one request follows a full second of stable phone identity",
          until(lambda: Car.asked_phone, 150) and 1000 <= Car.asked_phone[0] - ready < 1150, Car.asked_phone)
    live()
    check("direct USB keeps full height and does not ask Sensus to reopen", Car.says == [3] and not requests)


usb_settle_stage = usb_settle_input = usb_settle_preconnected = usb_settle
usb_settle_camera = usb_settle_lent = usb_settle


def usb_firstdraw():
    Direct.delay_render_until = now + 20000
    start(initial_state=4, wait_ms=2500)
    Car.connect()
    advance(600)
    check("no guard or display change before the first full render",
          props["requested"] and not apart() and not Car.says and "DIPOQUEUEMEM" not in files.values())
    check("a phone taking the unprepared display still opens the native menu", not usb_spontaneous())
    advance(800)
    check("the native page would be black, so the app asks for the screen",
          now_is("layoutState", "requested") == (7, 0) and requests and not Car.says, props)


def usb_early():
    kind = STORY.removeprefix("usb_early_")
    if kind == "manual":
        autolaunch_timeout()
        requests.clear()
        emit("fullScreenAsked()")
        check("the button requests fullscreen", len(requests) == 1, requests)
        requests.clear()
        place(4)
        advance(600)
        Car.connect()
    else:
        connected()
    owner = Car.SCREEN + 0x1C
    if kind == "stock":
        Car.size = (748, 480)
    advance(330)
    check("the ring is ready and the phone is recorded before its first word",
          Car.get(owner) == 3 and "DIPOQUEUEMEM" in files.values() and not Car.says and not Car.asked_phone and
          not Car.mem[Car.ASK] and not Decoder.given, props)
    if kind == "second_word":
        Car.put(owner, 0)
        advance(9)
        check("the phone can report car ownership again while connecting", Car.get(owner) == 3)
    if kind in ("partial", "shutdown", "gl"):
        usb_interruption(kind)
        advance(700)
        check("leaving before a request releases the temporary owner",
              not Car.get(owner) and sizes_right() and not Car.says and not Car.asked_phone and
              not requests, (props, Car.get(owner), Car.says))
        if kind == "shutdown":
            check("shutdown does not wait for an unrequested stream", exit_state.get("rc") == 0, exit_state)
            return
        check("factory takeover is available again", not usb_spontaneous())
        advance(1500)
        check("only the black page asks for the screen after factory takeover", len(requests) in (1, 2, 3) and
              not props["requested"] and not props["pictureHeight"] and not Car.says, (requests, props))
        return
    Car.picture_delay = 0
    check("the first spontaneous word cannot trigger the native page", usb_spontaneous())
    check("the first keyframe reaches the decoder without asking the phone",
          until(lambda: props["live"] == 2 and "at" in drawn, 800) and Decoder.given[0] == Car.sent[0] and
          not Car.asked_menu and not requests and not Car.asked_phone and Car.says == [3] and
          not any(a in (Car.ASK, Car.ASK_KIND, Car.ASK_NOT) for a, _ in Car.written) and
          props["pictureHeight"] == Car.size[1], (props, Car.says, Car.asked_phone))
    if kind != "stock":
        check("the first unsolicited stream starts touch input", tap())
    place(3)
    advance(1200)
    check("Home releases an adopted stream exactly once", not Car.stream and not Car.get(owner) and
          not props["requested"] and Car.says == [3, 6] and sizes_right() and not requests, props)


usb_early_manual = usb_early_stock = usb_early_second_word = usb_early
usb_early_partial = usb_early
usb_early_shutdown = usb_early_gl = usb_early


def usb_early_race():
    kind = STORY.removeprefix("usb_early_")
    connected()
    owner = Car.SCREEN + 0x1C
    if kind == "race":
        check("ring setup is in progress", until(lambda: getattr(Car, "opening_ring", False), 500))
        emit("notifyWillSetWidgetState()")
    elif kind == "blocked":
        Car.blocked_write = owner
    else:
        Car.put(Car.SCREEN + 0x58, 0)
        if kind == "camera_menu":
            Car.said(0)
    advance(600)
    check("no blind owner write through a transition or protected menu",
          (owner, 4) not in Car.written and not Car.says and not Car.asked_phone and not requests, props)
    if kind == "empty_menu":
        Car.put(Car.SCREEN + 0x58, 6)
        check("a stale camera value clearing before the wired ask permits one normal start",
              until(lambda: props["live"] == 2, 3000) and len(Car.asked_phone) == 1 and not Car.asked_menu, props)
    else:
        advance(1600)
        check("a blocked owner, pending layout or camera cannot start playback",
              not Car.says and not Car.asked_phone and not props["pictureHeight"] and not requests, props)


usb_early_blocked = usb_early_empty_menu = usb_early_camera_menu = usb_early_race


def usb_spontaneous_during_claim():
    connected()
    Car.picture_delay = 0

    def begin_before_notification(address):
        if Car.mem[Car.ASK] == 1:
            Car.on_read = None
            Car.phone_takes()

    Car.on_read = begin_before_notification
    advance(3000)
    check("a spontaneous start overtakes the prepared ask without another phone request",
          not Car.on_read and not Car.mem[Car.ASK] and not Car.asked_phone and not Car.asked_menu and
          not requests and Car.says == [3], (Car.says, Car.asked_phone, Car.asked_menu))
    check("the original keyframe survives the concurrent start",
          props["live"] == 2 and Decoder.made and Decoder.given[0] == Car.sent[0] and tap(), props)


def usb_spontaneous_during_yield():
    connected()
    owner = Car.SCREEN + 0x1C
    check("a temporary owner precedes Home",
          until(lambda: Car.get(owner) == 3, 500) and not Car.asked_phone and not Car.says, props)
    reads = 0
    writes = len(Car.written)

    def begin_during_owner_check(address):
        nonlocal reads
        if address == owner:
            reads += 1
            if reads == 2:
                Car.on_read = None
                Car.phone_takes()

    Car.on_read = begin_during_owner_check
    place(3, 0)
    advance(1800)
    check("Home never overwrites a stream that begins during the final owner check",
          not Car.on_read and Car.stream and Car.get(owner) == 3 and not props["requested"] and
          (owner, 4) not in Car.written[writes:] and not Car.asked_phone and not Car.asked_menu and
          not requests and not Decoder.given, (props, Car.get(owner), Car.written[writes:]))


def usb_reassert():
    kind = STORY.removeprefix("usb_reassert_")
    connected()
    check("the direct phone is asked once", until(lambda: Car.asked_phone, 1500) and Car.says == [3])
    owner = Car.SCREEN + 0x1C
    advance(Car.asked_phone[0] + 44 - now)
    before = len(Car.written)
    Car.put(owner, 0)
    if kind == "camera":
        Car.said(0)
    if kind == "menu":
        Car.put(Car.SCREEN + 0x58, 1)
    advance(12)
    if kind != "usb_reassert":
        check("an interruption or an expired answer interval prevents reassertion",
              (owner, 4) not in Car.written[before:] and Car.get(owner) != 3 and Car.says == [3], Car.written[before:])
        return
    check("the phone owner returns promptly without another ask",
          Car.get(owner) == 3 and Car.written[before:] == [(owner, 4)] and Car.says == [3], Car.written[before:])
    check("ordinary wired playback starts and Sensus stays on the app",
          until(lambda: props["live"] == 2, 1200) and len(Car.asked_phone) == 1 and not Car.asked_menu and
          not requests and Car.says == [3], props)


usb_reassert_camera = usb_reassert_menu = usb_reassert


def usb_gap():
    kind = STORY.removeprefix("usb_gap_")
    connected()
    if kind != "stable":
        Car.first_burst = 4
    if kind == "spontaneous":
        advance(420)
        check("the adapter starts the splash stream", usb_spontaneous())
    live()
    if kind == "stable":
        advance(3500)
        Car.car_takes(0)
        advance(600)
        check("a sustained picture ends protection before a later owner release",
              not props["requested"] and not props["reconnecting"] and not requests and not Car.get(Car.SCREEN + 0x1C), props)
        return
    advance(3500)
    check("the emulator reaches the silent adapter loading screen",
          len(Car.sent) == Decoder.made == 4 and 180 <= Car.sent_at[-1] - Car.sent_at[0] <= 186 and
          now - Car.sent_at[-1] > 3000, (Car.sent_at, now))
    owner = Car.SCREEN + 0x1C
    before = len(Car.written)
    loss = now
    Car.put(owner, 0)
    if kind == "delayed_stop":
        soon_done.append((now + 75, Car.stop))
    elif kind == "owner_race":
        Car.stop()

        def change_during_validation(address):
            if address == Car.ASK:
                Car.on_read = None
                Car.put(owner, 2)

        Car.on_read = change_during_validation
        advance(700)
        check("a rival owner or call just before the write wins",
              not Car.on_read and Car.get(owner) == 2 and (owner, 4) not in Car.written[before:] and
              not requests and Car.says == [3], (props, Car.written[before:]))
        return
    else:
        Car.stop()
    check("the same source is protected before its next stream",
          until(lambda: props["reconnecting"] and not props["pictureHeight"] and
                Car.get(owner) == 3 and not Cluster.active(), 600) and
          now_is("requested", "stopping", "layoutState") == (1, 0, 4) and Car.says == [3],
          (props, Car.get(owner), Car.says))
    writes = len(Car.written)
    count = int(kind != "spontaneous")
    check("neither loader teardown nor protection asked for video again",
          len(Car.asked_phone) == count and not any(a in (Car.ASK, Car.STATUS) for a, _ in Car.written[before:]))
    if kind in ("screen", "client", "settings", "told", "session"):
        addr = {"screen": Car.SCREEN_PTR, "client": Car.CLIENT_PTR,
                "settings": Car.CLIENT + 0x3C, "told": Car.CLIENT + 0x2C, "session": Car.SESSION}[kind]
        if kind != "session":
            Car.mem[Car.get(addr) + 0x400:Car.get(addr) + 0x600] = Car.mem[Car.get(addr):Car.get(addr) + 0x200]
        Car.put(addr, 3 if kind == "session" else Car.get(addr) + 0x400)
        advance(1000)
        check("a replacement identity cancels the guard without claiming its screen",
              not props["requested"] and not props["reconnecting"] and not requests and Car.says == [3] and
              not any(a in (Car.ASK, Car.STATUS, owner, owner + 0x400) for a, _ in Car.written[writes:]), Car.written[writes:])
        return
    if kind in ("will", "timeout", "shutdown",
                "camera", "lent"):
        if kind != "timeout":
            usb_interruption(kind)
        advance(5300 if kind == "timeout" else 700)
        check("the idle marker is withdrawn while another owner's screen stays intact",
              Car.get(owner) == (2 if kind == "camera" else int(kind == "lent")) and
              not requests and Car.says == [3] and len(Car.asked_phone) == count and sizes_right(),
              (props, Car.get(owner), Car.says))
        if kind == "shutdown":
            check("the process exits cleanly while waiting for the real stream", exit_state.get("rc") == 0, exit_state)
            return
        check("a cancelled wait never requests fullscreen or resumes on a timer",
              not props["requested"] and not props["reconnecting"] and not props["pictureHeight"], props)
        if kind == "timeout":
            check("factory CarPlay can use the next phone stream", not usb_spontaneous())
            advance(1500)
            check("the native page is black, and the app asks for the screen", len(requests) in (1, 2, 3) and
                  Car.says == [3] and not props["requested"], (requests, props))
        return
    advance(loss + 1534 - now)
    check("no scheduled claim follows a silent splash", len(Car.asked_phone) == count and Car.says == [3] and
          not requests and Car.get(owner) == 3 and not props["pictureHeight"], props)
    if kind == "touch":
        Car.put(Car.INPUT + 0x38, 0)
    if kind == "repeat":
        Car.first_burst = 4
    Car.phone_sends = False
    check("the second phone word never requests the factory page", usb_spontaneous())
    advance(165)
    Car.phone_sends = True
    Car.picture_delay = 0 if kind != "no_key" else 20000
    check("the adapter starts the real stream under the same owner", usb_spontaneous())
    if kind == "no_key":
        advance(13500)
        check("missing keyframes time out without another ask",
              not props["requested"] and len(Car.asked_phone) == count and not requests and not Car.stream, props)
        return
    check("the first real keyframe reaches the decoder with no fresh claim",
          until(lambda: props["pictureHeight"] == Car.size[1] and props["live"] == 2, 750) and
          len(Decoder.given) > 4 and Decoder.given[4] == Car.sent[4] and not props["reconnecting"] and
          not requests and not Car.asked_menu and len(Car.asked_phone) == count and
          Car.says == ([3, 3] if kind == "touch" else [3]) and
          not any(a in (Car.ASK, owner, Car.ASK_KIND, Car.ASK_NOT) for a, _ in Car.written[writes:]),
          (props, Car.says, Car.written[writes:]))
    if kind == "repeat":
        advance(2000)
        Car.car_takes(0)
        advance(900)
        check("a second loading sequence cannot extend protection",
              not props["requested"] and not props["reconnecting"] and not requests and Car.says == [3], props)
    else:
        if kind == "usb_gap":
            check("touch is active on the real stream", tap())
            advance(4500)
            check("the new stream keeps draining without loss", not Car.lost and Decoder.made > 200, Decoder.made)
        place(3)
        advance(1200)
        check("Home releases the real stream and keeps the sizes for the next iPhone",
              not props["requested"] and not requests and not Car.stream and not Car.get(owner) and
              Car.says[-1] == 6 and sizes_right() and not Cluster.active(), props)


usb_gap_spontaneous = usb_gap_repeat = usb_gap
usb_gap_delayed_stop = usb_gap
usb_gap_will = usb_gap
usb_gap_timeout = usb_gap_shutdown = usb_gap_camera = usb_gap
usb_gap_lent = usb_gap_stable = usb_gap
usb_gap_screen = usb_gap_client = usb_gap_settings = usb_gap_told = usb_gap_session = usb_gap
usb_gap_owner_race = usb_gap_no_key = usb_gap_touch = usb_gap


def takes_itself(after, told=100):
    takes, owner = Car.car_takes, Car.SCREEN + 0x1C

    def car_takes(to):
        takes(to)
        Car.turn = turn = object()

        def says_car():
            if Car.turn is turn and not Car.stream and Car.get(owner) == 3:
                Car.put(owner, 0)

        def takes_back():
            if Car.turn is turn and Car.get(owner) in (0, 3):
                Car.event(Car.phone_takes)

        if not to:
            if Car.told_delay:
                soon_done.append((now + Car.told_delay, says_car))
            if Car.back_delay:
                soon_done.append((now + Car.back_delay, takes_back))

    Car.back_delay, Car.told_delay, Car.car_takes = after, told, car_takes


def adapter_connects():
    Car.connect()
    soon_done.append((now + 230, lambda: Car.put(Car.SESSION, 3)))
    soon_done.append((now + 310, lambda: Car.event(Car.phone_takes)))


def adapter_live():
    takes_itself(520)
    connected()
    soon_done.append((now + 420, lambda: Car.event(Car.phone_takes)))
    live()


def adapter_home():
    adapter_live()
    for back, told, grant in ((520, 100, 300), (250, 30, 15), (900, 400, 300), (None, 100, 300)):
        advance(3000)
        Car.back_delay, Car.told_delay, Car.grant_delay = back, told, grant
        what = "back %s ms, told %s ms, granted %s ms" % (back, told, grant)
        place(3)
        advance(6000)
        check("Home stays, and the car's CarPlay page is not opened: " + what, not_black() and not requests and
              now_is("requested", "live", "pictureHeight") == (0, 0, 0), (Car.asked_menu, Car.player, props))
        before = drawn["n"]
        emit("fullScreenAsked()")
        place(4)
        requests.clear()
        check("and CarPlay can be opened again: " + what,
              until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 4500) and not_black() and props["pictureHeight"] == 856,
              (Car.asked_menu, Car.player, props))
        if fails:
            return


def adapter_camera():
    adapter_live()
    for first in (0, 1, 4):
        for word in (3, 6):
            for back, told, grant in ((520, 100, 300), (250, 30, 15), (480, 300, 3000), (900, 100, 900), (None, 100, 300)):
                advance(700)
                before = camera_on(first)
                Car.back_delay, Car.told_delay, Car.grant_delay = back, told, grant
                Car.menu(word)
                check("CarPlay comes back in full view after %s, %s: back %s ms, told %s ms, granted %s ms" % (first, word, back, told, grant),
                      until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 3500) and not_black() and not requests,
                      (props, Car.asked_menu, Car.player, requests))
                if fails:
                    return


def adapter_camera_home():
    adapter_live()
    for after in (30, -40, 150, 900):
        for back, told, grant in ((520, 100, 300), (250, 30, 15), (900, 400, 300), (None, 100, 300)):
            advance(700)
            before = camera_on()
            Car.back_delay, Car.told_delay, Car.grant_delay = back, told, grant
            home_with(3 if after > 100 else 6, after)
            check("Home dismisses the camera and CarPlay comes back: %s ms from Home, back %s ms, told %s ms, granted %s ms" % (after, back, told, grant),
                  back_in_full(before, 3500), (props, requests, Car.asked_menu, Car.player))
            if fails:
                return


def adapter_return():
    takes_itself(520)
    connected()
    for time in range(3):
        before = drawn.get("n", 0)
        adapter_connects()
        check("the adapter's own start fills the screen, time %d" % time,
              until(lambda: props["live"] == 2 and drawn.get("n", 0) > before + 5, 5000) and not_black() and not requests,
              (props, Car.asked_menu, Car.player, requests))
        advance(3000)
        Car.unplug(2)
        advance(4000)
        check("without its iPhone the app waits at the full height", props["requested"] and not props["pictureHeight"] and
              told() == Car.OURS[:4], props)
        if time == 1:
            advance(9000)
            calls = work["calls"]
            advance(2000)
            check("and looks less often after a while", work["calls"] - calls < 1000, work["calls"] - calls)
        if fails:
            return



def adapter_leave():
    adapter_live()
    owner, kind = Car.SCREEN + 0x1C, STORY.removeprefix("adapter_leave_")
    advance(3000)
    if kind == "ring":
        place(3)
        advance(3000)
        played = Car.played
        running.append("Lysview.exe")
        advance(3000)
        check("another app gets the pictures", props["car"] == -3 and Car.stream and (Car.played > played or Car.player == "failed"), (props, Car.player, Car.played))
        return
    Car.back_delay, Car.told_delay = None, None
    place(3)
    advance(300)
    check("the screen is noted as the phone's for a moment", Car.get(owner) == 3 and not Car.stream)
    if kind == "quit":
        host_quit()
    else:
        Car.menu(0)
    advance(2600)
    check("the car has its screen back", Car.get(owner) == (2 if kind == "camera" else 0) and not Car.stream and
          sizes_right(), (Car.get(owner), props))
    if kind == "quit":
        check("the app ends", exit_state.get("rc") == 0, exit_state)


adapter_leave_quit = adapter_leave_camera = adapter_leave_ring = adapter_leave


def adapter_icon():
    adapter_live()
    for after, load in ((30, 0), (300, 0), (700, 0), (1300, 0), (2000, 900)):
        advance(3000)
        Car.back_delay, Car.told_delay, Car.grant_delay, Car.load_delay = None, 100, 300, load
        place(3)
        advance(after)
        asked = len(Car.asked_phone)
        place(7)
        Car.menu(3)
        check("the car's own CarPlay page still asks the phone %d ms after Home" % after,
              until(lambda: len(Car.asked_phone) > asked, 600) and until(lambda: Car.stream, 600 + load), (Car.asked_phone, props))
        check("only once, and it keeps the screen", len(Car.asked_phone) == asked + 1 and Car.get(Car.SCREEN + 0x1C) == 3,
              (Car.asked_phone, Car.get(Car.SCREEN + 0x1C)))
        advance(1500)
        Car.menu(6)
        place(3)
        advance(1500)
        emit("fullScreenAsked()")
        place(4)
        requests.clear()
        check("and OnlyCarPlay can be opened again", until(lambda: props["live"] == 2 and props["pictureHeight"] == 856, 4500), props)
        if fails:
            return


def adapter_late():
    adapter_live()
    for back in (1500, 800):
        advance(3000)
        Car.back_delay, Car.load_delay = back, 400
        place(3)
        advance(4000)
        check("the app leaves the screen to a phone that took it after %d ms" % back, Car.stream and
              (back < 1000 or Car.get(Car.SCREEN + 0x1C) == 3), Car.get(Car.SCREEN + 0x1C))
        emit("fullScreenAsked()")
        place(4)
        requests.clear()
        check("and OnlyCarPlay can be opened again", until(lambda: props["live"] == 2 and props["pictureHeight"] == 856, 6500), props)
        if fails:
            return


def adapter_call():
    adapter_live()
    advance(3000)
    Car.back_delay, Car.told_delay = None, None
    place(3)
    slowest = 0
    for time in range(20):
        advance(1500 + 7 * time)
        Car.menu(1)
        advance(700 + 3 * time)
        Car.menu(6)
        since = now
        check("the screen is noted as the phone's after a call", until(lambda: Car.get(Car.SCREEN + 0x1C) == 3, 900))
        slowest = max(slowest, now - since)
        if fails:
            return
    check("at the first look", slowest <= 310, slowest)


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
    check("an iPhone that was there before the app has no map for the driver display",
          not Map.offered() and not Cluster.writes and Cluster.restored(), (Cluster.regs, len(Cluster.writes)))


def autolaunch_no_swap():
    start(before=Car.connect, wait_ms=250)
    Direct.withhold_swaps = 1
    place(3)
    did = did_reports[-1]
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
          len(requests) == 1 and 700 <= requests[0] - did <= 750 and not apart() and not Car.says, requests)


autolaunch_late_swap = autolaunch_lost_context = autolaunch_no_swap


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
          not apart() and not Car.says, (requests, props))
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
    advance(3100)
    check("the pauses run from the first actual send", [round((b - a) / 1000) for a, b in zip(requests, requests[1:])] == [1, 2] and
          props.get("launching") == 1 and not apart() and not Car.says, (requests, props))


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
          until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000), props)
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
          until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000), props)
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
    advance(260000)
    pauses = [b - a for a, b in zip(requests, requests[1:])]
    check("an unanswered full-screen request is repeated with growing pauses, without DiPO writes",
          len(pauses) == 9 and all(ms <= pause < ms + 400 for pause, ms in
                                   zip(pauses, (1000, 2000, 4000, 8000, 16000, 32000, 64000, 64000, 64000))) and
          props.get("launching") == 0 and not apart() and not Car.says, (pauses, props))


def manual_full_retry():
    autolaunch_timeout()
    Car.connect()
    advance(300)
    requests.clear()
    emit("fullScreenAsked()")
    check("manual Open full screen fires immediately",
          len(requests) == 1 and props.get("launching") == 1, (requests, props))
    advance(1100)
    check("unanswered manual Open full screen begins with short pauses again",
          len(requests) == 2 and requests[1] - requests[0] >= 1000 and props.get("launching") == 1, (requests, props))
    place(4)
    check("granting full screen after manual retry starts CarPlay automatically",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000), props)


def autolaunch_late_grant():
    autolaunch_timeout()
    place(4)
    check("a late full screen starts CarPlay by itself", until(lambda: now_is("requested", "size") == (1, 2), 1500), props)
    Car.connect()
    live()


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
    press()
    advance(300)
    check("a short tap", Car.touches == [(1, 100, 100), (0, 100, 100)] and Car.fingers == [5], (Car.touches, Car.fingers))
    Car.touches.clear()
    way = [(200 + 5 * i, 700 - 10 * i) for i in range(40)]
    Car.touch(5, *way)
    advance(25)
    press()
    advance(600)
    check("a swipe of the same finger, from its very start, and nothing of the tap", Car.touches == [(int(i < 39), x - 10, y - 56) for i, (x, y) in enumerate(way)], Car.touches)
    Car.touches.clear()
    press()
    advance(1000)
    check("a press that the unit does not have does nothing", not Car.touches and len(Car.fingers) == 2)
    place(3)
    advance(1500)
    check("away from full view the car takes the screen back, and the phone stops", Car.says == [3, 6] and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream and Car.get(0xC2ADC) == 6, Car.says)
    check("the touches' place and cluster display are restored",
          struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480) and Decoder.freed == 1 and
          props["live"] == 0 and (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and not Cluster.reserved)
    check("Home keeps the full size for the next iPhone", sizes_right() and props["requested"] == 0, props)
    place(4)
    check("re-entering full view resumes automatically", until(lambda: props["live"] == 2, 5000) and Car.says == [3, 6, 3], Car.says)
    check("full size restored after resuming from Home", picture_size() == Car.OURS and told() == Car.OURS[:4])
    edge(748, 856)
    place(3)
    advance(7000)
    check("the call queue is free and the unit is not waiting for a signal", not Car.waits and not Car.locked and u32(Car.QUEUE + 16) == 0)
    Car.unplug()
    advance(600)
    check("the player was let go", Car.player == "none")


def edge(w, h):
    x, y = 10 + w - 1, 56 + (856 - h) // 2 + h - 1
    Car.normalized.clear()
    Car.touch(9, (x, y), (x, y))
    advance(3)
    press()
    advance(480)
    check(f"bottom-right down and up reach the correct position at {w} x {h}",
          Car.normalized == [((w - 1) / w, (h - 1) / h)] * 2, Car.normalized)


def small():
    connected(first_size=False)
    check("an iPhone that was there before keeps its size, touches with it, and that is said", now_is("car", "size") == (2, 1) and picture_size() == Car.UNIT and told() == Car.OURS[:4], (props, told()))
    live((10, 56 + 188, 748, 480))
    Car.touch(9, (10, 244), (757, 723))
    advance(3)
    press()
    advance(200)
    check("touches count from the small picture's corner", Car.touches == [(1, 0, 0), (0, 747, 479)], Car.touches)
    check("the unit's player gets every picture of its own size", len(Car.sent) - Car.played < 2 and Car.player in ("waits", "reads"), (Car.played, len(Car.sent)))
    edge(748, 480)
    check("preconnected playback cannot populate the driver display", Cluster.restored())
    Car.unplug()
    advance(1500)
    check("the iPhone is pulled out: now the size is set", now_is("car", "size", "live") == (1, 2, 0) and picture_size() == Car.OURS and Decoder.freed == 1 and Car.says == [3], (props, Car.says))
    Car.connect()
    check("and comes back with the full size, shown at once", until(lambda: props["pictureHeight"] == 856, 6000) and drawn["at"] == place_of(10, 56, 748, 856), props)
    edge(748, 856)
    check("resized center video stays on the center display", Cluster.restored())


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
        check(name + ": left alone", len(Car.says) == n and (Car.get(0xC2ADC) if first == 5 else Car.word()) == first, Car.says)
        before = drawn["n"], len(Car.fingers)
        emit("afterRendering()")
        press()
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
    comes_back("the iPhone gave the screen back", 5000)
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
    Car.menu(int(STORY == "collapse"))
    advance(2100)
    before = drawn["n"]
    emit("afterRendering()")
    check("a forced repaint cannot redraw CarPlay while reversing or in a call", drawn["n"] == before and props["live"] == 3)
    if STORY == "collapse":
        place(3)
        advance(1400)
        Car.menu(6)
        advance(4000)
        check("no request to regain the display after losing the layout in a call",
              not requests and not props["requested"] and not Car.stream and sizes_right(), props)
        return
    Car.menu(3)
    check("direct return to CarPlay audio gets new frames within two seconds",
          until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2000), props)
    advance(7500)
    check("no stock page switch, interrupted stream or delayed retry",
          not Car.asked_menu and Car.says == [3, 6, 3] and Car.stream and drawn["n"] > before + 370, (Car.says, drawn, props))
    edge(748, 856)


loan = collapse = audio


def displaced(state=2):
    global layout
    handoff = STORY == "camerapollmedia"
    during_poll = handoff or STORY == "camerapollsize"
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
            Car.menu(0)
        advance(600)
        if STORY == "camerapollsize":
            check("new resolution triggers a second size check and a status retry before repolling",
                  Car.poll_reads == [Car.CLIENT + 0x160, Car.CLIENT + 0x160, 0xC2ADC, 0xD038C], Car.poll_reads)
        if during_poll:
            check("camera takeover during the settings read pauses playback without writes",
                  not camera_on_read[0] and Car.word() == 0 and props["live"] == 3
                  and not Car.wrote(writes), (props, Car.written[writes:]))
        before = drawn["n"], len(activations)
        place(state)
    advance(1100)
    emit("afterRendering()")
    press()
    check("no picture, touch, activation or request over the system view",
          now_is("covered", "pictureHeight") == (1, 0) and (drawn["n"], len(activations)) == before
          and not Car.fingers and not requests and Car.says == [3], (props, requests, Car.says))
    return before[0]


def camerahidden():
    global layout
    height = 480 if STORY in ("camerasmall", "camerapollsize") else 856
    before = displaced(2)
    if STORY == "cameragrant":
        place(4)
        advance(500)
        check("a grant alone cannot clear the camera", not requests and not props["pictureHeight"] and
              props["covered"] and drawn["n"] == before, props)
    small = STORY == "camerasmall"
    asked = len(Car.asked_phone)
    Car.menu(3)
    if STORY != "cameragrant":
        check("one full-screen request after the camera clears", until(lambda: requests, 1800)
              and len(requests) == 1 and not props["covered"], (props, requests))
        advance(800)
        Car.touch(9, (55, 60), (200, 200))
        press()
        emit("afterRendering()")
        advance(100)
        check("nothing is asked of a full-height phone, shown or touched before the grant",
              Car.stream == small and Car.player != "failed" and len(Car.asked_phone) == asked + small
              and not Car.fingers and drawn["n"] == before and not props["pictureHeight"], (props, Car.asked_phone))
        check("only a stock stream can select the factory page while waiting",
              len(Car.asked_menu) == small, Car.asked_menu)
        place(4)
    if STORY == "camerahome":
        place(3)
        advance(6000)
        check("Home during the return cannot start another attempt", len(requests) == 1
              and not props["requested"] and props["live"] == 0
              and not Car.stream and not Car.get(Car.SCREEN + 0x1C), (props, requests, Car.says))
        return
    check("the interrupted session resumes on fresh frames without a tap",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 4000 if small else 2000)
          and drawn["at"] == place_of(10, 56 + (856 - height) // 2, 748, height), props)
    advance(3500)
    freed = Decoder.freed
    check("one new stream, with no repeated request or replayed touch",
          Car.says == [3, 6, 3] and len(Car.asked_phone) == asked + 1 + small and Car.stream
          and freed == 1 + int(STORY == "camerapollsize") and not Car.fingers and len(requests) == int(STORY != "cameragrant"),
          (props, Car.says, Car.asked_phone, requests, Decoder.freed))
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
        check("a second return plays just the same", props["pictureHeight"] == 856 and len(requests) == 2
              and Car.says == [3, 6, 3, 6, 3] and not Car.asked_menu, (props, Car.says, requests))
        freed += 1
    place(3)
    advance(1200)
    check("Home after a return leads to the normal launcher and keeps the sizes",
          now_is("requested", "live") == (0, 0) and sizes_right() and Decoder.freed == freed + 1, (props, Decoder.freed))


cameragrant = cameraquick = camerahidden
camerapollsize = camerahidden
camerapollmedia = camerahidden
camerahome = cameratwice = camerasmall = camerahidden


def camera_dismiss_usb():
    kind = STORY.removeprefix("camera_dismiss_")
    owner = Car.SCREEN + 0x1C
    stock = kind == "stock"
    connected(first_size=not stock)
    if kind == "adapter":
        Car.first_burst = 4
    live((10, 244, 748, 480) if stock else (10, 56, 748, 856))
    if kind == "adapter":
        advance(3400)
        Car.car_takes(0)
        advance(1534)
        check("the wireless adapter starts real video after its splash", usb_spontaneous()
              and until(lambda: props["pictureHeight"] == 856 and Decoder.made > 4, 1500), props)
    advance(1250)
    writes = len(Car.written)
    Car.menu(0)
    advance(2400)
    before, played = drawn["n"], Car.played
    check("the camera owns the display until dismissed", props["covered"] and not Cluster.active()
          and Car.get(owner) == 2 and not requests and not Car.wrote(writes), props)
    Car.grant_delay = 300
    cleared = now + 50
    soon_done.append((cleared, lambda: Car.menu(3)))
    place(3)
    until(lambda: Car.asked_menu or requests, 1800)
    if Car.asked_menu:
        place(7)
    elif requests:
        check("no picture or touch while waiting for the grant", not props["pictureHeight"]
              and drawn["n"] == before and not Car.fingers and not Cluster.active(), props)
        place(4)
    advance(1800)
    if stock:
        check("Sensus can play a 480-line phone on its factory page", layout[-1] == 7 and Car.played > played
              and Car.player != "failed" and not requests and not props["requested"], props)
        return
    check("one delayed return brings fresh 856-line video without selecting the factory page",
          len(requests) == 1 and 500 <= requests[0] - cleared < 1000 and layout[-1] == 4 and
          not Car.asked_menu and Car.player != "failed" and Car.says == [3, 6, 3] and len(Car.asked_phone) == 2 and
          drawn["n"] > before + 5 and now_is("live", "pictureHeight") == (2, 856), (props, requests, cleared, Car.asked_menu, Car.asked_phone))
    edge(748, 856)
    place(3)
    advance(6200)
    check("a subsequent Home stops the protected stream without reopening OnlyCarPlay",
          len(requests) == 1 and not props["requested"] and not props["pictureHeight"] and
          Car.says == [3, 6, 3, 6] and not Car.stream and not Car.get(owner) and sizes_right() and not Cluster.active(), (props, Car.says))


camera_dismiss_adapter = camera_dismiss_stock = camera_dismiss_usb


def camera_hold_cancel():
    kind = STORY.removeprefix("camera_hold_")
    owner = Car.SCREEN + 0x1C
    before = displaced()
    writes, asked = len(Car.written), len(Car.asked_phone)
    Car.menu(3)
    advance(140)
    check("the car has its screen back and the phone is not asked yet", not Car.get(owner) and not Car.stream and
          not requests and not any(a in (Car.ASK, owner) for a, _ in Car.written[writes:]), (props, Car.written[writes:]))
    if kind in ("camera", "other"):
        advance(275)
        Car.menu({"camera": 0, "other": 2}[kind])
    elif kind == "quit":
        host_quit()
    advance(6400)
    check("an interrupted or expired return cannot replay video or touches",
          drawn["n"] == before and not Car.fingers and not Car.stream and not Car.asked_menu and len(Car.asked_phone) == asked and
          len(requests) == 0 and not Cluster.active(), (props, Car.says, requests))
    check("other menus keep their owners", Car.get(owner) == (2 if kind == "camera" else 0) and Car.says == [3, 6],
          (Car.says, Car.get(owner)))
    if kind == "quit":
        check("the app ends", exit_state.get("rc") == 0, exit_state)
    else:
        check("the request ends and the sizes are right", now_is("live", "requested") == (0, 0)
              and sizes_right(), props)


camera_hold_quit = camera_hold_cancel
camera_hold_camera = camera_hold_other = camera_hold_cancel


def camera_grant_nogl():
    kind = STORY.removeprefix("camera_grant_")
    owner = Car.SCREEN + 0x1C
    before = displaced(3)
    Car.phone_sends = True
    Car.menu(3)
    if kind == "session":
        advance(140)
        Car.put(Car.SESSION, 3)
        advance(1900)
        check("another connection ends the return", not requests and not props["requested"] and not Car.stream and
              not Car.get(owner) and not Car.asked_menu, props)
        return
    if kind == "ipc":
        advance(5)
        Car.locked = True
        w32(Car.QUEUE + 16, 2)
        advance(600)
        check("busy screen IPC prevents a fullscreen request", not requests and drawn["n"] == before, props)
        w32(Car.QUEUE + 16, 0)
        Car.locked = False
    check("the camera return requests fullscreen", until(lambda: requests, 2000), requests)
    if kind == "home":
        Direct.delay_render_until = now + 15000
        emit("sceneGraphInvalidated()")
    if kind == "media":
        Car.menu(2)
        place(2)
        advance(6400)
        check("another app opened during the return keeps the screen", len(requests) == 1 and not props["requested"] and
              not Car.stream and not Car.get(owner), (requests, props))
        return
    asked = len(requests)
    place(4)
    if kind == "home":
        advance(600)
        place(3)
    advance(6500)
    if kind == "ipc":
        check("the return, a late grant or a new manual request plays", drawn["n"] > before and props["pictureHeight"] == 856 and
              len(requests) == asked, (requests, props))
        return
    check("a late or unusable grant shows no picture", len(requests) == asked and drawn["n"] == before and not Car.stream and
          not Cluster.active() and not props["pictureHeight"] and not Car.asked_menu, (requests, props, Car.says, Car.asked_menu))
    check("and nothing is claimed", not Car.get(owner) and now_is("live", "requested") == (0, 0), props)


camera_grant_ipc = camera_grant_media = camera_grant_nogl
camera_grant_session = camera_grant_home = camera_grant_nogl


def not_black(): return not Car.asked_menu and Car.player != "failed" and layout[-1] != 7


def camera_on(word=0, ms=1500):
    Car.menu(word)
    advance(ms)
    check("the camera has the screen, with no picture or touch of ours", props["covered"] and not props["pictureHeight"]
          and not Car.stream and Car.get(Car.SCREEN + 0x1C) == (1 if word == 4 else 2) and not Cluster.active(), props)
    return drawn.get("n", 0)


def home_with(word, after=30):
    soon_done.append((now + 50 + after, lambda: Car.menu(word)))
    advance(50)
    place(3)


def back_in_full(before, ms=2500):
    asked = len(requests)
    until(lambda: len(requests) > asked or not not_black(), 2500)
    if len(requests) == asked:
        return False
    place(4)
    return until(lambda: now_is("live", "pictureHeight") == (2, 856) and drawn["n"] > before + 5, ms) and not_black()


def home_exits():
    asked = len(requests)
    advance(700)
    place(3)
    advance(7000)
    check("Home during normal playback exits and stays out", len(requests) == asked and
          now_is("requested", "live", "pictureHeight") == (0, 0, 0) and not Car.stream and
          not Car.get(Car.SCREEN + 0x1C) and sizes_right(), (requests, props))


def camera_home_carplay():
    word = {"carplay": 3, "other": 6, "media": 2}[STORY.removeprefix("camera_home_")]
    connected()
    live()
    for after, grant in ((30, 300), (30, 15), (30, 50), (30, 100), (-40, 50), (150, 50), (900, 100)):
        advance(700)
        before = camera_on()
        Car.grant_delay = grant
        home_with(word, after)
        what = "%d ms from Home, phone answers in %d ms" % (after, grant)
        if not back_in_full(before):
            check("Home dismisses the camera and full-screen CarPlay comes back: " + what, False,
                  (props, requests, Car.asked_menu, Car.player))
            return
    check("Home dismisses the camera and full-screen CarPlay comes back every time", len(requests) == 7, requests)
    edge(748, 856)
    home_exits()


camera_home_other = camera_home_carplay


def camera_home_retry():
    connected()
    live()
    advance(700)
    before = camera_on()
    home_with(6)
    did = did_reports[-1]
    check("the return waits for the tile to settle", until(lambda: requests, 2000) and requests[0] - did >= 350, (requests, did))
    advance(1100)
    check("a dropped full-screen request is sent again", len(requests) == 2 and requests[1] - requests[0] >= 1000, requests)
    place(4)
    check("the second request brings the video back", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500), props)
    advance(700)
    camera_on()
    home_with(3)
    advance(9000)
    check("requests that are never granted are repeated like those of a normal launch", len(requests) == 6 and
          now_is("requested", "live", "launching") == (0, 0, 0) and not_black(), (requests, props))
    place(4)
    comes_back("a late grant", 4000)


def camera_idle_tile():
    connected()
    live()
    advance(700)
    place(3, 0)
    advance(5000)
    for grant in (15, 50, 100, 300):
        for word in (3, 6):
            asked, writes = len(Car.asked_phone), len(Car.written)
            camera_on()
            Car.grant_delay = grant
            Car.menu(word)
            advance(2500)
            check("an 856-line phone stays off the factory page after the camera (%d, %d ms)" % (word, grant),
                  not_black() and len(Car.asked_phone) == asked and not Car.stream and not Car.get(Car.SCREEN + 0x1C)
                  and Car.get(Car.STATUS) == 6 and not props["covered"] and not requests, (props, Car.asked_menu))
            check("only the note and the touch mark were written",
                  set(Car.written[writes:]) <= {(Car.STATUS, 4), (Car.INPUT + 0x38, 4)}, Car.written[writes:])
    Car.menu(3)
    check("CarPlay chosen in the menu still opens the factory page", until(lambda: Car.asked_menu, 1000))
    Car.asked_menu.clear()
    Car.menu(6)
    advance(500)
    place(4)
    check("CarPlay can be opened again", until(lambda: now_is("live", "pictureHeight") == (2, 856), 4000), props)


camera_idle_launcher = camera_idle_tile


def camera_idle_stock():
    connected(first_size=False)
    live((10, 244, 748, 480))
    advance(700)
    place(3)
    advance(5000)
    writes, says = len(Car.written), len(Car.says)
    camera_on()
    Car.menu(3)
    check("a 480-line phone is left to the factory page", until(lambda: Car.asked_menu and Car.stream, 1500), props)
    place(7)
    advance(1500)
    check("which plays it, with nothing written or said", Car.player != "failed" and Car.played > 30 and
          len(Car.written) == writes and len(Car.says) == says and not requests and not props["requested"], props)


def camera_idle_unknown():
    connected(first_size=False)
    Car.size = (748, 856)
    advance(200)
    place(3, 0)
    advance(1000)
    writes = len(Car.written)
    camera_on()
    Car.menu(3)
    advance(1500)
    check("a phone whose size was never seen is left alone", len(Car.written) == writes and Car.asked_menu, Car.written[writes:])


def camera_then_home():
    connected()
    live()
    Car.grant_delay = 1500
    for word in (3, 6):
        advance(700)
        camera_on()
        Car.menu(word)
        advance(900)
        place(3)
        advance(7000)
        check("Home while CarPlay is on its way back after the camera exits (%d)" % word, not requests and
              now_is("requested", "live", "covered") == (0, 0, 0) and not Car.stream and not_black(), (requests, props))
        emit("fullScreenAsked()")
        place(4)
        requests.clear()
        live()


def camera_home_popup():
    connected()
    live()
    advance(700)
    Car.menu(5)
    advance(600)
    before = camera_on()
    home_with(6)
    check("a message before the camera does not lose the return", back_in_full(before), (props, requests))
    home_exits()


def camera_home_linger():
    connected()
    live()
    stopped = Car.stop
    for ms in (60, 300):
        advance(700)

        def late():
            running_stream = Car.mem[Car.STREAM]
            stopped()
            if running_stream:
                Car.mem[Car.STREAM] = 1
                soon_done.append((now + ms, lambda: Car.mem.__setitem__(Car.STREAM, 0)))

        Car.stop = late
        Car.menu(0)
        advance(20)
        place(3)
        advance(1000)
        Car.stop = stopped
        before = drawn["n"]
        check("Home just after the camera waits for the stream to end (%d ms)" % ms, props["live"] == 0 and props["car"] == 2, props)
        Car.menu(6)
        check("and CarPlay comes back after the camera (%d ms)" % ms, back_in_full(before), (props, requests))


def camera_idle_watched():
    connected(first_size=False)
    Car.size = (748, 856)
    advance(200)
    place(3, 0)
    advance(1000)
    writes = len(Car.written)
    Car.menu(0)
    advance(600)
    place(3)
    advance(300)
    Car.menu(6)
    advance(600)
    place(2)
    advance(600)
    check("an idle camera is only watched", len(Car.written) == writes and not requests, Car.written[writes:])


def camera_other_app():
    connected()
    live()
    for word, state in ((6, 2), (2, 2), (6, 7), (2, 7)):
        advance(700)
        camera_on()
        place(state)
        advance(300)
        Car.menu(word)
        advance(1000)
        place(2)
        advance(400)
        place(3)
        advance(200)
        check("another app opened during the camera keeps the screen (%d, layout %d)" % (word, state),
              not requests and not props["requested"] and not Car.stream and not Car.asked_menu, (requests, props))
        advance(6000)
        emit("fullScreenAsked()")
        requests.clear()
        place(4)
        live()


def camera_in_place():
    connected()
    live()
    for word, grant in ((3, 300), (3, 15), (3, 50), (3, 100), (6, 100), (2, 100)):
        for first in (0, 1, 4):
            advance(700)
            before = camera_on(first)
            Car.grant_delay = grant
            Car.menu(word)
            if not until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2000) or not not_black() or requests:
                check("CarPlay comes back in full view after %d, %d, %d ms" % (first, word, grant), False,
                      (props, Car.asked_menu, Car.player, requests))
                return
    check("CarPlay comes back in full view after every camera, call and dark screen", True)
    home_exits()


def camera_home_twice():
    connected()
    live()
    for ms in (30, 120, 200, 260, 300, 340, 380, 420, 450, 480, 520, 600, 900):
        advance(700)
        before = camera_on()
        home_with(3)
        advance(ms)
        Car.menu(0)
        advance(100)
        requests.clear()
        advance(1500)
        check("no request or picture during the second camera, %d ms after the first" % ms,
              props["covered"] and not requests and drawn["n"] == before and not Car.stream, (requests, props))
        Car.menu(6 if ms % 200 else 3)
        if not back_in_full(before):
            check("full-screen CarPlay comes back after the second camera, %d ms" % ms, False, (props, requests, Car.asked_menu))
            return
    check("full-screen CarPlay comes back after every second camera", True)
    home_exits()


def camera_home_late():
    connected()
    live()
    advance(700)
    camera_on()
    home_with(3)
    advance(9000)
    camera_on()
    count = len(requests)
    advance(9000)
    check("nothing is asked for during the next camera", len(requests) == count and not_black(), (requests, props))
    Car.menu(3)
    check("the full screen is asked for again after it", until(lambda: len(requests) > count, 9000), (requests, props))
    place(4)
    comes_back("the second camera", 4000)


def camera_call():
    connected()
    live()
    advance(700)
    before = camera_on()
    Car.menu(1)
    advance(1500)
    check("a call during the camera keeps CarPlay away", props["covered"] and drawn["n"] == before and not Car.stream, props)
    Car.menu(0)
    advance(1000)
    Car.grant_delay = 50
    Car.menu(3)
    check("in full view CarPlay is back after both", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500)
          and not_black() and not requests, (props, Car.asked_menu))
    advance(700)
    camera_on()
    place(3)
    Car.menu(1)
    advance(1500)
    Car.menu(3)
    advance(6000)
    check("a call in the tile ends the return, and the factory page stays shut", not requests and not_black() and
          now_is("requested", "live", "covered") == (0, 0, 0) and not Car.get(Car.SCREEN + 0x1C), (requests, props))


def message(moves=1200, lasts=1600):
    began = now
    Car.menu(5)
    for at, step in sorted(((moves, lambda: place(3)), (lasts, lambda: Car.menu(6))), key=lambda s: s[0]):
        advance(began + at - now)
        step()


def message_returns(what, plays=True):
    check("full screen is asked for once after " + what, until(lambda: requests, 3000) and len(requests) == 1 and
          not props["covered"] and not_black(), (requests, props))
    place(4)
    if plays:
        comes_back(what, 5000, touch=False)
    else:
        check("and the app waits for the iPhone again", until(lambda: now_is("requested", "live", "car") == (1, 0, 1), 1000), props)


def message_stays(what, ms=9000):
    advance(ms)
    check("no return after " + what, not requests and now_is("requested", "live", "launching") == (0, 0, 0) and
          not Car.stream, (requests, props))


def message_reopen():
    emit("fullScreenAsked()")
    place(4)
    requests.clear()


def message_playing():
    kind = STORY.removeprefix("message_")
    if kind == "playing":
        connected()
        live()
    else:
        start()
        place(4)
        requests.clear()
    for moves, lasts in ((1300, 1850), (1060, 1870), (1340, 1640), (1340, 1040), (2790, 1395)):
        what = "a message of %d ms that moved the app after %d ms" % (lasts, moves)
        advance(1500)
        if kind == "connecting":
            Car.unplug()
            advance(1500)
            Car.connect()
        message(moves, lasts)
        message_returns(what, kind != "waiting")
        requests.clear()
        place(3)
        message_stays("Home that follows the return from " + what)
        message_reopen()
        if fails:
            return
        advance(3000)


message_connecting = message_waiting = message_playing


def message_home():
    global layout
    connected()
    live()
    advance(1500)
    emit("notifyWillSetWidgetState()")
    advance(50)
    Car.menu(5)
    advance(150)
    layout = LAYOUTS[3]
    emit("notifyDidSetWidgetState()")
    advance(1000)
    Car.menu(6)
    message_stays("Home just before a message")
    message(5000, 1500)
    message_stays("a message over the tile")
    place(2)
    advance(500)
    Car.menu(5)
    advance(1500)
    Car.menu(6)
    message_stays("a message over the bar")
    place(3)
    message_reopen()
    live()
    advance(1500)
    message(3800, 1500)
    message_stays("Home 2.3 s after a message that left the app alone")
    Car.unplug()
    for lasts in range(1500, 1800, 50):
        message_reopen()
        advance(1500)
        message(1100, lasts)
        check("the app returns", until(lambda: requests, 1000), props)
        place(4)
        requests.clear()
        place(3)
        message_stays("Home at the very moment of the return (%d ms)" % lasts, 3000)


def message_left():
    connected()
    live()
    for state in (2, 7):
        advance(2000)
        Car.menu(5)
        advance(1200)
        place(3)
        advance(100)
        place(state)
        advance(100)
        Car.menu(2)
        advance(700)
        if state == 7:
            place(3)
        message_stays("another app opened during the message (layout %d)" % state)
        Car.menu(6)
        place(3)
        message_reopen()
        live()
    advance(2000)
    Car.car_takes(0)
    advance(2000)
    message()
    message_returns("a message while the iPhone had given the screen back")


def message_goes_on():
    global layout
    connected()
    live()
    advance(1500)
    message(1200, 40000)
    message_returns("a message of 40 s")
    requests.clear()
    for words in ((6, 5), (0,), (1,)):
        advance(1500)
        Car.menu(5)
        advance(1200)
        place(3)
        advance(400)
        for word in words:
            Car.menu(word)
            advance(100 if word == 6 else 1500)
        check("nothing is asked for while the car has the screen", not requests and props["covered"], (requests, props))
        Car.menu(6)
        message_returns("a message that is followed by %s" % {6: "another", 0: "the camera", 1: "a call"}[words[0]])
        requests.clear()
    advance(1500)
    Car.menu(5)
    advance(800)
    Car.menu(6)
    advance(300)
    emit("notifyWillSetWidgetState()")
    advance(1500)
    layout = LAYOUTS[3]
    emit("notifyDidSetWidgetState()")
    message_returns("a slow move to the home screen that began after the message")


def message_unplug():
    connected()
    live()
    advance(1500)
    Car.menu(5)
    advance(1200)
    place(3)
    if STORY == "message_unplug":
        Car.unplug()
    else:
        Car.ends()
        advance(3000)
        check("nothing is asked for without DiPO.exe", not requests and not props["requested"], (requests, props))
        Car.starts()
    advance(400)
    Car.menu(6)
    message_returns("a message during which CarPlay ended", False)
    Car.connect()
    comes_back("the next connection", 9000)


message_ends = message_unplug


def camera_loan_exit():
    kind = STORY.removeprefix("camera_loan_")
    connected()
    live()
    advance(700)
    camera_on()
    noted = Car.get(Car.STATUS)
    check("CarPlay is noted while the screen is lent", noted == 3, noted)
    if kind == "exit_word":
        Car.menu(3)
    if kind == "exit_unread":
        Car.blocked_read, Car.failed_reads = Car.STATUS, 1000
        soon_done.append((now + 120, lambda: setattr(Car, "blocked_read", None)))
    host_quit()
    until(lambda: "rc" in exit_state, 4000)
    check("the app ends", exit_state.get("rc") == 0 and picture_size() == Car.UNIT, exit_state)
    if kind == "exit_word":
        advance(1000)
        check("DiPO takes in the word that it had passed over", Car.get(Car.STATUS) == 3 and Car.says[-1] == 3 and
              Car.get(Car.SCREEN + 0x58) == 3, (Car.says, Car.get(Car.STATUS)))
        return
    check("the note is the camera's again", Car.get(Car.STATUS) == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and
          not Car.get(Car.INPUT + 0x38), Car.get(Car.STATUS))
    Car.menu(3)
    advance(1000)
    check("the menu's next word is news to DiPO", Car.asked_menu and Car.get(Car.STATUS) == 3, Car.get(Car.STATUS))


camera_loan_exit_word = camera_loan_exit_unread = camera_loan_exit


def camera_loan_unplug():
    connected()
    live()
    advance(700)
    before = camera_on()
    if STORY == "camera_loan_unplug_home":
        place(3)
        advance(500)
    Car.unplug()
    advance(600)
    check("without a phone the camera's word is noted again", Car.get(Car.STATUS) == 0 and props["covered"], Car.get(Car.STATUS))
    if STORY == "camera_loan_unplug_home":
        Car.menu(3)
        advance(1000)
        Car.connect()
        advance(6000)
        check("an unplugged phone ends the return", not requests and now_is("requested", "live", "covered") == (0, 0, 0), props)
        return
    Car.connect()
    advance(2500)
    check("a phone that comes back during the camera is not asked", props["covered"] and drawn["n"] == before and
          not Car.stream and Car.says == [3], (props, Car.says))
    Car.grant_delay = 50
    Car.menu(3)
    check("and plays after it without the factory page", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 8000)
          and not_black() and tap(), (props, Car.asked_menu))


camera_loan_unplug_home = camera_loan_unplug


def camera_loan_flap():
    connected()
    live()
    for word in (3, 6):
        advance(700)
        before = camera_on()
        Car.put(Car.SCREEN + 0x1C, 0)
        advance(1000)
        check("a connection that came back unseen leaves the camera its screen", props["covered"] and drawn["n"] == before and
              not Car.stream and Car.get(Car.SCREEN + 0x1C) == 2, (props, Car.get(Car.SCREEN + 0x1C)))
        Car.grant_delay = 50
        Car.menu(word)
        check("and CarPlay comes back after it (%d)" % word, until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500)
              and not_black(), (props, Car.asked_menu))


def camera_loan_unread():
    connected()
    live()
    for place_of_failure in (Car.STATUS, Car.INPUT + 0x38):
        advance(700)
        before = camera_on()
        Car.blocked_read, Car.failed_reads = place_of_failure, 1000
        Car.menu(3)
        advance(400)
        check("nothing is drawn or asked for while DiPO cannot be read", drawn["n"] == before and not Car.stream and
              not_black() and not requests, props)
        Car.blocked_read, Car.failed_reads = None, 0
        check("CarPlay comes back once it can be read", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500)
              and not_black(), props)
    Car.blocked_write = Car.STATUS
    advance(700)
    Car.menu(0)
    advance(1000)
    check("a note that cannot be written leaves the camera alone", props["covered"] and Car.get(Car.STATUS) == 0 and
          Car.get(Car.SCREEN + 0x1C) == 2, props)
    Car.blocked_write = None
    advance(300)
    Car.menu(3)
    check("and is made up for later", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500) and not_black(), props)


def camera_loan_rival():
    connected()
    live()
    advance(700)
    camera_on()
    running.append("Lysview.exe")
    check("the other app gets the display with the camera's word in place",
          until(lambda: props["car"] == -3, 3500) and Car.get(Car.STATUS) == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and
          props["covered"], (props, Car.get(Car.STATUS)))
    Car.menu(6)
    advance(6000)
    check("and nothing is asked for after it", not requests and not props["requested"] and not props["covered"], (requests, props))


def camera_loan_lost():
    connected()
    live()
    advance(700)
    camera_on()
    place(3)
    advance(500)
    Car.ends()
    advance(3000)
    check("DiPO ends during the camera: no request, no session", not requests and not props["requested"] and
          props["car"] <= 0, (requests, props))


def camera_kept(before, ms=5000):
    until(lambda: not props["covered"] or Car.stream or Car.get(Car.SCREEN + 0x1C) == 3 or
          drawn.get("n", 0) > before + 1 or requests, ms)
    check("the camera keeps the screen", props["covered"] and not Car.stream and Car.get(Car.SCREEN + 0x1C) in (1, 2) and
          drawn.get("n", 0) <= before + 1 and not requests, (props, Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C), requests))


def camera_loan_key():
    connected()
    live()
    advance(700)
    before = camera_on()
    w32(Car.QUEUE + 20, 2, 1)
    advance(100)
    Car.put(Car.SCREEN + 0x1C, 0)
    camera_kept(before)
    Car.grant_delay = 50
    Car.menu(3)
    check("CarPlay comes back after it", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 2500) and
          not_black(), (props, Car.asked_menu))


def camera_loan_start():
    start()
    place(4)
    requests.clear()
    advance(1500)
    Car.menu(0)
    advance(1500)
    Car.connect()
    check("the screen is lent before the app has said a word",
          until(lambda: Car.get(Car.STATUS) == 3, 2000) and not Car.says, (Car.get(Car.STATUS), Car.says))
    Car.put(Car.SCREEN + 0x1C, 0)
    camera_kept(0)
    Car.grant_delay = 50
    Car.menu(3)
    check("CarPlay starts after it", until(lambda: props["live"] == 2 and drawn["n"] > 5, 6000) and not Car.asked_menu,
          (props, Car.asked_menu))


def camera_loan_kept():
    connected(first_size=False)
    live((10, 244, 748, 480))
    for unread in (1, 2, 3, 4):
        advance(700)
        before = camera_on()
        reads = []

        def on_read(a):
            if a == Car.STATUS:
                reads.append(a)
                if len(reads) == unread:
                    Car.blocked_read, Car.failed_reads, Car.on_read = Car.STATUS, 1, None

        Car.on_read = on_read
        place(3)
        Car.on_read = None
        camera_kept(before, 3000)
        Car.menu(6)
        advance(1000)
        requests.clear()
        emit("fullScreenAsked()")
        place(4)
        check("CarPlay comes back after it", until(lambda: props["live"] == 2 and Car.stream, 6000), props)
        requests.clear()


def camera_loan_unplug_unread():
    connected()
    live()
    advance(700)
    before = camera_on()
    Car.blocked_read, Car.failed_reads = Car.STATUS, 1000
    Car.unplug()
    advance(200)
    Car.blocked_read, Car.failed_reads = None, 0
    advance(1000)
    Car.connect()
    camera_kept(before, 7000)


def camera_unheard():
    connected()
    live()
    for ms in range(540, 572, 2):
        advance(700)
        camera_on(0, 300)
        Car.menu(3)
        advance(ms)
        Car.busy = now + 8
        Car.menu(0)
        advance(100)
        before = drawn["n"]
        advance(1200)
        if not props["covered"] or drawn["n"] > before + 1:
            check("a second camera %d ms after the first keeps the screen" % ms, 0, (props, drawn["n"] - before))
        Car.menu(6)
        check("CarPlay comes back after both", until(lambda: props["live"] == 2 and Car.stream, 6000), (ms, props))
        requests.clear()


def camera_unheard_exit():
    connected(first_size=False)
    live((10, 244, 748, 480))
    for ms in range(0, 16, 2):
        advance(700)
        camera_on(0, 400)
        Car.grant_delay = 50
        soon_done.append((now + 30, lambda: Car.menu(3)))
        soon_done.append((now + 30 + ms, lambda: Car.menu(0)))
        advance(30)
        place(3)
        advance(1500)
        check("a camera %d ms after the word that Home passed on keeps the screen" % ms, Car.get(Car.STATUS) == 0 and
              u32(Car.QUEUE + 24) == 0, (Car.get(Car.STATUS), u32(Car.QUEUE + 24), Car.says))
        Car.menu(6)
        advance(1500)
        Car.asked_menu.clear()
        requests.clear()
        emit("fullScreenAsked()")
        place(4)
        check("CarPlay comes back after both", until(lambda: props["live"] == 2 and Car.stream, 6000), (ms, props))
        requests.clear()


def camera_replug_home():
    connected()
    live()
    advance(700)
    camera_on()
    Car.unplug()
    advance(1500)
    Car.connect()
    advance(4000)
    Car.grant_delay = 50
    home_with(3)
    advance(4000)
    check("the factory page stays shut for an iPhone that came back during the camera", not Car.asked_menu and
          Car.player != "failed", (Car.asked_menu, Car.player, props))


def camera_leftover():
    def crashed():
        Car.connect()
        Car.car_takes(2)
        Car.put(Car.SCREEN + 0x58, 0)
        Car.put(Car.STATUS, 3)
        Car.put(Car.INPUT + 0x38, 0)

    start(before=crashed)
    check("a note left by an app that crashed is taken for the camera", props["covered"], (props, Car.get(Car.STATUS)))
    camera_kept(0)
    Car.grant_delay = 50
    Car.menu(3)
    advance(1000)
    emit("fullScreenAsked()")
    place(4)
    check("CarPlay starts after it", until(lambda: props["live"] == 2 and drawn.get("n", 0) > 5, 6000) and not Car.asked_menu,
          (props, Car.asked_menu))


def camera_clock():
    connected()
    live()
    symbols = (OUT / (EXE + ".map")).read_text()
    back = int(re.search(r"\s+camera_back\s+([0-9a-f]+)\s", symbols)[1], 16)
    for shift in range(20):
        advance(700 + shift)
        before = camera_on(0, 600)
        home_with(6)
        until(lambda: u32(back) == 2, 2000)
        Car.on_read = lambda a: setattr(Car, "yield_after_read", True)
        until(lambda: u32(back) != 2, 1500)
        advance(45)
        Car.on_read = None
        Car.yield_after_read = False
        check("a return that the shell takes while the worker looks stays noted", u32(back) == 3, (shift, u32(back)))
        place(4)
        requests.clear()
        check("and CarPlay is back", until(lambda: props["live"] == 2 and drawn["n"] > before + 5, 5000), props)


def camera_loan_busy():
    connected()
    live()
    advance(700)
    before = camera_on()
    Car.slow = 2500
    Car.grant_delay = 50
    home_with(3)
    check("a slow DiPO at the end of the camera delays the return", back_in_full(before, 6000) or
          back_in_full(before, 6000), (props, requests, Car.asked_menu))
    advance(700)
    camera_on()
    Car.menu(3)
    advance(5)
    Car.menu(0)
    advance(1500)
    check("a camera that is on again before the word is answered keeps the screen", props["covered"] and not Car.stream and
          Car.get(Car.SCREEN + 0x1C) == 2 and not_black(), (props, Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def cameralate():
    global layout
    connected()
    live()
    Car.menu(0)
    advance(750)
    advance(8500)
    layout = (0, 0, 0, 0, 0, 0, 2)
    Car.menu(3)
    advance(100)
    check("a delayed factory page displacement gets one request", until(lambda: requests, 1800), requests)
    place(4)
    advance(2000)
    check("the picture is back in full view", props["pictureHeight"] == 856 and len(requests) == 1
          and Car.says == [3, 6, 3] and not Car.asked_menu, (props, Car.says))


camerasilent = cameralate


def cameraidle():
    start(initial_state=4)
    advance(600)
    Car.menu(0)
    advance(700)
    place(2)
    if STORY != "cameraidle":
        Car.connect()
    advance(3000)
    Car.menu(3)
    check("the camera does not end the wait for the iPhone", until(lambda: requests, 2000) and not Car.asked_menu,
          (requests, props, Car.says, Car.asked_menu))
    place(4)
    comes_back("a camera before the iPhone", 9000, plug=STORY == "cameraidle")


cameraearly = cameraidle


def cameradenied():
    global layout
    before = displaced()
    if STORY == "cameraunplug":
        Car.unplug()
        advance(500)
        Car.connect()
        advance(500)
    if STORY == "cameraread":
        Car.failed_reads = 0
    Car.menu(3)
    if STORY == "cameraagain":
        advance(70)
        Car.menu(0)
        advance(1600)
        check("a second camera prevents a request on a transient clear", not requests and
              props["covered"] and drawn["n"] == before, (props, requests))
        Car.menu(3)
    says = {"cameraread": [3]}.get(STORY, [3, 6])
    count = int(STORY == "cameraagain")
    advance(7500)
    check("the bar asks at most once and the session is cleaned up",
          len(requests) == count and not props["requested"] and not props["pictureHeight"] and props["live"] == 0
          and sizes_right()
          and Car.says == says and not props["covered"] and Decoder.freed == 1, (props, Car.says, requests))
    check("nothing was drawn meanwhile", drawn["n"] == before)
    place(4)
    comes_back("a later full view", 6000)


cameraunplug = cameraagain = cameradenied
cameraread = cameradenied


def jam():
    Car.plays = False
    connected(first_size=False)
    live((10, 56 + 188, 748, 480))
    advance(30000)
    check("a player that does not read does not hold up the picture", len(Decoder.given) > 1700 and Decoder.given == Car.sent[:len(Decoder.given)] and Car.lost < 3, (len(Decoder.given), len(Car.sent), Car.lost))
    check("the player never received a fragmented frame", Car.played == 0)


def comes_back(after, ms, plug=False, touch=True):
    if plug:
        check("the app waits for the iPhone after " + after, until(lambda: props["car"] == 1 and props["size"] == 2, 4000), props)
        Car.connect()
    frames = drawn.get("n", 0)
    check("CarPlay is back without a tap after " + after,
          until(lambda: now_is("live", "requested", "pictureHeight") == (2, 1, Car.size and Car.size[1]) and
                drawn.get("n", 0) > frames + 5, ms), (props, Car.says, Car.asked_phone))
    if touch and Car.size[1] == 856:
        check("and touch works after " + after, tap())


def leaves(gone, since):
    late = [(hex(a), n) for a, n in Car.written[since:] if gone <= a < gone + 0x200]
    check("nothing is written into what DiPO.exe has let go", not late, late)


def reopens(after, **how):
    check("the unit is asked to end the app and to open it again after " + after,
          until(lambda: Arbiter.kept, 20000) and props["fault"] == -1, (props, Arbiter.closed, Arbiter.opened))
    check("the app ends, and the unit has its own again",
          until(lambda: "rc" in exit_state, 5000) and exit_state["rc"] == 0 and exit_state["size"] == Car.UNIT and
          exit_state["told"] == Car.UNIT[:4] and not exit_state["stream"] and not exit_state["owner"], exit_state)
    relaunch(**how)


def reopen_decoder():
    connected()
    live()
    Decoder.transition_delay = 10 ** 9
    Car.unplug()
    check("a decoder that does not stop is known", until(lambda: now_is("live", "car", "requested", "fault") == (-6, -1, 0, 2), 9000) and
          not Arbiter.closed, props)
    how = {"reopen_bar": 2}.get(STORY, 3)
    if STORY.startswith("reopen_camera"):
        Car.menu(0)
        advance(30000)
        check("the camera is not disturbed", props["covered"] and not Arbiter.closed, props)
        Car.menu(6)
    if STORY == "reopen_home":
        place(3)
        advance(30000)
        check("nothing opens by itself once the driver has left", not Arbiter.closed and props["fault"] == 2, props)
        place(4)
    reopens("a decoder that does not stop", initial_state=how)
    Car.connect()
    check("full screen is asked for", until(lambda: requests, 4000), props)
    place(4)
    comes_back("the new start", 9000)
    check("it is still marked", start_mark())
    advance(121000)
    check("two good minutes clear the mark", not start_mark() and props["live"] == 2, props)


reopen_bar = reopen_camera = reopen_home = reopen_decoder


def reopen_picture():
    connected()
    live()
    if STORY == "reopen_fence":
        Direct.wait_failure = True
    else:
        Direct.gl_error = 0x507
    check("the page says what is wrong", until(lambda: props["fault"] == 1, 1000) and not Arbiter.closed, props)
    reopens("a picture that cannot be drawn", initial_state=4)
    comes_back("the new start", 9000)


reopen_context = reopen_fence = reopen_picture


def reopen_cluster():
    connected()
    live()
    check("map active", until(Cluster.active, 1500))
    Cluster.restore_failures = 10 ** 9
    Car.unplug()
    reopens("a driver display that is not let go", initial_state=4)
    check("the next start gives the driver display back", until(Cluster.restored, 9000), Cluster.regs)
    Car.connect()
    comes_back("the new start", 9000)


def reopen_limit():
    put(HOME + "data\\start-try", b"\0")
    connected()
    live()
    for n in range(4):
        Decoder.transition_delay = 10 ** 9
        Car.unplug()
        if n == 3:
            break
        reopens("fault %d" % (n + 1), initial_state=4)
        check("each new start is counted on the disk", Path(real(HOME + "data\\start-try")).read_bytes() == b"%d" % (n + 1))
        Car.connect()
        live()
    advance(60000)
    check("after three the app stays open, quiet, and says what is wrong", len(Arbiter.closed) == 3 and gui.wake == NEVER and
          not exiting and props["fault"] == 2 and not requests, (props, Arbiter.closed))
    check("the next start is a normal one", not start_mark())


reopen_garbled = reopen_limit


def reopen_hangs():
    connected()
    live()
    Decoder.transition_delay = 10 ** 9
    Car.unplug()
    calls = int(STORY in ("reopen_hangs", "reopen_refused"))
    check("the page says what is wrong", until(lambda: len(Arbiter.closed) == calls and props["fault"] == (-1 if Arbiter.hangs else 2), 20000), props)
    advance(16000)
    check("without an answer the app stays", props["fault"] == 2, props)
    Car.connect()
    advance(60000)
    check("and asks no second time", len(Arbiter.closed) == calls and not Arbiter.opened and not exiting and
          not requests and props["fault"] == 2, (props, Arbiter.closed))


reopen_refused = reopen_full_disk = reopen_hangs


def silent():
    Car.answers = False
    connected()
    check("DiPO.exe does not answer", until(lambda: props["live"] == -2, 8000), props)
    check("the screen's owner is as before, and the queue is free", Car.get(Car.SCREEN + 0x1C) == 0 and u32(Car.QUEUE + 16) == 0)
    asks = []
    for _ in range(3):
        before = Car.says.count(3)
        until(lambda: props["requested"], 70000)
        asks.append(now)
        check("it is tried again by itself", until(lambda: props["live"] == -2, 9000) and Car.says.count(3) >= before, props)
    check("with growing pauses", asks[2] - asks[1] > asks[1] - asks[0] > 2000, asks)
    Car.answers = True
    comes_back("a time without an answer", 30000)


def nothing():
    Car.phone_sends = False
    connected()
    check("the phone sends nothing: three tries, then it is said", until(lambda: props["live"] == -3, 60000) and Car.says == [3, 6] * 3, (props, Car.says))
    check("no decoder was asked for", Decoder.comp == 0)
    Car.phone_sends = True
    comes_back("a phone that sent nothing", 9000)


def gone():
    connected()
    live()
    Car.ends()
    if STORY == "gone_full":
        w32(Car.DATA + 12, Car.RING - 8, 0, 1)
    advance(3000)
    check("DiPO.exe ends during playback: nothing is left of it, nor of the picture",
          now_is("car", "live", "requested") == (0, 0, 0) and Decoder.freed == 1 and ENDED not in files.values() and
          owned_mutexes["CarPlayCoreOwner"] == 0 and not_black(), (props, owned_mutexes))
    advance(20000)
    Car.starts()
    comes_back("the new DiPO.exe", 9000, plug=True)


gone_full = gone


def gone_often():
    def opened():
        return Counter([f for f in files.values() if "UI_FUNCDB" in str(f) or "EVHANDLER" in str(f)] +
                       ["view of the queue"] * views.count(Car.QUEUE))
    connected()
    live()
    playing = opened()
    check("the menu's queue is open once", len(playing) == 5 and set(playing.values()) == {1}, playing)
    for time in ("first", "second", "third"):
        Car.ends()
        advance(3000)
        check("the %s DiPO.exe ends: its queue is let go" % time, not opened(), opened())
        Car.starts()
        comes_back("the %s end of DiPO.exe" % time, 9000, plug=True)
        check("and the queue of the new one is open once", opened() == playing, opened())


def gone_refused():
    connected()
    live()
    Car.blocked_write = Car.THREAD + 0xF0
    place(3)
    check("a touch area cannot be put back", until(lambda: props["live"] == -6, 3000), props)
    Car.ends()
    Car.blocked_write = None
    advance(3000)
    Car.starts()
    check("the new DiPO.exe has nothing to put back, and the tile can be used", until(lambda: now_is("car", "live") == (1, 0), 5000), props)


def idleloss():
    start(initial_state=2)
    Car.ends()
    covered = []
    for _ in range(300):
        advance(10)
        covered.append(props.get("covered"))
    check("the page does not take a missed read for the camera", not any(covered))
    check("idle process loss releases the process and owner handles",
          ENDED not in files.values() and owned_mutexes.get("CarPlayCoreOwner") == 0, owned_mutexes)
    check("an idle loss needs no rollback", now_is("car", "live") == (0, 0) and not apart(), props)
    Car.starts()
    Car.connect()
    check("idle discovery can recover without changing CarPlay", until(lambda: props["car"] == 2 and props["size"] == 0, 5000)
          and not apart() and not Car.says, props)


def back():
    start(initial_state=2)
    Car.put(Car.CLIENT + 0x160, *Car.OURS)
    Car.connect()
    advance(700)
    check("a previous full size is left alone while hidden", props["car"] == 2 and not apart(), props)
    place(4)
    live()
    check("the menu does not switch to the unit's own CarPlay", len(Car.asked_phone) == 1 and not Car.asked_menu)


def busy():
    connected_settling()
    Car.slow = 9000
    check("an accepted request without a confirmed release is reported",
          until(lambda: now_is("live", "car", "requested") == (-6, -1, 0), 8000) and Car.says == [3], props)
    comes_back("an answer that comes seconds late", 9000)


def unaccepted():
    connected()
    Car.busy = now + 9000
    check("an unaccepted request reports a timeout", until(lambda: props["live"] == -2, 8000) and not Car.says, props)
    check("a timeout gives the screen back and keeps the sizes", Car.get(Car.SCREEN + 0x1C) == 0 and
          sizes_right())
    comes_back("a time in which the unit took no request", 60000)


def leave():
    connected()
    live()
    host_quit()
    advance(3000)
    check("the page is ended: the next iPhone gets the car's own size", picture_size() == Car.UNIT and told() == Car.UNIT[:4], (picture_size(), told()))
    check("and the program does end cleanly with cluster restored", gui not in threads and (Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS)


def autolaunch_direct_hide():
    connected()
    live()
    place(2)
    check("going directly from full screen to hidden cleans up",
          until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000), props)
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
        check("Home drains the previous session", until(lambda: now_is("live", "stopping", "requested") == (0, 0, 0), 4000), props)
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
    check("window recovery never starts CarPlay", not Car.says and not apart())


def remove():
    connected(first_size=False)
    live((10, 244, 748, 480))
    place(3)
    Car.unplug()
    advance(1600)
    check("Home finishes cleanup before closing", now_is("stopping", "requested", "live") == (0, 0, 0), props)
    check("both display sizes are ready for the next iPhone", sizes_right())
    area = (10, 424, 748, 480)
    check("both touch rectangles are stock", all(struct.unpack_from("<4I", Car.mem, a) == area
          for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)))
    said, written = list(Car.says), apart()
    host_quit()
    advance(3000)
    check("Host shutdown exits without another CarPlay request", gui not in threads and said == Car.says and written == apart())
    check("and both display sizes are the unit's own", sizes_right())
    check("the installed app remains intact", open(real(HOME + "app\\" + EXE), "rb").read() == exe)
    check("unrelated files remain intact", open(real(HOME + "data\\out\\programs.txt"), "rb").read() == b"old")
    check("no recovery markers remain", sorted(os.listdir(real(HOME + "data"))) == ["out", "surface"], os.listdir(real(HOME + "data")))
    check("and the surface is known to work", open(real(HOME + "data\\surface"), "rb").read() == b"3")


def restorefail():
    connected()
    live()
    if STORY == "restorefail":
        Car.blocked_write = Car.TOLD + 0x18
        host_quit()
        advance(3000)
        check("a size that cannot be put back does not hold up the end, nor the other one",
              exit_state.get("rc") == 0 and (picture_size(), told()) == (Car.UNIT, Car.OURS[:4]) and gui not in threads, (exit_state, told()))
        return
    Car.blocked_write = Car.THREAD + 0xF0
    place(3)
    advance(1800)
    check("unconfirmed cleanup is visible", now_is("car", "live", "requested", "stopping") == (-1, -6, 0, 0), props)
    check("failed cleanup releases the decoder and hides the picture", Decoder.freed == 1 and not props["pictureHeight"])
    check("a failure in one record does not prevent independent cleanup", sizes_right()
          and struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480))
    before = len(Car.written)
    place(4)
    advance(1500)
    check("a restore failure blocks retries", len(Car.written) == before and not props["requested"])
    host_quit()
    advance(3000)
    check("the host can still close OnlyCarPlay after a restore fault", gui not in threads)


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
    check("size and touch cleanup still ran", sizes_right()
          and struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480))
    check("the original status is restored after a timeout", Car.get(0xC2ADC) == 6 and u32(Car.QUEUE + 16) == 0)


def replaced():
    connected()
    live()
    area = (55, 66, 600, 400)
    Car.put(Car.INPUT + 0xC, *area)
    place(3, 0)
    advance(1500)
    check("OnlyCarPlay does not overwrite changed Sensus touch data, and is ready",
          struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == area and now_is("requested", "live", "car") == (0, 0, 2), props)


def exitwaiting():
    start()
    place(4)
    advance(800)
    check("there is a pending size change before exiting", picture_size() == Car.OURS)
    host_quit()
    advance(2600)
    check("quitting with no iPhone restores settings and exits", picture_size() == Car.UNIT and gui not in threads
          and not Car.says)


def exit_moments():
    symbols = (OUT / (EXE + ".map")).read_text()
    worker, wanted, ending = (int(re.search(r"\s+%s\s+([0-9a-f]+)\s+carplay\.o" % n, symbols)[1], 16)
                              for n in ("carplay_worker", "wanted", "ending"))
    looks = [0]

    def quits(*_):
        if current.name == "thread at %x" % (worker | 1):
            looks[0] += 1
            if looks[0] == moment:
                w32(wanted, 0)
                w32(ending, 1)

    connected()
    for moment in range(1, 13):
        if moment > 1:
            relaunch(initial_state=4)
        check("CarPlay plays", until(lambda: props["live"] == 2, 6000), props)
        looks[0] = 0
        hook = uc.hook_add(UC_HOOK_MEM_READ, quits, begin=ending, end=ending + 3)
        uc.ctl_flush_tb()
        advance(100)
        uc.hook_del(hook)
        uc.ctl_flush_tb()
        host_quit()
        advance(4000)
        check_clean_exit(moment)


def quietcamera():
    start(before=lambda: Car.put(0xC2ADC, 0), initial_state=3, wait_ms=600)
    before = len(activations)
    place(2)
    place(4)
    advance(2600)
    check("the idle launcher yields to the camera without any CarPlay changes", props["covered"] == 1
          and not Car.says and not apart() and not props["requested"] and not requests)
    check("layout changes cannot request focus over the camera", len(activations) == before, activations)
    Car.menu(6)
    advance(700)
    check("the full view goes on after the camera", props["covered"] == 0 and props["requested"] and
          picture_size() == Car.OURS and not Car.says, props)


def touchfail():
    Car.blocked_write = Car.THREAD + 0xF0
    connected()
    advance(4000)
    check("a failed touch placement prevents playback", "at" not in drawn and not Car.fingers and
          props["live"] <= 1, props)
    check("partial touch placement is undone", all(struct.unpack_from("<4I", Car.mem, a) == (10, 424, 748, 480)
          for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)))
    check("the sizes are right after a failed touch placement", until(lambda: not props["requested"] and
          sizes_right(), 9000))
    Car.blocked_write = None
    comes_back("a touch area that could not be set", 70000)


def nosettings():
    start(Car.connect, initial_state=2)
    Car.put(Car.CLIENT + 0x3C, 0)
    place(4)
    advance(1500)
    check("a missing settings record stops the request without writes", props["car"] == -1 and not apart() and not Car.says, props)


def noguard():
    connected()
    advance(2000)
    check("no screen request without a running frame guard", props["live"] == -1 and not Car.says, props)
    check("the sizes stay right after a guard failure", until(lambda: not props["requested"] and sizes_right(), 3000))
    guard_works[0] = True
    comes_back("a guard that could not start", 30000)


def noshader():
    connected()
    advance(3500)
    press()
    advance(500)
    check("failure to draw the first picture ends playback", now_is("car", "requested", "live") == (-1, 0, 0)
          and "at" not in drawn and not Car.fingers, props)
    check("a graphics failure releases the display and gives the unit its own sizes back", sizes_right() and not Car.stream and Decoder.freed == 1)


def handoff():
    connected()
    w32(Car.QUEUE + 16, 2)
    Car.locked = True
    advance(550)
    Car.said(0)
    w32(Car.QUEUE + 16, 0)
    Car.locked = False
    advance(1200)
    check("a pending request yields to the camera", not Car.says and Car.word() == 0 and not Car.fingers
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
          and Car.word() == 0 and Car.says == [3, 6]
          and sizes_right(), (props, Car.says, Car.word()))
    Car.menu(6)
    place(4)
    live()


def homerace():
    connected()
    w32(Car.QUEUE + 16, 2)
    Car.locked = True
    advance(550)
    place(3, 0)
    w32(Car.QUEUE + 16, 0)
    Car.locked = False
    advance(1500)
    check("Home before acknowledgement leaves no phone request", not Car.says and not Car.asked_phone and not Car.stream)
    check("Home during take() exits cleanly with no error", now_is("car", "live", "requested") == (2, 0, 0)
          and sizes_right(), props)
    live()


def pendingoverlap():
    Car.grant_delay = 12900
    connected()
    check("the first request is pending", until(lambda: len(Car.asked_phone) == 1, 2000))
    Car.grant_delay = 1000
    check("a second start was acknowledged before the first grant",
          until(lambda: len(Car.asked_phone) == 2, 14500) and not Car.stream)
    place(3, 0)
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
    check("an unresolved grant does not hold up the end", exit_state.get("rc") == 0, exit_state)


def pendingreset():
    Car.grant_delay = 4500
    connected()
    check("Home interrupts an acknowledged start", until(lambda: Car.asked_phone, 2000) and not Car.stream)
    place(3)
    check("the unanswered start is not over at once", until(lambda: now_is("live", "stopping") == (-6, 0), 2000) and
          Car.says == [3, 6] and not Car.stream, props)
    check("but two seconds later, by itself", until(lambda: props["live"] == 0, 2400) and
          now_is("requested", "layoutState", "car") == (0, 3, 2), props)
    Car.unplug()
    check("the disconnect was observed", until(lambda: props["car"] == 1, 800))
    host_quit()
    advance(400)
    check("the app ends without another word to the unit", exit_state.get("rc") == 0 and Car.says == [3, 6], exit_state)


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
    if not gap:
        Car.put(0xD03AC, Car.INPUT + 0x100)
    advance(1800)
    check("the start is not known to be over", now_is("live", "stopping") == (-6, 0) and not Car.stream, props)
    check("the warning goes by itself without a second request", until(lambda: props["live"] == 0, 2400) and
          now_is("requested", "layoutState") == (0, 3) and len(Car.asked_phone) == 1, props)
    unplug = STORY == "pendingresetinputunplug"
    if unplug:
        Car.unplug()
        check("the disconnect was observed", until(lambda: props["car"] == 1, 800))
    host_quit()
    advance(400)
    check("an unverified start does not hold up the end", exit_state.get("rc") == 0, exit_state)
    check("the screen is given back only once it is known to be the app's own",
          Car.says == ([3, 6] if gap else [3]) and not any(
              a in (0xD03B9, 0xC2ADC, Car.SCREEN + 0x1C) for a, _ in Car.written[before:]), Car.says)


pendingresetinputunplug = pendingresetgap = pendingresetinput


def steadyreleased():
    connected()
    Car.put(0xC2ADC, 3)
    check("the app started playback on status 3", until(lambda: props["live"] == 2, 6000) and Car.stream)
    advance(300)
    Car.car_takes(0)
    if STORY == "steadychanged":
        Car.put(0xD0390, 3)
    before = len(Car.written)
    place(3, 0)
    advance(900)
    check("the released display stays untouched", Car.says == [3] and Car.get(0xC2ADC) == 3
          and not any(a in (0xD03B9, 0xC2ADC, Car.SCREEN + 0x1C) for a, _ in Car.written[before:]))
    expected = (0, 2, 0) if STORY == "steadyreleased" else (-6, -1, 0)
    check("a stopped stream and an unchanged session confirm release", now_is("live", "car", "stopping") == expected, props)


steadychanged = steadyreleased


def steadyprevious():
    connected()
    Car.put(0xC2ADC, 3)
    check("our request began on status 3 and reached playback",
          until(lambda: props["live"] == 2, 6000) and len(Car.asked_phone) == 1)
    advance(300)
    place(3, 0)
    advance(350)
    check("Home promptly stops our established stream and restores status 3",
          Car.says == [3, 6] and not Car.stream and Car.get(Car.SCREEN + 0x1C) == 0
          and Car.get(0xC2ADC) == 3 and now_is("live", "stopping") == (0, 0), (props, Car.says))


def pendingdeadline():
    if STORY == "pendinggap":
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
    if STORY == "pendinggap":
        check("the unanswered attempt has just been released", until(lambda: Car.says == [3, 6], 15000))
    before = len(Car.written)
    place(3, 0)
    if STORY == "pendingprevious":
        advance(150)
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
        check("Home prevents another attempt", Car.says == [3, 6])
        return
    check("no stop was sent against another claim", Car.says == [3] and Car.stream, Car.says)
    if STORY == "pendingqueue":
        check("the session changed at queue acquisition", Car.get(0xD0390) == 3)
        check("the abort leaves the menu status untouched",
              Car.get(0xC2ADC) == 6 and not any(a == 0xC2ADC for a, _ in Car.written[before:]))
    else:
        check("no request after takeover, and only the camera's word is put back",
              [a for a, _ in Car.written[before:] if a in (Car.ASK, Car.STATUS)] == ([Car.STATUS] if STORY == "pendingecho" else []))
        if STORY == "pendingrace":
            check("the input changed before release", Car.get(0xD03AC) != Car.INPUT)
        else:
            check("the camera keeps its display", Car.get(0xC2ADC) == 0 and Car.get(Car.SCREEN + 0x1C) == 2)


pendingprevious = pendingecho = pendingrace = pendingqueue = pendinggap = pendingdeadline


def pendinghome():
    if STORY == "pendingtimeout":
        Car.phone_sends = False
    connected_settling()
    advance(400)
    check("DiPO has asked the phone but the stream has not started",
          len(Car.asked_phone) == 1 and not Car.stream and Car.get(0xC2ADC) == 6)
    if STORY == "pendingexit":
        host_quit()
    else:
        place(3, 0)
    advance(100)
    check("cleanup stays pending until the phone responds",
          gui in threads if exiting else Car.says == [3] and picture_size() == Car.OURS, (props, exit_state))
    takeover = {"pendingfactory": 3, "pendingcamera": 0}.get(STORY)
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
    if STORY in ("pendingcamera", "pendinginput"):
        check("cleanup cannot release a changed claim", Car.says == [3] and props["live"] == -6
              and Car.get(0xC2ADC) == (6 if takeover is None else takeover), (props, Car.says))
        return
    check("the late start is stopped before handing back the display",
          Car.says == [3, 6] and not Car.asked_menu and not Car.stream and Car.player == "none"
          and Car.get(Car.SCREEN + 0x1C) == 0 and sizes_right(),
          (Car.says, Car.asked_menu, Car.player, props))
    if exiting:
        check("exit waits for a verified stop", exit_state.get("rc") == 0 and not exit_state["stream"]
              and exit_state["owner"] == 0, exit_state)
        return
    check("cleanup finished cleanly", now_is("live", "requested", "stopping") == (0, 0, 0), props)
    live()
    place(3, 0)
    advance(350)
    check("established playback stops promptly", not Car.stream and Car.player == "none"
          and now_is("live", "requested", "stopping") == (0, 0, 0), props)


pendingexit = pendingfactory = pendingcamera = pendinginput = pendingtimeout = pendinghome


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
    place(3, 0)
    advance(2200)
    check("unplug after connected release sample sends no stale stop",
          not Car.on_read and Car.says == [3] and not any(a in (Car.ASK, Car.STATUS) for a, _ in Car.written[before:]),
          (Car.says, Car.written[before:]))
    check("completed teardown during release returns to idle", now_is("live", "stopping") == (0, 0), props)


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
    place(3, 0)
    advance(2000)
    check("identity change during rectangle read prevents stale write",
          not Car.on_read and not any(a == address for a, _ in Car.written[before:]) and props["live"] == -6, props)


swapthreadrect = swapinputrect


def unplugcluster():
    connected()
    live()
    check("map active", until(Cluster.active, 1500))
    Cluster.restore_failures = 1000
    Car.unplug()
    advance(9500)
    check("failed cluster release blocks new playback", Cluster.reserved and
          now_is("live", "requested", "stopping") == (-6, 0, 0), props)


def black_page():
    phone = STORY != "black_page_stock"
    connected(first_size=phone)
    live() if phone else live((10, 244, 748, 480))
    Car.menu(3)
    place(7)
    advance(9000)
    if not phone:
        check("the car's own page is left alone while it can show the phone", not requests, requests)
        return
    pauses = [round((b - a) / 1000) for a, b in zip(requests, requests[1:])]
    check("a black page of the car asks for the full screen, three times at most", len(requests) == 3 and pauses == [1, 2], (requests, props))
    if STORY == "black_page_other":
        place(2)
        advance(9000)
        check("another app is left alone after it", len(requests) == 3 and not props["requested"], (requests, props))
        place(7)
        check("the next black page asks again", until(lambda: len(requests) == 4, 2000), requests)
    if STORY == "black_page_again":
        for _ in range(3):
            place(4)
            advance(100)
            place(7)
            advance(9000)
        check("nor is a page that opens again and again fought over", len(requests) == 3, requests)
        return
    place(4)
    comes_back("a black page", 9000)


black_page_stock = black_page_other = black_page_again = black_page


def phone_left():
    connected()
    live()
    Car.load_delay = 3500 if STORY == "phone_left_slow" else 0
    pauses = []
    for _ in range(4):
        advance(2000)
        Car.car_takes(0)
        check("the iPhone gives the screen back: the picture goes", until(lambda: now_is("live", "requested") == (0, 0), 1000) and
              not Car.stream and not Car.get(Car.SCREEN + 0x1C), props)
        gone = now
        check("it is asked again", until(lambda: props["requested"], 20000), props)
        pauses.append(now - gone)
        comes_back("the iPhone gave the screen back", 8000)
    check("with growing pauses", 1500 < pauses[0] and all(2 * a - 500 < b < 2 * a + 500 for a, b in zip(pauses, pauses[1:])), pauses)
    advance(2000)
    Car.car_takes(0)
    advance(1000)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("a new connection does not wait for the end of a long pause", until(lambda: props["requested"], 1500), props)
    comes_back("a new connection in the pause", 8000)
    advance(6000)
    Car.car_takes(0)
    until(lambda: not props["requested"], 1000)
    check("the pause is short again after a picture that stayed", until(lambda: props["requested"], 2500), props)
    comes_back("a later one", 8000)
    advance(2000)
    Car.car_takes(0)
    advance(1000)
    place(3)
    advance(9000)
    check("Home in the pause ends it, and the home screen stays", not requests and not props["requested"] and not Car.stream, (requests, props))


phone_left_slow = phone_left


def phone_left_camera():
    connected()
    live()
    advance(2000)
    Car.car_takes(0)
    advance(700)
    check("the iPhone has given the screen back", now_is("live", "requested") == (0, 0), props)
    before = camera_on()
    home_with(6)
    check("a camera in the pause does not end CarPlay", back_in_full(before, 5000), (requests, props))


def other_app():
    connected()
    live()
    place(3)
    advance(1000)
    place(7)
    advance(3000)
    place(3)
    advance(9000)
    check("the home screen stays when another app is left", not requests and not props["requested"], (requests, props))
    place(2)
    advance(1000)
    place(3)
    check("a tile opened by hand asks for the full screen", until(lambda: requests, 1500), requests)


def left_unanswered_home():
    Car.grant_delay = 2500
    connected()
    check("the driver leaves before the phone answers", until(lambda: Car.asked_phone, 2000) and not Car.stream)
    place(3, 0)
    check("the start is given back a little later", until(lambda: props["live"] == -6, 2000) and
          until(lambda: props["live"] == 0, 5000), props)
    advance(5000)
    Car.menu(0)
    advance(2000)
    Car.menu(6)
    advance(9000)
    check("a camera later does not bring CarPlay back", not requests and not props["requested"], (requests, props))


def home_in_pause():
    Car.answers = False
    connected()
    for _ in range(4):
        check("another fault", until(lambda: props["requested"], 20000) and until(lambda: props["live"] == -2, 9000), props)
    place(3)
    advance(1000)
    Car.answers = True
    emit("fullScreenAsked()")
    place(4)
    check("CarPlay opened by hand does not wait for the pause of old faults", until(lambda: props["requested"], 500), props)



def launch_covered():
    start(initial_state=3, wait_ms=900)
    check("the tile asks for the full screen", len(requests) == 1, requests)
    Car.menu(0)
    advance(9000)
    check("the camera is not covered", len(requests) == 1 and props["covered"], (requests, props))
    Car.menu(6)
    check("the tile asks again after the camera", until(lambda: len(requests) == 2, 3000), (requests, props))
    place(4)
    advance(600)
    Car.connect()
    live()


def unpluginput():
    connected_settling()
    if STORY == "unplugpending":
        check("claim awaiting grant", until(lambda: Car.asked_phone, 1200) and not Car.stream)
    else:
        live()
    before = len(Car.written)
    if STORY != "unplugconnected":
        Car.unplug()
    Car.put(Car.INPUT_PTR, 0)
    if STORY in ("unplugpending", "unplugstream"):
        Car.put(Car.SCREEN_PTR, 0)
    if STORY == "unplugstream":
        Car.mem[Car.STREAM] = 1
    elif STORY == "unplugread":
        Car.blocked_read, Car.failed_reads = Car.INPUT_PTR, 1000
    elif STORY == "unplugreplace":
        Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)
    elif STORY == "unplugnewscreen":
        Car.put(Car.SCREEN_PTR, Car.SCREEN + 0x400)
    elif STORY == "unplugconnected":
        place(3, 0)
    advance(2200)
    if STORY != "unplugconnected":
        forbidden = {Car.SCREEN + 0x1C, Car.SCREEN + 0x41C, Car.ASK, Car.STATUS}
        forbidden.update((Car.INPUT + 0xC, Car.THREAD + 0xF0, Car.INPUT + 0x40C))
        check("disconnect sends no stale stop or writes through vanished objects",
              Car.says == [3] and not any(a in forbidden for a, _ in Car.written[before:]),
              (Car.says, Car.written[before:]))
    if STORY in ("unplugstream", "unplugread", "unplugreplace", "unplugnewscreen", "unplugconnected"):
        Car.failed_reads = 0
        check("nothing is shown after the disconnect", not props["pictureHeight"] and
              owned_mutexes["CarPlayCoreOwner"] == 1, props)
        if STORY == "unplugconnected":
            check("a stop without an input device is done", now_is("live", "car", "requested") == (0, 2, 0), props)
            return
        Car.mem[Car.STREAM] = 0
        Car.put(Car.SCREEN_PTR, Car.SCREEN, Car.INPUT)
        Car.put(Car.INPUT + 8, 0, 10, 424, 748, 480)
        comes_back("a disconnect that could not be confirmed", 9000, plug=True)
        return
    check("confirmed teardown returns to USB wait without Home",
          now_is("car", "live", "requested", "stopping") == (1, 0, 1, 0) and
          not Direct.images and not Direct.syncs and not Cluster.reserved, props)
    Car.put(Car.SCREEN_PTR, Car.SCREEN, Car.INPUT)
    Car.put(Car.INPUT + 8, 0, 10, 424, 748, 480)
    Car.connect()
    check("a fresh phone connection plays and accepts touch",
          until(lambda: props["pictureHeight"] == 856, 6000) and tap(), props)
    place(3)
    advance(1000)
    check("Home gives the screen back after a reconnect and keeps the sizes",
          sizes_right() and not Car.stream and props["live"] == 0, props)


unplugpending = unpluginput
unplugstream = unplugread = unplugreplace = unplugnewscreen = unplugconnected = unpluginput


def unended_call():
    w32(Car.QUEUE + 16, 4)
    Car.waits, Car.signalled = True, False


def call_left():
    start(before=unended_call)
    place(4)
    advance(1000)
    check("an answer that was given just now is left to its caller", Car.waits and u32(Car.QUEUE + 16) == 4)
    advance(2500)
    check("DiPO.exe does not wait for a caller that is gone", not Car.waits and u32(Car.QUEUE + 16) == 0,
          (Car.waits, u32(Car.QUEUE + 16)))
    Car.connect()
    live()
    advance(1000)
    check("and CarPlay works", Car.says == [3] and tap(), (Car.says, props))


def call_left_asked():
    def left():
        w32(Car.QUEUE + 8, 8, 0, 1, 0, 6)
        Car.woken = True
    start(before=left)
    place(4)
    advance(3500)
    check("DiPO.exe answers a caller that is gone, and does not wait for it", Car.says == [6] and not Car.waits and
          u32(Car.QUEUE + 16) == 0, (Car.says, Car.waits, u32(Car.QUEUE + 16)))
    Car.connect()
    live()


def call_left_rival():
    owned_mutexes["CarPlayCoreOwner"] = 1
    start(before=unended_call)
    place(4)
    advance(3000)
    check("nothing is ended while another app has DiPO.exe", Car.waits and u32(Car.QUEUE + 16) == 4)
    owned_mutexes["CarPlayCoreOwner"] = 0
    check("the call that it left is ended after it", until(lambda: not Car.waits and not u32(Car.QUEUE + 16), 6000),
          (Car.waits, u32(Car.QUEUE + 16)))
    Car.connect()
    live()


def call_left_ended():
    start(before=unended_call)
    advance(600)
    Car.ends()
    advance(2500)
    Car.starts()
    unended_call()
    until(lambda: props["car"] == 1, 5000)
    advance(1000)
    check("a call to the next DiPO.exe has its own time", Car.waits and u32(Car.QUEUE + 16) == 4)


def call_left_unknown():
    Car.SUM += 1
    start(before=unended_call)
    for state in (4, 3) * 20:
        place(state)
        advance(100)
    check("the queue of an unknown DiPO.exe is left as it is", props["car"] == -2 and Car.waits and u32(Car.QUEUE + 16) == 4,
          (props["car"], Car.waits, u32(Car.QUEUE + 16)))


def call_slow():
    seen = []

    def begins():
        unended_call()
        soon_done.append((now + 1900, ends))

    def ends():
        seen.append((u32(Car.QUEUE + 16), Car.signalled))
        w32(Car.QUEUE + 16, 0)
        Car.signalled = True
    start(before=begins)
    place(4)
    advance(2500)
    check("a call that the menu ends itself is left alone", seen == [(4, False)], seen)
    Car.connect()
    live()


def abandoned():
    connected()
    live()
    advance(1000)
    place(3)
    advance(1500)
    check("abandoned IPC mutexes are released cleanly", not held and sizes_right() and props["live"] == 0, (held, props))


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
    check("map owns the display before shutdown", until(Cluster.active, 1500), Cluster.regs)
    Cluster.restore_failures = 1 if STORY == "clusterrestoreonce" else 1000
    host_quit()
    advance(5000)
    if STORY == "clusterrestoreonce":
        check_clean_exit()
    else:
        check("failed cluster restore preserves ownership data",
              exit_state.get("rc") == 0 and exit_state["cluster"] != Cluster.CARS and
              exit_state["cluster_reserved"] and os.path.exists(real(HOME + "data\\plane.own")), exit_state)
        check("DiPO cleanup still runs after a failed cluster restore",
              exit_state["size"] == Car.UNIT and exit_state["owner"] == 0 and not exit_state["stream"], exit_state)


clusterrestorefails = clusterrestoreonce


def fault(code=0xC0000005):
    record = alloc(80)
    w32(record, code)
    info = alloc(8)
    w32(info, record, record)
    threads.append(Thread(Car.on_fault, (info,), "a thread with an exception"))
    return threads[-1]


def touch_areas():
    return [struct.unpack_from("<4I", Car.mem, a) for a in (Car.INPUT + 0xC, Car.THREAD + 0xF0)]


def all_the_cars():
    return ((Cluster.regs[0x1B6], Cluster.regs[0x1B7]) == Cluster.CARS and (picture_size(), told()) == (Car.UNIT, Car.UNIT[:4]) and
            touch_areas() == [(10, 424, 748, 480)] * 2)


def cluster_fault():
    connected()
    live()
    check("map starts", map_shown())
    advance(3000)
    check("and taps arrive", tap())
    areas, asked = touch_areas(), len(Car.asked_phone)
    for _ in range(2):
        shown = drawn["n"]
        fault(0xE06D7363 if STORY == "cluster_fault_throw" else 0xC0000005)
        advance(20)
        check("an exception: the car has its display, both sizes and both touch areas", all_the_cars(),
              (Cluster.regs, picture_size(), told(), touch_areas()))
        flips_ = len(Cluster.flips)
        for _ in range(2):
            tap(300, 700)
            check("the program's other threads take nothing back at once, and no tap goes astray",
                  all_the_cars() and len(Cluster.flips) == flips_ and not Car.touches, (len(Cluster.flips) - flips_, told(), Car.touches))
        check("CarPlay itself never stops", props["live"] == 2 and drawn["n"] - shown > 50, (drawn["n"] - shown, props))
        check("somebody has dealt with it: the map comes back by itself", map_shown(4000), Cluster.regs)
        check("and so do the sizes and the touch areas", (picture_size(), told(), touch_areas()) == (Car.OURS, Car.OURS[:4], areas),
              (picture_size(), told(), touch_areas()))
        check("taps arrive again, and the iPhone was asked for nothing", tap() and len(Car.asked_phone) == asked and not Map.asks())
        Map.check_image()
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next iPhone brings its map and the full size", map_shown(6000) and until(lambda: props["live"] == 2, 6000) and
          Car.size == Car.OURS[:2], (Car.size, props))
    host_quit()
    advance(5000)
    check_clean_exit(2)


cluster_fault_throw = cluster_fault


def cluster_fault_idle():
    start()
    place(4)
    advance(1500)
    for state in (4, 3):
        place(state)
        advance(1500)
        check("the next iPhone is to get the full size", picture_size() == Car.OURS, picture_size())
        fault()
        advance(1000)
        check("an exception without an iPhone: the next one gets the car's size", picture_size() == Car.UNIT, picture_size())
        advance(2000)
        check("the program goes on: it gets the full size again", picture_size() == Car.OURS and props["size"] == 2, (picture_size(), props))
    Car.connect()
    advance(3000)
    fault()
    advance(1000)
    check("an exception while an iPhone waits in the tile", (picture_size(), told()) == (Car.UNIT, Car.UNIT[:4]), (picture_size(), told()))
    advance(2000)
    check("the full size again after it", (picture_size(), told()) == (Car.OURS, Car.OURS[:4]), (picture_size(), told()))
    place(4)
    live()
    check("and CarPlay comes with its map", map_shown(4000) and tap())


def cluster_fault_moments():
    connected()
    live()
    check("map starts", map_shown())

    def plugged_early():
        Car.unplug()
        advance(1500)
        fault()
        advance(100)
        Car.connect()
        check("an iPhone that comes right then has the car's size", Car.size == Car.UNIT[:2], Car.size)
        check("and is shown at it", until(lambda: props["live"] == 2 and props["pictureHeight"] == 480, 6000), props)
        advance(3000)
        Car.unplug()
        advance(1500)
        Car.connect()

    def replaced():
        fault()
        advance(100)
        Car.ends()
        advance(1500)
        Car.starts()
        check("the new DiPO.exe is prepared", until(lambda: picture_size() == Car.OURS, 6000), (picture_size(), props))
        Car.connect()

    def then(ms, *steps):
        def run_():
            fault()
            advance(ms)
            for step in steps:
                step()
                advance(1000)
        return run_

    for what, moment in (
        ("the reversing camera", then(100, lambda: Car.menu(0), lambda: Car.menu(6))),
        ("the camera, before", then(0, lambda: Car.menu(0), lambda: None, lambda: Car.menu(6))),
        ("a call", then(100, lambda: Car.menu(1), lambda: Car.menu(3))),
        ("Home", then(100, lambda: place(3), lambda: place(4))),
        ("the iPhone unplugged", then(100, Car.unplug, lambda: None, Car.connect)),
        ("an iPhone plugged in", plugged_early),
        ("a new DiPO.exe", replaced),
    ):
        moment()
        check("an exception and %s: CarPlay comes back in full" % what,
              until(lambda: props["live"] == 2 and props["pictureHeight"] == 856, 15000), props)
        check("with the map, the sizes and the touches", map_shown(8000) and until(sizes_right, 3000) and tap(),
              (Cluster.regs, picture_size(), told(), touch_areas()))


def cluster_fault_exit():
    connected()
    live()
    check("map starts", map_shown())
    fault()
    advance(100)
    host_quit()
    advance(5000)
    check_clean_exit()


def cluster_fault_crash():
    small = STORY == "cluster_fault_crash_small"
    connected(first_size=not small)
    live((10, 244, 748, 480) if small else (10, 56, 748, 856))
    check("the map is there, but for an iPhone from before", map_shown() != small)
    advance(2000)
    check("our touch areas are there", (10, 424, 748, 480) not in touch_areas(), touch_areas())
    before, Car.blocked_write = dict(locks), Car.TOLD + 0x18
    Car.on_read = lambda a: a == Car.THREAD + 0xF0 and setattr(Car, "blocked_write", None)
    locks.update(dict.fromkeys(locks, (gui, 1)))
    check("a crash is dealt with at once, whatever lock another thread holds", resume(fault()) == "ended")
    locks.update(before)
    check("a write that did not arrive was done again", not Car.blocked_write)
    for t in [t for t in threads if not t.foreign]:
        threads.remove(t)
    timers.clear()
    links.clear()
    check("the program is gone: the car has its display, both sizes and both touch areas", all_the_cars(),
          (Cluster.regs, picture_size(), told(), touch_areas()))
    Car.unplug()
    advance(1000)
    Car.connect()
    check("the next iPhone gets the size that the car's own page can show, and no second screen",
          Car.size == Car.UNIT[:2] and not Map.offered(), (Car.size, Library.told))


cluster_fault_crash_small = cluster_fault_crash


def cluster_fault_stuck():
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    Cluster.pause_flip = True
    check("the driver display's thread is held up in its write", until(lambda: Cluster.paused, 1000))
    first = fault()
    advance(20)
    second = fault()
    advance(5)
    check("a second exception does not wait for the first", first in threads and second not in threads)
    advance(200)
    check("and the first waits only for a moment", first not in threads and all_the_cars(),
          (Cluster.regs, picture_size(), told(), touch_areas()))
    Cluster.pause_flip = False
    advance(300)
    check("the late write is taken back", all_the_cars(), Cluster.regs)
    check("the map comes back by itself", map_shown(4000) and tap(), Cluster.regs)


def slowdecoder():
    connected()
    live()
    Decoder.transition_delay = 1500
    host_quit()
    advance(6000)
    check_clean_exit()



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
    check("a decoder that does not stop does not hold up the end", exit_state.get("rc") == 0, exit_state)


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
    check("a decoder failure leaves both display sizes right", sizes_right())
    before = len(Car.says)
    place(4)
    advance(1800)
    check("no new decoder after failed shutdown", props["live"] == -6 and len(Car.says) == before)
    host_quit()
    advance(2000)
    check("shutdown failure does not hold up the end", exit_state.get("rc") == 0, exit_state)


bufferfail = handlefail = deinitfail = starttimeout


def interrupt_input(resize):
    if resize:
        units = settings(748, 480) + [b"\x25" + bytes(200)]
        Car.write(bytes(8), b"".join(struct.pack(">I", len(u)) + u for u in units))
    else:
        place(3, 0)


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

    worker.observe_reads = observe
    advance(2)
    worker.observe_reads = None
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
        check("shutdown is bounded", exit_state.get("rc") == 0 and not exit_state["freed"], exit_state)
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
        if STORY == "refillsplit" and rejected:
            return 0
        rejected.append(current)
        return 0x80001005 if STORY in ("refillsplit", "refillexhaust") else 0x80001011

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
    elif STORY == "refillsplit":
        advance(3500)
        check("one hard rejection leaves remaining outputs drawing through the watchdog interval",
              len(rejected) == 1 and calls.count(calls[0]) == 1 and calls[0] not in Decoder.free_out
              and drawn["n"] > draws + 150 and not Decoder.freed and Car.says == [3])
        send(config[0])
        send(config[1] + b"\x80")
        send(key)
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
        Decoder.refill = None
        comes_back("a decoder without outputs", 9000)
    elif STORY == "refillpermanent":
        for _ in range(500):
            advance(.1)
            if len(calls) >= 4:
                break
        check("a transient rejection gets exactly three retries on the same buffer",
              len(calls) >= 4 and len(set(calls[:4])) == 1 and calls.count(calls[0]) == 4, calls)
        send(*config, key)
        advance(50)
        send(*config, key)
        check("persistent rejection on the replacement decoder stops playback",
              until(lambda: props["live"] == -4, 2500) and Decoder.freed == 2 and not Decoder.buffers[1]
              and len(set(replacement)) == Decoder.ports[1][4] - 1
              and all(replacement.count(b) == 4 for b in replacement), (props, len(replacement), len(set(replacement))))
        Decoder.refill = None
        comes_back("two decoders without outputs", 9000)
    else:
        for _ in range(500):
            advance(.1)
            if rejected:
                break
        assert rejected
        rejected[0].wake = now + 200
        if STORY == "refillstop":
            place(3, 0)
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


refillsplit = refillexhaust = refillpermanent = refillstop = refillresize = refill


def decoderretry():
    connected()
    check("the one-off initialization error is visible", until(lambda: now_is("live", "requested", "stopping") == (-4, 0, 0), 3500) and
          Decoder.failing is None, props)
    check("the failed attempt leaves both sizes right", until(sizes_right, 500))
    comes_back("a decoder that failed once", 9000)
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
          not apart() and not Car.says and "at" not in drawn, props)
    touch_import_available = True
    check("playback starts by itself once the import is available",
          until(lambda: now_is("live", "pictureHeight") == (2, 480), 9000), props)
    edge(748, 480)


def touchread():
    connected()
    live()
    Car.unplug()
    Car.blocked_read = Car.INPUT + 8
    Car.failed_reads = 1 if STORY == "touchread" else 1000
    place(3, 0)
    advance(1200)
    check("restore recovers the independent input rectangle", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480))
    if STORY == "touchread":
        check("a transient read failure does not discard the saved thread rectangle",
              until(lambda: struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480)
                    and now_is("car", "live") == (1, 0), 3000), props)
    else:
        check("an unreadable thread is not a confirmed teardown", now_is("car", "live", "requested") == (-1, -6, 0), props)
        Car.failed_reads = 0
        place(3)
        check("the thread rectangle is put back once it can be read",
              until(lambda: struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480)
                    and now_is("car", "live") == (1, 0), 9000), props)


lostthread = touchread


def unplugstop():
    connected()
    live()
    Car.unplug()
    Car.put(Car.INPUT + 8, 0)
    Car.blocked_read, Car.failed_reads = 0xD0390, 1000
    place(3, 0)
    advance(1500)
    expected = (-1, -6, 0)
    check("a missing thread leaves nothing to put back", now_is("car", "live", "requested") == expected, props)
    check("both display sizes are right", sizes_right())


sessionread = unplugstop


def newinput():
    connected()
    live()
    replacement = Car.INPUT + 0x400
    Car.put(replacement + 8, Car.THREAD, 1, 2, 300, 400)
    Car.put(0xD03AC, replacement)
    before = len(Car.written)
    place(3, 0)
    advance(1600)
    touched = {replacement + 0xC, Car.INPUT + 0xC, Car.THREAD + 0xF0}
    check("no writes through a replacement input device", not any(address in touched for address, _ in Car.written[before:]))
    check("the changed device makes recovery uncertain", now_is("live", "car", "requested") == (-6, -1, 0), props)
    check("but not for long", until(lambda: now_is("live", "car") == (0, 2), 9000), props)


def popuprelease():
    connected()
    live()
    target = {"popuprelease": 5, "pausedstop": 5, "pendingpopup": 5, "camerarelease": 0}[STORY]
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
    check("Home leaves the system overlay in control", (Car.get(0xC2ADC) if target else Car.word()) == target and props["covered"] == 1 and not props["requested"])
    if target == 0:
        check("confirmed camera takeover is clean", not Car.stream and Car.get(Car.SCREEN + 0x1C) == 2
              and now_is("live", "car") == (0, 2), props)
    else:
        check("an overlay without release is not a successful stop", Car.stream and Car.get(Car.SCREEN + 0x1C) == 3
              and now_is("live", "car") == (-6, -1), props)
        Car.menu(6)
        check("the screen is given back once the message is over", until(lambda: now_is("live", "car") == (0, 2), 9000) and
              not Car.stream and not Car.get(Car.SCREEN + 0x1C) and sizes_right() and
              not props["requested"], (props, Car.says))
        place(4)
        comes_back("a stop during a message", 6000)


camerarelease = pausedstop = pendingpopup = popuprelease


def lingeringowner():
    connected()
    live()
    Car.menu(0)
    advance(600)
    if STORY == "lingeringowner":
        Car.put(Car.SCREEN + 0x1C, 3)
    else:
        Car.blocked_read, Car.failed_reads = 0xD03ED, 1000
    place(3)
    advance(2200)
    check("Home requires both a released owner and a confirmed stopped stream",
          now_is("live", "car", "requested") == (-6, -1, 0) and Car.says == [3], props)
    check("the camera state was preserved", Car.get(0xC2ADC) == 0 and props["covered"] == 1)


streamread = lingeringowner


def ownerstop():
    connected()
    live()
    advance(300)
    Car.put(Car.SCREEN + 0x1C, 0)
    before = len(Car.written)
    place(3, 0)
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
        Car.stop()
    advance(250)
    ok = STORY in ("ownerstop", "ownerstopcamera", "ownerstopcall")
    check("only a stopped stream on the same display confirms release",
          now_is("live", "car", "stopping") == ((0, 2, 0) if ok else (-6, -1, 0)), props)
    check("release sends no stop and never edits the owner, stream or menu",
          Car.says == [3] and (Car.word() if overlay in (0, 1) else Car.get(Car.STATUS)) == (6 if overlay is None else overlay) and
          not any(a in (Car.ASK, Car.STATUS, Car.SCREEN + 0x1C, Car.STREAM) for a, _ in Car.wrote(before)),
          (Car.says, Car.written[before:]))


ownerstopinput = ownerstopscreen = ownerstopread = ownerstop
ownerstopcamera = ownerstopcall = ownerstoppopup = ownerstop


def statuswrite():
    connected()
    Car.blocked_write = 0xC2ADC
    advance(3500)
    check("own status cannot be mistaken for the factory CarPlay page",
          now_is("live", "car", "requested") == (-6, -1, 0) and not props.get("covered") and Car.says == [3], (props, Car.says))
    check("a failed menu restore leaves the sizes right and suppresses video",
          sizes_right() and "at" not in drawn)
    Car.blocked_write = None
    comes_back("a status that could not be written", 15000)


def latecamera():
    connected_settling()
    home = STORY in ("latehome", "queuedhomereturn")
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
        check("the menu's queued camera retains control", Car.word() == 0 and Car.get(Car.SCREEN + 0x1C) == 2)
    else:
        check("the delayed action really ran after the camera", Car.get(0xC2ADC) == (6 if home else 3))
    Car.touch(9, (55, 60), (200, 200))
    emit("afterRendering()")
    press()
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


latehome = queuedcamera = queuedhomereturn = queuedaudioreturn = latecamera


def unheard():
    connected()
    live()
    advance(3000)
    Car.busy = now + 100
    Car.menu(0)
    place(3, 0) if STORY == "unheard_home" else Car.stop()
    advance(5000)
    check("a camera that DiPO.exe has yet to hear of is not overruled by our own word",
          Car.says == [3] and Car.word() == 0 and props["covered"] == 1 and not props["pictureHeight"], (Car.says, Car.word(), props))
    Car.menu(6)
    after_cover()


unheard_home = unheard_full = unheard


def unheard_zero():
    connected()
    live()
    advance(3000)
    Car.waits = False
    w32(Car.QUEUE + 20, 0, 0)
    host_quit()
    advance(200)
    w32(Car.QUEUE + 20, 0x8000)
    advance(3000)
    check("an answer of 0 in the queue is not the camera, and the car has its screen back", Car.says == [3, 6], Car.says)
    check_clean_exit()


def unheard_first():
    connected()
    Car.busy = now + 1500
    Car.menu(0)
    advance(5000)
    check("nor by the first word after the start", not Car.says and Car.word() == 0 and props["covered"] == 1 and not props["pictureHeight"],
          (Car.says, Car.word(), props))
    Car.menu(6)
    after_cover()


def unheard_exit():
    start(wait_ms=900)
    requests.clear()
    place(4)
    advance(600)
    Car.menu(3)
    advance(100)
    Car.connect()
    live()
    advance(3000)
    Car.busy = now + 200
    Car.menu(0)
    host_quit()
    advance(5000)
    check("the iPhone does not keep the screen when the app ends at that moment", exit_state.get("rc") == 0 and exit_state["owner"] != 3
          and not exit_state["stream"] and exit_state["size"] == Car.UNIT, (Car.says, exit_state))


def crossing():
    connected()
    live()
    advance(3000)
    Car.slow = 20
    seen = []

    def word(v):
        Car.waits = False
        w32(Car.QUEUE + 20, 0x1E0000, v)
        Car.event(lambda: (w32(Car.QUEUE + 20, 0x8000), Car.said(v)))

    def camera():
        if 6 not in Car.says or u32(Car.QUEUE + 16) or Car.locked:
            soon_done.append((now + 1, camera))
            return
        seen.append(now)
        word(0)

    camera()
    place(3, 0) if STORY == "crossing_home" else Car.stop()
    check("the camera comes right after our own word", until(lambda: seen and props.get("covered") == 1, 3000), (Car.says, props))
    advance(1500)
    check("and keeps the screen", props["covered"] == 1 and not props["pictureHeight"] and Car.says == [3, 6], (Car.says, props))
    word(6)
    after_cover()


crossing_home = crossing_full = crossing


def after_cover():
    check("the page is free after the camera", until(lambda: not props["covered"], 3000), (Car.says, props))
    if layout[-1] == 3:
        emit("fullScreenAsked()")
        until(lambda: requests, 3000)
        if requests:
            place(4)
    check("CarPlay comes back", until(lambda: props["live"] == 2 and props["pictureHeight"] and Car.stream, 20000), (Car.says, props))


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
    place(3, 0)
    advance(1500)
    check("restoration survives interrupted observations", now_is("car", "live", "requested") == (2, 0, 0)
          and not Car.stream and sizes_right()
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
    finish = {"readfinish": Car.SCREEN + 0x1C, "readfinishverify": Car.TOLD + 0x18}

    def miss_finish(address):
        if address == 0xD038C:
            Car.on_read = None
            Car.blocked_read, Car.failed_reads = finish[STORY], 1

    if STORY in finish:
        Car.on_read = miss_finish
    if STORY == "readfinishverify":
        host_quit()
        advance(3000)
        check("a missed observation at the end still restores both sizes", exit_state.get("rc") == 0 and
              not Car.on_read and not Car.failed_reads and sizes_right() and Car.says == [3, 6], exit_state)
        return
    place(3, 0)
    advance(1500)
    if STORY in finish:
        check("a missed observation at Home leaves both sizes right",
              not Car.on_read and not Car.failed_reads and sizes_right()
              and now_is("car", "live", "requested") == (2, 0, 0) and Car.says == [3, 6], props)
        return
    before = len(Car.written)
    for address in (Car.SCREEN + 0x1C, Car.CLIENT + 0x2C, 0xD038C):
        Car.blocked_read, Car.failed_reads = address, 1
        advance(750)
        check("a missed attached read at %x preserves the link without reclaiming the display" % address,
              not Car.failed_reads and len(Car.written) == before and Car.says == [3, 6]
              and now_is("car", "live", "requested") == (2, 0, 0)
              and not props["pictureHeight"], props)


readfinish = readfinishverify = readidle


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
            Car.moves(Car.CLIENT + 0x3C)
        elif STORY == "readtoldrace":
            Car.moves(Car.CLIENT + 0x2C)
        else:
            Car.put(owner, 0)
            Car.stop()
        Car.put(Car.CLIENT + 0x160, *Car.UNIT)
        Car.on_read = None

    Car.blocked_read, Car.failed_reads = (Car.THREAD + 0xF0 if STORY == "readthreadrace" else owner), 1
    Car.on_read = replace
    shown = drawn["n"]
    advance(1000)
    check("a changed identity ends the picture", not Car.on_read and not Car.failed_reads and
          now_is("requested", "pictureHeight") == (0, 0) and drawn["n"] <= shown + 3, props)
    gone = {"readclientrace": Car.CLIENT, "readtoldrace": Car.TOLD, "readthreadrace": Car.THREAD}.get(STORY)
    if gone:
        leaves(gone, before)
    comes_back("a changed identity", 9000, touch=False)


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
    check("the previous static picture is not shown after the client was replaced",
          not Car.on_read and not Car.failed_reads and len(Car.sent) == 10 and
          now_is("requested", "pictureHeight") == (0, 0), props)
    leaves(Car.CLIENT, before)
    comes_back("a new client", 9000, touch=False)


readlateclient = readnewclient


def readinputenable():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    enable = Car.INPUT + 0x38
    status = 0xC2ADC
    reads = 0
    target = {"readinputplace": 6, "readthreadplace": 7}.get(STORY, 8)

    def intercept(address):
        nonlocal reads
        if address != status:
            return
        reads += 1
        if reads != target:
            return
        Car.on_read = None
        if STORY == "readownerenable":
            Car.put(Car.SCREEN + 0x1C, 0)
        elif STORY in ("readinputenable", "readinputplace"):
            replacement = Car.INPUT + 0x400
            Car.mem[replacement:replacement + 0x40] = Car.mem[Car.INPUT:Car.INPUT + 0x40]
            Car.put(0xD03AC, replacement)
        else:
            Car.put(Car.INPUT + 8, Car.THREAD + 0x400)

    Car.put(enable, 0)
    if STORY == "readthreadplace":
        Car.put(Car.THREAD + 0xF0, 10, 424, 748, 480)
    if STORY != "readenable":
        Car.blocked_read, Car.failed_reads = Car.SCREEN + 0x1C, 1
    if STORY not in ("readenable", "readrecoverenable"):
        Car.on_read = intercept
    advance(1000)
    check("touch enable exercise consumed the configured observations", not Car.on_read and not Car.failed_reads)
    if STORY in ("readenable", "readrecoverenable"):
        check("the same input is enabled exactly once without interrupting playback",
              Car.get(enable) == 1 and Car.written[before:] == [(enable, 4)] and Car.says == [3]
              and now_is("car", "live", "requested", "pictureHeight") == (2, 2, 1, 856), props)
    else:
        check("late identity or owner changes end the picture before the input is enabled",
              Car.get(enable) == 0 and now_is("requested", "pictureHeight") == (0, 0), (props, Car.written[before:]))
        if "owner" not in STORY:
            leaves(Car.INPUT if "input" in STORY else Car.THREAD, before)
        comes_back("a late change", 9000, touch=False)


readenable = readrecoverenable = readinputenable
readthreadplace = readinputplace = readownerenable = readinputenable


def readcamerarace():
    connected()
    live()
    advance(2000)
    before = len(Car.written)
    owner = Car.SCREEN + 0x1C
    status = 0xC2ADC
    trigger, count, view = {
        "readcamerasyncguard": (status, 5, 0), "readcameraenable": (status, 8, 0),
        "readcallrace": (owner, 3, 1), "readcalltouch": (owner, 5, 1)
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
          not Car.on_read and not Car.failed_reads and not Car.wrote(before) and Car.says == [3]
          and now_is("car", "live", "requested", "covered", "pictureHeight") == (2, 3, 1, 1, 0), props)
    if view == 1:
        return
    frames = drawn["n"]
    if view == 0:
        place(2)
        advance(600)
        check("hiding during camera cover draws, asks for and claims nothing",
              now_is("live", "requested", "covered") == (0, 0, 1) and not requests and drawn["n"] == frames
              and not any(a in (owner, Car.ASK) for a, _ in Car.written[before:]), props)
    Car.menu(3)
    if view == 0:
        check("camera clear requests exactly one full-screen grant",
              until(lambda: requests, 1800) and len(requests) == 1 and Car.says == [3, 6] and not Car.asked_menu, props)
        place(4)
    check("fresh frames come back without a tap or another request",
          until(lambda: props["live"] == 2 and drawn["n"] > frames, 2000) and Decoder.freed == int(view == 0)
          and Car.says == ([3, 6, 3] if view == 0 else [3]) and len(requests) == int(view == 0), props)
    place(3, 0)
    advance(1500)
    check("a stop after the cover leaves both sizes right", now_is("car", "live", "requested") == (2, 0, 0)
          and sizes_right(), props)


readcallrace = readcalltouch = readcamerarace
readcamerasyncguard = readcameraenable = readcamerarace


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
    persistent = {"readowner": Car.SCREEN + 0x1C, "readsize": Car.CLIENT + 0x160, "readthread": Car.THREAD + 0xF0}
    Car.blocked_read = persistent.get(STORY, Car.TOLD + 0x10)
    Car.failed_reads = 1000 if STORY in persistent else 1
    advance(2500)
    check("the read failure was exercised", Car.failed_reads < (1000 if STORY in persistent else 1))
    if STORY == "readcamera":
        check("the camera keeps control during the recheck", now_is("car", "live", "requested", "covered") == (2, 3, 1, 1)
              and Car.word() == 0 and Car.says == [3] and not Car.wrote(before), props)
        return
    if STORY == "readtake":
        comes_back("the iPhone gave the screen back during a missed read", 9000)
        return
    if STORY == "readchanged":
        check("unknown geometry is preserved", picture_size()[:2] == (999, 888))
        return
    if STORY in persistent:
        check("nothing is shown while DiPO.exe cannot be read", not props["pictureHeight"], props)
        if STORY == "readowner":
            check("nor is a size written", not [a for a, _ in Car.written[before:] if a in (Car.CLIENT + 0x160, Car.TOLD + 0x18)])
        Car.failed_reads = 0
    if STORY == "readsession":
        check("a phone that connects again is waited for", not props["pictureHeight"], props)
        Car.put(Car.SESSION, 4)
    if STORY == "readscreen":
        check("a new screen object is asked without a tap", until(lambda: len(Car.asked_phone) > 1, 9000), props)
        return
    comes_back("a failed read", 9000, plug=STORY == "readprocess")


readsize = readthread = readcamera = readtake = readchanged = readowner
readprocess = readscreen = readsession = readowner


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
    check("Home keeps the full size while disconnected", sizes_right() and not props["requested"], props)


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
    place(3, 0)
    advance(1)
    check("Home wakes the waiting worker immediately", sizes_right())
    place(4)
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


def picturewait():
    connected()
    live()
    advance(4000)
    waits, before, given = Car.worker_waits, len(Car.sent), len(Decoder.given)
    waits.clear()
    late = []
    for _ in range(1000):
        advance(1)
        late.append(len(Car.sent) - len(Decoder.given))
    sent = len(Car.sent) - before
    check("each picture is fed on arrival without polling for it",
          sent > 50 and len(Decoder.given) - given == sent and not any(late) and Car.lost == Car.played == 0 and
          len(waits) <= sent + 26 and all(0 < ms <= 20 for _, ms, _ in waits), (sent, max(late), len(waits), waits[:4]))
    Decoder.delay = 100
    advance(3000)
    waits.clear()
    advance(200)
    check("pictures left in a full queue keep the 4 ms fallback",
          len(Car.sent) > len(Decoder.given) and sum(ms == 4 for _, ms, _ in waits) > 40, waits[:8])
    Decoder.delay = 0
    advance(1500)
    check("a drained queue waits for pictures again", props["live"] == 2 and Car.lost == 0)
    advance(Car.poll_worker.wake - now + 1)
    Car.poll_reads.clear()
    began = now
    w32(Car.QUEUE + 24, 0)
    Car.menu(0)
    advance(40)
    check("a camera request is seen within 20 ms, before the next status poll is due",
          Car.poll_reads and Car.poll_reads[0] - began <= 20, (began, Car.poll_reads))
    advance(450)
    check("camera pauses the picture", props["live"] == 3, props)
    Car.menu(6)
    check("camera return restores video", until(lambda: props["live"] == 2, 5000), props)


def hiddenidle():
    connected()
    live()
    beats = lambda: [t[0] for t in timers.values() if t[1] != NEVER and t[0] != 250]
    check("the visible page keeps its fast beat", beats() == [25], beats())
    place(3)
    advance(100)
    place(2)
    advance(3000)
    check("a hidden page slows its beat", beats() == [200] and now_is("live", "requested") == (0, 0), (beats(), props))
    before = {t: t.wakes for t in threads}
    advance(3000)
    woken = sorted(t.wakes - n for t, n in before.items())
    check("the ring guard and both decoder threads sleep while hidden", len(woken) >= 5 and woken[:3] == [0, 0, 0], woken)
    check("the other threads stay at their status cadence", sum(woken) <= 36, woken)
    place(4)
    check("showing the page restores its fast beat at once", beats() == [25], beats())
    live()
    check("the sleeping guard hides the first picture of the next session", Car.played == Car.lost == 0,
          (Car.played, Car.lost))


def hiddenreplug():
    library_on()
    library_phone()
    place(3)
    advance(100)
    place(2)
    advance(1500)
    told = []
    for k in range(8):
        Library.listens = False
        Car.unplug()
        advance(3000 + 41 * k)
        Library.server()
        advance(150)
        Library.hello()
        told.append(len(hid_fields(Library.info()["screen"])))
        Car.connect()
        advance(1500)
    check("every iPhone that connects while the app is hidden hears of two fingers", told == [2] * 8, told)


def cameratouch():
    connected()
    live()
    before = len(Car.written)
    Car.put(Car.INPUT + 0xC, 10, 424, 748, 480)
    camera_on_read[0] = True
    advance(600)
    check("a camera transition blocks a pending touch rectangle update",
          not camera_on_read[0] and not Car.wrote(before), Car.written[before:])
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
          and not Car.wrote(before), props)


def own():
    start(Car.connect, initial_state=2)
    Car.mem[0xD03BC] = 0
    Car.menu(3)
    advance(3000)
    check("stock CarPlay still gets its pictures while OnlyCarPlay is hidden",
          Car.stream and Car.played > 50 and not apart() and not Car.says and not requests, (Car.stream, Car.played, Car.player))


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
        press()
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


def map_shown(ms=2500):
    return until(Cluster.active, ms)


def map_source():
    connected()
    told_, screen = Library.told, Library.told["displays"][-1]
    check("the iPhone is told of the driver display as a second screen", Map.offered(), told_)
    if not Map.offered():
        return
    check("with its size, 15 pictures a second and the map's address",
          (screen["widthPixels"], screen["heightPixels"], screen["widthPhysical"], screen["heightPhysical"], screen["maxFPS"],
           screen["features"], screen["initialURL"]) ==
          (640, 384, 115, 69, 15, 0, "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned"), screen)
    check("and that it is of the type of the map's stream, by which an adapter tells it from the middle one", screen.get("type") == 111, screen)
    area, = screen["viewAreas"]
    check("what can be seen between the gauges is the safe area",
          (area["widthPixels"], area["heightPixels"], screen["initialViewArea"]) == (640, 384, 0) and
          [area["safeArea"][k] for k in ("originXPixels", "originYPixels", "widthPixels", "heightPixels")] == [96, 16, 448, 352], area)
    check("both sides say that they know second screens and view areas",
          told_["extendedFeatures"] == Library.features["enabledFeatures"] == ["altScreen", "viewAreas"], (told_, Library.features))
    check("stream 111 is answered, and the centre's is left to the library",
          Library.answer.get("streams") == [{"type": 111, "dataPort": 7011}], Library.answer)
    check("room for the pictures was there before the iPhone came", Library.maps == 1, Library.maps)
    live()
    check("the iPhone's route is on the driver display", map_shown() and len(Cluster.buffers) == 2)
    advance(600)
    Map.check_image()
    count = Map.flips(2000)
    check("every picture of it is drawn, in turn into two buffers", 29 <= count <= 31 and
          all(a != b for a, b in zip(Cluster.writes, Cluster.writes[1:])), count)
    check("the iPhone is asked once to show the map, and never for a whole picture",
          [c["type"] for c in Library.commands] == ["showUI"], Library.commands)
    place(3)
    advance(1500)
    check("Home gives the centre back, and the route stays on the driver display",
          now_is("live", "requested") == (0, 0) and not Car.stream and Map.flips(1000) >= 14)
    Map.check_image()
    advance(20000)
    check("nothing is left behind that would turn the map off", Map.mark("try") is Map.mark("key") is Map.mark("off") is None)
    place(4)
    live()
    advance(300)
    Map.check_image()
    host_quit()
    advance(3000)
    check_clean_exit(freed=2)
    check("the next iPhone is not told of a second screen without the app", u32(Map.word("on")) == 0)


def map_call():
    connected()
    live()
    check("map starts", map_shown())
    for what, word, back in (("popup", 5, 3), ("phone call", 1, 3), ("reversing camera", 0, 6)):
        Car.menu(word)
        advance(400)
        check("%s: the centre is covered, and the route goes on beside it" % what,
              props["covered"] and Map.flips(2000) >= 29, props)
        Map.check_image()
        Car.menu(back)
        check("%s: the centre returns" % what, until(lambda: props["live"] == 2, 6000), props)
    Car.menu(2)
    advance(1500)
    check("the car's own music plays, and the route goes on", Map.flips(2000) >= 29, props)
    Map.check_image()
    check("nothing was lost or asked for", not Map.asks() and u32(Map.word("came")) == 1)


def map_unplug():
    connected()
    live()
    check("map starts", map_shown())
    for _ in range(2):
        Car.unplug()
        check("unplugged: the display is Volvo's at once, though the stream in there does not end",
              until(Cluster.restored, 400) and u32(Map.word("came")) == u32(Map.word("ended")) + 1)
        flips_ = len(Cluster.flips)
        advance(2500)
        check("and stays so", len(Cluster.flips) == flips_ and Cluster.restored())
        Car.connect()
        check("the next iPhone brings its map", Map.offered() and map_shown(6000), Library.told)
        check("and the centre comes too", until(lambda: props["live"] == 2, 6000), props)
        Map.check_image()
    check("without room or the code being put there again", Library.maps == 1, Library.maps)
    check("nothing was asked for", not Map.asks())
    Library.answers, Library.offers = "nothing", False
    Map.lose()
    check("a picture is lost and asked for", until(lambda: len(Map.asks()) == 1, 1000))
    Car.unplug()
    advance(2500)
    Car.connect()
    count = Map.flips(9000)
    check("the next iPhone asks for no map: the old one's is not shown, nor asked for again",
          not count and Cluster.restored() and len(Map.asks()) == 1 and props["live"] == 2, (count, Library.commands))


def map_gone():
    connected()
    live()
    check("map starts", map_shown())
    Car.ends()
    check("DiPO.exe ends: the display is Volvo's again", until(Cluster.restored, 1500) and Map.mark("off") is None)


def map_gone_unseen():
    connected()
    live()
    check("map starts", map_shown())
    place(3)
    advance(2000)
    Car.blocked_read, Car.failed_reads = Car.CLIENT_PTR, 2
    check("DiPO.exe cannot be read, but has not ended yet", until(lambda: "DiPO.exe" not in files.values(), 1000))
    Car.ends()
    check("the display is Volvo's again", until(Cluster.restored, 1500))
    Car.starts()
    check("the next DiPO.exe is found", until(lambda: props["car"] == 1, 5000), props)
    advance(3000)
    check("and nothing in it leads to an address of the old one", all(u32(u32(Library.SERVER + at)) for at in (0x1C, 0x24)))
    place(4)
    comes_back("a DiPO.exe that was lost before it ended", 9000, plug=True)


def map_silent():
    connected()
    live()
    check("map starts", map_shown())
    Library.sends = False
    advance(55000)
    check("a map that stands still stays", Cluster.active() and not Map.flips(1000))
    check("one that is silent for long gives the display back", until(Cluster.restored, 6000) and props["live"] == 2)
    Library.sends = True
    check("its next picture brings it back, without a whole one", map_shown(1500) and not Map.asks())
    advance(200)
    Map.check_image()


def map_lost():
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    Library.answers = {"map_lost_middle": "middle", "map_lost_deaf": "nothing"}.get(STORY, "map")
    if STORY == "map_lost_junk":
        Library.send(0, struct.pack(">I", 900) + b"\x65" + b"\x11" * 100)
    else:
        Map.lose()
    check("a lost picture gives the display back at once", until(Cluster.restored, 200))
    if STORY == "map_lost_junk":
        check("a whole one brings the map back", map_shown(2000))
        check("it was asked for once, for the map's screen",
              Map.asks() == [{"type": "forceKeyFrame", "params": {"uuid": Library.told["displays"][-1]["uuid"]}}], Library.commands)
        advance(500)
        Map.check_image()
        check("the mark of the asking is gone", Map.mark("key") is None)
        Map.lose()
        check("and a second time", until(Cluster.restored, 200) and map_shown(4000) and len(Map.asks()) == 2)
        Map.lose()
        advance(100)
        Car.unplug()
        count = len(Map.asks())
        advance(4000)
        check("an iPhone that is gone is not asked", len(Map.asks()) == count and Map.mark("key") is None)
        return
    if STORY == "map_lost_middle":
        original = Library.asked
        Library.asked = lambda command: (original(command), setattr(Car, "key_next", command["type"] == "forceKeyFrame"))
    advance(12000)
    count = len(Map.asks())
    check("an iPhone that answers with the centre's picture is asked once, a deaf one three times",
          count == (1 if STORY == "map_lost_middle" else 3), (count, Library.commands))
    check("the centre goes on", props["live"] == 2 and Cluster.restored(), props)
    Library.answers = "map"
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next connection has its map", map_shown(6000))
    Map.lose()
    advance(3000)
    check("and only the deaf one is asked again", len(Map.asks()) == count + (STORY == "map_lost_deaf"), Library.commands)


map_lost_junk = map_lost_middle = map_lost_deaf = map_lost


def map_lost_camera():
    connected()
    live()
    check("map starts", map_shown())
    advance(6000)
    Library.answers = "nothing"
    Map.lose()
    check("a whole picture is asked for", until(lambda: Map.asks(), 1000))
    Car.menu(0)
    advance(400)
    keys = len([s for s in Car.sent if b"\0\0\0\1\x25" in s])
    Car.menu(3)
    check("the camera goes, and the centre begins with a whole picture of its own",
          until(lambda: len([s for s in Car.sent if b"\0\0\0\1\x25" in s]) > keys, 6000), props)
    Library.answers = "map"
    check("which is not taken for an answer: the map is asked for again and comes", map_shown(4000), Library.commands)


def map_lost_often():
    global now
    connected()
    live()
    check("map starts", map_shown())
    original, asked = Library.send, 0

    def send(kind, data):
        nonlocal asked
        key = not kind and data[4] & 31 == 5
        if not key or Cluster.active() or len(Map.asks()) > asked:
            original(kind, data)
        if key:
            asked = len(Map.asks())
    Library.send = send

    def back(ms):
        Map.lose()
        return until(Cluster.restored, 200) and map_shown(ms)
    quick = []
    for _ in range(10):
        advance(1000)
        quick.append(back(1000))
    check("ten losses in a quarter of a minute: the map is back within a second each time", all(quick) and len(Map.asks()) == 10, quick)
    advance(1000)
    check("then the iPhone is left alone for a minute", not back(50000) and len(Map.asks()) == 10 and Map.mark("key") is None, Map.asks())
    check("and the map comes back by itself", map_shown(10000) and len(Map.asks()) == 11, Map.asks())
    advance(500)
    Map.check_image()
    now += 60000
    advance(1000)
    check("a loss a minute later is asked for at once", back(1000) and len(Map.asks()) == 12, Map.asks())


def map_overrun():
    connected()
    live()
    check("map starts", map_shown())
    Cluster.pause_flip = True
    while not Cluster.paused:
        advance(1)
    Library.sends = False
    for _ in range(24):
        Library.send(0, struct.pack(">I", 65524) + b"\x0c" + b"\xff" * 65522 + b"\x80")
    advance(1500)
    check("more came than the ring holds", u32(Map.word("put")) - u32(Map.word("start")) > 0x100000)
    Library.sends = True
    Cluster.pause_flip = False
    check("it is noticed, and a whole picture brings the map back",
          until(lambda: len(Map.asks()) == 1, 3000) and map_shown(2000))
    advance(500)
    Map.check_image()


def map_restart():
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    rooms = Library.rooms, Library.maps
    if STORY == "map_restart_stale":
        host_quit()
        advance(4000)
        Car.unplug()
        advance(2000)
        Car.connect()
        check("an iPhone that comes while the app is closed is not told of a second screen", not Map.offered(), Library.told)
    else:
        w32(Map.word("start"), u32(Map.word("put")) - 0x100001)
        if STORY == "map_restart_killed":
            place(3)
            advance(1500)
    relaunch(killed=STORY == "map_restart_killed")
    place(4)
    if STORY == "map_restart_stale":
        count = len(Cluster.flips)
        advance(5000)
        check("the stream from before is neither shown nor asked for anything",
              len(Cluster.flips) == count and Cluster.restored() and not Map.asks())
        Car.unplug()
        advance(1500)
        Car.connect()
        check("the next iPhone brings its map", Map.offered() and map_shown(6000))
    else:
        check("a new start finds the stream, asks for a whole picture and shows the map",
              map_shown(8000) and len(Map.asks()) == 1, (props, Library.commands))
        advance(500)
        Map.check_image()
    check("nothing is put into DiPO.exe a second time", (Library.rooms, Library.maps) == rooms, (rooms, Library.rooms, Library.maps))


map_restart_killed = map_restart_stale = map_restart


def map_left():
    failed, starts, taken = [], 1, 1
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    word = Library.LIB + Library.at["left"]
    block = u32(word)
    if STORY == "map_left_version":
        w32(block, u32(block) - 1)
        starts, taken = 2, 2
    elif STORY == "map_left_unnoted":
        w32(word, 0)
        relaunch()
        place(4)
        advance(1500)
    elif STORY == "map_left_foreign":
        w32(word, 7)
        taken = 2
    for _ in range(starts):
        if STORY == "map_left_killed":
            killed()
        else:
            host_quit()
            advance(4000)
        Car.unplug()
        advance(2000)
        Car.connect()
        advance(1000)
        if STORY == "map_left_refused":
            Library.refuses = lambda a: block <= a < block + 0x1000 and not failed and not failed.append(a)
        relaunch(killed=STORY == "map_left_killed")
        place(4)
        advance(3000)
        if STORY == "map_left_killed":
            Library.info()
            check("an iPhone that came while the app was closed is not told of a second screen later", not u32(Map.word("on")) and not Map.offered())
        Car.unplug()
        advance(1500)
        Car.connect()
        check("the next iPhone brings its map", Map.offered() and map_shown(8000), (Library.told, props))
    check("no more is taken in DiPO.exe than it has to be", (Library.rooms, Library.maps) == (taken, taken), (Library.rooms, Library.maps))
    check("the word leads to the block, or is not touched", u32(word) == (7 if STORY == "map_left_foreign" else u32(u32(Library.SERVER + 0x1C) + 8)))
    check("the write was refused", bool(failed) == (STORY == "map_left_refused"), failed)


map_left_refused = map_left_killed = map_left_version = map_left_unnoted = map_left_foreign = map_left


def map_sockets():
    connected()
    live()
    check("map starts", map_shown())
    for reader in ("waits for a picture", "has half of one", "waits for the iPhone", "has just been reached"):
        if reader == "has half of one":
            Library.send(1, b"")
            Library.packets[-1] = Library.packets[-1][:60]
            advance(10)
        elif reader != "waits for a picture":
            Library.setup(Library.STREAMS)
            advance(10)
            Library.alive = reader == "has just been reached"
        Library.connect()
        check("a stream that comes while the thread of the one before %s is read" % reader,
              Library.answer.get("streams") and until(lambda: Library.taken > 5, 2000), (Library.answer, Library.taken))
    check("and its map is shown", map_shown())


def map_tries():
    start()
    place(4)
    advance(600)
    for attempt in range(1, 9):
        Library.offers = False
        Library.connect()
        if not Map.offered():
            break
        advance(3000)
        check("the iPhone is told, and the mark says so until it was once too often",
              Map.mark("try") == (None if attempt == 4 else "1"), Map.mark("try"))
        Library.unplug()
        advance(6000)
    check("an iPhone that never stays with a second screen is not told of it any more",
          attempt == 5 and Map.mark("off") is Map.mark("try") is None, (attempt, Map.mark("off")))
    Library.unplug()
    advance(1500)
    Car.connect()
    live()
    advance(3000)
    check("and CarPlay works", not Map.offered() and Cluster.restored() and tap(), props)
    relaunch()
    place(4)
    live()
    advance(1000)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next start offers it again", Map.offered() and Library.maps == 1)
    advance(1500)
    put(HOME + "data\\map.off", b"0.0.1")
    relaunch()
    place(4)
    live()
    advance(1000)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("another version of the app tries again", Map.offered())


def map_drops():
    start()
    place(4)
    advance(600)
    for attempt in range(1, 9):
        Car.connect()
        if not Map.offered():
            break
        advance(3000)
        check("the iPhone is told, and its map comes", Map.mark("try") == "1" and Cluster.active(), Map.mark("try"))
        Car.unplug()
        advance(6000)
    check("after six short connections the map rests, and nothing is left behind",
          attempt == 7 and Map.mark("off") is Map.mark("try") is None, (attempt, Map.mark("off"), Map.mark("try")))
    live()
    advance(3000)
    check("CarPlay works", Cluster.restored() and tap(), props)
    relaunch()
    place(4)
    live()
    advance(1000)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next start offers it again", Map.offered() and map_shown(6000))


def map_slow():
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    Map.slow = 70
    advance(1000)
    seen = [Map.flips(3000) for _ in range(10)]
    check("a decoder that is a little too slow still shows new pictures", min(seen) >= 4 and Cluster.active(), seen)
    Map.slow = 0
    advance(4000)
    check("and they are all shown once it is fast enough", Map.flips(2000) >= 25 and not Map.asks(), Map.asks())
    Map.check_image()


def map_late():
    connected()
    live()
    check("map starts", map_shown())
    advance(1000)
    Map.slow = 140
    check("a map that falls ever further behind gives the display back", until(Cluster.restored, 30000))
    Map.slow, before = 0, Map.reads
    advance(5000)
    check("it is neither drawn, decoded nor asked for while it rests", Cluster.restored() and Map.reads == before and
          not Map.asks() and props["live"] == 2, (Map.reads - before, Map.asks(), props))
    check("and comes back by itself, from a whole picture", map_shown(6000) and len(Map.asks()) == 1, Map.asks())
    advance(500)
    Map.check_image()
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next connection has it again", Map.offered() and map_shown(6000))


def map_behind():
    Decoder.delay = 300
    gone = until(Cluster.restored, 1500)
    Decoder.delay = 0
    return gone


def map_rests():
    global now
    connected()
    live()
    check("map starts", map_shown())
    advance(3500)

    def rests(seconds):
        global now
        gone, asks, reads = map_behind(), len(Map.asks()), Map.reads
        advance(3000)
        now += seconds * 1000 - 4000
        advance(500)
        still = Cluster.restored() and (len(Map.asks()), Map.reads) == (asks, reads)
        return gone and still and map_shown(1500) and len(Map.asks()) == asks + 1 and Map.reads - reads < 10
    held = [rests(seconds) for seconds in (10, 20, 40, 80, 160, 320, 320)]
    check("each time the centre falls behind again the map rests twice as long, five minutes at most", all(held), held)
    now += 320000
    advance(1000)
    check("after five minutes without trouble it begins with ten seconds again", map_shown() and rests(10))
    map_behind()
    asks, reads = len(Map.asks()), Map.reads
    advance(19000)
    Decoder.delay = 300
    advance(1500)
    Decoder.delay = 0
    advance(3000)
    check("a centre that is behind at the end of a rest prolongs it", Cluster.restored() and (len(Map.asks()), Map.reads) == (asks, reads),
          (Map.asks(), Map.reads - reads))
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next connection does not wait for its end", map_shown(6000))
    advance(3500)
    check("and begins with ten seconds", rests(10))
    map_behind()
    host_quit()
    advance(3000)
    check_clean_exit(freed=2)


def map_rests_deaf():
    connected()
    live()
    check("map starts", map_shown())
    advance(3500)
    Library.answers = "nothing"
    Map.lose()
    advance(8000)
    check("a deaf iPhone is asked three times", len(Map.asks()) == 3 and Cluster.restored(), Map.asks())
    Decoder.delay = 300
    advance(1500)
    Decoder.delay = 0
    advance(15000)
    check("and no more after the centre fell behind", len(Map.asks()) == 3, Map.asks())
    check("a whole picture that it sends by itself brings the map back", map_shown(20000) and len(Map.asks()) == 3, Map.asks())


def map_leftover():
    connected()
    live()
    check("map starts", map_shown())
    version = re.search(r"VersionName *= *(\S+)", (OUT.parents[1] / "app" / "app.conf").read_text())[1]
    put(HOME + "data\\map.off", version.encode())
    place(3)
    advance(1500)
    relaunch(killed=True)
    place(4)
    advance(1500)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("an app without the map takes back what the one before it left in DiPO.exe", not Map.offered() and
          not u32(Map.word("on")))
    live()
    advance(3000)
    check("and CarPlay works", tap() and not Cluster.active(), props)


def map_early_crash():
    start()
    for attempt in range(1, 6):
        emit("fullScreenAsked()")
        place(4)
        advance(5000)
        place(3)
        advance(1500)
        Car.connect()
        if not Map.offered():
            break
        advance(300 if STORY == "map_early_crash_seen" else 100)
        Car.ends()
        advance(4000)
        Car.starts()
    check("DiPO.exe that ends each time an iPhone is told is not made to tell it again", attempt == 4, (attempt, props))
    check("for good only if the app saw the iPhone", (Map.mark("off") is not None) == (STORY == "map_early_crash_seen"),
          Map.mark("off"))


map_early_crash_seen = map_early_crash


def map_swapped():
    Car.grant_delay = 4500
    connected()
    check("Home interrupts an acknowledged start", until(lambda: Car.asked_phone, 2000) and not Car.stream and map_shown())
    advance(100)
    place(3)
    advance(2000)
    check("the start is given up, and with it the map", now_is("live", "car") == (-6, -1) and Cluster.restored(), props)
    Car.unplug()
    advance(3000)
    Library.offers = False
    Library.answers = "nothing"
    Car.connect()
    advance(3000)
    flips = len(Cluster.flips)
    advance(6000)
    check("the map of the iPhone before is neither shown nor asked for", len(Cluster.flips) == flips and not Map.asks(),
          (len(Cluster.flips) - flips, Map.asks()))


def map_display_late():
    connected()
    live()
    Cluster.regs[0x1B6] = 0x81400000
    advance(45000)
    check("the driver display is not ready: CarPlay goes on", props["live"] == 2 and not Cluster.active(), props)
    Cluster.regs[0x1B6] = Cluster.CARS[0]
    check("once it is, the map comes", map_shown(15000), (Cluster.surface_opens, props))


def map_crash():
    twice = STORY == "map_crash_twice"
    put(HOME + "data\\map.try", b"2" if twice else b"1")
    if twice:
        connected()
        check("two starts in a row that ended as an iPhone was told: it is not told again",
              not Map.offered() and Map.mark("off") and Map.mark("try") is None and not Library.maps)
        live()
        return
    connected()
    check("one is forgiven", Map.offered() and until(lambda: Map.mark("try") == "2", 300), Map.mark("try"))
    live()
    check("map starts", map_shown())
    advance(26000)
    check("a connection that holds makes it good", Map.mark("try") is None)
    Car.unplug()
    advance(1000)
    Car.connect()
    check("and the next one counts from the beginning", until(lambda: Map.mark("try") == "1", 1500), Map.mark("try"))


map_crash_twice = map_crash


CARS_LINE = {0: ["Position", "---", "", ""]}


def song_line(*texts, ms=3500):
    return until(lambda: Dim.line() == {0: [*texts, "", ""]}, ms)


def song_shown(title="Title", artist="Artist"):
    connected()
    live()
    check("map starts", map_shown())
    Song.next(title, artist)
    check("the song stands under it", song_line(title, artist, ms=14000), Dim.line())


def song():
    connected()
    live()
    check("map starts", map_shown())
    Song.next("Title", "Artist")
    check("then the song stands there, once", song_line("Title", "Artist", ms=12000) and len(Dim.drawn) == 1, Dim.drawn)
    check("as nothing was known of the car's line, it was watched for ten seconds before", 10000 <= Dim.drawn[0][0] - Dim.looked < 10200, (Dim.drawn, Dim.looked))
    check("a note of it is kept for the next start", Path(real(HOME + "data\\song.own")).read_bytes() == struct.pack("<I", Dim.ID))
    check("the memory of the calls is free again", [u32(Dim.QUEUE + a) for a in (8, 12, 16)] == [0, 0, 0])
    calls_, flips_ = Dim.touched, len(Cluster.flips)
    advance(10000)
    check("while it plays on, nothing is written, locked or rung", len(Dim.drawn) == 1 and Dim.touched == calls_, (Dim.drawn, Dim.touched, calls_))
    check("and the map goes on", len(Cluster.flips) - flips_ >= 145, len(Cluster.flips) - flips_)
    for title, artist in (("Next", "Band"), ("Without an artist", ""), ("Next", "Band"), ("a", "b"), ("ab", "cd")):
        Song.next(title, artist)
        check("the next song: " + title, song_line(title, artist), Dim.line())
    check("each was written once", len(Dim.drawn) == 6, Dim.drawn)
    for n in range(5):
        Song.next("Skipped %d" % n, "Artist")
        advance(1000)
    check("five songs skipped in five seconds: the last one, though it lies where the first did", song_line("Skipped 4", "Artist"), Dim.line())
    Song.next("ab", "cd")
    check("and the next", song_line("ab", "cd"), Dim.line())
    Song.plays(2)
    check("paused: the car's line is back", until(lambda: Dim.line() == CARS_LINE, 3500), Dim.line())
    check("and no note is left", until(lambda: not os.path.exists(real(HOME + "data\\song.own")), 200))
    Song.plays(1)
    check("goes on: the song is back", song_line("ab", "cd"), Dim.line())
    Song.plays(0)
    check("stopped: the car's line", until(lambda: Dim.line() == CARS_LINE, 3500), Dim.line())
    Song.next("Last", "One")
    check("another begins", song_line("Last", "One"), Dim.line())
    host_quit()
    advance(4000)
    check_clean_exit()
    check("the app closes: the car's line, and no note", Dim.line() == CARS_LINE and not os.path.exists(real(HOME + "data\\song.own")), Dim.line())


def song_street():
    song_shown()
    for name in ("Main Street", "A4", "---"):
        before = len(Dim.drawn)
        Dim.street(name)
        check("a new street: it is never held up", until(lambda: len(Dim.drawn) > before, 200) and Dim.drawn[before][1][:2] == ["Position", name], Dim.drawn[before:])
        check("and the song is written again after it, once", until(lambda: Dim.line() == {0: ["Title", "Artist", "", ""]}, 300) and len(Dim.drawn) == before + 2, Dim.drawn[before:])
        check("as the car writes there", {s[2:] for s in Dim.shows[0]} == {(3, 2)}, Dim.shows)
    Dim.signs.add(77)
    Dim.street("Ring", cross=77)
    advance(400)
    check("the song stands there", Dim.line() == {0: ["Title", "Artist", "", ""]}, Dim.line())
    Song.ours(False)
    check("another source plays: exactly what the car wrote last, with its road sign",
          until(lambda: Dim.shows == {0: Dim.look(Dim.last)}, 3500) and Dim.line()[0][2] == "sign", Dim.shows)
    Dim.street("Other street")
    advance(3000)
    check("the next street stays", Dim.line() == {0: ["Position", "Other street", "sign", ""]}, Dim.line())
    Song.ours(True)
    check("CarPlay plays again: the song", song_line("Title", "Artist"), Dim.line())
    for n in range(20):
        Dim.street("Street %d" % n)
        advance(37 * (n % 5) + 5)
    advance(500)
    check("many streets in a row: the song in the end", Dim.line() == {0: ["Title", "Artist", "", ""]}, Dim.line())
    check("and the menu waited for its calls only for moments", max(Dim.waited) <= 40, Dim.waited)


def song_other_calls():
    song_shown()
    for n in range(40):
        Dim.hmi([0xE0003, *range(1, 2 + n % 7)])
        if n % 4 == 0:
            Song.next("Title %d" % n, "Artist")
        advance(700)
    check("the menu's other calls and the song do not disturb each other", song_line("Title 36", "Artist"), Dim.line())
    check("the menu waited only for moments", max(Dim.waited) <= 40, Dim.waited)


def song_between():
    song_shown()
    for n in range(6):
        before = len(Dim.drawn)
        Dim.comes_between = lambda: Dim.directions("%d m" % n, "Main Street") if n % 2 else Dim.street("Street %d" % n)
        Song.next("Between %d" % n, "Artist")
        check("the menu's call comes just before the song's", until(lambda: len(Dim.drawn) > before, 3500) and Dim.drawn[before][2], Dim.drawn[before:])
        if n % 2:
            advance(2000)
            check("directions stay", Dim.line() == {1: ["%d m" % n, "Main Street", "arrow"]}, Dim.line())
            Dim.street("---")
        check("the song comes after it", song_line("Between %d" % n, "Artist"), Dim.line())


def song_unread():
    song_shown()
    Dim.reading = 900
    for n in range(6):
        Song.next("Unread %d" % n, "Artist")
        advance(700 + 150 * n)
        Dim.street("Street %d" % n)
        advance(890)
        check("while the menu has not read its answer, the song waits", Dim.line()[0][1] == "Street %d" % n, Dim.line())
        check("then it comes", song_line("Unread %d" % n, "Artist"), Dim.line())


def song_directions():
    connected()
    live()
    check("map starts", map_shown())
    Song.next("Title", "Artist")
    advance(4000)
    Dim.directions("300 m", "Main Street")
    advance(15000)
    way = {1: ["300 m", "Main Street", "arrow"]}
    check("directions of the car: the song waits, however long they stay the same", Dim.line() == way and len(Dim.drawn) == 1, Dim.line())
    Dim.street("Main Street")
    check("they are over: the song comes", song_line("Title", "Artist", ms=1000), Dim.line())
    for n in range(10):
        before = len(Dim.drawn)
        Dim.directions("%d m" % (100 - n), "Side Street")
        check("directions go first at once, and nothing of ours stays beside them" if not n else "the next ones, too",
              until(lambda: len(Dim.drawn) > before, 200) and Dim.line() == {1: ["%d m" % (100 - n), "Side Street", "arrow"]}, Dim.line())
        Song.next("Song %d" % n, "Artist")
        advance(1500)
        check("a new song leaves them there", len(Dim.drawn) == before + 1, Dim.drawn[before:])
    Library.alive = False
    advance(2000)
    check("the map goes while they stand: nothing is written", Dim.line() == {1: ["91 m", "Side Street", "arrow"]} and Cluster.restored(), Dim.line())
    check("and no note is left", not os.path.exists(real(HOME + "data\\song.own")))


def song_map_gone():
    song_shown()
    Library.alive = False
    check("the map goes, and with it the song", until(lambda: Cluster.restored() and Dim.line() == CARS_LINE, 1500), Dim.line())
    written = len(Dim.drawn)
    advance(15000)
    check("nothing more is written", len(Dim.drawn) == written)
    Library.open_map(Library.told["displays"][1:])
    check("the map comes again", map_shown(6000))
    check("and the song", song_line("Title", "Artist", ms=14000), Dim.line())
    if map_behind():
        check("the map gives way to the middle screen: the car's line", until(lambda: Dim.line() == CARS_LINE, 500), Dim.line())
        check("both come back", map_shown(14000) and song_line("Title", "Artist", ms=14000), Dim.line())


def song_unplug():
    song_shown()
    for title in ("Second phone", "Third phone"):
        Car.unplug()
        check("the iPhone leaves: the car's line is back", until(lambda: Dim.line() == CARS_LINE, 1000), Dim.line())
        advance(2500)
        Song.ours(False)
        Car.connect()
        check("the next iPhone brings its map", map_shown(6000))
        advance(12000)
        check("but no song until it plays one", Dim.line() == CARS_LINE, Dim.line())
        Song.next(title, "Artist")
        check("then its song", song_line(title, "Artist"), Dim.line())
    Car.ends()
    check("DiPO.exe ends: the car's line is back", until(lambda: Dim.line() == CARS_LINE, 1500), Dim.line())


def song_fault():
    song_shown()
    for _ in range(2):
        fault()
        advance(60)
        check("an exception: the car's line is back at once, and no note is left",
              Dim.line() == CARS_LINE and not os.path.exists(real(HOME + "data\\song.own")), Dim.line())
        advance(1500)
        check("and stays for a while", Dim.line() == CARS_LINE)
        check("somebody has dealt with it: the song comes back with the map", song_line("Title", "Artist", ms=14000) and Cluster.active(), Dim.line())


def song_crash():
    song_shown()
    if STORY == "song_crash_asked":
        Dim.slow = 80
        Song.next("Second", "Artist")
        check("the program is in the middle of a call", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000))
    before = dict(locks)
    locks.update(dict.fromkeys(locks, (gui, 1)))
    first = fault()
    for t in [t for t in threads if not t.foreign and t is not first]:
        threads.remove(t)
    timers.clear()
    links.clear()
    advance(400)
    locks.update(before)
    check("a crash is dealt with", first not in threads)
    check("the program is gone: the car's line is back", Dim.line() == CARS_LINE, Dim.line())
    check("and the menu can put its calls", [u32(Dim.QUEUE + a) for a in (8, 12, 16)] == [0, 0, 0])
    Dim.street("Main Street")
    advance(100)
    check("which arrive", Dim.line() == {0: ["Position", "Main Street", "sign", ""]}, Dim.line())


song_crash_asked = song_crash


def song_killed():
    song_shown()
    place(3)
    advance(1500)
    if STORY == "song_killed_asked":
        Dim.slow = 80
        Song.next("Second", "Artist")
        check("the program is killed in the middle of a call", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000))
    if STORY == "song_killed_restart":
        Dim.ID = 0xD18
        w32(Car.LISTED + 0x2888 + 4 * 14, Dim.ID)
        Dim.begin()
        Dim.drawn.clear()
    Song.ours(False)
    relaunch(killed=True)
    if STORY == "song_killed_directions":
        Dim.directions("300 m", "Main Street")
    place(4)
    advance(1000)
    note = os.path.exists(real(HOME + "data\\song.own"))
    if STORY == "song_killed_restart":
        check("the unit has started anew since: only the note goes", not note and not Dim.drawn and Dim.line() == CARS_LINE, Dim.drawn)
        return
    if STORY == "song_killed_directions":
        advance(12000)
        check("the car's own directions stand there by now: they stay", Dim.line() == {1: ["300 m", "Main Street", "arrow"]}, Dim.line())
        check("and the note goes", not os.path.exists(real(HOME + "data\\song.own")))
        return
    if STORY == "song_killed_asked":
        check("the memory of the calls is freed for the menu", until(lambda: not u32(Dim.QUEUE + 16), 2000))
    check("a run that was killed left its song: the next one puts the car's line back", until(lambda: Dim.line() == CARS_LINE, 13000), Dim.line())
    check("and its note goes", until(lambda: not os.path.exists(real(HOME + "data\\song.own")), 500))
    check("the map starts", map_shown())
    Song.ours(True)
    check("and the song comes", until(lambda: Dim.line()[0][1] == "Artist", 14000), Dim.line())


song_killed_asked = song_killed_restart = song_killed_directions = song_killed


def song_held():
    put(HOME + "data\\plane.try", b"1")
    put(HOME + "data\\song.own", struct.pack("<I", Dim.ID))
    Dim.shows = {}
    connected()
    Dim.shows = {0: Dim.look(Dim.message(["Old", "Song"], kinds=(1, 1, 0, 0)))}
    live()
    check("the map is held back, and the old song still goes", until(lambda: Dim.line() == CARS_LINE, 13000) and not Cluster.writes, Dim.line())
    host_quit()
    advance(3000)
    check_clean_exit()


def song_other_dim():
    def other():
        if STORY == "song_other_table":
            Dim.mem[0xBE878 + 4 * 4] = 0x17A50
        elif STORY == "song_other_draw":
            Dim.mem[0x34F00] ^= 1
        else:
            Dim.mem[0x17800] ^= 1
    put(HOME + "data\\song.own", struct.pack("<I", Dim.ID))
    start_ = Dim.begin
    Dim.begin = lambda: (start_(), other())
    connected()
    live()
    check("map starts", map_shown())
    Song.next("Title", "Artist")
    advance(20000)
    check("a DIMManager.exe that is not the known one is looked at once and left alone",
          Dim.reads and len(Dim.reads) <= 3 and not Dim.drawn and "UI_FUNCDB_QUEUE_FUNCTION_14" not in files.values(), (Dim.reads, Dim.drawn))
    check("and the map goes on", Map.flips(2000) >= 29)


song_other_table = song_other_draw = song_other_code = song_other_dim


def song_busy():
    song_shown()
    if STORY == "song_locked":
        Dim.locked = True
    elif STORY == "song_no_answer":
        Dim.answers = False
    else:
        w32(Dim.QUEUE + 16, 1)
    refused, flips_, shown = len(Dim.refused), len(Cluster.flips), drawn["n"]
    Song.next("Second", "Artist")
    states = set()
    for _ in range(300):
        advance(50)
        states.add(u32(Dim.QUEUE + 16))
    check("nothing is written", Dim.line() == {0: ["Title", "Artist", "", ""]} and len(Dim.drawn) == 1, Dim.line())
    check("the map and the middle go on meanwhile", len(Cluster.flips) - flips_ >= 210 and drawn["n"] - shown >= 895, (len(Cluster.flips) - flips_, drawn["n"] - shown))
    if STORY == "song_no_answer":
        check("a call without an answer is taken back, for the menu's sake", states == {0, 1} and not u32(Dim.QUEUE + 16), states)
        Dim.answers = True
        advance(5000)
        check("and after three of them it is given up", Dim.unanswered == 3 and len(Dim.drawn) == 1, (Dim.unanswered, Dim.drawn))
        Dim.street("Main Street")
        advance(5000)
        check("the car goes on by itself", Dim.line() == {0: ["Position", "Main Street", "sign", ""]}, Dim.line())
        return
    if STORY == "song_locked":
        check("the lock is asked for once a second", 10 <= len(Dim.refused) - refused <= 16, len(Dim.refused) - refused)
        Dim.locked = False
    else:
        check("the call of another is not touched", states == {1}, states)
        w32(Dim.QUEUE + 16, 0)
    check("then the song comes", song_line("Second", "Artist"), Dim.line())
    if STORY == "song_locked":
        Dim.locked = True
    else:
        w32(Dim.QUEUE + 16, 1)
    host_quit()
    advance(5000)
    check_clean_exit()
    check("busy at the exit: the note stays for the next start", os.path.exists(real(HOME + "data\\song.own")))


song_locked = song_no_answer = song_busy


def song_late_answer():
    song_shown()
    Dim.slow = 1500
    Song.next("Second", "Artist")
    check("a call is not answered in time", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000) and until(lambda: not u32(Dim.QUEUE + 16), 1200))
    w32(Dim.QUEUE + 16, 4)
    Dim.slow = 2
    check("the answer comes after all: it does not stand in the menu's way", until(lambda: not u32(Dim.QUEUE + 16), 1500))
    Dim.street("Main Street")
    check("whose streets arrive", until(lambda: any("Main Street" in texts for _, texts, _ in Dim.drawn), 200), Dim.drawn)
    check("and the song after them", song_line("Second", "Artist"), Dim.line())


WAY = {1: ["300 m", "Side Street", "arrow"]}


def calls(*made, gap=2):
    for call_ in made:
        until(lambda: not Dim.calling, 200)
        advance(gap)
        call_()


def way():
    Dim.directions("300 m", "Side Street")


def deletes():
    Dim.hmi([0xE000F, 1, 2, 3])


def makes(n=700):
    Dim.hmi([0xE000D, *(0x9E3779B1 * i & 0xFFFFFFFF if i % 37 else 0 for i in range(1, n))])


def song_followed():
    song_shown()
    for gap in (0, 2, 9, 30, 50, 90):
        calls(lambda: Dim.street("Main Street"), deletes, gap=gap)
        check("a street with another call %d ms behind it: the song comes back" % gap, song_line("Title", "Artist"), Dim.line())
        calls(deletes)
        advance(300)
        calls(way, deletes, gap=gap)
        advance(1500)
        check("directions with another call behind them", Dim.line() == WAY, Dim.line())
        Song.next("Second", "Artist")
        advance(3000)
        check("a new song leaves them there", Dim.line() == WAY, Dim.line())
        Song.next("Title", "Artist")
        Song.plays(2)
        advance(3000)
        check("a pause, too", Dim.line() == WAY, Dim.line())
        Song.plays(1)
    Library.sends = False
    advance(1500)
    for n in range(6):
        Dim.street("Side Street")
        check("while the map stands still, too: the song", song_line("Title", "Artist"), Dim.line())
        calls(deletes)
        advance(400 + 17 * n)
        calls(way, deletes)
        Song.next("Still", "Artist")
        advance(2500)
        check("directions between two calls that are the same", Dim.line() == WAY, Dim.line())
        Song.next("Title", "Artist")
        advance(2500)
    Library.sends = True
    calls(lambda: Dim.street("Side Street"), deletes)
    advance(3000)
    check("they are over: the song", Dim.line() == {0: ["Title", "Artist", "", ""]}, Dim.line())
    calls(makes, deletes)
    Song.next("Third", "Artist")
    check("a picture that the menu had made does not look like directions", song_line("Third", "Artist"), Dim.line())
    calls(lambda: Dim.street("Last Street"), makes)
    Song.plays(2)
    check("a pause: the car's street", until(lambda: Dim.line()[0][0] == "Position", 3500), Dim.line())


def song_back():
    song_shown()
    way()
    advance(3000)
    Library.alive = False
    advance(6000)
    check("directions stay without the map", Dim.line() == WAY and Cluster.restored(), Dim.line())
    Library.open_map(Library.told["displays"][1:])
    check("the map comes again", map_shown(6000))
    advance(20000)
    check("they stay, though they have not changed", Dim.line() == WAY, Dim.line())
    if map_behind():
        advance(30000)
        check("also after the map gave way to the middle screen", Cluster.active() and Dim.line() == WAY, Dim.line())
    Library.alive = False
    advance(2000)
    Dim.street("Main Street")
    advance(3000)
    Library.open_map(Library.told["displays"][1:])
    check("they ended while the map was away: the song comes with it", map_shown(6000) and song_line("Title", "Artist"), Dim.line())
    Library.alive = False
    advance(4000)
    Library.open_map(Library.told["displays"][1:])
    check("nothing has changed meanwhile: the song need not wait", map_shown(6000) and song_line("Title", "Artist"), Dim.line())
    Song.plays(2)
    advance(3000)
    Library.alive = False
    advance(4000)
    Library.open_map(Library.told["displays"][1:])
    check("the map comes again", map_shown(6000))
    Song.plays(1)
    check("nor if it was paused before", song_line("Title", "Artist"), Dim.line())
    way()
    advance(2000)
    Library.alive = False
    advance(4000)
    makes()
    Library.open_map(Library.told["displays"][1:])
    check("the map comes again", map_shown(6000))
    advance(20000)
    check("directions of before stay, whatever other call came meanwhile", Dim.line() == WAY, Dim.line())


def was_written(words):
    Dim.shows, Dim.before = {words[0]: Dim.look(words)}, words[0]
    w32(Dim.QUEUE + 20, *words)
    w32(Dim.QUEUE + 20, 1, 2, 3)
    w32(Dim.QUEUE + 8, 12, 12)


def stood(message):
    begins = Dim.begin
    Dim.begin = lambda: (begins(), was_written(message()))
    connected()
    live()
    check("map starts", map_shown())
    Song.next("Title", "Artist")


def song_just_before():
    song_shown()
    calls(lambda: Dim.street("Main Street"))
    check("the song", song_line("Title", "Artist"))
    calls(deletes)
    advance(500)
    Dim.comes_between = lambda: was_written(Dim.message(["300 m", "Side Street", "arrow"], 1, kinds=(1, 1, 0)))
    Song.next("Second", "Artist")
    advance(4000)
    check("directions and another call that come and go just before the song's: they stay", not Dim.comes_between and Dim.line() == WAY, Dim.line())


def song_first():
    stood(lambda: Dim.message(["300 m", "Side Street", "arrow"], 1, kinds=(1, 1, 0)))
    advance(20000)
    check("directions with another call behind them stood there before the map: they stay", Dim.line() == WAY, Dim.line())
    Dim.street("Main Street")
    check("they are over: the song", song_line("Title", "Artist"), Dim.line())


def song_first_street():
    stood(lambda: Dim.message(["Position", "F\u0151 utca", "sign", ""]))
    check("the street that stood there is known: no need to watch for ten seconds", song_line("Title", "Artist", ms=5000), Dim.line())
    Song.plays(2)
    check("and comes back", until(lambda: Dim.line()[0][:2] == ["Position", "F\u0151 utca"], 3500), Dim.line())


def song_odd():
    song_shown()
    Dim.directions("x" * 256, "Side Street")
    advance(2000)
    Song.next("Second", "Artist")
    advance(4000)
    check("directions with a text of 256 letters stay", 1 in Dim.line() and 0 not in Dim.line(), Dim.line())


def song_state():
    song_shown()
    Dim.ends = int(STORY[-1])
    Song.next("Second", "Artist")
    check("a call ends in another way", until(lambda: u32(Dim.QUEUE + 16) == Dim.ends, 3000))
    check("the call memory is free again within moments", until(lambda: not u32(Dim.QUEUE + 16), 1200))
    host_quit()
    advance(5000)
    check_clean_exit()
    check("also after the exit", not u32(Dim.QUEUE + 16), u32(Dim.QUEUE + 16))


song_state_2 = song_state_3 = song_state


def song_slow():
    song_shown()
    for slow in (40, 80, 150):
        Dim.slow = slow
        Song.next("Song %d" % slow, "Artist")
        check("a call is put", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000))
        while u32(Dim.QUEUE + 16) == 1:
            advance(1)
        lay = 0
        while u32(Dim.QUEUE + 16) and lay < 99:
            advance(1)
            lay += 1
        check("its answer after %d ms does not lie in the menu's way" % slow, lay <= 5, lay)


def song_taken():
    song_shown()
    after = Dim.serve
    def taken():
        after()
        w32(Dim.QUEUE + 16, 0)
        w32(Dim.QUEUE + 12, u32(Dim.QUEUE + 8))
    Dim.serve = taken
    Song.next("Second", "Artist")
    advance(4000)
    Dim.serve = after
    check("somebody else takes our answer: the song stands", Dim.line() == {0: ["Second", "Artist", "", ""]}, Dim.line())
    Song.plays(2)
    check("and is not taken for the car's line", until(lambda: Dim.line() == CARS_LINE, 3500), Dim.line())


def song_late_gone():
    connected()
    live()
    check("map starts", map_shown())
    Dim.slow = 1200
    Song.next("Title", "Artist")
    check("the first call is not answered in time", until(lambda: u32(Dim.QUEUE + 16) == 1, 14000))
    Library.alive = False
    check("and is taken back", until(lambda: not u32(Dim.QUEUE + 16), 1500))
    Dim.slow = 2
    Dim.shows = {0: Dim.look(Dim.message(["Title", "Artist"], kinds=(1, 1, 0, 0)))}
    w32(Dim.QUEUE + 8, 4 * 120, 0, 4)
    check("the answer comes after the map has gone: it is taken away", until(lambda: not u32(Dim.QUEUE + 16), 2500), u32(Dim.QUEUE + 16))
    check("and the car's line is back", until(lambda: Dim.line() == CARS_LINE, 14000), Dim.line())
    check("without a note", until(lambda: not os.path.exists(real(HOME + "data\\song.own")), 500))


def song_exit_asked():
    song_shown()
    Dim.answers = False
    Song.next("Second", "Artist")
    check("a call has no answer", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000) and until(lambda: not u32(Dim.QUEUE + 16), 1500))
    host_quit()
    advance(5000)
    check_clean_exit()
    check("the app has closed, and no call of it lies there", not u32(Dim.QUEUE + 16), u32(Dim.QUEUE + 16))


def song_held_asked():
    put(HOME + "data\\plane.try", b"1")
    put(HOME + "data\\song.own", struct.pack("<I", Dim.ID))
    connected()
    live()
    Dim.locked, Dim.answers = True, False
    check("an old song shall go, and the lock is not free", until(lambda: Dim.refused, 14000))
    advance(900)
    Dim.locked = False
    check("then it is, but there is no answer", until(lambda: u32(Dim.QUEUE + 16) == 1, 3000))
    advance(8000)
    check("the last call is taken back, too", not u32(Dim.QUEUE + 16), u32(Dim.QUEUE + 16))


def song_killed_way():
    song_shown()
    place(3)
    way()
    advance(1500)
    check("directions stand: no note of a song", not os.path.exists(real(HOME + "data\\song.own")))
    makes()
    advance(500)
    Song.ours(False)
    relaunch(killed=True)
    advance(15000)
    check("a run that was killed meanwhile: the next one leaves them there", Dim.line() == WAY, Dim.line())


def song_five():
    song_shown()
    for n in range(5):
        Song.next("Skipped %d" % n, "Artist")
    check("five changes at once, so that the place is the same: the last one", song_line("Skipped 4", "Artist"), Dim.line())


def song_new_dipo():
    song_shown()
    Car.ends()
    check("DiPO.exe ends: the car's line is back", until(lambda: Dim.line() == CARS_LINE, 1500), Dim.line())
    advance(3000)
    Song.MANAGER, Song.DATA = Car.CLIENT + 0x7800, Car.CLIENT + 0x7900
    Car.starts()
    comes_back("the new DiPO.exe", 9000, plug=True)
    check("and its map", map_shown(20000))
    Song.next("New", "Song")
    check("and its songs, which lie elsewhere now", song_line("New", "Song", ms=14000), Dim.line())


def song_titles():
    song_shown("\u00c1rv\u00edzt\u0171r\u0151 t\u00fck\u00f6rf\u00far\u00f3g\u00e9p", "\u6771\u4eac\u4e8b\u5909")
    long_ = "".join(chr(65 + i % 26) for i in range(500))
    for title, artist, shown in (
        (long_, long_[1:], (long_[:60], long_[1:61])),
        ("x" * 60, "y" * 61, ("x" * 60, "y" * 60)),
        ("x" * 59 + "\U0001f3b5", "\U0001f3b5" * 30, ("x" * 59, "\U0001f3b5" * 30)),
        ("\u0420\u0443\u0441", "", ("\u0420\u0443\u0441", "")),
    ):
        Song.next(title, artist)
        check("%d and %d letters" % (len(title), len(artist)), song_line(*shown), Dim.line())
    Song.next("", "An artist without a title")
    check("no title: the car's line", until(lambda: Dim.line() == CARS_LINE, 3500), Dim.line())
    Song.next("Title", "Artist")
    check("the next one with a title", song_line("Title", "Artist"), Dim.line())


def map_key_mark():
    version = re.search(r"VersionName *= *(\S+)", (OUT.parents[1] / "app" / "app.conf").read_text())[1]
    put(HOME + "data\\map.key", version.encode())
    connected()
    live()
    check("the map itself needs no asking", map_shown())
    Map.lose()
    advance(6000)
    check("the unit went down as a whole picture was asked for: it never is again", not Map.asks() and Cluster.restored())


def map_room():
    failed = []

    def once(name, then=lambda: None):
        return lambda a: a == Map.word(name) and not failed and (failed.append(a), then())

    if STORY == "map_room":
        Library.room = 0x100000
    elif STORY == "map_room_last":
        Library.refuses = once("room")
    else:
        Library.refuses = once("ring")
    start()
    if STORY == "map_room":
        place(4)
        advance(600)
        Car.connect()
        live()
        check("without room the iPhone hears of no second screen", Library.maps > 1 and not Map.offered(), Library.maps)
        count = Library.maps
        advance(120000)
        check("it is asked for ever less often", 2 < Library.maps - count < 7, Library.maps - count)
        check("pinch works and CarPlay plays", len(gesture(*APART)) == 50 and not stale() and tap() and props["live"] == 2, props)
        check("nothing is held against the map", Map.mark("off") is Map.mark("try") is None)
        Library.room = 1 << 31
        Library.maps = 0
        Car.unplug()
        advance(1500)
    else:
        check("one write fails", until(lambda: failed, 2000))
        place(4)
        check("the size is set", until(lambda: now_is("car", "size") == (1, 2), 5000), props)
        advance(3000)
    check("the room is taken once", Library.maps == 1 and u32(Map.word("room")) and
          u32(Map.word("ring")) == u32(Map.word("room")) + 0x80000, Library.maps)
    Car.connect()
    check("and the iPhone brings its map without delay", Map.offered() and map_shown(1500), props)
    advance(300)
    Map.check_image()
    Library.alive = False
    check("an end of the map is seen as fast as ever", until(Cluster.restored, 1000))


map_room_ring = map_room_last = map_room


def map_absent():
    Library.offers = False
    connected()
    live()
    check("the iPhone is told, but asks for no map", Map.offered())
    advance(26000)
    check("the centre is as ever, and the driver display is Volvo's", props["live"] == 2 and not Cluster.opened_dtd and not Cluster.writes)
    check("that is not a failed connection", Map.mark("try") is Map.mark("off") is None)
    Library.open_map(Library.told["displays"][1:])
    check("a map that is asked for later is shown", map_shown())
    advance(300)
    Map.check_image()


def map_early():
    connected(first_size=False)
    live((10, 244, 748, 480))
    advance(600)
    check("an iPhone that was there before the app has no map", not Map.offered() and Cluster.restored())
    Car.unplug()
    advance(1000)
    Car.connect()
    check("connected again, it has", Map.offered() and map_shown(6000))


def map_bar():
    start(initial_state=2, wait_ms=3000)
    Car.connect()
    advance(900)
    check("the iPhone hears of the driver display while the app is only the small bar",
          Car.size == Car.OURS[:2] and Map.offered(), Car.size)
    place(4)
    live()
    check("and its map comes", map_shown(6000))


def map_bar_restart():
    start(initial_state=2, wait_ms=1500)
    check("the app prepares DiPO.exe while it is only the small bar", Library.hooked())
    Car.blocked_read, Car.failed_reads = Car.CLIENT_PTR, 1000
    check("a DiPO.exe that is about to end is let go", until(lambda: props["car"] == 0, 2000), props)
    Car.ends()
    Car.blocked_read, Car.failed_reads = None, 0
    advance(100)
    Car.starts()
    check("the next one is prepared from the start", until(lambda: props["car"] == 1 and Library.hooked(), 5000) and
          u32(u32(Library.SERVER + 0x1C)) == 0xE59FC000, hex(u32(u32(Library.SERVER + 0x1C))))
    advance(500)
    Car.connect()
    advance(900)
    check("and its iPhone hears of the driver display", Car.size == Car.OURS[:2] and Map.offered(), Car.size)
    place(4)
    live()
    check("and its map comes", map_shown(6000))


def map_adapter():
    start(before=lambda: Car.put(Car.SESSION, 2), wait_ms=900)
    place(4)
    check("the next connection is prepared with the full height",
          until(lambda: picture_size()[:4] == Car.OURS[:4], 3000))
    for time in ("first", "second"):
        Library.told = {}
        Car.connect()
        check("the %s connection is told of the driver display along with the full height" % time,
              Car.size == (748, 856) and Map.offered(), Car.size)
        check("the %s route is on it" % time, map_shown(9000), props)
        advance(3000)
        Car.unplug(2)
        advance(1500)



def map_adapter_short():
    start(before=lambda: Car.put(Car.SESSION, 2), wait_ms=900)
    place(4)
    advance(1500)
    Library.offers = False
    for attempt in range(1, 9):
        Library.told = {}
        Car.connect()
        advance(5000)
        check("connection %d shows CarPlay" % attempt, props["live"] == 2 and Car.stream, props)
        if not Map.offered():
            break
        Car.unplug(2)
        advance(4000)
    check("an adapter without a map that loses its iPhone early three times is not told any more, for this start only",
          attempt == 4 and Map.mark("off") is Map.mark("try") is None, (attempt, Map.mark("off")))
    Car.unplug()
    advance(1500)
    Library.offers = True
    relaunch()
    place(4)
    advance(1500)
    Car.connect()
    check("the next start has the map by cable", Map.offered() and map_shown(6000))


def map_adapter_shortmap():
    start(before=lambda: Car.put(Car.SESSION, 2), wait_ms=900)
    place(4)
    advance(1500)
    Car.connect()
    live()
    check("the driver display cannot be used", until(lambda: Cluster.next_phys > 0x82000000 and not Cluster.reserved, 1500) and
          not Cluster.writes)
    Car.unplug(2)
    advance(1500)
    Library.told = {}
    Car.connect()
    check("the adapter's next connection is not told of a second screen", Library.told and not Map.offered())


def map_library():
    Library.begin()
    w32(Library.LIB + 0x10D4, u32(Library.LIB + 0x10D4) ^ 1)
    connected()
    check("another DipoClient.dll is left alone", not Library.rooms and not Library.hooked() and not Map.offered())
    live()
    advance(1000)
    check("and CarPlay works", props["live"] == 2 and Cluster.restored() and not Cluster.opened_dtd)


def map_restore_retry():
    connected()
    live()
    check("map is active before the stall", map_shown())
    Cluster.restore_failures = 100
    Map.lose()
    advance(1000)
    symbols = (OUT / (EXE + ".map")).read_text()
    released = int(re.search(r"\s+cluster_released\s+([0-9a-f]+)\s", symbols)[1], 16)
    check("failed cleanup keeps both surfaces reserved and the lease held",
          not call(released | 1) and Cluster.active() and len(Cluster.reserved) == 2 and
          os.path.exists(real(HOME + "data\\plane.own")))
    running.append("Lysview.exe")
    advance(3200)
    check("a rival cannot take ownership while a restore is pending",
          props["stopping"] and not owner_handoffs and Cluster.active(), (props, owner_handoffs))
    Cluster.restore_failures = 0
    check("handoff completes only after both registers and surfaces are released",
          until(lambda: props["car"] == -3, 2500) and owner_handoffs == [(Cluster.CARS, set())],
          (props, owner_handoffs))


def map_allocation():
    Cluster.fail_second_pixmap = True
    connected()
    live()
    check("one surface is freed when the second allocation fails",
          until(lambda: not Cluster.fail_second_pixmap and Cluster.restored(), 1000) and not Cluster.writes)
    check("ten seconds later both can be had", not map_shown(8000) and map_shown(4000) and len(Cluster.reserved) == 2)
    advance(300)
    Map.check_image()


def map_race():
    connected()
    live()
    check("map starts", map_shown())
    Cluster.pause_flip = True
    check("one flip is in flight", until(lambda: Cluster.paused, 300))
    Car.unplug()
    advance(400)
    Cluster.pause_flip = False
    check("a late flip is taken back", until(Cluster.restored, 500))
    count = len(Cluster.flips)
    advance(300)
    check("and none follows", len(Cluster.flips) == count)


def map_cadence():
    connected()
    live()
    check("map playback starts before timing", map_shown())
    advance(500)
    Cluster.delays = [20] * 40
    center = drawn["n"]
    count = Map.flips(2000)
    check("20 ms of flip work fits within the 15 fps map period",
          29 <= count <= 31 and drawn["n"] - center >= 119, (count, drawn["n"] - center))


def map_order():
    Cluster.regs[0x27D] = 0
    connected()
    live()
    advance(1500)
    check("with Volvo's map switched off nothing is drawn, and nothing of the display is taken",
          Cluster.dtd_opens == 1 and not Cluster.writes and Cluster.restored() and
          not Cluster.surface_opens and Cluster.try_writes <= 1 and not os.path.exists(real(HOME + "data\\plane.try")))
    Library.sends = False
    Cluster.regs[0x27D] = 0x20
    check("switched on, the newest picture appears", map_shown(1500))
    Library.sends = True
    Cluster.regs[0x27D] = 0
    check("switched off again, the display is as it was", until(Cluster.restored, 500))
    previous = Cluster.try_writes, Cluster.surface_opens, len(Cluster.writes)
    advance(800)
    check("and is left alone", previous == (Cluster.try_writes, Cluster.surface_opens, len(Cluster.writes)))
    Cluster.regs[0x27D] = 0x20
    check("the map resumes, without a whole picture", map_shown(1500) and not Map.asks())


def map_load():
    connected()
    live()
    check("map starts before center congestion", map_shown())
    advance(3500)
    Decoder.delay = 5000
    check("sustained backlog releases the plane first", until(Cluster.restored, 1500))
    reads = u32(Map.word("put"))
    advance(1000)
    Decoder.delay = 0
    advance(3000)
    check("the map stays away for now, and its stream goes on", Cluster.restored() and not Map.asks()
          and u32(Map.word("put")) > reads)
    check("and comes back by itself, from a whole picture", map_shown(8000) and len(Map.asks()) == 1 and props["live"] == 2, Map.asks())
    Car.unplug()
    advance(1500)
    Car.connect()
    check("fresh connection recovers both displays", map_shown(6000), props)


def cluster():
    connected()
    check("the driver display is not touched before CarPlay is live", not Cluster.writes and not Cluster.opened_dtd and "cluster" not in props, props)
    live()
    advance(2800)
    check("the map is on the driver display, and plane.try is gone",
          Cluster.active() and len(Cluster.writes) >= 30 and
          os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.try")),
          (len(Cluster.writes), hex(Cluster.regs[0x1B6])))
    Map.check_image()
    check("the center retains its only hardware decoder and normal rate",
          Decoder.made >= 160 and Decoder.freed == 0 and Car.OURS[5] == 60 and not Direct.overwrite_errors)


def cluster8():
    leftover_plane()
    connected()
    live()
    advance(1000)
    check_unrepaired()
    check("8-inch driver display is skipped automatically without touching DTD1: registers",
          not Cluster.writes and not Cluster.opened_dtd and not Cluster.reserved and props.get("live") == 2, props)
    check("nothing is allocated for a map, and the iPhone hears of none",
          not Library.maps and not Map.offered(), Library.maps)
    reads = len(cluster_kind_reads)
    advance(500)
    place(3)
    advance(1000)
    place(4)
    live()
    advance(600)
    check("the cluster's size is not asked for again", len(cluster_kind_reads) == reads and not Cluster.opened_dtd, reads)


def memory():
    def works(name, to, value, n, wanted):
        touched.clear()
        uc.mem_write(room, before)
        return (call(at[name], room + to, value, n) == room + to
                and uc.mem_read(room, size) == before[:to] + wanted + before[to + n:]
                and all(room + to <= a and a + k <= room + to + n if access == UC_MEM_WRITE else
                        value <= a and a + k <= value + n for access, a, k in touched))

    start()
    program, touched, size, lengths = Functions(), [], 1024, (*range(67), 127, 128, 129, 320)
    at = {program(a).split()[0]: a | 1 for a in program.loops}
    room, before = alloc(size), bytes(i * 167 + i // 256 & 0xFF for i in range(size))
    uc.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, lambda _uc, access, a, n, _value, _: touched.append((access, a, n)),
                begin=room, end=room + size - 1)
    check("memory is filled for every length and alignment",
          all(works("memset", 32 + d, 0x1A5, n, b"\xA5" * n) for n in lengths for d in range(16)))
    check("copied for every length and alignment",
          all(works("memcpy", 32 + d, room + 512 + s, n, before[512 + s:512 + s + n]) for n in lengths for d in range(8) for s in range(8)))
    check("and moved over itself in both directions",
          all(works("memmove", 64 + d, room + 64, n, before[64:64 + n]) for n in lengths for d in range(-20, 21)))


def clusterbounds():
    connected()
    live()
    check("the map reaches both surfaces", until(lambda: len(Cluster.flips) >= 4, 2000))
    for buf in Cluster.buffers.values():
        check("map writes respect the display bounds",
              uc.mem_read(buf - 8, 8) == uc.mem_read(buf + 640 * 480 * 4, 8) == b"\xA5" * 8)
    Map.check_image()


def clustershortmap():
    connected()
    live()
    check("a short or unverified mapping is released before rendering",
          until(lambda: Cluster.next_phys > 0x82000000 and not Cluster.reserved, 1500) and not Cluster.writes,
          (hex(Cluster.next_phys), Cluster.reserved))
    at = Cluster.next_phys
    advance(12000)
    check("mapping failure stops further map attempts", not Cluster.writes and Cluster.next_phys == at, Cluster.writes)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next iPhone is not told of a second screen", not Map.offered())


clusterbadquery = clustershortmap


def clusterunknown():
    Cluster.kind = 0
    connected()
    live()
    advance(4100)
    check("an unknown driver display is not touched, and gets no memory in DiPO.exe",
          not Cluster.opened_dtd and not Cluster.writes and props.get("live") == 2 and not Library.maps
          and not Map.offered() and 30 <= len(cluster_kind_reads) <= 35, (len(cluster_kind_reads), props))
    Cluster.kind = 2
    advance(2000)
    check("found late, the iPhone that is there has no map", not Cluster.opened_dtd and props["live"] == 2)
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next one has", Map.offered() and map_shown(6000))


def clusterdtdretry():
    lasting = STORY == "clusterdtdlimit"
    Cluster.dtd_open_failures = 6 if lasting else 1
    connected()
    live()
    advance(1000)
    check("a driver that does not open leaves CarPlay alone and is not tried in a row",
          Cluster.dtd_opens == 1 and not Cluster.writes and not Cluster.reserved and props.get("live") == 2,
          (Cluster.dtd_opens, props))
    if not lasting:
        check("ten seconds later it opens", not map_shown(6000) and map_shown(5000) and Cluster.dtd_opens == 2, Cluster.dtd_opens)
        return
    advance(45000)
    check("it is tried every ten seconds, and CarPlay goes on",
          Cluster.dtd_opens == 5 and not Cluster.writes and not Cluster.reserved and props.get("live") == 2, Cluster.dtd_opens)
    check("until it opens", map_shown(25000) and Cluster.dtd_opens == 7, Cluster.dtd_opens)


clusterdtdlimit = clusterdtdretry


def leftover_plane():
    stale = (0x82000000, 0x82200000)
    Cluster.regs[0x1B6], Cluster.regs[0x1B7] = stale[0], stale[0]
    put(HOME + "data\\plane.own", struct.pack("<2I", *stale))


def check_unrepaired():
    check("unverified or unsupported targets retain the marker without driver access",
          not Cluster.dtd_opens and not Cluster.writes and os.path.exists(real(HOME + "data\\plane.own")) and
          not os.path.exists(real(HOME + "data\\plane.fix")))


def clusterrepair():
    leftover_plane()
    if STORY == "factory_repair_late":
        Cluster.kind = 0
    if STORY == "factory_repair_dtd":
        Cluster.dtd_open_failures = 1
    start(initial_state=2)
    if STORY == "factory_repair_late":
        check("startup waits for cluster identification", cluster_kind_reads and not Cluster.opened_dtd)
        if STORY == "factory_repair_late":
            advance(3500)
            check("identification polling slows after the initial timeout", 30 <= len(cluster_kind_reads) <= 33, len(cluster_kind_reads))
        check_unrepaired()
        Cluster.kind = 2
    if STORY == "factory_repair_dtd":
        check("one failed driver open retains the marker without spinning",
              Cluster.dtd_opens == 1 and not Cluster.writes and os.path.exists(real(HOME + "data\\plane.own")))
    check("startup repair restores Sensus addresses from leftover plane.own",
          until(Cluster.restored, 1800) and
          not os.path.exists(real(HOME + "data\\plane.own")) and
          not os.path.exists(real(HOME + "data\\plane.fix")),
          (hex(Cluster.regs[0x1B6]), hex(Cluster.regs[0x1B7])))


factory_repair_late = factory_repair_dtd = clusterrepair


def clusterhandoff():
    connected()
    live()
    check("map takes the display before handoff", until(Cluster.active, 1500))
    other = 0x81400000
    Cluster.regs[0x1B6] = other
    Car.unplug()
    check("active release restores only the register still owned by the map",
          until(lambda: not Cluster.reserved, 1000) and Cluster.writes[-1] == (other, Cluster.CARS[1]) and
          not os.path.exists(real(HOME + "data\\plane.own")))


def clusterrepair_mixed():
    leftover_plane()
    other = 0x81400000
    Cluster.regs[0x1B7] = other
    start(initial_state=2)
    check("repair replaces only the stale address and preserves a handed-off slot",
          Cluster.writes == [(Cluster.CARS[0], other)] and not os.path.exists(real(HOME + "data\\plane.own")))


def clusterrepair_failed():
    leftover_plane()
    Cluster.regs[0x1B6] = Cluster.CARS[0]
    Cluster.restore_failures = 1
    start(initial_state=2)
    check("a failed partial repair retains the recovery marker",
          not Cluster.restore_failures and not Cluster.writes and os.path.exists(real(HOME + "data\\plane.own")))
    check("retry completes the partial restore on the same launch",
          until(Cluster.restored, 1800) and Cluster.dtd_opens == 2 and
          not os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.fix")))


def clusterrepair_limit():
    leftover_plane()
    Cluster.dtd_open_failures = 10
    connected()
    live()
    advance(9000)
    check("playback wakeups cannot exhaust the retry budget early",
          len(cluster_kind_reads) == 4 and all(b - a >= 1499 for a, b in zip(cluster_kind_reads, cluster_kind_reads[1:])),
          cluster_kind_reads)
    check("persistent driver failures exhaust the repair budget without a map",
          Cluster.dtd_opens == 4 and not Cluster.writes and not Map.offered() and props["live"] == 2 and
          os.path.exists(real(HOME + "data\\plane.own")) and not os.path.exists(real(HOME + "data\\plane.fix")))


def clusterrepair_held():
    leftover_plane()
    put(HOME + "data\\plane.fix", b"\x02")
    connected()
    live()
    advance(500)
    check("interrupted repairs stop without losing ownership records or starting map playback",
          not Map.offered() and not Cluster.dtd_opens and not Cluster.writes and
          os.path.exists(real(HOME + "data\\plane.own")) and os.path.exists(real(HOME + "data\\plane.fix")))


def clusterheld():
    def tried(): return os.path.exists(real(HOME + "data\\plane.try"))

    def again():
        relaunch(killed=True)
        place(4)
        advance(3000)
        Car.unplug()
        advance(20000)
        Car.connect()
        live()

    put(HOME + "data\\plane.try", b"1")
    connected()
    live()
    advance(600)
    check("leftover plane.try holds driver display without touching DTD1: or cluster config",
          not Cluster.opened_dtd and not Cluster.writes and not Cluster.reserved and not cluster_kind_reads, (cluster_kind_reads, props))
    check("and is gone, whatever ends this start", not tried())
    again()
    check("the start after a held one that was killed has the map", until(Cluster.active, 10000), (tried(), props))
    check("killed while the map comes up, the mark stays", tried())
    again()
    advance(10000)
    check("so the next start is held, and the car has its display", Cluster.restored() and not tried(), (tried(), props))
    again()
    check("and the one after that has the map again", until(Cluster.active, 10000), (tried(), props))
    check("which leaves no mark", until(lambda: not tried(), 5000))


def bounded_frames(height, marker):
    rows = (height + 15) & ~15
    span = 768 * (rows + height // 2 - 1) + 748
    return [(marker, span, 0), (marker + 1, span - 1, 0), (marker + 2, span, 12)]


def frameburst():
    connected()
    full = 768 * 864 * 3 // 2
    Decoder.burst = [(81, full, 0), (92, full, 0)]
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


def backlog_adapter():
    Car.kept, Car.heavy, Decoder.delay = 61, 3, 10
    streams, begins = [], Car.phone_streams

    def phone_streams():
        streams.append(now)
        Decoder.ready = now + 300
        begins()
    Car.phone_streams = phone_streams
    takes_itself(520)
    connected()
    live()
    advance(6000)
    given = len(Decoder.given)
    check("an adapter sends all that it has kept at once, and none of it is lost",
          given > 300 and Decoder.given == Car.sent[:given] and len(Car.sent) - given < 3 and Car.lost == 0,
          (given, len(Car.sent), Car.lost))
    check("so the screen is asked for once", len(streams) == 1 and Car.says == [3] and props["live"] == 2, (streams, Car.says, props))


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
            profile.fail_local = 131072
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
          Direct.direct_draws > 3, Direct.direct_draws)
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
    advance(4500)
    ages = [a for _, _, a in drawn.get("ages", [])][-5:]
    last_seq = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    check("wrapped keyframe record is found and decoded during ring saturation",
          Car.wrapped_key and props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          last_seq > len(Car.sent) - 75 and max(ages, default=9999) < 1200,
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
    advance(8000)
    ages = [a for _, _, a in drawn.get("ages", [])][-5:]
    last_seq = Car.sent.index(Decoder.given[-1]) + 1 if Decoder.given[-1] in Car.sent else -1
    sps_b, pps_b = settings(748, 856)
    cfg_prefix = b"\0\0\0\1" + sps_b + b"\0\0\0\1" + pps_b + b"\0\0\0\1\x25"
    split_keys_fed = [d for d in Decoder.given if d.startswith(cfg_prefix)]
    check("split SPS/PPS + IDR records preserve codec config and bound lag during saturation",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          len(split_keys_fed) == 3 and all(d in Car.sent for d in Decoder.given) and
          last_seq > len(Car.sent) - 75 and max(ages, default=9999) < 1200,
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
        for i in range(140):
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
    advance(3500)
    n_slow = len(Decoder.given)
    check("slow decoder with no new keyframe never skips reference P-frames",
          props["live"] == 2 and Car.says == [3] and Car.lost == 0 and
          Decoder.given == Car.sent[:n_slow] and len(Car.sent) - n_slow > 131,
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
    for i in range(140):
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


def backlog_slow_copy():
    connected()
    live()
    Decoder.copy_ms = 80
    advance(3000)
    check("a picture stays whole while it is copied for the decoder and newer ones arrive",
          len(Decoder.given) > 30 and all(d in Car.sent for d in Decoder.given) and Car.lost == 0,
          (len(Decoder.given), sum(d not in Car.sent for d in Decoder.given), Car.lost))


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
        for n in range(12):
            send(b"\x21\x80" + bytes([n + 1]) * 600)
        advance(70)
        delta = b"\x21\x40" + b"\x61" * 600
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


def hid_fields(b):
    fingers, at, bits_, used = [], 0, 0, []
    while at < len(b):
        n = b[at] & 3
        tag, v = b[at] & 0xFC, int.from_bytes(b[at + 1:at + 1 + n], "little")
        at += 1 + n
        if tag == 0x08:
            used.append(v)
        elif tag == 0xA0:
            fingers += [[]] if v == 2 else []
            used = []
        elif tag == 0x74:
            bits_ = v
        elif tag == 0x80:
            fingers[-1].append((used.pop(0) if used else 0, bits_))
    return fingers


ONE_FINGER = [(0x38, 8), (0x33, 1), (0, 7), (0x30, 16), (0x31, 16)]


def library_on():
    Library.begin()
    start()
    place(4)
    advance(600)
    check("the size is set", now_is("car", "size") == (1, 2) and picture_size() == Car.OURS, props)
    check("the injected code is in the library's server", until(Library.hooked, 1000), props)


def library_phone(**more):
    Library.connect(**more)
    Car.connect()
    live()
    advance(300)
    Library.forget()
    Car.touches.clear()
    return Library.told["screen"]


def library():
    library_on()
    said = library_phone()
    check("the iPhone hears of two fingers, each with number, touch, x and y",
          hid_fields(said) == [ONE_FINGER, ONE_FINGER], hid_fields(said))
    Car.touch(1, *[(300, 400)] * 5)
    advance(3)
    press((291 << 16) | 344)
    advance(500)
    heard = Library.heard()
    check("a finger reaches the iPhone in the form that it was told of",
          heard and all(len(r) == 12 for r in Library.reports) and heard[0][0] == (1, 290, 344), heard)


def gesture(first, second=(), fingers=(1, 2), after=40, told=True):
    Library.forget()
    Car.touches.clear()
    Car.touch(fingers[0], *first)
    if second:
        soon_done.append((now + after, lambda: Car.touch(fingers[1], *second)))
    advance(3)
    if told:
        (x, y), (left, top) = first[0], struct.unpack_from("<2I", Car.mem, Car.THREAD + 0xF0)
        press((x - left + 1) << 16 | (y - top))
    advance(max(10 * len(first), after + 10 * len(second)) + 100)
    return Library.heard()


def stale(second=2):
    def far(a, b):
        return a[0] != b[0] or a[0] and max(abs(a[1] - b[1]), abs(a[2] - b[2])) > 1

    wrong = []
    for (when, first, others), got in zip(Library.passed, Library.heard(), strict=True):
        down, x, y = others.get(second, (0, 0, 0))
        if far(got[0], first) or len(got) != 2 or far(got[1], (down and first[0], x, y)):
            wrong.append((round(when), first, others, got))
    return wrong


def both_up(heard):
    return bool(heard) and not heard[-1][0][0] and not heard[-1][1][0]


def pinch_tap(x=300, y=400):
    Library.forget()
    tap(x, y)
    return [[f[0] for f in r] for r in Library.heard()] == [[1, 0], [0, 0]] and not stale()


APART = [(300 - 3 * i, 500) for i in range(50)], [(400 + 3 * i, 520 + i) for i in range(46)]


def pinch():
    library_on()
    said = library_phone()
    check("the iPhone is told of two fingers", hid_fields(said) == [ONE_FINGER, ONE_FINGER], hid_fields(said))
    check("one finger arrives as one", pinch_tap(), Library.heard())
    ways = (
        ("move apart", *APART),
        ("come together", APART[0][::-1], APART[1][::-1]),
        ("go to the side together", [(400 + 8 * i, 500) for i in range(40)], [(300 + 8 * i, 560) for i in range(36)]),
        ("and back", [(700 - 8 * i, 500) for i in range(40)], [(600 - 8 * i, 560) for i in range(36)]),
    )
    for Car.keeps_passed in (False, True):
        for name, a, b in ways:
            Car.fingers.clear()
            got = gesture(a, b)
            check("two fingers that %s: every report says where both are at that moment" % name,
                  len(got) == len(a) and sum(r[1][0] for r in got) >= len(b) - 2 and not stale(), stale()[:3])
            check("the last report has both up, without another touch", both_up(got), got[-1:])
            check("and only the first finger was named", Car.fingers == [1], Car.fingers)
        check("then a tap", pinch_tap(), Library.heard())
        got = gesture([(600 - 10 * i, 500) for i in range(40)], told=False)
        check("a swipe that the page is not told of arrives whole", len(got) == 40 and not stale(), stale()[:3])
        got = gesture([(600, 500)] * 80 + [(600 - 10 * i, 500) for i in range(40)], told=False)
        Car.fingers.clear()
        late = gesture(*APART, told=False)
        check("two fingers that the page is not told of arrive too, as one gesture",
              len(Car.fingers) == 1 and [f[0] for f in late[-2]] == [1, 1] and both_up(late) and
              all(w[0] == round(Library.passed[0][0]) for w in stale(1)),
              (Car.fingers, late[-6:]))
        check("also after a long rest", len(got) >= 60 and got[-1][0] == (0, 200, 444), got[-1:])
    check("full view stays", props["live"] == 2 and len(requests) == 1 and Car.says == [3], (requests, Car.says, props))


def pinch_lift():
    library_on()
    library_phone()
    for Car.keeps_passed in (False, True):
        a, b = [(300 - 2 * i, 500) for i in range(60)], [(400 + 4 * i, 520) for i in range(20)]
        got = gesture(a, b)
        check("the second finger lifts first: the other one goes on alone, to its end",
              len(got) == 60 and [r[1][0] for r in got[30:]] == [0] * 30 and not stale() and both_up(got), stale()[:3])
        a, b = [(300 - 5 * i, 500) for i in range(20)], [(500 - 5 * i, 600) for i in range(80)]
        for i in range(2):
            Car.fingers.clear()
            got = gesture(a, b)
            check("the first finger lifts first: that ends the gesture",
                  len(got) == 20 and not stale() and both_up(got), (len(got), stale()[:3]))
            check("what the one that stayed still does is no touch of its own", Car.fingers == [1], Car.fingers)
        check("then a tap", pinch_tap(), Library.heard())
        got = gesture([(300, 400)] * 3, fingers=(2, 1))
        check("and one of the finger that had stayed", len(got) == 3 and both_up(got) and not stale(1), stale(1))
        advance(200)
        got = gesture([(200 + 10 * i, 700) for i in range(40)], fingers=(2, 1), told=False)
        check("and a swipe of it", len(got) == 40 and both_up(got) and not stale(1), (len(got), stale(1)[:3]))
        soon_done.append((now + 300, lambda: Car.touch(1, *[(300, 500)] * 110)))
        soon_done.append((now + 303, lambda: press(291 << 16 | 444)))
        Car.fingers.clear()
        gesture([(300, 500)] * 20, [(500, 600)] * 60)
        advance(900)
        check("one that lifts during the next, long gesture", Car.fingers == [1, 1], Car.fingers)
        check("is new when it comes again", len(gesture([(300, 400)] * 3, fingers=(2, 1))) == 3 and not stale(1), stale(1))
        gesture([(300, 500)] * 20, [(500, 600)] * 40)
        Car.touch(3, *[(300, 700)] * 75)
        advance(900)
        check("also if other touches came between", len(gesture([(300, 400)] * 3, fingers=(2, 1))) == 3 and not stale(1), stale(1))


def pinch_history():
    global now
    library_on()
    library_phone()
    for Car.keeps_passed in (False, True):
        now += 65536 - (int(now) & 0xffff) - 700
        a = [(300 - i % 100, 500) for i in range(200)]
        b = [(450 + i % 90, 560) for i in range(196)]
        got = gesture(a, b)
        check("a gesture far beyond the sixty kept touches, and across the clock's wrap, is never behind",
              len(got) == 200 and sum(r[1][0] for r in got) >= 194 and not stale() and both_up(got), (len(got), stale()[:3]))
        got = gesture(a, [(450, 560)] * 196)
        check("nor is it lost while the second finger rests", len(got) == 200 and not stale(), stale()[:3])
        check("then a tap", pinch_tap(), Library.heard())


def pinch_edges():
    library_on()
    library_phone()
    got = gesture([(300, 300 + 5 * i) for i in range(30)], [(2, 2)] * 26)
    check("a finger outside the picture is not the iPhone's", len(got) == 30 and not any(r[1][0] for r in got), got[:3])
    got = gesture([(10, 56)] * 30, [(757, 911)] * 26)
    check("both corners of the picture can be reached", got[20][0] == (1, 0, 0) and got[20][1][0] == 1 and
          got[20][1][1] >= 746 and got[20][1][2] >= 854, got[20])
    soon_done.append((now + 100, lambda: Car.touch(3, *[(600 - 5 * i, 800) for i in range(30)])))
    a, b = [(300 - 3 * i, 500) for i in range(50)], [(400 + 3 * i, 520) for i in range(46)]
    got = gesture(a, b)
    there = [r[1] for r in got if r[1][0]]
    check("a third finger never takes the second one's place",
          len(got) == 50 and there and all(r[2] in (463, 464, 465) for r in there) and not stale(), there[:3])
    check("then a tap", pinch_tap(), Library.heard())


def pinch_after():
    library_on()
    library_phone()
    for Car.keeps_passed in (False, True):
        for gap in (4, 11, 18, 30, 60):
            for first, last in ((20, 16), (12, 24)):
                Library.forget()
                Car.touches.clear()
                Car.fingers.clear()
                end = now + 10 * max(first - 1, last + 3)
                Car.touch(1, *[(300 - 3 * i, 500) for i in range(first)])
                soon_done.append((now + 40, lambda: Car.touch(2, *[(400 + 3 * i, 520) for i in range(last)])))
                advance(3)
                press(291 << 16 | 444)
                soon_done.append((end + gap, lambda: Car.touch(1, (500, 700), (500, 700), (500, 700))))
                advance(end + gap + 2 - now)
                press(491 << 16 | 644)
                advance(300)
                got = Library.heard()
                check("a tap %d ms behind a gesture whose %s finger lifted first arrives once" %
                      (gap, "second" if first > last else "first"),
                      Car.fingers == [1, 1] and len(got) == first + 3 and not stale() and
                      [r[0] for r in got[-3:]] == [(1, 490, 644), (1, 490, 644), (0, 490, 644)] and both_up(got[:first]),
                      (Car.fingers, len(got), got[-4:]))


def pinch_cover():
    library_on()
    library_phone()
    for Car.keeps_passed in (False, True):
        for cause in ("popup", "camera", "call", "Home"):
            for first, last in ((60, 50), (30, 70)):
                soon_done.append((now + 200, lambda: cause != "Home" and Car.menu({"popup": 5, "camera": 0, "call": 1}[cause])))
                Library.forget()
                Car.touch(1, *[(300 - 2 * i, 500) for i in range(first)])
                soon_done.append((now + 40, lambda: Car.touch(2, *[(400 + 2 * i, 520) for i in range(last)])))
                advance(3)
                press(291 << 16 | 444)
                advance(200)
                check("both fingers are down as it comes: " + cause, [f[0] for f in Library.heard()[-1]] == [1, 1])
                if cause == "Home":
                    place(3)
                advance(800)
                check("both are up behind it, without another touch", both_up(Library.heard()), Library.heard()[-1:])
                count = len(Library.reports)
                if cause == "Home":
                    place(4)
                else:
                    Car.menu(3 if cause == "popup" else 6)
                check("live after it", until(lambda: props["live"] == 2, 6000), props)
                advance(300)
                check("nothing of the gesture comes later", len(Library.reports) == count, Library.heard()[count:])
                check("and the first tap is clean", pinch_tap(), Library.heard())
        check("then two fingers as before", len(gesture(*APART)) == 50 and not stale(), stale()[:3])


def pinch_pulled():
    library_on()
    library_phone()
    gone = 0x0DEAD000
    Car.touch(1, *[(300, 500)] * 60)
    soon_done.append((now + 40, lambda: Car.touch(2, *[(400, 520)] * 80)))
    advance(3)
    press(291 << 16 | 444)
    advance(150)
    check("two fingers are there", [f[0] for f in Library.heard()[-1]] == [1, 1], Library.heard()[-1:])
    for name, at, values in (
        ("the thread for touches", Car.INPUT + 8, (0,)), ("its memory", Car.INPUT + 8, (gone,)),
        ("the list of touches", Car.THREAD + 0x108, (gone,)), ("its end", Car.THREAD + 0x108, (gone, gone + 40)),
        ("all touches", Car.THREAD + 0x108, (Car.LIST, Car.LIST)), ("the input", Car.INPUT_PTR, (gone,)),
    ):
        was = [Car.get(at + 4 * i) for i in range(len(values))]
        Car.put(at, *values)
        Library.forget()
        Library.finger(1, 290, 444)
        Car.put(at, *was)
        check(name + " is gone: the first finger arrives alone", Library.heard() == [[(1, 290, 444), (0, 390, 464)]],
              Library.heard())
    Library.listens = False
    Car.unplug()
    advance(1500)
    check("the app is back at its prompt", props["car"] == 1 and props["live"] != 2, props)
    for _ in range(2):
        Library.server()
        check("the next server is ours too", until(Library.hooked, 300))
        check("the next iPhone hears of two fingers", hid_fields(library_phone()) == [ONE_FINGER, ONE_FINGER])
        check("its first tap is clean", pinch_tap(), Library.heard())
        check("and two fingers arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])
        Car.unplug()
        advance(1500)


def pinch_fallback():
    Library.begin()

    def first():
        Library.hello()
        Library.info()
        Car.connect()
    start(before=first, wait_ms=900)
    place(4)
    advance(300)
    live((10, 244, 748, 480))
    check("an iPhone that was there first keeps what it was told", Library.told["screen"] == Library.OWN)
    Library.forget()
    edge(748, 480)
    check("and its touch as ever", Car.fingers == [9] and Library.reports and {len(r) for r in Library.reports} == {5})
    Library.forget()
    Car.touches.clear()
    got = gesture([(300 - 3 * i, 500) for i in range(30)], [(400, 520)] * 26)
    check("of two fingers it hears the first one", len(got) == 30 and {len(r) for r in Library.reports} == {5}, got[-2:])
    Car.unplug()
    advance(1200)
    Library.server()
    advance(300)
    check("connected again it hears of two", hid_fields(library_phone()) == [ONE_FINGER, ONE_FINGER])
    check("and they arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])


def pinch_stock():
    Library.begin()
    start()
    check("the iPhone may come while the app is in its tile", until(Library.hooked, 1000))
    Library.connect()
    Car.connect()
    Car.size = Car.UNIT[:2]
    advance(900)
    place(4)
    advance(300)
    live((10, 244, 748, 480))
    advance(300)
    got = gesture([(300 - 3 * i, 400) for i in range(50)], [(400 + 3 * i, 420 + i) for i in range(46)])
    check("in the unit's own smaller picture two fingers are where they are too",
          len(got) == 50 and sum(r[1][0] for r in got) >= 44 and not stale(), stale()[:3])
    got = gesture([(300, 400)] * 30, [(400, 100)] * 26)
    check("and one above it is not the iPhone's", len(got) == 30 and not any(r[1][0] for r in got), got[-3:])


def pinch_other():
    reads = []
    Library.begin(known=STORY != "pinch_other")
    Library.hides = lambda a: a == Library.LIB + 0x10D4 and reads.append(now)
    if STORY == "pinch_no_write":
        Library.refuses = lambda a: a >= Library.ROOM
    elif STORY == "pinch_half":
        Library.refuses = lambda a: a == Library.SERVER + 0x1C
    connected()
    live()
    copy = u32(Library.SERVER + 0x1C)
    check("the library answers for itself", copy == Library.LIB + Library.at["copy"], hex(copy))
    if STORY != "pinch_half":
        check("nothing of it is changed", u32(Library.SERVER + 0x24) == Library.LIB + Library.at["session"])
    check("no block is taken twice", Library.rooms == (STORY != "pinch_other"),
          Library.rooms)
    Car.unplug()
    advance(1500)
    said = library_phone()
    check("the iPhone is told what the library says", said == Library.OWN)
    check("and has its one finger as ever", tap() and [len(r) for r in Library.reports] == [5, 5], Library.reports)
    got = gesture([(300 - 3 * i, 500) for i in range(30)], [(400, 520)] * 26)
    check("also while there are two", len(got) == 30 and {len(r) for r in Library.reports} == {5} and not got[-1][0][0], got[-2:])
    check("another library is read once", STORY != "pinch_other" or len(reads) == 1, reads)


pinch_no_write = pinch_half = pinch_other


def setup():
    Library.begin()
    Map.on, failed = True, []
    before = lambda: None

    def once(at, then=lambda: None):
        return lambda a: a == at and not failed and (failed.append(a), then())

    if STORY == "setup_room":
        Library.room = 0
    elif STORY == "setup_hook":
        before, Library.refuses = lambda: leftover("1.4.0", False), once(Library.SERVER + 0x24)
    start(before=before)
    if STORY == "setup_room":
        check("no room is given at first", Library.rooms and not Library.hooked())
        Library.room = 1 << 31
        Library.rooms = 0
    elif STORY == "setup_left":
        check("the hooks are set", until(Library.hooked, 1000))
        w32(Library.SERVER + 0x1C, Library.LIB + Library.at["copy"])
        relaunch(killed=True)
    else:
        check("one call fails", until(lambda: failed, 1000))
    place(4)
    check("it is made good without a hand", until(Library.hooked, 5000) and until(lambda: now_is("car", "size") == (1, 2), 1000),
          (hex(u32(Library.SERVER + 0x1C)), hex(u32(Library.SERVER + 0x24)), props))
    check("with one block", Library.rooms == 1, Library.rooms)
    advance(600)
    Car.connect()
    live()
    advance(300)
    Library.forget()
    check("the iPhone hears of two fingers", hid_fields(Library.told["screen"]) == [ONE_FINGER, ONE_FINGER])
    check("and they arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])
    check("and its map is on the driver display", map_shown(6000))


setup_room = setup_hook = setup_left = setup


def setup_never():
    tries = []
    Library.begin()
    Library.hides = lambda a: a == Library.LIB + 0x74DF0 and not tries.append(now)
    connected()
    live()
    advance(60000)
    gaps = [b - a for a, b in zip(tries, tries[1:])]
    check("a read that always fails is tried ever less often", 8 < len(tries) < 13 and min(gaps) > 190 and gaps[-1] > 12000, gaps)
    check("nothing is written, and CarPlay plays", not Library.rooms and not Library.hooked() and tap(), (Library.rooms, props))
    Library.hides = None
    check("it is made good once it can be read", until(Library.hooked, 14000))


def setup_relaunch():
    library_on()
    library_phone()
    check("two fingers arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])
    failed = []
    Library.hides = lambda a: a == Library.LIB + 0x16F4 and not failed and not failed.append(a)
    place(3)
    advance(1500)
    relaunch(killed=True)
    place(4)
    live()
    advance(1000)
    check("one read fails in the new start, and two fingers arrive again", failed and len(gesture(*APART)) == 50 and not stale(), stale()[:3])


def pinch_exit():
    library_on()
    library_phone()
    check("two fingers arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])
    running.append("Lysview.exe")
    check("another player takes over", until(lambda: props["car"] == -3, 4000))
    Library.forget()
    Car.touches.clear()
    check("this iPhone keeps the form that it was told", hid_fields(Library.info()["screen"]) == [ONE_FINGER, ONE_FINGER])
    Library.finger(1, 100, 100)
    check("and one finger, as nobody says where the picture is", Library.heard()[0][1][0] == 0 and len(Library.reports[0]) == 12)
    running.remove("Lysview.exe")
    check("and back", until(lambda: props["car"] == 2, 4000))
    live()
    advance(300)
    check("two fingers arrive again", len(gesture(*APART)) == 50 and not stale(), stale()[:3])
    place(3)
    advance(1500)
    Library.forget()
    Car.touch(2, *[(400, 600)] * 5)
    advance(30)
    Library.finger(1, 100, 100)
    check("the unit's own CarPlay has one finger while the app is in its tile", Library.heard()[0][1][0] == 0, Library.heard())
    advance(200)
    host_quit()
    advance(3000)
    check("the app ends as it should", exit_state.get("rc") == 0 and gui not in threads, exit_state)
    rooms = Library.rooms
    Library.forget()
    Library.finger(1, 100, 100)
    Library.finger(0, 100, 100)
    check("the iPhone has one finger in the unit's own CarPlay", [[f[0] for f in r] for r in Library.heard()] == [[1, 0], [0, 0]])
    Car.unplug()
    advance(500)
    Library.hello()
    check("and the next one hears of one", Library.info()["screen"] == Library.OWN and Library.rooms == rooms == 1)


def pinch_replaced():
    library_on()
    library_phone()
    block = u32(u32(Library.SERVER + 0x1C) + 8)
    running.append("Lysview.exe")
    check("another player takes over", until(lambda: props["car"] == -3, 4000))
    w32(block, u32(block) - 1)
    running.remove("Lysview.exe")
    check("and back", until(lambda: props["car"] == 2, 4000))
    live()
    advance(300)
    check("its code is replaced", Library.rooms == 2 and u32(u32(Library.SERVER + 0x1C) + 8) != block, Library.rooms)
    got = gesture(*APART)
    check("this iPhone has its first finger", len(got) == 50 and both_up(got) and not any(r[1][0] for r in got), got[-3:])
    Car.unplug()
    advance(1500)
    Library.server()
    advance(300)
    check("the next one hears of two", hid_fields(library_phone()) == [ONE_FINGER, ONE_FINGER])
    check("and they arrive", len(gesture(*APART)) == 50 and not stale(), stale()[:3])


RECONNECT_TRY = HOME + "data\\reconnect.try"
key_leads_home = lambda: Car.get(Car.KEY_PTR) == Library.LIB + Library.at["button"]


def there_before(session=4, state=2, before=lambda: None):
    start(before=lambda: (Car.connect(session), Library.runs(state), before()), wait_ms=900)
    check("an iPhone that was there before has the car's size", now_is("car", "size") == (2, 1) and picture_size() == Car.UNIT, props)
    place(4)


def ends(within=9000):
    ended = until(lambda: Library.calls and not Car.get(Car.CLIENT + 0x68), within)
    advance(300)
    check("its session is ended, once, and the page says that it connects", ended and [c[0] for c in Library.calls] == ["stop"] and
          Car.get(Car.SESSION) == 2 and now_is("car", "reconnecting", "requested") == (1, 4, 1) and os.path.exists(real(RECONNECT_TRY)), (Library.calls, props))
    check("the car's keys lead where they did", key_leads_home() and not Library.keys, (hex(Car.get(Car.KEY_PTR)), Library.keys))


def begins(after=3500, within=5000):
    check("the next one begins", until(lambda: len(Library.calls) == 2, within) and Library.calls[1][0] == "start" and
          after <= Library.calls[1][1] - Library.calls[0][1] - Library.ends_in < after + 400, Library.calls)


def full_again():
    check("the picture comes with the full size", until(lambda: now_is("live", "pictureHeight") == (2, 856), 9000) and
          now_is("car", "size", "reconnecting") == (2, 2, 0) and picture_size() == Car.OURS and told() == Car.OURS[:4], props)
    check("and nothing is left behind", not os.path.exists(real(RECONNECT_TRY)) and key_leads_home())


def as_before(calls=0):
    check("the small picture comes, as before", until(lambda: now_is("live", "pictureHeight") == (2, 480), 9000) and
          now_is("car", "size", "reconnecting") == (2, 1, 0), props)
    advance(5000)
    check("and it stays", now_is("live", "pictureHeight") == (2, 480) and len(Library.calls) == calls and key_leads_home() and
          not os.path.exists(real(RECONNECT_TRY)), (Library.calls, props))


def reconnect():
    there_before()
    ends()
    begins()
    full_again()
    check("the iPhone hears of two fingers and of the driver's map", hid_fields(Library.told["screen"]) == [ONE_FINGER, ONE_FINGER] and Map.offered())
    advance(30000)
    place(3)
    advance(2000)
    place(4)
    advance(5000)
    check("there is no second time", len(Library.calls) == 2 and props["pictureHeight"] == 856, (Library.calls, props))
    host_quit()
    advance(4000)
    check("the app ends as it should", exit_state.get("rc") == 0, exit_state)


def reconnect_adapter():
    Library.session = 3
    there_before(session=3)
    ends()
    begins()
    full_again()


def reconnect_lost():
    Library.comes = False
    there_before()
    ends()
    begins()
    advance(9000)
    check("the page says for ten seconds that it reconnects", props["reconnecting"] == 4, props)
    check("then it says that CarPlay did not come back", until(lambda: now_is("car", "reconnecting", "requested") == (1, 2, 1), 3000), props)
    advance(60000)
    check("and nothing more is tried", props["reconnecting"] == 2 and len(Library.calls) == 2 and key_leads_home() and not os.path.exists(real(RECONNECT_TRY)), Library.calls)
    Library.comes = True
    Car.unplug()
    advance(3000)
    check("without the iPhone the page asks for it", now_is("car", "reconnecting", "requested") == (1, 0, 1), props)
    Library.plug()
    full_again()


def reconnect_leaves():
    there_before()
    ends()
    advance(200)
    Car.unplug()
    for _ in range(7):
        advance(1000)
        check("the adapter starts itself again, and the page says that CarPlay comes back", now_is("car", "reconnecting", "requested") == (1, 3, 1), props)
    Library.plug()
    full_again()
    advance(5000)
    check("nothing is ended a second time", [c[0] for c in Library.calls].count("stop") == 1, Library.calls)


def reconnect_late():
    there_before()
    ends()
    advance(200)
    Car.unplug()
    advance(29200)
    Library.plug()
    for _ in range(40):
        advance(50)
        check("an adapter that is back just before the half minute is not called lost", props["reconnecting"] != 2, props)
    full_again()


def reconnect_small():
    there_before()
    ends()
    advance(200)
    Car.unplug()
    advance(5000)
    lead = Car.connect
    Car.connect = lambda session=4: (Car.put(Car.TOLD + 0x18, *Car.UNIT[:4]), Car.put(Car.CLIENT + 0x160, *Car.UNIT), lead(session))
    Library.plug()
    for _ in range(2):
        advance(20000)
        check("it came back small, and is not ended again", props["pictureHeight"] == 480 and [c[0] for c in Library.calls].count("stop") == 1, (props, Library.calls))
        place(3)
        advance(3000)
        place(4)
    Car.connect = lead
    Library.calls.clear()
    relaunch()
    place(4)
    ends()
    begins()
    full_again()


def reconnect_page():
    start(before=lambda: (Car.connect(), Library.runs()), wait_ms=900)
    Car.event(lambda: Car.said(3))
    advance(1000)
    place(4)
    advance(300)
    check("the car's own page still has CarPlay", not Library.calls and props["live"] != 2, (Library.calls, props))
    Car.event(lambda: Car.said(6))
    ends()
    begins()
    full_again()


def reconnect_new_dipo():
    there_before()
    ends()
    advance(200)
    Car.unplug()
    advance(3000)
    Car.ends()
    advance(2000)
    Car.starts()
    Car.connect()
    Library.runs()
    Library.calls.clear()
    ends(20000)
    begins()
    full_again()


def reconnect_exception():
    connected()
    Library.runs()
    live()
    advance(3000)
    fault()
    advance(300)
    if STORY == "reconnect_crash":
        killed()
        links.clear()
    else:
        host_quit()
        advance(4000)
    relaunch(killed=STORY == "reconnect_crash")
    place(4)
    advance(20000)
    check("a session that has the full size is not ended after an exception", not Library.calls and props["live"] == 2, (Library.calls, props))


reconnect_crash = reconnect_exception


def reconnect_unplug():
    there_before()
    ends()
    advance(1000)
    Car.unplug()
    advance(500)
    check("pulled out in the pause: the page waits for it", now_is("car", "reconnecting", "requested") == (1, 3, 1), props)
    advance(28000)
    check("and nothing is begun for nobody", len(Library.calls) == 1 and props["reconnecting"] == 3, (Library.calls, props))
    check("after half a minute the page asks for it", until(lambda: now_is("car", "reconnecting", "requested") == (1, 0, 1), 3000), props)
    Library.plug()
    check("as soon as it is there the page says that it connects", until(lambda: now_is("car", "reconnecting", "requested") == (1, 1, 1), 200), props)
    full_again()


def reconnect_replug():
    there_before()
    ends()
    advance(1000)
    Car.unplug()
    advance(1000)
    Library.plug()
    full_again()
    advance(5000)
    check("pulled out and put in within the pause: one session begins, the car's own", [c[0] for c in Library.calls] == ["stop", "start"], Library.calls)


def reconnect_camera():
    word, wait = {"reconnect_camera": (0, 8000), "reconnect_call": (1, 60000)}[STORY]
    there_before()
    ends()
    advance(1000)
    Car.menu(word)
    if not word:
        advance(wait)
        check("the reversing camera comes in the pause and stays alone", len(Library.calls) == 1 and Car.get(Car.STATUS) == 0 and props["covered"] == 1, props)
        Car.menu(6)
        check("after it the next session begins", until(lambda: len(Library.calls) == 2, 500), Library.calls)
    else:
        check("a call has half a minute, then the next session begins behind it", until(lambda: len(Library.calls) == 2, 40000) and
              30000 <= Library.calls[1][1] - Library.calls[0][1] - Library.ends_in - 3500 < 30500 and Car.word() == 1 and not Car.says, Library.calls)
        advance(10000)
        check("and the call keeps the screen", Car.word() == 1 and not Car.says and props["covered"] == 1, (Car.word(), Car.says))
        Car.menu(6)
    full_again()


reconnect_call = reconnect_camera


def reconnect_covered():
    there_before(before=lambda: setattr(Car, "answers", False))
    check("the car's own thread is busy", until(lambda: u32(Car.QUEUE + 16) == 1, 3000), props)
    Car.put(Car.STATUS, 0)
    Car.answers = True
    advance(400)
    check("the camera came before the key: nothing is ended, and the library gets the key", not Library.calls and Library.keys == [(4, 0)] and key_leads_home(), (Library.calls, Library.keys))
    Car.put(Car.STATUS, 6)
    as_before()


def reconnect_in_a_call():
    there_before(before=lambda: Car.put(Car.CLIENT + 0x7100 + 0x120, 0x1000, 0x101C))
    as_before()


def reconnect_closed():
    there_before()
    ends()
    advance(1000)
    host_quit()
    advance(1500)
    check("the app ends in the pause, with the car's sizes", exit_state.get("rc") == 0 and picture_size() == Car.UNIT, exit_state)
    begins()
    advance(3000)
    check("the iPhone is back with the car's size", Car.get(Car.SESSION) == 4 and told() == Car.UNIT[:4] and Car.size[1] == 480)
    relaunch()
    place(4)
    advance(3000)
    check("the next start leaves it as it is", now_is("pictureHeight", "reconnecting") == (480, 0) and len(Library.calls) == 2, (props, Library.calls))


def killed():
    for t in [t for t in threads if not t.foreign]:
        threads.remove(t)
        stacks.append(t.place)
    timers.clear()
    owned_mutexes.clear()


def reconnect_killed():
    there_before()
    ends()
    advance(1000)
    check("the next session would have the full size", picture_size() == Car.OURS)
    killed()
    begins()
    advance(3000)
    check("the app was killed: the iPhone is back with the car's size", Car.get(Car.SESSION) == 4 and picture_size() == Car.UNIT and told() == Car.UNIT[:4] and Car.size[1] == 480)
    relaunch(killed=True)
    place(4)
    as_before(2)


def reconnect_restarted():
    there_before()
    ends()
    advance(500)
    relaunch(killed=True, wait_ms=900)
    place(4)
    begins()
    check("killed and opened again in the pause: the iPhone is back with the full size", until(lambda: now_is("live", "pictureHeight", "size") == (2, 856, 2), 9000), props)
    check("and hears of two fingers", hid_fields(Library.told["screen"]) == [ONE_FINGER, ONE_FINGER])
    advance(20000)
    check("nothing more is tried", len(Library.calls) == 2 and not os.path.exists(real(RECONNECT_TRY)), Library.calls)


def reconnect_unknown():
    written = []
    see = lambda: written.append(Car.get(Car.KEY_PTR)) or soon_done.append((now + 1, see))
    change = {
        "reconnect_unknown": lambda: w32(Library.LIB + 0x79C00 + 400, 7),
        "reconnect_state": lambda: Car.put(Car.CLIENT + 0x68, 1),
        "reconnect_button": lambda: Car.put(Car.KEY_PTR, Library.LIB + 0x1234),
    }[STORY]
    there_before(before=change)
    see()
    Library.at["button"] = Car.get(Car.KEY_PTR) - Library.LIB
    as_before()
    check("where the keys lead was not touched", len(set(written)) == 1, set(written))


reconnect_state = reconnect_button = reconnect_unknown


def reconnect_silent():
    there_before(before=lambda: setattr(Car, "answers", False))
    advance(5000)
    check("the car does not take the key: where it leads is as it was", key_leads_home() and not Library.calls, Library.calls)
    Car.answers = True
    as_before()
    check("and it was taken back", not Library.keys, Library.keys)


def reconnect_full():
    connected()
    Library.runs()
    live()
    for _ in range(2):
        place(3)
        advance(2000)
        place(4)
        advance(6000)
    check("an iPhone that has the full size is left alone", props["pictureHeight"] == 856 and not Library.calls and key_leads_home(), (props, Library.calls))


def reconnect_reopened():
    reconnect_full()
    relaunch()
    place(4)
    advance(6000)
    check("also when the app was closed and opened again", props["pictureHeight"] == 856 and not Library.calls and not Library.keys, (props, Library.calls))
    Car.unplug()
    advance(2000)
    host_quit()
    advance(3000)
    if STORY == "reconnect_reopened":
        Library.SESSION += 0x80
    Library.runs(0)
    Library.plug()
    advance(3000)
    Library.calls.clear()
    relaunch()
    check("the next one came while the app was closed", now_is("car", "size") == (2, 1), props)
    place(4)
    ends()
    begins()
    full_again()


reconnect_same_place = reconnect_reopened


def reconnect_key():
    there_before()
    lead = Car.key
    Car.key = lambda *_: (lead(3, 1), lead(4, 1), lead(*_), lead(4, 0))
    until(lambda: Library.calls, 5000)
    Car.key = lead
    check("keys of the car that come meanwhile reach the library", Library.keys == [(3, 1), (4, 1), (4, 0)], Library.keys)
    Library.keys.clear()
    ends()
    begins()
    full_again()


def reconnect_led():
    there_before(before=lambda: setattr(Car, "answers", False))
    check("the key is on its way", until(lambda: u32(Car.QUEUE + 16) == 1, 5000) and not key_leads_home())
    killed()
    advance(2000)
    Car.answers = True
    advance(1000)
    w32(Car.QUEUE + 16, 0)
    Car.signalled = True
    advance(1000)
    for key in (4, 0), (2, 1), (2, 0):
        Car.key(*key)
    check("the app was killed just then: every key reaches the library, and nothing ends", not key_leads_home() and
          Library.keys == [(4, 0), (4, 0), (2, 1), (2, 0)] and not Library.calls, (Library.keys, Library.calls))
    relaunch(killed=True)
    place(4)
    advance(6000)
    check("the next start tries nothing", not Library.calls and props["pictureHeight"] == 480, (Library.calls, props))
    host_quit()
    advance(3000)
    relaunch()
    place(4)
    Library.keys.clear()
    ends()
    begins()
    full_again()


def reconnect_dipo():
    there_before()
    ends()
    advance(1000)
    Car.ends()
    advance(3000)
    check("DiPO.exe ends in the pause", now_is("reconnecting") == (0,), props)
    Library.ended = 0
    Car.starts()
    advance(3000)
    Car.connect()
    check("the next one is as after a start of the car", until(lambda: now_is("live", "pictureHeight") == (2, 856), 9000) and len(Library.calls) == 1, props)


def icon_there():
    library_on()
    library_phone()
    icon, = Library.told["oemIcons"]
    check("the iPhone is told of one icon with its name", Library.told["oemIconVisible"] is True and Library.told["oemIconLabel"] == "Camera" and
          (icon["widthPixels"], icon["heightPixels"], icon["prerendered"]) == (120, 120, True), Library.told)
    check("and gets its picture whole", bytes(icon["imageData"]) == (Path(__file__).parents[1] / "assets" / "camera.png").read_bytes())


ASK_CAMERA = 0x69504C56
OPEN = ("Camera", "ActivateStatus", ASK_CAMERA, 0)
PRESSED = ["tells its parts", "camera button"]


def camera_holds():
    return Car.get(Car.SCREEN + 0x58) == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and props.get("covered") == 1


def posted(what, count, did=PRESSED):
    check(what, Library.posts == [OPEN] * count and Menu.did == did * count and not Arbiter.names, (Library.posts, Menu.did, Arbiter.names))
    Library.posts.clear()
    Menu.did.clear()


def icon_opens():
    check("the car's own way out of CarPlay is not taken", Library.tap_icon() == [])
    check("the camera is over CarPlay", until(camera_holds, 5000), (Library.posts, Menu.did, props))
    advance(6000)
    posted("the car's menu presses its own camera button once", 1)
    check("and it stays", camera_holds(), props)
    Car.menu(6)
    check("CarPlay is back after it, on the full screen", until(lambda: now_is("live", "pictureHeight") == (2, 856), 8000), props)
    advance(1000)


def icon():
    icon_there()
    icon_opens()
    icon_opens()


def icon_address():
    icon_there()
    check("a request for a video goes where the car sends it", [w[0] for w in Library.tap_icon("videoplayback:")] == ["request_ui"])
    advance(3000)
    posted("and does not open the camera", 0)
    check("an empty address is the icon's", Library.tap_icon("") == [] and until(camera_holds, 5000), Library.posts)


def icon_twice():
    Menu.opens = False
    icon_there()
    for _ in range(3):
        check("no tap takes the car's own way", Library.tap_icon() == [])
        advance(500)
    posted("quick taps ask once", 1)
    advance(1000)
    Library.tap_icon()
    advance(100)
    posted("and a later one asks again", 1)


def icon_nothing():
    Menu.opens = False
    icon_there()
    Library.tap_icon()
    advance(9000)
    posted("the camera does not come: nothing more is asked", 1)
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)
    Library.tap_icon()
    advance(500)
    Car.menu(0)
    advance(5000)
    posted("the reversing camera comes meanwhile", 1)
    check("and it stays", camera_holds(), props)


def icon_closed():
    icon_there()
    host_quit()
    advance(4000)
    check("the app ends as it should", exit_state.get("rc") == 0, exit_state)
    check("the menu is the car's own again", not Menu.led() and not os.path.exists(real(HOME + "data\\menu.try")))
    Car.menu(3)
    advance(1500)
    Library.tap_icon()
    advance(3000)
    posted("in the car's own CarPlay the menu does not know the icon", 1, [])
    check("and CarPlay plays on", Car.get(Car.STATUS) == 3, Car.get(Car.STATUS))
    Library.connect()
    check("the next iPhone is told of no icon", "screen" in Library.told and "oemIcons" not in Library.told, list(Library.told))


def icon_dead(what):
    icon_there()
    Library.tap_icon()
    advance(5000)
    posted(what, 1, [])
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)


def camera_comes():
    check("the camera comes at once", until(camera_holds, 1500), (Menu.did, props))
    Car.menu(6)
    check("and CarPlay after it", until(lambda: now_is("live", "pictureHeight") == (2, 856), 8000), props)
    advance(1000)


MISSED = [(4000, 1)], [("source", 4000), ("starts", 4000)], [4000, 11000]


def sound_on():
    library_on()
    library_phone()


def sound_missed():
    sound_on()
    Sound.play()
    advance(20000)
    check("the car does not answer: music starts after 4 s, with the car's own two messages", *Sound.same(MISSED))
    check("the sound is CarPlay's from then on", Car.get(Sound.IS + 0x44) == 1)
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)


def sound_answered():
    sound_on()
    for what, source, starts, goes in (("at once", 7, 551, (551, 1)), ("late", 7, 12000, (12000, 1)),
                                       ("just in time", 3990, 4400, (4400, 1)), ("but never starts", 7, 99000, (15000, 0))):
        Car.put(Sound.IS + 0x44, 2, 0, 0)
        Sound.play((source, Sound.source, Sound.CARPLAY), (starts, Sound.starts, Sound.CARPLAY))
        advance(20000)
        got = Sound.heard()
        check("the car answers %s: it goes as the car has it" % what, got[:2] == ([goes], []), got)


def sound_radio():
    sound_on()
    Sound.play((1000, Sound.source, Sound.RADIO))
    advance(20000)
    got = Sound.heard()
    check("the radio is chosen meanwhile: nothing is said", got[:2] == ([(15000, 0)], []), got)
    Sound.play()
    advance(20000)
    got = Sound.heard()
    check("the radio plays and the car does not answer: nothing is said", got[:2] == ([(15000, 0)], []), got)


def sound_other_waits():
    sound_on()
    Sound.there = True
    Sound.enter(Sound.WAIT + 0x100, 15000, BACK | 1)
    Sound.enter(Sound.WAIT, 10000, BACK | 1)
    advance(20000)
    got = Sound.heard()
    check("every other wait is the car's own", got == ([], [], [15000, 10000]), got)


def sound_unplug():
    sound_on()
    Sound.play()
    advance(1000)
    Car.unplug()
    advance(20000)
    check("the iPhone leaves meanwhile: it ends as well", *Sound.same(MISSED))
    library_phone()
    check("and the next one plays", props["live"] == 2 and pinch_tap(), props)


def sound_closed():
    sound_on()
    Sound.play()
    advance(1000)
    host_quit()
    advance(20000)
    check("the app ends meanwhile, and music starts", *Sound.same(MISSED))
    check("and it ended well", exit_state.get("rc") == 0, exit_state)


def sound_refused():
    Car.blocked_write = Sound.SLOT
    sound_on()
    check("the place cannot be written yet", Car.get(Sound.SLOT) < Library.LIB or Car.get(Sound.SLOT) >= Library.END)
    Car.unplug()
    advance(1000)
    Car.blocked_write = None
    check("it is tried again", until(lambda: Library.ROOM <= Car.get(Sound.SLOT) < Library.END, 3000), hex(Car.get(Sound.SLOT)))
    Sound.play()
    advance(20000)
    check("and music starts", *Sound.same(MISSED))


def sound_restart():
    sound_on()
    leads = Car.get(Sound.SLOT)
    for killed in (False, True):
        relaunch(killed=killed)
        place(4)
        advance(1500)
        check("the next start of the app finds it there", Car.get(Sound.SLOT) == leads and Library.ROOM <= leads < Library.END, hex(leads))
        Car.put(Sound.IS + 0x44, 2, 0, 0)
        Sound.play()
        advance(20000)
        check("and music starts", *Sound.same(MISSED))
    other = Library.LIB + 0x1234
    Car.put(Sound.SLOT, other)
    relaunch()
    place(4)
    advance(1500)
    check("where it leads elsewhere, the app leaves it alone", Library.hooked() and Car.get(Sound.SLOT) == other, hex(Car.get(Sound.SLOT)))


def sound_new_dipo():
    sound_on()
    Sound.play()
    advance(1000)
    Car.ends()
    advance(3000)
    Car.starts()
    check("the next DiPO.exe gets it as well", until(lambda: Library.ROOM <= Car.get(Sound.SLOT) < Library.END, 20000), hex(Car.get(Sound.SLOT)))
    Sound.heard()
    Sound.play()
    advance(20000)
    check("and music starts", *Sound.same(MISSED))


def sound_update():
    sound_on()
    Car.unplug()
    advance(1500)
    leads, old = Car.get(Sound.SLOT), Map.block
    w32(old, u32(old) - 1)
    relaunch()
    place(4)
    check("the next version leads it", until(lambda: Car.get(Sound.SLOT) != leads, 3000) and u32(old) != u32(Car.get(Sound.SLOT) & ~0xFFFF), hex(leads))
    Sound.play()
    advance(20000)
    got = Sound.heard()
    check("and music starts once", got[:2] == MISSED[:2], got)
    for what, car, goes in (("the radio is chosen", [(1000, Sound.source, Sound.RADIO)], (15000, 0)),
                            ("the car is slow", [(7, Sound.source, Sound.CARPLAY), (12000, Sound.starts, Sound.CARPLAY)], (12000, 1))):
        Car.put(Sound.IS + 0x44, 2, 0, 0)
        Sound.play(*car)
        advance(20000)
        got = Sound.heard()
        check(what + ": neither of the two versions says anything", got[:2] == ([goes], []), got)


def menu_passes():
    icon_there()
    check("the page says nothing about a menu that is known", props["unknownMenu"] == 0, props)
    check("every other part of the menu reads its numbers as before", all(Menu.other_reads(n) == n for n in (0, 1, 7, 0xFFFFFFFF, ASK_CAMERA)))
    Menu.camera_says(2)
    Menu.camera_says(0)
    check("an event for another camera does nothing, as before", not Menu.did, Menu.did)
    for _ in range(2):
        Menu.camera_says(1)
        check("reverse gear: the menu opens the camera its own way", Menu.did == ["opens it itself"], Menu.did)
        camera_comes()
        Menu.did.clear()
        icon_opens()


def menu_2021():
    Menu.unknown = int(re.search(r"\s+menu_unknown\s+([0-9a-f]+)\s", (OUT / (EXE + ".map")).read_text())[1], 16)
    menu_passes()
    host_quit()
    advance(4000)
    check("the app ends: the menu is its own again", exit_state.get("rc") == 0 and not Menu.led(), exit_state)


def menu_reversing():
    icon_there()
    Library.tap_icon()
    Menu.page = 2
    advance(3000)
    posted("the reversing camera is faster than the tap: its page is left alone", 1, [])
    Menu.page = 5
    advance(1000)
    icon_opens()


def menu_other_handler():
    Menu.SUMS = dict(Menu.SUMS)
    at = list(Menu.SUMS)[("handler", "end", "button", "view", "page", "says").index(STORY.split("_")[-1])]
    Menu.SUMS[at] = Menu.SUMS[at][0], Menu.SUMS[at][1] ^ 1
    icon_dead("another menu program: the icon does nothing")
    check("and the page is told which one it is", props["unknownMenu"] & 0xFFFFFFFF == (0x811C9DC5 * pow(0x01000193, 101, 1 << 32) & 0xFFFFFFFF if "2021" in STORY else Menu.SUMS[at][1]), props)
    advance(6000)
    looks = Menu.looks
    advance(60000)
    check("nothing is written to it, and after a second look it is left alone", not Menu.written and not Menu.rooms and Menu.looks == looks, (Menu.written, Menu.looks - looks))


menu_other_end = menu_other_button = menu_other_view = menu_other_page = menu_other_says = menu_2021_other_button = menu_2021_other_page = menu_other_handler


def menu_unread_page():
    Menu.unread = (list(Menu.TABLE)[("page", "chart", "opens", "says", "number").index(STORY.split("_")[-1])],)
    icon_dead("an address of the menu cannot be read: the icon does nothing")
    advance(20000)
    check("and nothing is written to the menu", not Menu.written and not Menu.rooms, Menu.written)


menu_unread_chart = menu_unread_opens = menu_unread_says = menu_unread_number = menu_unread_page


def menu_other_first():
    sums = Menu.SUMS
    Menu.SUMS = {at: (words, total ^ 1) for at, (words, total) in sums.items()}
    icon_there()
    check("the first look finds another menu", until(lambda: props["unknownMenu"], 3000) and not Menu.led(), props)
    Menu.SUMS = sums
    check("the second one the known menu: it is led", until(Menu.led, 11000), Menu.written)
    advance(1000)
    check("and the page says nothing more", props["unknownMenu"] == 0, props)
    icon_opens()


def menu_unseen():
    Menu.unread = tuple(Menu.SUMS)
    icon_dead("a menu that cannot be read: the icon does nothing")
    advance(20000)
    check("and the page shows no code for it", props["unknownMenu"] == 0 and Menu.looks > 1 and not Menu.written, (props, Menu.looks))


def menu_other_piece():
    Menu.slot = Menu.STRANGE
    Library.begin()
    start()
    place(4)
    advance(20000)
    check("somebody else leads the menu there: that stays", not Menu.written and not Menu.rooms, Menu.written)
    host_quit()
    advance(4000)
    check("also when the app ends", exit_state.get("rc") == 0 and u32(Menu.NUMBER) == Menu.STRANGE, exit_state)


def menu_lost_piece():
    Menu.has_room = STORY != "menu_no_room"
    if STORY == "menu_lost_piece":
        Menu.lost = {Menu.ROOM + n * Menu.SIZE: (1, 0) for n in range(2)}
    if STORY == "menu_lost_lead":
        Menu.lost = {Menu.NUMBER: (1, 0)}
    icon_dead("the piece does not get into the menu: the icon does nothing")
    advance(60000)
    check("and the menu is as it was", not Menu.led() and Menu.NUMBER not in Menu.written, Menu.written)
    Menu.camera_says(1)
    camera_comes()


menu_lost_lead = menu_no_room = menu_no_mark = menu_lost_piece


def menu_arrived():
    Menu.lost = {Menu.NUMBER: (0, 1)}
    icon_there()
    check("the pointer is said to be refused, but it arrived", Menu.led() and Menu.rooms == 1)
    Menu.lost = {}
    host_quit()
    advance(4000)
    check("the app ends: the menu is its own again", exit_state.get("rc") == 0 and not Menu.led(), exit_state)
    Menu.lost = {Menu.NUMBER: (0, 1)}
    relaunch()
    place(4)
    advance(23000)
    check("the second look finds it in place", Menu.led() and Menu.rooms == 2 and not os.path.exists(real(HOME + "data\\menu.try")), Menu.rooms)


def menu_replaced():
    icon_there()
    w32(Menu.NUMBER, Menu.STRANGE)
    host_quit()
    advance(4000)
    check("somebody else leads the menu since: that stays at the end", exit_state.get("rc") == 0 and u32(Menu.NUMBER) == Menu.STRANGE, exit_state)


def menu_restart():
    icon_there()
    host_quit()
    advance(4000)
    check("the app ends: the menu is its own again", not Menu.led())
    relaunch()
    place(4)
    check("the next start leads it again", until(Menu.led, 3000) and Menu.written.count(Menu.NUMBER) == 3, Menu.written)
    Car.connect()
    live()
    advance(1000)
    icon_opens()


def menu_killed():
    icon_there()
    relaunch(killed=True)
    place(4)
    advance(5000)
    check("a run that was killed left its piece: it is used again", Menu.rooms == 1 and Menu.led(), Menu.written)
    Car.connect()
    live()
    advance(1000)
    icon_opens()
    Menu.camera_says(1)
    camera_comes()
    host_quit()
    advance(4000)
    check("and taken out at the end", exit_state.get("rc") == 0 and not Menu.led(), exit_state)


menu_2021_reversing, menu_2021_killed = menu_reversing, menu_killed


def slow_there(on=True):
    icon_there()
    Drive.at(60)
    check("the page offers it, and it is off", props["slow"] == 0, props)
    advance(3000)
    check("as long as it is off, no speed is read", not Drive.looked, Drive.looked)
    if on:
        emit("slowAsked()")
        check("the driver turns it on", props["slow"] == 1 and os.path.exists(real(HOME + "data\\slow-camera")), props)
        advance(1000)


def slow_asks(what, count=1, did=PRESSED):
    check(what, [n for _, n in Drive.asked] == [ASK_CAMERA] * count and Menu.did == did * count, (Drive.asked, Menu.did))
    Drive.asked.clear()
    Menu.did.clear()


def slow_opens(kmh=22):
    Drive.at(60)
    advance(1000)
    Drive.at(kmh)
    at = now
    check("the camera opens over CarPlay at %s km/h" % kmh, until(camera_holds, 3000), (Drive.asked, Menu.did, props))
    check("a good second after the car is slow", 1000 <= Drive.asked[0][0] - at <= 1500, (at, Drive.asked))
    slow_asks("the menu presses its own camera button once")
    looks = len(Drive.looked)
    advance(5000)
    check("and it stays, and no speed is read meanwhile", camera_holds() and len(Drive.looked) == looks, props)
    Car.menu(6)
    check("CarPlay is back after it, on the full screen", until(lambda: now_is("live", "pictureHeight") == (2, 856), 8000), props)
    advance(3000)
    slow_asks("still slow: it does not open again", 0)


def slow():
    slow_there()
    slow_opens()
    slow_opens(3)
    for kmh in (24.9, 25, 22.001):
        Drive.at(60)
        advance(1000)
        Drive.at(kmh)
        advance(5000)
        slow_asks("%s km/h is not slow yet" % kmh, 0)
    looks = len(Drive.looked)
    advance(10000)
    check("the speed is read four times a second", 30 <= len(Drive.looked) - looks <= 41, len(Drive.looked) - looks)
    emit("slowAsked()")
    check("the driver turns it off", props["slow"] == 0 and not os.path.exists(real(HOME + "data\\slow-camera")), props)
    Drive.looked.clear()
    Drive.at(60)
    advance(1000)
    Drive.at(10)
    advance(5000)
    slow_asks("then it opens no more", 0)
    check("and no speed is read", not Drive.looked, Drive.looked)


def slow_off():
    slow_there(False)
    Drive.at(10)
    advance(5000)
    slow_asks("whoever does not turn it on gets nothing of it", 0)
    check("also no look at the car's menu", not Drive.looked and props["live"] == 2 and pinch_tap(), (Drive.looked, props))


def slow_car_first():
    slow_there()
    Drive.reopens = True
    Drive.at(60)
    advance(1000)
    Drive.at(20)
    camera_comes()
    check("the car opens its camera itself", Menu.did == ["opens it itself"] and not Drive.asked, (Menu.did, Drive.asked))
    Menu.did.clear()
    advance(5000)
    slow_asks("the app asks for no second one", 0)
    Drive.reopens = False
    slow_opens()


def slow_not():
    slow_there()
    Drive.at(20)
    advance(600)
    Drive.at(23)
    advance(3000)
    slow_asks("slow for a moment only: it stays closed", 0)
    Drive.at(30)
    for gear in (Drive.N, Drive.R, 0):
        Drive.at(10, gear)
        advance(3000)
        slow_asks("not in a forward gear: it stays closed", 0)
    emit("slowAsked()")
    advance(500)
    emit("slowAsked()")
    Drive.at(10)
    advance(3000)
    slow_asks("turned on while slow: it waits for the next time", 0)
    Drive.at(-0.001)
    advance(3000)
    Drive.at(10)
    advance(3000)
    slow_asks("no speed is known for a while: that is not fast", 0)
    for limits, kind, what in (((22000, 25000), 0x28337F0, "something else stands where the speed should be"), ((0, 0), 0x28337EC, "no limits are known"),
                               ((25000, 22000), 0x28337EC, "the limits make no sense")):
        Drive.at(60)
        Drive.kind = 0
        advance(1000)
        Drive.limits, Drive.kind = limits, kind
        advance(6000)
        Drive.looked.clear()
        advance(10000)
        check("%s: it looks again every five seconds only" % what, len(Drive.looked) <= 10, len(Drive.looked))
        Drive.at(10)
        advance(3000)
        slow_asks("and the camera stays closed", 0)
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)


def slow_nothing():
    Menu.opens = False
    slow_there()
    Drive.at(10)
    advance(20000)
    slow_asks("the camera does not come: it is asked for once, however long the car is slow")
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)


def slow_kept():
    slow_there()
    for killed in (False, True):
        Car.unplug()
        advance(3000)
        relaunch(killed=killed)
        place(4)
        Car.connect()
        live()
        advance(3000)
        check("the next start remembers it", props["slow"] == 1, props)
        slow_opens()
    emit("slowAsked()")
    relaunch()
    place(4)
    advance(5000)
    check("and also that it was turned off", props["slow"] == 0, props)


def slow_refused():
    slow_there(False)
    emit("slowAsked()")
    check("the choice cannot be kept: it stays off", props["slow"] == 0, props)


def slow_locked():
    slow_there()
    Drive.locked = True
    Drive.at(10)
    advance(4000)
    slow_asks("the car holds its queue: nothing is written", 0)
    check("no wait is long", Drive.refused and all(ms <= 20 for _, ms in Drive.refused), Drive.refused)
    check("and CarPlay plays on", props["live"] == 2 and pinch_tap(), props)
    Drive.locked = False
    check("then the camera opens", until(camera_holds, 3000), (Drive.asked, props))
    slow_asks("once")


def slow_full():
    slow_there()
    w32(Drive.QUEUE + 8, 0x40000 - 56, 0, 1)
    was = bytes(uc.mem_read(Drive.QUEUE, 0x40020))
    Drive.at(10)
    advance(4000)
    check("no room in the car's queue: not a byte of it changes", bytes(uc.mem_read(Drive.QUEUE, 0x40020)) == was)
    other = [3, 0x610043, 0x72, 5, 0x74006F, 0x650068, 0x72, 0, 1, 7]
    w32(Drive.QUEUE + 20, *other)
    w32(Drive.QUEUE + 8, 4 * len(other), 0, 1)
    check("behind an event of the car there is: the camera opens", until(camera_holds, 3000), (Drive.asked, props))
    slow_asks("once")


def slow_late():
    Drive.there = False
    slow_there()
    Drive.at(10)
    advance(3000)
    slow_asks("the car's camera service is not up yet: nothing opens", 0)
    Drive.there = True
    advance(6000)
    slow_asks("nor when it comes while the car is slow", 0)
    slow_opens()


def slow_covered():
    slow_there()
    Car.menu(1)
    advance(1000)
    Drive.at(10)
    looks = len(Drive.looked)
    advance(3000)
    check("a call is over CarPlay: no speed is read", len(Drive.looked) == looks and props["covered"] == 1, props)
    Car.menu(6)
    check("CarPlay is back", until(lambda: now_is("live", "pictureHeight") == (2, 856), 8000), props)
    advance(3000)
    slow_asks("and the camera does not open late", 0)
    slow_opens()


def slow_menu_ends():
    slow_there()
    advance(11000)
    Menu.ends()
    Menu.starts()
    advance(1000)
    looks = len(Drive.looked)
    Drive.at(10)
    advance(4000)
    check("the menu is away: nothing is read and nothing is asked", len(Drive.looked) == looks and not Drive.asked, (Drive.looked[looks:], Drive.asked))
    Drive.at(60)
    running.append("HMIManager.exe")
    check("the next one is led", until(Menu.led, 11000))
    advance(6000)
    slow_opens()


def slow_closing():
    slow_there()
    Drive.at(10)
    advance(1000)
    host_quit()
    advance(4000)
    check("the app ends as the car slows down: nothing is left behind", exit_state.get("rc") == 0 and not Menu.led() and Drive.LOCK not in held, exit_state)
    check("and the car's queue is empty", u32(Drive.QUEUE + 8) == 0 and len(Drive.asked) < 2, Drive.asked)


def menu_2021_slow():
    icon_there()
    Drive.at(60)
    check("another menu: the page does not offer it", props["slow"] == -1, props)
    emit("slowAsked()")
    advance(1000)
    Drive.at(10)
    advance(3000)
    check("and no speed is read", props["slow"] == -1 and not Drive.looked and not Drive.asked, (props, Drive.looked))


def menu_ends():
    icon_there()
    advance(11000)
    mark = real(HOME + "data\\menu.try")
    check("after ten seconds the menu runs well with it", Menu.led() and not os.path.exists(mark))
    Menu.ends()
    Menu.starts()
    advance(20000)
    check("the menu ends: CarPlay plays on", props["live"] == 2 and Menu.rooms == 1, props)
    running.append("HMIManager.exe")
    advance(6000)
    check("the next one is led too", Menu.led() and Menu.rooms == 2, Menu.written)
    check("and nothing of the last one is held", Menu.ENDED not in files.values())
    icon_opens()
    Menu.ends()
    advance(1000)
    host_quit()
    advance(4000)
    check("the app ends while the menu is away", exit_state.get("rc") == 0, exit_state)


def menu_breaks():
    icon_there()
    for n in range(1, 4):
        check("the menu is led", until(Menu.led, 11000) and Menu.rooms == n, Menu.rooms)
        advance(3000)
        Menu.ends()
        Menu.starts()
        running.append("HMIManager.exe")
    advance(60000)
    check("three times it ended soon after: it is left alone", not Menu.led() and Menu.rooms == 3, Menu.rooms)
    relaunch()
    place(4)
    advance(60000)
    check("also after the next start", not Menu.led() and Menu.rooms == 3, Menu.rooms)
    Menu.camera_says(1)
    check("and reverse gear opens the camera", Menu.did == ["opens it itself"], Menu.did)
    mark = Path(real(HOME + "data\\menu.try"))
    was = mark.read_bytes()
    check("the count is of this version", was[:1] == b"3" and len(was) > 5, was)
    mark.write_bytes(was[:1] + was[1:-1].swapcase().translate(bytes.maketrans(b"0123456789", b"1234567890")) + was[-1:])
    relaunch()
    place(4)
    check("another version tries again", until(Menu.led, 3000) and mark.read_bytes()[:1] == b"1", mark.read_bytes())


def menu_late():
    running.remove("HMIManager.exe")
    icon_there()
    advance(20000)
    check("the menu is not there yet", not Menu.written)
    running.append("HMIManager.exe")
    advance(6000)
    icon_opens()


def menu_starting():
    icon_there()
    advance(11000)
    Menu.ends()
    w32(Menu.NUMBER, Menu.UNBOUND)
    advance(7000)
    running.append("HMIManager.exe")
    check("the next menu is seen while it still starts", until(lambda: "HMIManager.exe" in files.values(), 6000) and Menu.rooms == 1)
    advance(300)
    Menu.starts()
    check("a second look leads it", until(Menu.led, 11000) and Menu.rooms == 2, Menu.written)
    icon_opens()
    advance(5000)
    check("and it runs well with it", not os.path.exists(real(HOME + "data\\menu.try")))


def menu_closing():
    Library.begin()
    Menu.slot = Menu.UNBOUND
    for early in (10, 5, 2):
        looks = Menu.looks
        if early == 10:
            start()
        else:
            Menu.starts()
            relaunch()
        place(4)
        check("the menu still starts", until(lambda: Menu.looks > looks, 3000) and not Menu.written)
        advance(Menu.looked_at + 10000 - early - now)
        w32(Menu.NUMBER, Menu.CARS)
        host_quit()
        advance(4000)
        check("the app ends %d ms before the second look: the menu is its own" % early, exit_state.get("rc") == 0 and not Menu.led(), (exit_state, Menu.written))


def leftover(version, killed):
    block, data = Library.ROOM, bytearray(zlib.decompress((Path(__file__).parent / ("inside-%s.z" % version)).read_bytes()))
    if version >= "1.5.0":
        thunk, does, switches, on = 596, 676, 12, (killed, killed, 0, killed)
        calls = ("CreateThread", "WaitForSingleObject", "CloseHandle", "GetTickCount", "ReadProcessMemory",
                 "accept", "recv", "closesocket", "ioctlsocket", "select")
        if version == "1.7.1":
            does, calls = 708, calls[:5] + ("WriteProcessMemory", "Sleep", "CreateMutexW", "GetLastError") + calls[5:]
    else:
        thunk, does, switches, on = 468, 596, 872, (killed and version == "1.4.0", 0, killed, killed)
        calls = ("CreateThread", "WaitForSingleObject", "CloseHandle", "accept", "recv", "closesocket",
                 "ioctlsocket", "select", "GetTickCount", "Sleep", "ReadProcessMemory")
        struct.pack_into("<I", data, 880, 1)
    for i, name in enumerate(calls):
        struct.pack_into("<I", data, does + 4 * i, stub(name))
    uc.mem_write(block, bytes(data))
    Library.room_at += 0x190000
    w32(Library.SERVER + 0x1C, block + thunk)
    w32(Library.SERVER + 0x24, block + thunk + 16)
    Library.connect()
    w32(block + switches, *on, 10, 56, 748, 856, (32767 << 16) // 748, (32767 << 16) // 856)
    if version == "1.3.0":
        mail = block + len(data) - 64
        assert u32(mail) == 0x50494E43
        w32(mail + 4, int(killed), 7, 7, 1, 0)
        uc.mem_write(mail + 32, struct.pack("<BBHHBBHH", 0, 1, 9000, 9000, 1, 1, 20000, 20000))
    Library.finger(1, 100, 100)
    check("the block is %s's own" % version, len(Library.reports[0]) == 12 and
          Library.heard()[0][0] == ((1, 205, 132) if killed and version == "1.3.0" else (1, 100, 100)), Library.heard())


def pinch_update():
    Library.begin()
    version = STORY[13:18].replace("_", ".")
    start(before=lambda: (leftover(version, not STORY.endswith("_ended")), Car.connect()), wait_ms=900)
    place(4)
    advance(300)
    live((10, 244, 748, 480))
    advance(300)
    check("nothing of it is sent any more", pinch_tap(), Library.heard())
    got = gesture([(300 - 3 * i, 400) for i in range(50)], [(400 + 3 * i, 420 + i) for i in range(46)])
    check("this iPhone has its first finger", len(got) == 50 and both_up(got) and not any(r[1][0] for r in got), got[-3:])
    Library.listens = False
    Car.unplug()
    advance(1200)
    Library.server()
    advance(300)
    check("the next one hears of two fingers and of the icon", hid_fields(library_phone()) == [ONE_FINGER, ONE_FINGER] and "oemIcons" in Library.told)
    check("and they arrive", len(gesture(*APART)) == 50 and not stale() and pinch_tap(), stale()[:3])


pinch_update_1_3_0 = pinch_update_1_4_0 = pinch_update
pinch_update_1_5_0_ended = pinch_update_1_5_1 = pinch_update_1_5_1_ended = pinch_update
pinch_update_1_7_1 = pinch_update_1_7_1_ended = pinch_update


def map_update():
    def before():
        leftover(STORY[11:].replace("_", "."), True)
        Map.on = False
        Car.connect()
        Map.on = True
    start(before=before, wait_ms=900)
    place(4)
    live((10, 244, 748, 480))
    advance(5000)
    check("its map still streams into the old block, and the car's own stays on the driver display",
          Library.given > 60 and not Cluster.flips and Library.rooms == 1, (Library.given, len(Cluster.flips), Library.rooms))
    check("CarPlay plays and takes a touch", props["live"] == 2 and pinch_tap(), props)
    if STORY != "map_update_1_4_0":
        check("the old block opens no other one", "streams" not in Library.setup(Library.STREAMS))
    Car.unplug()
    advance(1500)
    Car.connect()
    check("the next iPhone brings its map", Map.offered() and map_shown(8000), (Library.told, props))
    Map.check_image()
    check("from the new block, and it hears of two fingers", u32(Map.word("came")) == 1 and
          hid_fields(Library.told["screen"]) == [ONE_FINGER, ONE_FINGER])


map_update_1_4_0 = map_update_1_5_0 = map_update_1_5_1 = map_update_1_7_1 = map_update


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
        press(command)
        advance(delay)
        Car.touch(7, (300, 400), (300, 400))
        advance(600)
        delivered(7)

    for age, delay in ((22, 3), (22, 5), (22, 8), (10, 3), (6, 3)):
        Car.touch(9, (319, 400), (319, 400))
        advance(age)
        press(point)
        advance(delay)
        Car.touch(7, (300, 400), (300, 400))
        advance(500)
        delivered(7)

    Car.touch(9, (301, 400), (301, 400))
    advance(6)
    press(point)
    advance(3)
    Car.touch(7, (300, 400), (300, 400))
    advance(500)
    delivered(7)

    Car.touch(7, (300, 400), (300, 400))
    advance(22)
    press((310 << 16) | 344)
    advance(16)
    delivered(7)

    for offset, delay in ((19, 1), (3, 5), (-8, 8)):
        Car.touch(3, (300, 400), (300, 400))
        advance(22)
        press(point)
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
            press(point)
        else:
            advance(22)
            press(point)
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
        press(point)
        advance(500)
        delivered(3)

    Car.touch(3, (300, 400), (300, 400))
    advance(10)
    Car.touch(4, (319, 400), (319, 400))
    advance(10)
    Car.touch(4, (550, 590), (550, 590))
    advance(10)
    press(point)
    advance(500)
    delivered(3)

    Car.touch(5, (300, 400), (300, 400))
    advance(11)
    Car.touch(5, (550, 590), (550, 590))
    advance(11)
    press(point)
    advance(500)
    check("reused finger cannot replay an unrelated tap", not Car.fingers and not Car.touches,
          (Car.fingers, Car.touches))

    press(point)
    Car.touch(1, *[(300, 400)] * 4)
    advance(2)
    check("a matching down is forwarded immediately", Car.fingers == [1], Car.fingers)
    advance(25)
    press((391 << 16) | 344)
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
    press(point)
    advance(12)
    Car.touch(6, (300, 400), (300, 400))
    advance(500)
    delivered(6)

    Car.touch(2, (300, 400), (300, 400))
    advance(25)
    press(point)
    advance(8)
    check("a completed tap waits for late samples", not Car.fingers and not Car.touches,
          (Car.fingers, Car.touches))
    advance(4)
    delivered(2)
    press(point)
    advance(3)
    Car.touch(2, (300, 400), (300, 400))
    advance(30)
    delivered(2)

    now += 65536 - (int(now) & 0xffff) - 100
    Car.touch(4, (300, 400), (300, 400))
    advance(102)
    press(point)
    advance(3)
    Car.touch(6, (300, 400), (300, 400))
    advance(50)
    delivered(6)

    now += 65536 - (int(now) & 0xffff) - 2
    Car.touch(3, (300, 400), (300, 400))
    advance(3)
    press(point)
    advance(40)
    delivered(3)

    now += 65536 - (int(now) & 0xffff) - 5
    Car.touch(3, (300, 400), (300, 400))
    advance(15)
    press(point)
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
    press((291 << 16) | 344)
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
            press((291 << 16) | 344)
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
        press((291 << 16) | 344)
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
            press((291 << 16) | 344)
        advance(500)
        check(f"an evicted down blocks the swipe suffix with told={told}, drain={drain}",
              not Car.fingers and not Car.touches, (Car.fingers, Car.touches))
        if drain:
            check("an independent tap drains the queued release", tap() and Car.fingers == [1], Car.fingers)
            Car.fingers.clear()
            Car.touches.clear()
        Car.touch(6, (300, 400), (300, 400))
        advance(3)
        press((291 << 16) | 344)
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
    press((291 << 16) | 344)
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
    press()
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
        press()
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
    press()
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
    check("nothing but the sizes is written while hidden, even while connecting", not apart())
    place(4)
    advance(500)
    Car.connect()
    live()
    check("the first iPhone after full view has the full size", Car.size == (748, 856) and now_is("car", "size") == (2, 2), (Car.size, props))


def early_bar():
    how = 2
    first = STORY == "early_adapter"
    start(before=Car.connect if first else lambda: Car.put(Car.STATUS, 0 if STORY == "early_camera" else 6), initial_state=how, wait_ms=3000)
    if first:
        check("an iPhone that was there before the app has the car's size", Car.size == Car.UNIT[:2] and sizes_right() and
              now_is("car", "size") == (2, 1), props)
        Car.unplug(2 if STORY == "early_adapter" else 1)
        advance(700)
    check("the full size waits for the next iPhone while the app is not open", sizes_right() and not apart() and not Car.says, Car.written)
    if STORY == "early_rival":
        running.append("Lysview.exe")
        check("another CarPlay app finds the car's sizes", until(lambda: props["car"] == -3, 3000) and
              picture_size() == Car.UNIT, props)
        running.remove("Lysview.exe")
        check("and once it has gone they are ours again", until(lambda: picture_size() == Car.OURS, 3000), props)
    requests.clear()
    Car.connect()
    advance(900)
    check("the iPhone has the full height", Car.size == Car.OURS[:2] and now_is("car", "size") == (2, 2), props)
    if STORY == "early_camera":
        Car.menu(6)
        advance(600)
    if STORY == "early_adapter":
        advance(300)
        Car.phone_takes()
        place(7)
        Car.said(3)
        check("the car's own page would be black, so the app asks for the screen", until(lambda: requests, 1500), props)
    place(4)
    comes_back("an early iPhone", 9000)
    host_quit()
    advance(3000)
    check("at the end the car has its own sizes again", exit_state.get("size") == Car.UNIT and exit_state.get("told") == Car.UNIT[:4], exit_state)


early_camera = early_adapter = early_rival = early_bar


def early_other():
    start(initial_state=2, wait_ms=3000)
    Car.connect()
    advance(900)
    place(7)
    Car.said(3)
    Car.phone_takes()
    advance(9000)
    check("the car's own page asks for the screen three times at most", len(requests) == 3, requests)
    Car.unplug()
    advance(1000)
    check("the sizes stay for the next one", sizes_right() and not props["requested"], props)


def early_init():
    seen = set()
    start(before=lambda: Car.put(Car.CLIENT_PTR, 0, 0), initial_state=2, wait_ms=100)
    for _ in range(100):
        advance(50)
        seen.add(props.get("car"))
    check("a DiPO.exe that is still starting is waited for", seen <= {None, 0} and not Car.written, (seen, props))
    Car.put(Car.CLIENT_PTR, Car.CLIENT, 1)
    advance(600)
    Car.connect()
    advance(900)
    check("its first iPhone has the full height", Car.size == Car.OURS[:2] and now_is("car", "size") == (2, 2), (Car.size, props))



def early_killed():
    start(initial_state=2, wait_ms=3000)
    relaunch(killed=True, initial_state=2, wait_ms=3000)
    check("an app that was ended from outside leaves its sizes", picture_size() == Car.OURS)
    host_quit()
    advance(3000)
    check("the next one gives them back at its end", exit_state.get("size") == Car.UNIT, exit_state)


def layout():
    global layout
    start(initial_state=3, wait_ms=600)
    press()
    advance(500)
    check("compact view never starts a session before full layout", not apart() and not Car.says)
    layout = (10, 56, 748, 480, 10, 56, 4)
    emit("notifyDidSetWidgetState()")
    press()
    advance(600)
    check("unexpected full-screen geometry is rejected", not apart() and not Car.says and not props["requested"])


def home_waiting():
    start()
    place(4)
    advance(800)
    check("waiting with the full size prepared", picture_size() == Car.OURS and props["requested"])
    requests.clear()
    place(3, 0)
    advance(700)
    check("Home keeps the full size for the next iPhone", sizes_right() and not props["requested"])
    Car.connect()
    advance(2500)
    check("a late phone gets it, and is not asked for its picture", Car.size == Car.OURS[:2] and not requests and not Car.says and not Car.asked_phone)
    place(4)
    comes_back("Home", 4000)


def blocked():
    start(initial_state=2)
    Car.menu(0)
    advance(500)
    place(4)
    advance(2500)
    check("no resize or screen request while the camera is active", not apart() and not Car.says and now_is("covered", "requested") == (1, 0), props)
    Car.menu(6)
    advance(600)
    check("size prepared when the camera is done", picture_size() == Car.OURS, props)


def badsize():
    start(initial_state=2)
    Car.put(Car.CLIENT + 0x160, 999, 888)
    place(4)
    advance(700)
    check("unrecognized dimensions are left alone", props["car"] == -1 and not apart() and not Car.says, props)


noivi = noqml = nogl = nocommand = start


def other():
    Library.begin()
    start()
    place(4)
    advance(300)
    Car.connect()
    press()
    advance(3000)
    check("another DiPO.exe is not touched and never asks full screen", now_is("car", "size", "live") == (-2, 0, 0) and not Car.written and not Car.says and not requests, (props, Car.written, requests))
    check("nor is anything put into its library", not Library.rooms and u32(Library.SERVER + 0x1C) == Library.LIB + Library.at["copy"])
    check("nor into the car's menu", not Menu.looks and not Menu.led(), Menu.looks)


def closed():
    start()
    place(4)
    press()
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
          sizes_right() and not Car.stream, props)
    place(4)
    check("reopening after delayed Home release starts CarPlay immediately",
          until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


def restore_tile():
    connected()
    live()
    Car.blocked_write = Car.THREAD + 0xF0
    place(3)
    advance(9000)
    check("a touch area that cannot be put back is tried again and again", now_is("car", "live") == (-1, -6), props)
    Car.blocked_write = None
    check("until it is back", until(lambda: now_is("car", "live") == (2, 0), 9000) and sizes_right() and
          struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480) and not requests, (requests, props))
    emit("fullScreenAsked()")
    place(4)
    comes_back("a restore that failed for a time", 5000)


def restore_camera():
    connected()
    live()
    Car.blocked_write = Car.THREAD + 0xF0
    place(3)
    advance(3000)
    Car.menu(0)
    advance(1000)
    writes = len(Car.written)
    advance(20000)
    check("nothing is written during the camera while a touch area waits to be put back", len(Car.written) == writes and
          now_is("live", "covered") == (-6, 1), (Car.written[writes:], props))
    Car.blocked_write = None
    check("it is put back all the same", until(lambda: props["live"] == 0, 5000) and
          struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0) == (10, 424, 748, 480), props)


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


def renderloop():
    start(before=Car.connect, initial_state=4)
    check("Qt gets its render loop before the view is made",
          render_loops == [None], render_loops)
    check("CarPlay starts either way", until(lambda: props["live"] == 2 and "at" in drawn, 5000), props)


renderloop_absent = renderloop


def guardaud():
    connected()
    w32(Car.DATA + 4, Car.RING - 28, Car.RING - 28)
    live()
    advance(500)
    n = len(Decoder.given)
    check("full-height video with a wrapped SPS bypasses the native reader and reaches OMX intact",
          Car.played == Car.lost == 0 and n > 25 and Decoder.given == Car.sent[:n],
          (Car.played, Car.lost, n))


guardedge = guardaud


def guardspslimit():
    guardaud()
    delays = sorted(t - sent for t, sent in zip(Decoder.submitted_at, Car.sent_at))
    check("SPS-first AVCC beyond the sparse header limit reaches OMX in the producer tick",
          len(delays) > 25 and delays[len(delays) * 95 // 100] == 0, delays)


def guardnulshort():
    connected()
    check("a one-byte zero AVCC unit preserves native playback",
          until(lambda: Car.played > 25, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))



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
    w32(Car.DATA + 4, Car.RING - 380, Car.RING - 380)
    check("exact AVCC framing without an AVCC SPS preserves native playback",
          until(lambda: Car.played > 25, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))


guardtailwrap = guard363


def guardbadannex():
    connected()
    check("a forbidden Annex B IDR header preserves the native reader",
          until(lambda: Car.played > 0, 3000) and not Decoder.given, (Car.played, len(Decoder.given)))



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


def glhome():
    connected()
    live()
    advance(500)
    for lost in (False, True):
        gl_calls.clear()
        Car.menu(0)
        advance(600)
        place(2 if lost else 3)
        advance(1200)
        before = drawn["n"]
        Car.menu(3)
        check("camera release requests full screen", until(lambda: requests, 1800))
        requests.clear()
        place(4)
        check("video resumes after hide", until(lambda: drawn["n"] > before, 5000), props)
        check_pipeline(lost)
        advance(500)


glcamera = glhome


def glwarmup():
    start()
    check("tile skips playback shaders", "glLinkProgram" not in gl_calls)
    gl_calls.clear()
    Direct.link_error = {"glwarmup_loss": 0x0507, "glwarmup_retry": 0x0502}.get(STORY, 0)
    place(4)
    advance(600)
    check("fullscreen prepares the program without touching Qt bindings or video",
          gl_calls.count("glLinkProgram") == 1 and gl_calls.count("glDeleteShader") == 2
          and not any(n.startswith(("glBind", "glUse", "glUniform", "glDraw", "glViewport",
                                    "glEnable", "glDisable", "glActive", "glGen")) for n in gl_calls)
          and not Direct.images and not Direct.syncs and not Direct.direct_draws, gl_calls)
    if STORY == "glwarmup_loss":
        check("context loss stops GL immediately", gl_calls[-1] == "glGetError" and "glDeleteProgram" not in gl_calls)
        lose_context()
        emit("afterRendering()")
        check("the replacement context rebuilds the program", gl_calls.count("glLinkProgram") == 1)
    elif STORY == "glwarmup_retry":
        check("a failure releases the program without cancelling the request",
              gl_calls.count("glDeleteProgram") == 1 and props["requested"])
    gl_calls.clear()
    for _ in range(3):
        emit("afterRendering()")
    check("no repeated GL work while waiting for the phone", not gl_calls, gl_calls)
    Car.connect()
    live()
    check("first video reuses the prepared program or retries failed preparation",
          gl_calls.count("glLinkProgram") == int(STORY == "glwarmup_retry") and Direct.direct_draws > 0)


glwarmup_retry = glwarmup_loss = glwarmup


def glwarmup_full():
    start(initial_state=4)
    check("a direct fullscreen launch prepares the program before USB",
          props["requested"] and gl_calls.count("glLinkProgram") == 1
          and not Direct.images and not Direct.syncs, gl_calls)


def glwarmup_home():
    global layout
    start()
    gl_calls.clear()
    place(4)
    place(3, 0)
    advance(600)
    check("Home before the prompt renders skips preparation", not gl_calls and not props["requested"])
    layout = LAYOUTS[4]
    emit("notifyWillSetWidgetState()")
    emit("afterRendering()")
    check("a pending layout transition suppresses preparation", not gl_calls)
    emit("notifyDidSetWidgetState()")
    advance(600)
    check("a stable full view prepares the program", gl_calls.count("glLinkProgram") == 1)


def glfirstdraw():
    Direct.delay_render_until = now + 5000
    start()
    place(4)
    Car.connect()
    advance(1200)
    check("requested playback waits for Qt before taking over DiPO",
          props["requested"] and not apart() and not Car.says and sizes_right(), props)
    Direct.delay_render_until = 0
    Direct.gl_error = 0x507
    emit("afterRendering()")
    advance(600)
    check("a lost ES 3 context cannot authorize takeover", not apart() and not Car.says and props["requested"], props)
    emit("sceneGraphInvalidated()")
    emit("afterRendering()")
    live()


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
    Graphics.failed_query = 0x8919
    emit("afterRendering()")
    check("no Qt restoration on a lost context", Graphics.failed_query is None and
          not any(n in gl_calls for n in ("glDisable", "glBindSampler", "glBindTexture", "glViewport")))
    check("context loss before importing suspends GL without closing playback",
          gl_calls[-1:] == ["glGetError"] and not Direct.images
          and drawn["n"] == before and props["live"] == 2 and Car.stream, (gl_calls, props))
    Car.fingers.clear()
    Car.touch(5, (200, 300), (200, 300))
    press()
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
    press()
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
    advance(1200)
    check("no takeover before the first render", not gl_calls and not apart() and not Car.says)
    Direct.delay_render_until = 0
    emit("afterRendering()")
    advance(500)
    check("ES 2 refuses playback before touching factory CarPlay",
          now_is("car", "requested") == (-1, 0) and not apart() and not Car.says and not Direct.images, props)
    check("ES 2 never enters an ES 3 probe or a fallback renderer", set(gl_calls) <= {"glGetString", "glGetError"}, gl_calls)


def popupshort():
    connected()
    live()
    advance(1200)
    check("independent map is active before popup", until(Cluster.active, 2000), Cluster.regs)
    Car.menu(5)
    check("popup pauses the center without DiPO calls",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3, 600)
          and Car.says == [3], (props, Car.says))
    before_writes = len(Car.written)
    before_drawn = drawn["n"]
    before_cluster = len(Cluster.flips)
    before_fingers = len(Car.fingers)
    before_updates = updates
    before_given = len(Decoder.given)
    advance(200)
    emit("afterRendering()")
    Car.touch(5, (200, 300), (200, 300))
    advance(3)
    press()
    advance(100)
    check("short popup keeps decoding cheaply with zero draws, copies, touches, or DiPO writes, and the map",
          len(Decoder.given) > before_given + 10 and Direct.memcpy_after_direct == 0 and
          updates == before_updates and drawn["n"] == before_drawn and
          len(Cluster.flips) >= before_cluster + 4 and Cluster.active() and
          len(Car.fingers) == before_fingers and len(Car.written) == before_writes and
          now_is("live", "covered", "pictureHeight") == (3, 1, 0),
          (len(Decoder.given) - before_given, Direct.memcpy_after_direct, updates - before_updates,
           drawn["n"] - before_drawn, len(Cluster.flips) - before_cluster,
           len(Car.fingers) - before_fingers, Car.written[before_writes:], props))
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
    check("touch and independent map recover immediately after short popup",
          tap() and until(Cluster.active, 1500), (Car.touches, Cluster.regs))
    place(3)
    advance(1200)
    check("Home after a message leads to the normal launcher and keeps the sizes",
          now_is("requested", "live") == (0, 0) and sizes_right() and Decoder.freed == 1, props)


def popupwrap():
    connected()
    live()
    advance(1200)
    check("independent map is active before long popup", until(Cluster.active, 2000), Cluster.regs)
    Car.menu(5)
    check("popup enters covered state",
          until(lambda: props.get("covered") == 1 and props.get("live") == 3, 600), props)
    before_writes = len(Car.written)
    before_drawn = drawn["n"]
    before_cluster = len(Cluster.flips)
    before_fingers = len(Car.fingers)
    before_updates = updates
    before_given = len(Decoder.given)
    for _ in range(3):
        advance(2000)
        emit("afterRendering()")
        Car.touch(6, (250, 350), (250, 350))
        advance(3)
        press()
    advance(100)
    check("multi-wrap popup stays synced across ring wraps with zero copies, draws, touches, or DiPO writes, and the map",
          Car.lost == 0 and len(Decoder.given) > before_given + 300 and Direct.memcpy_after_direct == 0 and
          updates == before_updates and drawn["n"] == before_drawn and
          len(Cluster.flips) >= before_cluster + 85 and Cluster.active() and
          len(Car.fingers) == before_fingers and len(Car.written) == before_writes and Car.says == [3],
          (Car.lost, len(Decoder.given) - before_given, Direct.memcpy_after_direct, updates - before_updates,
           drawn["n"] - before_drawn, len(Cluster.flips) - before_cluster,
           len(Car.fingers) - before_fingers, Car.written[before_writes:], Car.says))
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
          Car.word() == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and not Car.stream and
          now_is("live", "covered") == (3, 1) and Car.says == [3] and not Car.wrote(before_writes),
          (Car.word(), Car.get(Car.SCREEN + 0x1C), Car.stream, props, Car.says, Car.written[before_writes:]))
    before = drawn["n"]
    Car.menu(3)
    check("return from popup-to-camera resumes cleanly",
          until(lambda: props["live"] == 2 and drawn["n"] > before, 2000) and Car.says == [3, 6, 3] and tap(),
          (props, Car.says, Car.touches))
    Car.menu(5)
    advance(400)
    Car.menu(0)
    advance(300)
    place(2)
    advance(1200)
    check("popup-to-camera displacement exits cleanly",
          now_is("live", "car", "requested") == (0, 2, 0) and Decoder.freed == 1 and
          sizes_right(), props)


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
    for i in range(100):
        unit = b"\x21" + bytes([i + 1]) * 600
        assert not Car.write(bytes(8), struct.pack(">I", len(unit)) + unit)
        Car.sent.append(b"\0\0\0\1" + unit)
    advance(700)
    check("decoder queue filled and unread records remain in ring during popup",
          len(Car.sent) > len(Decoder.given) + 131, (len(Car.sent), len(Decoder.given)))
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
direct_no_sampler = direct_no_finish = direct_no_destroy = start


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


def direct_draw_loss():
    connected()
    advance(6000)
    check("context loss in the first draw retains its output without further draws",
          Direct.direct_draws == 1 and Direct.images and Direct.textures and Direct.pending_gpu
          and not Decoder.freed and props["live"] == -6,
          (Direct.direct_draws, Direct.images, Direct.textures, Direct.pending_gpu, props))
    host_quit()
    advance(3000)
    check("unconfirmed GPU completion blocks reuse and reports failure",
          exit_state.get("rc") == 0 and not Decoder.freed, exit_state)


def direct_first_loss():
    start()
    Direct.gl_error = 0x0502
    place(4)
    advance(600)
    check("a prior GL error defers compilation to the first video frame",
          props["requested"] and "glLinkProgram" not in gl_calls)
    Car.connect()
    check("initial GL setup loses the context", until(lambda: Direct.context_losses, 3000))
    advance(300)
    check("the suspended draw leaves no GPU work or imported siblings",
          not Direct.images and not Direct.textures and not Direct.pending_gpu and not Direct.direct_draws
          and gl_calls[-1:] == ["glGetError"] and props["live"] == 2, gl_calls[-5:])
    lose_context()
    check("a replacement context renders direct video",
          until(lambda: Direct.direct_draws > 10, 1800) and "glVertexAttribPointer" not in gl_calls, props)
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
    draws = Direct.direct_draws
    lose_context()
    check("scene invalidation releases cached EGLImages with zero GLES calls", not Direct.images and not Direct.textures)
    check("the new context resumes direct video",
          until(lambda: Direct.direct_draws > draws + 10, 1000) and Direct.finishes == 0 and 0 < len(Direct.images) <= Decoder.ports[1][4],
          (Direct.finishes, len(Direct.images)))
    place(3)
    check("leaving after context recreation releases cached images and restores Qt's vertex layout",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.pending_gpu and not Direct.images and not Direct.textures
          and "glVertexAttribPointer" not in gl_calls, (Decoder.freed, Direct.images, Direct.textures))


def direct_no_preservation():
    connected_settling()
    advance(2000)
    check("rejected preservation closes playback cleanly without an unpreserved retry",
          Direct.rejected_imports == 1 and not Direct.direct_draws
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
    check("unconfirmed allocation shutdown is bounded", exit_state.get("rc") == 0 and not Decoder.freed, exit_state)


def direct_destroy_failure():
    connected()
    live()
    check("direct rendering starts with cached images before teardown", until(lambda: Direct.direct_draws > 10, 1500))
    place(3, 0)
    advance(4000)
    check("a failed EGLImage release retains OMX storage and stops playback",
          Direct.images and not Direct.textures and not Decoder.freed and props["live"] == -6, props)
    host_quit()
    advance(3000)
    check("failed release reaches main without hanging", exit_state.get("rc") == 0 and not Decoder.freed, exit_state)


def direct_teardown_host_error():
    connected()
    live()
    check("direct rendering starts before host-error teardown", until(lambda: Direct.direct_draws > 10, 1500))
    drawn["host_error"] = 0x0502
    place(3, 0)
    check("a pre-existing Qt GL error does not fail direct teardown",
          until(lambda: Decoder.freed == 1 and now_is("live", "stopping", "requested") == (0, 0, 0), 4000)
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu,
          (Decoder.freed, props, Direct.images, Direct.textures, Direct.syncs))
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
    check("retained hidden shutdown is bounded",
          exit_state.get("rc") == 0 and Decoder.freed == 0, exit_state)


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
    emit("frameSwapped()")
    emit("afterRendering()")
    Direct.withhold_swaps = 2
    advance(200)
    for _ in range(4):
        emit("afterRendering()")
    advance(1000)
    check("direct playback stays healthy after delayed swaps and redraws",
          Direct.direct_draws > before + 40 and not Direct.overwrite_errors
          and Direct.finishes == 0 and props["live"] == 2,
          (Direct.direct_draws, Direct.overwrite_errors, Direct.finishes, props))
    place(3)
    check("Home teardown after delayed swaps releases all images and fences cleanly",
          until(lambda: Decoder.freed == 1, 4000) and not Direct.images and not Direct.textures
          and not Direct.syncs and not Direct.pending_gpu and Direct.finishes == 1,
          (Decoder.freed, Direct.images, Direct.textures, Direct.syncs, Direct.finishes))
    host_quit()
    advance(3000)
    check_clean_exit()


def direct_waited_for():
    connected()
    live()
    advance(1000)
    before = Direct.direct_draws
    advance(3000)
    check("a driver that only says that the GPU is done while it is waited for does not stop the picture",
          Direct.direct_draws - before > 170 and not Decoder.freed and not Direct.overwrite_errors, (Direct.direct_draws - before, Decoder.freed))
    check("and a look at all eight waits for no longer than a picture takes", 0 < 8 * Direct.longest_wait <= 16000000, Direct.longest_wait)


def direct_first_sync_failure():
    connected_settling()
    advance(2000)
    check("eglCreateSyncKHR failing for the first picture drains once and closes cleanly",
          Direct.direct_draws == 1 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_wait_failure():
    connected_settling()
    advance(2000)
    check("eglClientWaitSyncKHR failing closes cleanly after the first picture",
          Direct.direct_draws == 1 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    symbols = (OUT / (EXE + ".map")).read_text()
    ready = int(re.search(r"\s+gl_ready\s+([0-9a-f]+)\s", symbols)[1], 16)
    check("and the picture counts as failed, as after every other GL fault", u32(ready) == 0xFFFFFFFF, u32(ready))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_destroy_sync_once():
    connected_settling()
    advance(2000)
    check("eglDestroySyncKHR failing once retries after glFinish and closes cleanly",
          0 < Direct.direct_draws <= 3 and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs and not Direct.pending_gpu
          and now_is("car", "requested", "live") == (-1, 0, 0) and Decoder.freed == 1,
          (Direct.direct_draws, Direct.finishes, Direct.images, Direct.textures, Direct.syncs, Decoder.freed, props))
    host_quit()
    advance(5000)
    check_clean_exit()


def direct_destroy_sync_stuck():
    connected()
    advance(3500)
    check("persistent eglDestroySyncKHR failure keeps the fatal release path and retains OMX storage",
          0 < Direct.direct_draws <= 3 and Direct.finishes >= 1
          and Direct.syncs and not Direct.textures and not Decoder.freed and props["live"] == -6,
          (Direct.direct_draws, Direct.finishes, Direct.syncs, Direct.textures, Decoder.freed, props))
    host_quit()
    advance(3000)
    check("stuck fence release reaches main without hanging", exit_state.get("rc") == 0 and not Decoder.freed, exit_state)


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
    place(3, 0)
    advance(260)
    check("delayed visible render keeps OMX storage alive instead of timing out early",
          Decoder.freed == 0 and Direct.images and Direct.textures and Direct.finishes == 0,
          (Decoder.freed, len(Direct.images), len(Direct.textures), Direct.finishes))
    check("once visible rendering resumes, render-thread release frees OMX cleanly",
          until(lambda: Decoder.freed == 1 and now_is("live", "stopping", "requested") == (0, 0, 0), 2000)
          and not Direct.images and not Direct.textures and not Direct.syncs and Direct.finishes == 1,
          (Decoder.freed, props, Direct.images, Direct.textures, Direct.syncs, Direct.finishes))
    live()
    check("second generation starts", until(lambda: Direct.direct_draws > 30, 1500))
    Direct.delay_render_until = now + 5000
    place(3, 0)
    check("stalled visible render past timeout retains OMX storage and reports failure",
          until(lambda: props["live"] == -6, 2000) and Decoder.freed == 1 and Direct.images and Direct.textures and props["live"] == -6,
          (Decoder.freed, len(Direct.images), len(Direct.textures), props))
    host_quit()
    advance(3000)
    check("stalled release exits boundedly",
          exit_state.get("rc") == 0 and Decoder.freed == 1, exit_state)


def direct_delayed_return():
    connected()
    live((10, 56, 748, 856))
    check("direct rendering starts", until(lambda: Direct.direct_draws > 10, 800))
    Direct.return_delay = 30000 if STORY == "direct_stuck_return" else 1200
    check("OMX output return is active", until(lambda: Direct.returning, 500))
    place(3, 0)
    advance(700)
    check("shutdown waits for the active return", Direct.returning in Decoder.buffers[1] and not Decoder.freed)
    if STORY == "direct_stuck_return":
        advance(8500)
        check("a missing return blocks retries without freeing the port",
              props["live"] == -6 and Direct.returning in Decoder.buffers[1] and not Decoder.freed, props)
        host_quit()
        advance(3000)
        check("failed drain reaches main", exit_state.get("rc") == 0 and not Decoder.freed, exit_state)
        return
    check("shutdown completes after return", until(lambda: Decoder.freed == 1, 2000) and not Direct.returning)
    live()
    check("the next generation renders", until(lambda: Direct.direct_draws > 50, 1800))


direct_stuck_return = direct_delayed_return


def direct():
    connected()
    live()
    advance(2500)
    data_files = lambda: set(os.listdir(real(HOME + "data")))
    check("direct zero-copy OMX EGLImage path activates and verifies pixels",
          Direct.direct_draws > 110 and Direct.memcpy_after_direct == 0,
          (Direct.direct_draws, Direct.memcpy_after_direct))
    check("direct buffers are imported once and retained without per-frame glFinish",
          0 < Direct.imports <= Decoder.ports[1][4] and Direct.destroys == 0 and Direct.finishes == 0
          and len(Direct.images) == len(Direct.textures) == Direct.imports,
          (Direct.imports, Decoder.ports[1][4], Direct.destroys, Direct.finishes, len(Direct.images), len(Direct.textures)))
    check("zero-copy writes no direct marker files",
          not ({"direct.good", "direct.try", "direct.try2", "direct.bad"} & data_files()), data_files())
    check("OMX never overwrites a direct buffer still on screen", not Direct.overwrite_errors, Direct.overwrite_errors)
    check("looking whether the GPU is done does not wait for it, in the registers that the car's compiler reads", Direct.longest_wait == 0, Direct.longest_wait)
    check("center OMX buffers stay independent of the cluster", Cluster.restored() and not Cluster.opened_dtd)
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
          Direct.direct_draws > 50 and not Direct.overwrite_errors, (Direct.direct_draws, Direct.overwrite_errors))
    Car.unplug()
    advance(1200)
    Car.connect()
    live((10, 56, 748, 856))
    before_draws = Direct.direct_draws
    advance(1500)
    check("reconnecting at 748x856 releases old EGLImages and re-activates direct mode",
          Direct.direct_draws > before_draws + 50 and not Direct.overwrite_errors,
          (Direct.direct_draws - before_draws, Direct.overwrite_errors))


def wrongplaces():
    leftover_plane()
    start()
    place(4)
    advance(600)
    check_unrepaired()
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
    check("nor is the car's menu touched", not Menu.looks and not Menu.led(), Menu.looks)
    refs = list(files.values()).count("coredll.dll")
    advance(9000)
    check("mutex retries keep the rival blocked without accumulating coredll references",
          props["car"] == -3 and "DiPO.exe" not in files.values() and not requests and
          list(files.values()).count("coredll.dll") == refs and owned_mutexes["CarPlayCoreOwner"] == 1, props)
    owned_mutexes["CarPlayCoreOwner"] = 0
    check("releasing rival mutex allows automatic attachment",
          until(lambda: props.get("car") == 1, 3500) and owned_mutexes.get("CarPlayCoreOwner", 0) == 1,
          (props, owned_mutexes))
    check("full view sets full size before iPhone connects", until(lambda: props.get("size") == 2, 1000), props)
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


def rival_asked():
    connected()
    live()
    symbols = (OUT / (EXE + ".map")).read_text()
    release, wanted = (int(re.search(r"\s+%s\s+([0-9a-f]+)\s+%s\.o" % n, symbols)[1], 16)
                       for n in (("dipo_release_owner", "dipo"), ("wanted", "carplay")))
    asks = []
    hook = uc.hook_add(UC_HOOK_CODE, lambda *_: asks.append(w32(wanted, 1)), begin=release, end=release + 1)
    uc.ctl_flush_tb()
    running.append("Lysview.exe")
    until(lambda: props["car"] == -3, 5000)
    uc.hook_del(hook)
    uc.ctl_flush_tb()
    advance(1000)
    check("a request that comes while a rival takes over does not stay", asks and now_is("car", "requested") == (-3, 0), props)


def rival_activation():
    start(initial_state=2)
    check("attached before rival starts", props["car"] == 1 and not apart(), props)
    running.append("Lysview.exe")
    place(4)
    advance(500)
    check("activation rechecks for a rival before resizing",
          now_is("car", "size", "live", "requested") == (-3, 0, 0, 0) and not apart() and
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
    restoring = STORY == "rival_stop_read"

    def miss(address):
        if restoring and Car.says != [3, 6]:
            return
        if address != (Car.TOLD + 0x10 if restoring else Car.CLIENT_PTR):
            return
        Car.on_read = None
        Car.blocked_read, Car.failed_reads = address, 1
        if STORY == "rival_changed_pid":
            Car.ends()
            Car.starts()
        elif STORY == "rival_changed_input":
            Car.put(Car.INPUT_PTR, Car.INPUT + 0x400)

    before = len(Car.written)
    Car.on_read = miss
    running.append("Lysview.exe")
    if STORY == "rival_stop_read":
        place(3, 0)
    if STORY in ("rival_changed_pid", "rival_changed_input"):
        advance(1000)
        check("a changed process or input still prevents rollback through stale state", not props["requested"] and
              not Car.on_read and not Car.failed_reads and Car.says == [3], (props, Car.written[before:]))
        if STORY == "rival_changed_pid":
            check("a changed process is not written to", len(Car.written) == before, Car.written[before:])
        else:
            leaves(Car.INPUT, before)
        check("then the rival gets the display", until(lambda: props["car"] == -3, 9000) and
              owned_mutexes["CarPlayCoreOwner"] == 0, (props, owned_mutexes))
        return
    check("a verified retry yields promptly after a missed read",
          until(lambda: props["car"] == -3, 3100 if restoring else 1100) and
          not Car.on_read and not Car.failed_reads and now_is("size", "live", "requested") == (0, 0, 0) and
          sizes_right() and not Car.stream and
          owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says, owned_mutexes))
    writes = len(Car.written)
    advance(2300)
    check("the rival keeps control through another discovery interval",
          props["car"] == -3 and len(Car.written) == writes and Car.says == [3, 6] and
          owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says))
    running.remove("Lysview.exe")
    if STORY == "rival_stop_read":
        advance(9000)
        check("CarPlay stays off as the driver left it", props["car"] == 2 and not props["requested"] and Car.says == [3, 6], props)
    else:
        comes_back("the rival has gone", 9000)


rival_stop_read = rival_changed_pid = rival_changed_input = rival_poll_read


def loss_drain():
    connected()
    live()
    Decoder.transition_delay = 4000 if STORY == "loss_drain_failed" else 1500
    place(3, 0)
    check("display restoration precedes decoder shutdown",
          until(lambda: props["stopping"] and sizes_right() and not Car.stream, 1000)
          and not Decoder.freed and not owner_handoffs, props)
    Car.ends()
    advance(500)
    check("loss during decoder shutdown keeps the lease", not Decoder.freed and not owner_handoffs, props)
    if STORY == "loss_drain_failed":
        advance(5000)
        check("failed decoder shutdown preserves ownership after loss",
              now_is("car", "live", "stopping") == (0, -6, 0) and not owner_handoffs and
              owned_mutexes["CarPlayCoreOwner"] == 1, (props, owned_mutexes))
        return
    advance(2750)
    check("successful drain releases ownership without reopening stale IPC",
          Decoder.freed == 1 and now_is("car", "size", "live", "stopping") == (0, 0, 0, 0) and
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
    frames = drawn["n"]
    advance(600)
    check("the phone can take ownership without OnlyCarPlay reclaiming or drawing",
          len(Car.asked_menu) == 1 and props["car"] == -3 and drawn["n"] == frames and
          (Car.SCREEN + 0x1C, 4) not in Car.written[before:], (props, Car.written[before:]))


def rival_idle_camera():
    start(initial_state=2)
    check("attached before playback", props["car"] == 1 and not apart(), props)
    running.append("Lysview.exe")
    check("idle handoff releases the lease",
          until(lambda: props["car"] == -3, 3000) and owned_mutexes["CarPlayCoreOwner"] == 0, props)
    baseline = len(activations)
    Car.menu(0)
    advance(300)
    place(3)
    advance(400)
    check("a camera starting after handoff blocks tile activation",
          props["covered"] and len(activations) == baseline and not apart(), props)
    Car.menu(6)
    check("the idle observer tracks camera dismissal without writes",
          until(lambda: not props["covered"], 700) and props["car"] == -3 and not apart(), props)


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
    Car.ends()
    advance(300)
    running.remove("Lysview.exe")
    Car.starts()
    if used:
        comes_back("a replacement process after the rival has gone", 9000, plug=True)
    else:
        check("an idle observer reconnects to the replacement without writing",
              until(lambda: props["car"] == 1 and not props["covered"], 3500) and old not in files and
              "DiPO.exe" in files.values() and owned_mutexes["CarPlayCoreOwner"] == 1 and not apart(), props)


rival_used_restart = rival_idle_restart


def rival_cluster():
    connected()
    live()
    check("driver display map is active", until(Cluster.active, 1000), Cluster.regs)
    Cluster.restore_failures = {"rival_cluster_stuck": 1000}.get(STORY, 0)
    running.append("Lysview.exe")
    if STORY == "rival_cluster_stuck":
        advance(12000)
        check("failed map cleanup ends the drain and retains ownership",
              now_is("car", "live", "stopping") == (-1, -6, 0) and
              not owner_handoffs and owned_mutexes["CarPlayCoreOwner"] == 1, (props, owner_handoffs))
    else:
        check("handoff waits for both driver display registers and both surface releases",
              until(lambda: props["car"] == -3, 3500) and owner_handoffs == [(Cluster.CARS, set())],
              (props, owner_handoffs))


rival_cluster_stuck = rival_cluster


def rival_restore():
    connected()
    live()
    Car.blocked_write = Car.TOLD + 0x18
    running.append("Lysview.exe")
    advance(4000)
    check("a failed restore retains ownership", now_is("car", "live") == (-1, -6) and
          owned_mutexes["CarPlayCoreOwner"] == 1, (props, owned_mutexes))
    Car.blocked_write = None
    check("until what was written is back", until(lambda: props["car"] == -3, 9000) and picture_size() == Car.UNIT and
          told() == Car.UNIT[:4] and owned_mutexes["CarPlayCoreOwner"] == 0, (props, owned_mutexes))
    running.remove("Lysview.exe")
    comes_back("the rival has gone", 9000)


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
    check("full view sets full size before iPhone connects", until(lambda: props.get("size") == 2, 1000), props)
    Car.connect()
    live()
    check("CarPlay runs cleanly after rival process exits", tap())


def connecting3():
    connected()
    advance(1200)
    check("OnlyCarPlay waits while iPhone is still connecting (session 3) without calling DiPO",
          Car.get(0xD0390) == 3 and props.get("live") == 1 and not Car.says, (props, Car.says))
    check("CarPlay starts cleanly once session reaches 4",
          until(lambda: props.get("live") == 2 and "at" in drawn, 5000) and not Car.asked_menu,
          (props, Car.asked_menu))


def wordstale():
    connected_settling()
    advance(1600)
    check("a completed handshake keeps its first word and starts promptly",
          Car.get(Car.INPUT + 0x40) == 0 and (Car.INPUT + 0x40, 4) not in Car.written and props["live"] == 2,
          (Car.get(Car.INPUT + 0x40), props))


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
        elif STORY == "wordhome":
            place(3, 0)
            advance(600)
            check("Home preserves the word", not props["requested"] and Car.get(addr) == 2, props)
        else:
            advance(4000)
            check("the full stage four wait is respected", not Car.says, Car.says)
    if STORY != "wordhome":
        check("startup proceeds promptly after the wait", until(lambda: props["live"] == 2, 1300), props)
    if STORY == "wordnonzero":
        check("the new nonzero phone word is preserved", Car.get(addr) == 1, Car.get(addr))
    check("default startup never writes the ownership word",
          all(not (a <= addr < a + size) for a, size in Car.written), Car.written)


wordnonzero = wordunchanged = wordhome = wordzero


def wordupdate():
    connected()
    addr = Car.INPUT + 0x40
    Car.put(addr, 2)
    Car.word_handoff = True
    advance(1100)
    check("a phone update during validation survives", not Car.word_handoff and Car.get(addr) == 1,
          (Car.word_handoff, Car.get(addr), props))


def ownerbounce():
    Car.camera_on_echo = True
    connected()
    advance(1800)
    check("the camera returns between status reads",
          not Car.camera_on_echo and Car.word() == 3, props)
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
          now_is("requested", "covered", "live") == (1, 1, 3) and Car.word() == 0 and Car.says == [3],
          (props, Car.says))
    Car.menu(3)
    check("the pending request resumes when the camera clears", until(lambda: props["live"] == 2, 5000), props)


ownerreturn = ownerfirst


def callclaim():
    Car.camera_on_status_restore = True
    connected()
    advance(1800)
    check("a call during claim keeps its actual menu status",
          not Car.camera_on_status_restore and Car.word() == 1 and
          now_is("requested", "covered", "live") == (1, 1, 3), (props, Car.word()))


def callagain():
    connected()
    live()
    Car.menu(1)
    advance(300)
    Car.put(Car.SCREEN + 0x1C, 1)
    Car.menu_on_return = 1
    Car.menu(3)
    advance(150)
    check("a renewed call wins over the word that ends the loan",
          Car.menu_on_return is None and Car.word() == 1 and Car.get(Car.SCREEN + 0x1C) == 2 and now_is("covered", "live") == (1, 3),
          (Car.word(), Car.get(Car.SCREEN + 0x1C), props))


callloan = callagain


def calltomedia():
    connected()
    live()
    Car.menu(1)
    advance(300)
    menu = {"calltooff": 4, "calltocamera": 0}[STORY]
    Car.menu_on_return = menu
    Car.menu(3)
    advance(125)
    check("the new menu keeps its stock owner during call return",
          Car.menu_on_return is None and Car.word() == menu and
          Car.get(Car.SCREEN + 0x1C) == {0: 2, 4: 1}.get(menu, 0) and props["requested"],
          (Car.word(), Car.get(Car.SCREEN + 0x1C), props))
    if menu in (0, 4):
        check("the camera or blank screen remains covered", now_is("covered", "live") == (1, 3), props)
        Car.menu(3)
    check("the pending request resumes when permitted", until(lambda: props["live"] == 2, 5000), props)


calltooff = calltocamera = calltomedia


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
            Car.ends()
            Car.starts()
        elif STORY == "rival_reply_session":
            Car.put(0xD0390, 3)

    Car.on_read = interrupt
    advance(650)
    check("the rival arrives after the reply and before the grant",
          writes and not Car.failed_reads and not Car.stream and Car.says == [3], (props, Car.says))
    if STORY != "rival_reply":
        check("a changed process, owner or session prevents a new request and the picture",
              not props["requested"] and not [a for a, _ in Car.written[writes[0]:] if a in (Car.ASK, Car.STATUS, Car.SCREEN + 0x1C)] and
              not Decoder.given and not drawn.get("n"), (props, Car.written[writes[0]:]))
        check("then the rival gets a clean stop", until(lambda: props["car"] == -3, 9000) and
              owned_mutexes["CarPlayCoreOwner"] == 0, (props, owned_mutexes))
        return
    check("the verified claim waits for the grant before releasing ownership",
          not props["requested"] and Car.get(0xC2ADC) == 6 and picture_size() == Car.OURS and
          owned_mutexes["CarPlayCoreOwner"] == 1, props)
    check("the rival gets a clean stop without playback",
          until(lambda: props["car"] == -3, 1800) and now_is("live", "requested") == (0, 0) and
          not Decoder.given and not drawn.get("n") and Car.says == [3, 6] and not Car.stream and
          Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(0xC2ADC) == 6 and picture_size() == Car.UNIT and
          told() == Car.UNIT[:4] and owned_mutexes["CarPlayCoreOwner"] == 0, (props, Car.says))
    running.remove("Lysview.exe")
    comes_back("a rival has gone", 9000)


rival_reply_pid = rival_reply_session = rival_reply


def claimreadlost():
    connected()

    def interrupt(address):
        if address != 0xD03AC or Car.says != [3] or Car.get(0xC2ADC) != 3:
            return
        Car.on_read = None
        Car.blocked_read, Car.failed_reads = address, 2 if STORY == "claimreadlost" else 1
        if STORY == "claimreadowner":
            Car.car_takes(0)

    Car.on_read = interrupt
    advance(1800)
    check("the missed identity read interrupted the pending claim", not Car.on_read and not Car.failed_reads, props)
    check("an unverified claim never restores the old menu or starts playback",
          Car.says == [3] and (0xC2ADC, 4) not in Car.written and not props["requested"] and not drawn.get("n"),
          (Car.says, Car.written, props))


claimreadowner = claimreadlost


def sametime():
    Car.camera_on_status_restore = True
    connected()
    advance(1800)
    check("simultaneous camera takeover during claim restores camera status and pauses cleanly",
          not Car.camera_on_status_restore and Car.word() == 0 and Car.get(Car.SCREEN + 0x1C) == 2 and
          props.get("covered") == 1 and props.get("live") == 3,
          (Car.camera_on_status_restore, Car.word(), Car.get(Car.SCREEN + 0x1C), props))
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
          Car.word() == 1 and Car.get(Car.SCREEN + 0x1C) == 2 and props.get("live") == 3,
          (Car.word(), Car.get(Car.SCREEN + 0x1C), props))
    Direct.delay_render_until = now + 5000
    lose_context()
    Car.menu(3)
    advance(1500)
    check("return from a call waits for replacement validation",
          Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream and Car.says == [3, 6], props)
    Direct.delay_render_until = 0
    emit("afterRendering()")
    check("returning from a call to SAID_CARPLAY never has DiPO ask the menu for its page",
          until(lambda: props.get("live") == 2 and drawn["n"] > before + 5, 2000) and
          not Car.asked_menu and Car.says == [3, 6, 3] and Car.get(Car.SCREEN + 0x1C) == 3,
          (props, Car.asked_menu, Car.says, Car.get(Car.SCREEN + 0x1C)))


glreclaim = callreturn


def allocations():
    connected()
    retained = None
    for session in range(1, 4):
        if session > 1:
            Car.connect()
        live()
        advance(1000)
        if session > 1:
            check("no repeated queue allocations", not profile.created["queue"], profile.created)
        expected = 2 * 65536 + 4 * 524288 + 8 * 768 * 864 * 3 // 2
        expected += profile.sizes()["other"]
        check("peak requested storage matches the warmed video pools",
              profile.peak == sum(profile.live.values()) == expected, profile.peak)
        warm = profile.report(session, "startup")
        check("full decoder pools, warmed queue and no surfaces without a map",
              warm["input"] == 4 and warm["output"] == 8 and warm["queue"] == 2
              and not warm["plane"] and Cluster.restored()
              and 0 < warm["image"] <= 8, warm)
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
        check("only warmed slots and shell objects remain",
              stopped == {"queue": 2, "other": 4} and Decoder.freed == session
              and not any(Decoder.buffers.values()) and not Direct.textures and Cluster.restored(), stopped)
        cpu = profile.live.copy()
        if retained is None:
            retained = cpu
        else:
            check("no growth of retained CPU buffers across reconnects", cpu == retained)
    lose_context()
    check("no GL storage remains after final context loss",
          profile.report(3, "invalidated") == {"queue": 2, "other": 4})


def allocations8():
    Cluster.kind = 1
    allocations()
    check("8-inch playback never opens DTD1", not Cluster.opened_dtd)


def allocation_recovery():
    connected()
    advance(1800)
    check("failed ring setup leaves only the four app objects and never starts the decoder",
          not Decoder.failing and props["live"] == -1 and not Decoder.use
          and profile.counts() == {"other": 4}, (props, profile.live))

    profile.fail_local = 65536
    live()
    advance(500)
    check("a refused first buffer does not stop the start", not profile.fail_local and props["live"] == 2, props)
    before = drawn["n"]
    profile.fail_local = 131072
    large = b"\x21" + b"\x33" * 70000
    Car.write(struct.pack("<Q", 0), struct.pack(">I", len(large)) + large)
    advance(1000)
    check("failed queue growth drops the large packet and recovers full capacity",
          not profile.fail_local and all(large not in packet for packet in Decoder.given)
          and drawn["n"] >= before + 59 and profile.counts()["queue"] == 2
          and not Decoder.freed, (props, profile.live))
    place(3)
    advance(1500)
    check("clean stop after allocation failures", Decoder.freed == 1 and Cluster.restored()
          and profile.counts() == {"queue": 2, "other": 4}, profile.live)

    place(4)
    live()
    advance(500)
    size = sum(profile.live.values())
    Car.write(struct.pack("<Q", 0), struct.pack(">I", len(large)) + large)
    advance(1000)
    check("a successful retry grows one slot by 64 KiB and feeds the large packet",
          any(large in packet for packet in Decoder.given) and sum(profile.live.values()) == size + 65536,
          profile.live)
    place(3)
    advance(1500)
    check("the larger slot is retained after cleanup",
          Decoder.freed == 2 and Cluster.restored() and profile.counts()["queue"] == 2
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
        check(mode + " keeps the driver display independent", (len(Cluster.flips) > initial) == (Cluster.kind == 2))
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
        profile.report(1, mode)
        check(mode + " stays within frame age, draw interval and skip limits",
              stats["age"][0] <= median and stats["age"][1] <= p95 and stats["gap"][1] <= gap
              and stats["skipped"] <= skipped and stats["out_draw"][1] < 1, stats)
    place(3)
    check("delayed playback releases all direct buffers", until(lambda: Decoder.freed == 1, 3000)
          and not Direct.syncs and not Direct.pending_gpu and not Direct.images and not Car.lost)


frame_delay8 = frame_delay


def speed():
    def on_block(_uc, at, size, _):
        work["code"] += size
        work_profile.blocks[current, at, size] += 1
        if at in loops:
            work_profile.copies[current, "own loop", uc.reg_read(UC_ARM_REG_LR), arg(2)] += 1

    def measure(name, ms):
        for k in work:
            work[k] = 0
        work_profile.clear()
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
            map_active=Cluster.active(),
            buffers=list(Cluster.buffers),
            flips=flips,
            cluster_writes=len(flips),
        )
        print("count", name, json.dumps(got))
        work_profile.report(name, got["came"], got["seconds"])

    loops = work_profile.name.loops
    image_size = (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF
    uc.hook_add(UC_HOOK_BLOCK, on_block, begin=base, end=base + image_size - 1)
    start(initial_state=3, wait_ms=600)
    place(4)
    advance(1500)
    if STORY == "speed":
        measure("waiting", 4000)
    Library.sends = False
    Car.connect()
    live()
    Library.sends = True
    advance(2500)
    measure("full view (8-inch cluster)" if STORY == "speed8" else "full view", 2000)
    place(3)
    advance(2000)
    place(2)
    advance(1000)
    if STORY == "speed":
        measure("hidden, with the map", 4000)
        Library.alive = False
        advance(1000)
        measure("hidden", 4000)
    else:
        check("8-inch speed benchmark never touched DTD1:", not Cluster.opened_dtd and not Cluster.writes)
    check("speed benchmark ran cached zero-copy playback and released cleanly",
          Direct.direct_draws > 200 and Direct.memcpy_after_direct == 0
          and 0 < Direct.imports <= Decoder.ports[1][4] and Direct.finishes == 1
          and not Direct.images and not Direct.textures and not Direct.syncs,
          (Direct.direct_draws, Direct.memcpy_after_direct,
           Direct.imports, Decoder.ports[1][4], Direct.finishes, Direct.images, Direct.textures, Direct.syncs))


speed8 = speed


def with_meter():
    global beside
    from meter_machine import Meter

    class Beside:
        clock, sticks, closed = 9 * 3600000, [], False
        shared = {name: lambda at=at: uc.mem_read(at, 0x3000) for name, at in list(Car.shared.items())[:2]}
        now = property(lambda _: now)

        def programs(self):
            own = [(0x900 + t.place, 251, t.wakes / 20) for t in threads + [gui] if t and not t.foreign]
            return [(0x501, EXE, own)] * (not self.closed) + [(Car.ID, "DiPO.exe", [])]

        def modules(self, _pid):
            return []

        def where(self, id_):
            return next(t.pc for t in threads + [gui] if 0x900 + t.place == id_), 0

        def read(self, pid, at, n):
            if pid == 0x501:
                return None if self.closed else uc.mem_read(at, n)
            return Car.mem[at:at + n] if at + n <= len(Car.mem) else uc.mem_read(at, n)

        def may_write(self, path):
            return not path.startswith("\\UH") or path.split("\\")[1] in self.sticks

    beside = Meter(Beside())
    return beside.unit


def meter_report(unit):
    unit.sticks = ["UH0"]
    advance(5000)
    report, = (text.decode("ascii") for path, text in beside.files.items() if path.startswith("\\UH0\\OnlyCarPlay-meter-"))
    print(report)
    return report


def reconnect_meter():
    start(before=lambda: (Car.connect(), Library.runs()), wait_ms=900)
    unit = with_meter()
    advance(500)
    place(4)
    full_again()
    advance(2000)
    timeline = meter_report(unit).split("timeline")[1]
    for name, steps in (("again", "0>2 2>3 3>5"), ("reconnect", "0>2 2>3 3>5 5>10"), ("state", "2 2>3 3>0 0>2"), ("session", "4 4>2 2>4"),
                        ("size", "1 1>2"), ("infos", "0>1"), ("sessions", "0>1"), ("menu", "102")):
        got = " ".join(re.findall(rf" {name} (\S+)", timeline))
        check(f"the timeline has {name} {steps}", steps in got, got)
    beside.quit = True
    advance(4000)
    check("the meter ends", beside.ended == 0)


def camera_meter():
    icon_there()
    unit = with_meter()
    advance(1500)
    Library.tap_icon()
    advance(5000)
    timeline = meter_report(unit).split("timeline")[1]
    for name, steps in (("taps", "0>1"), ("owner", "3>2")):
        got = " ".join(re.findall(rf" {name} (\S+)", timeline))
        check(f"the timeline has {name} {steps}", steps in got, got)
    beside.quit = True


def meter():
    start(initial_state=3, wait_ms=600)
    unit = with_meter()
    place(4)
    advance(1500)
    Library.sends = False
    Car.connect()
    live()
    Library.sends = True
    advance(4000)
    seen = Decoder.made, drawn["n"]
    place(2)
    advance(3000)
    Car.said(0)
    advance(1000)
    Car.said(3)
    advance(1000)
    unit.closed, flipped = True, len(Cluster.flips)
    advance(4000)
    Car.said(6)
    advance(3000)
    report = meter_report(unit)
    full = report[report.index("full+map, "):]
    decoded, shown = (int(re.search(k + r" (\d+)", full)[1]) for k in ("decoded", "shown"))
    check("the meter counts the pictures that OnlyCarPlay decoded and drew", seen[0] - 60 < decoded <= seen[0] and seen[1] - 60 < shown <= seen[1], (seen, decoded, shown))
    flips = sum(int(n) for n in re.findall(r"map pictures (\d+)", report))
    check("and those of the driver display", abs(flips - flipped) <= 2, (flips, flipped))
    for change in ("live 1>2", "layout 4>2", "word 6>0", "app 1>0", "word 3>6", "session 1>2", "infos 0>1", "sessions 0>1", "asked 0>1", "came 0>1", "sealed 0>2", "menu 0>3", "hook 1", "map 0>1", "visible 1>0", "changing 0>1"):
        check("the timeline has " + change, change in report)
    beside.quit = True
    advance(4000)
    check("the meter ends", beside.ended == 0)


def refused():
    start()
    place(4)
    advance(600)
    check("nothing can be written: said, and nothing more is tried", now_is("car", "size") == (-1, 0), props)
    Car.connect()
    advance(700)
    advance(3000)
    check("not when the iPhone comes either", not Car.says and props["live"] == 0)


print("----", STORY)
globals()[STORY]()
broken = [hex(a) for a, n in sizes.items() if bytes(uc.mem_read(a + n, 16)) != b"\xA5" * 16]
check("no write behind a block of memory", not broken, broken)
if VERBOSE:
    print("state", props, "calls", Car.says, "memory writes", len(Car.written))
sys.exit(1 if fails else 0)
