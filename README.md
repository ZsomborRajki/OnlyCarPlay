# iPlayView

Minimal, open-source native full-screen Apple CarPlay viewer and 12.3-inch driver display mirror for Volvo Sensus IHU 3.2 head units.

> **Use at your own risk.** Installing unofficial software can damage your head unit. Requires **Sensus IHU 3.2** with factory wired Apple CarPlay and OpenGL ES 3.0. Not affiliated with Volvo Cars or Apple.

## v1.2.6-beta.10 for IHU 3.2

[Download the performance package](https://github.com/ZsomborRajki/iPlayView/releases/download/v1.2.6-beta.10/iPlayView_v1.2.6-beta.10-perf.vbf) to test the return to fullscreen when Home dismisses the reversing camera. The camera has priority while it is active. Once Sensus reports that the camera has cleared and CarPlay is selected again, iPlayView can resume the interrupted session. Pressing Home during normal playback still exits fullscreen.

Beta 10 keeps the [CarPlay Core approach](https://github.com/nis057489/Sensus-CarPlay-Core/pull/5) used in beta 9 for direct USB and wireless adapter startup. The factory receiver continues to handle CarPlay. See the [diagnostic guide](docs/graphics-diagnostic.md) for what to check and how to export the report.

| [USB package](https://github.com/ZsomborRajki/iPlayView/releases/tag/v1.2.6-beta.10) | Driver display | Manual report |
| --- | --- | --- |
| `iPlayView_v1.2.6-beta.10.vbf` | Standard converter | No |
| `iPlayView_v1.2.6-beta.10-perf.vbf` | Standard converter | Yes |
| `iPlayView_v1.2.6-beta.10-perf-uncached.vbf` | Experimental direct writes to uncached buffers | Yes |

While parked, install one file using the USB steps below. Choose **Reinstall** if prompted. Each package replaces the current copy and uses version code 13. The Homebrew catalog stays on [v1.2.5](https://github.com/ZsomborRajki/iPlayView/releases/tag/v1.2.5), which you can reinstall for rollback.

Only the uncached experiment also accepts protection 0x204 for direct BGRA writes. All builds check alignment, writability and mapping bounds. Other buffers use the staged row copy. To reproduce a package, run the matching command after setting up the local build environment. Save the VBF before building another variant.

```sh
IPLAYVIEW_DIRECT_BGRA=1 build/tools/bin/python build.py usb CC
IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_DIAG=1 build/tools/bin/python build.py usb CD
IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_DIAG=1 IPLAYVIEW_UNCACHED_BGRA=1 build/tools/bin/python build.py usb CE
```

## Features

- **Full-screen launch**: Opening iPlayView requests full screen (`748 x 856` at up to 60 fps) and starts CarPlay when Sensus grants it.
- **Driver display map mirroring**: Automatically mirrors CarPlay onto the 12.3-inch driver cluster display in 1:1 framing with a 38 px bottom trim (safely skipped on 8-inch clusters).
- **Clean Sensus handoff**: Pauses playback for the reversing camera, calls and popups. On exit, iPlayView restores the factory display, touch and cluster settings.
- **Bare-metal native binary**: Compiled with Zig's Clang/LLVM at `-O2 -nostdlib` for Windows CE 7 ARMv7 Thumb-2.

## Install with SPAppstore (Homebrew)

The recommended way to install, update, and remove **iPlayView** is through [SPAppstore](https://github.com/aaayd/SPAppstore/tree/main) (shown on the head unit as **Homebrew**).

### Prerequisites

- A Volvo SPA head unit running **Sensus IHU 3.2** with working factory Apple CarPlay and an OpenGL ES 3.0 context in Qt. For units without ES 3, keep [v1.2.3](https://github.com/ZsomborRajki/iPlayView/releases/tag/v1.2.3).
- **Homebrew** ([aaayd/SPAppstore](https://github.com/aaayd/SPAppstore/tree/main)) installed on the head unit. If you do not have it yet, follow the install instructions in the [SPAppstore README](https://github.com/aaayd/SPAppstore/tree/main#install) using the latest release.

### Option 1: Direct from Homebrew (recommended)

1. Open **Homebrew** on the center display.
2. Go to **Repositories** -> **Add repository** and type:
   ```
   ZsomborRajki/iPlayView
   ```
   *(Or find `iPlayView` under **Repositories** -> **Discover**.)*
3. Open the **Apps** tab and tap **iPlayView** to install. Future updates will appear automatically in Homebrew.

### Option 2: Install from USB via Homebrew

The repository listing restricts iPlayView to IHU 3.2. Homebrew can show a standalone USB package as installable on other generations when the repository listing is unavailable. Confirm your unit is IHU 3.2 before using USB installation.

1. Download `iPlayView_v1.2.5.vbf` from [stable releases](https://github.com/ZsomborRajki/iPlayView/releases/latest) or choose one of the beta files above. To build the regular beta locally:
   ```sh
   IPLAYVIEW_DIRECT_BGRA=1 build/tools/bin/python build.py usb CC
   ```
   This creates `build/iplayview/usb/iPlayView_v1.2.6-beta.10.vbf`.
2. Copy the selected VBF to the **root** of a **FAT32** USB stick (not inside a subfolder).
3. Plug the USB stick into the car and open **Homebrew** -> **Repositories** -> **Install from USB**.
4. Select the same file to install. Homebrew keeps any replaced version so you can roll back or remove it later from **Installed**.

> **Note:** `iPlayView` uses its own PackageID (`0x000000E5`) and PartNumber (`49000229AA`), so it does not conflict with other apps in Homebrew.

## Connect your iPhone

While parked, open **iPlayView** with your iPhone unplugged. If the launcher stays in the tile, tap **Open full screen**. Wait for the USB prompt, then connect your iPhone.

During startup, iPlayView briefly marks the display as belonging to the phone. This lets a wireless adapter start video without asking Sensus to open the factory page. After the adapter’s loading picture ends, iPlayView waits up to five seconds for phone video. Home and Cancel end the wait.

If Sensus still opens the factory page, iPlayView hands back the display. It can notify the factory page once if Sensus missed the request for video. To return to fullscreen, reopen **iPlayView** manually with the device still connected.

If the phone connects before Qt renders the first frame, Sensus may already have negotiated a 748 × 480 picture. iPlayView waits for a valid OpenGL ES 3 context before changing the display. For 748 × 856 playback, disconnect the phone while parked and reconnect it at the full-screen USB prompt.

## Start with the car through Homebrew (experimental)

While parked, leave the iPhone unplugged, open **Homebrew**, then open **iPlayView**. On the full-screen launcher, tap **Start with car**. Tap again to confirm within eight seconds. If another app already starts with the car, clear its selection in **Homebrew → Installed** first.

[Homebrew 1.6.0](https://github.com/aaayd/SPAppstore/blob/1.6.0/docs/qtarbiter.md#L82-L93) makes one launch request about 75 seconds after a cold start, even without a phone connected. iPlayView then waits for USB as usual. A phone that connected earlier may need to be reconnected for full resolution. Homebrew can skip the next launch after an interrupted start.

To turn it off, use the same control or tap **Starts with car** on iPlayView in **Homebrew → Installed**. Homebrew manages its own service. iPlayView only contacts its local API when you tap the control and rechecks the current selection right before saving, though Homebrew 1.6.0's `/api/autostart` endpoint applies updates unconditionally. This path has been tested in simulation and still needs in-car verification.

## Stop, recover, or remove iPlayView

- While parked, press **Home** to end a session or **Cancel** while iPlayView is waiting for CarPlay. Wait for any **Returning control to Sensus** message to clear before starting another session.
- If iPlayView reports that it could not confirm recovery, disconnect the iPhone. Use **Restart** if the launcher offers it. If the warning persists, leave iPlayView closed and check that Sensus and factory wired CarPlay work normally. Seek service if Sensus controls or the reversing camera remain affected.
- For an installation managed by Homebrew, open **Installed**, select **iPlayView**, and choose **Remove**. Confirm that the tile is gone, then check factory wired CarPlay again.

## ES 3 renderer

Normal and diagnostic builds require a Qt OpenGL ES 3 context. The center display uses a single triangle generated by `gl_VertexID`. The fragment shader reads exact packed NV12 texels from the preserved EGLImage and interpolates chroma at the same sample positions as before. Qt keeps its vertex array and buffer bindings throughout playback. The worker continues to poll EGL fences before returning decoder buffers. The driver display still uses NEON.

In the 120-frame emulator benchmark, both cluster sizes went from 4,200 to 2,760 GL calls (35 to 23 per frame, down 34.3%). Both runs uploaded zero frame bytes. These counts measure API work in Unicorn. The [USB graphics diagnostic](docs/graphics-diagnostic.md) checks the ES 3 shaders on the head unit before phone connection.

## Profile video allocations

Run the following after a default build. The full unit suite also runs these four scenarios.

```sh
build/tools/bin/python tests/test_unit.py allocations
build/tools/bin/python tests/test_unit.py allocations8
build/tools/bin/python tests/test_unit.py allocation_failures
build/tools/bin/python tests/test_unit.py allocation_recovery
```

The ARM emulator plays three 748 × 856 sessions in one process with two USB reconnects, a scene graph rebuild during the second session and Home after the third. Each session warms up for one second after the first draw, then sends, decodes and displays 120 frames in two seconds. Each `allocations` line reports successful creations and peak bytes since the previous line, plus live counts and requested bytes at the end of that phase. Category peaks can occur at different times.

| Default synthetic stream | 8-inch cluster | 12.3-inch cluster |
| --- | ---: | ---: |
| First startup storage allocations | 43 | 45 |
| Storage allocations per reconnect | 12 | 14 |
| Storage allocations per 120 steady frames | 0 | 0 |
| Peak live bytes through warmup | 12,104,948 | 14,562,548 |
| Steady live bytes | 12,104,948 | 14,562,548 |
| Live bytes after stop | 2,045,172 | 2,045,172 |
| Live bytes after final scene graph invalidation | 2,045,172 | 2,045,172 |

Each session allocates four OMX inputs (2,097,152 bytes total) and eight outputs (7,962,624 bytes). The 12.3-inch mirror adds two 640 × 480 surfaces (2,457,600 bytes). Eight EGLImages and their texture bindings reuse the output storage. A fence is created per draw to protect decoder reuse. The table counts storage requests separately from these handles. The initial renderer probe releases a 47,872-byte readback buffer and an equally sized RGBA texture before the queue fills.

The ring scratch buffer (468,992 bytes), 24 compressed queue slots (1,572,864 bytes) and four application objects (3,316 bytes) remain stable across reconnects. Larger packets can grow individual slots. The recovery test injects a failed growth and a successful retry with a 70,001-byte NAL unit, leaving one extra 64 KiB after stop. Releasing the slots at each stop would save idle memory at the cost of 24 new allocations on each reconnect, with no reduction in playback peak. This workload showed no reason to change buffer lifetimes or decoder capacity.

These measurements cover `LocalAlloc` requests, OMX payloads, GL texture storage, and mirror pixels. The profiler tracks EGLImages and fences but excludes GL texture names for zero-copy aliases, shader programs and framebuffer objects (FBOs). The byte counts exclude shared DiPO mappings, static arrays, stacks, allocator overhead and private Qt, OMX and graphics driver memory. The emulator identifies local video buffers by request size for this fixture. Actual IHU memory usage and timing require device measurements.

## Benchmark the 1:1 driver display conversion

The [unchanged-crop experiment](docs/cluster-crop.md) measures the cost of checking visible pixels before converting a new decoder frame. It remains opt-in because it adds about 904 KiB of static storage and increases work during continuous scrolling.

After setting up the local build environment below, run `build/tools/bin/python tests/test_nv12.py --bench`. Add `--exhaustive` to compare all 16,777,216 YUV triplets. The tests check both kernels against a scalar reference on individual rows and compare complete 640 × 480 frames byte for byte.

Each timed frame runs 240 row pairs in ARM Unicorn. The staged cases reuse three 64-byte-aligned source buffers and one output pair, just as the default mirror does. A 748-pixel image starts at column 54, leaving a two-byte offset after staging. The other cases walk synthetic pitched planes directly to vary alignment. Timings exclude staging copies and display flips. Host milliseconds and instruction counts cannot predict IHU 3.2 latency.

For a matched on-device comparison, use distinct USB software versions (here AN and AO). Each build replaces the USB output, so save each VBF outside `build/iplayview` before rebuilding.

```sh
mkdir -p build/nv12-comparison &&
IPLAYVIEW_NV12_PIPELINED=0 build/tools/bin/python build.py usb AN &&
cp build/iplayview/usb/*.vbf build/nv12-comparison/baseline-AN.vbf &&
IPLAYVIEW_NV12_PIPELINED=1 build/tools/bin/python build.py usb AO &&
cp build/iplayview/usb/*.vbf build/nv12-comparison/pipelined-AO.vbf
```

Only AO selects the experimental loop in `tests/`. When [playback diagnostics](https://github.com/ZsomborRajki/iPlayView/issues/70) are available, enable them for both builds and alternate runs while parked with the same phone, content and mirror settings. Compare median and p95 `mirror_convert` alongside center playback pacing and frame drops. This diagnostic measures total mirror conversion time including staging copies. Keep the default loop until device measurements show a repeatable gain without a playback regression.

## Build and test locally

Requires Python 3.13 (the `build/tools` virtual environment is local and gitignored):

```sh
python3 -m venv build/tools
build/tools/bin/python -m pip install -r requirements-dev.txt

build/tools/bin/python build.py
build/tools/bin/python build.py usb AE
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_page.py build/iplayview/screens
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_nv12.py
build/tools/bin/python tests/test_speed_checks.py
build/tools/bin/python tests/test_speed.py
build/tools/bin/python tests/test_diag.py
```

The Unicorn speed test reports work per second while idle and per frame during playback. It compares exact totals in `tests/speed.json` over four seconds of idle time or two seconds of 60 fps playback. The limits allow 2% more memory writes, uploads, OpenGL calls and redraws, and 10% more work for the other counters. To record an intentional change, run `build/tools/bin/python tests/test_speed.py --accept` and review the baseline diff.

See [frame scheduling measurements](docs/frame-delay.md) for ring-to-draw latency, skipped pictures and draw cadence under bursts, delayed fences and decoder backlog.

The Homebrew package has no performance monitoring or graphics probes. For playback timings, use `IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_DIAG=1 build/tools/bin/python build.py usb CD`. The performance build includes a manual **Export report to USB** action. It skips the separate graphics tests even if both build flags are set. See the [diagnostic guide](docs/graphics-diagnostic.md) for collection steps, startup checkpoints and the graphics-only configuration.

Diagnostics use fixed-size in-memory histograms and counters with `QueryPerformanceCounter` (falling back to `GetTickCount`) and write a bounded summary (up to 16 KiB, with no phone content or per-frame writes) to `\HDD3\Qt\0x000000E5\data\diag.txt` once when a session ends or on exit. Center playback stages (frame arrival, decoder feed/output, draw submission), superseded frames, failures, and cluster mirror conversion/flips are reported separately with median (`p50`) and `p95` timings in microseconds. For matched runs with cluster mirroring disabled on a 12.3-inch unit, either create `\HDD3\Qt\0x000000E5\data\diag.nomirror` between runs or build with `IPLAYVIEW_DIAG=1 IPLAYVIEW_DIAG_NO_MIRROR=1`. Disabled builds compile out all diagnostic code and retain the default speed baseline; run `build/tools/bin/python tests/test_diag.py` to verify both modes and restore the default build.

Video playback uses zero-copy OMX-to-EGLImage rendering exclusively. Each OMX output buffer is imported once into a cached `EGLImage` and texture after a one-frame byte-order and fence verification, gated for decoder reuse via per-buffer `EGL_KHR_fence_sync` fences (with zero per-frame `glFinish`), and released on Qt's render thread or scene graph invalidation before freeing OMX storage.

The default build reads the phone’s connection word separately from the display owner. After connection it waits up to five seconds for a nonzero starting value to change. An initial zero allows immediate startup, so a delayed second zero is indistinguishable from an immediate one.

For emulator testing, run `IPLAYVIEW_CONNECT_MARKER=1 build/tools/bin/python build.py` and rerun `build/tools/bin/python tests/test_unit.py`. The suite selects the connection tests for the active build. This experimental mode writes a temporary marker to distinguish repeated values. A simultaneous phone update can be lost because the two processes do not share a lock for this word. Run the normal build again to restore the default.

The [mirror timing comparison](docs/cluster-cadence.md) covers idle wakeups, the first update after a pause and center frame pacing under load.

The 12.3-inch driver display keeps NEON conversion. The [GPU feasibility report](docs/cluster-gpu.md) explains why the emulator prototype was rejected and how to reproduce the comparison.

## License

`iPlayView` application source is licensed under GNU GPL v2 ([LICENSE](LICENSE)). See [NOTICE.txt](NOTICE.txt), [ihu/LICENSE.md](ihu/LICENSE.md), and [ihu/openihu/LICENSE](ihu/openihu/LICENSE) for third-party tooling licenses.
