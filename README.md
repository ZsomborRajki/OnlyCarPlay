# iPlayView

Minimal, open-source native full-screen Apple CarPlay viewer for Volvo Sensus IHU 3.2 head units.

> **Use at your own risk.** Installing unofficial software can damage your head unit. Requires **Sensus IHU 3.2** with factory wired Apple CarPlay and OpenGL ES 3.0. Not affiliated with Volvo Cars or Apple.

## v1.2.6 for IHU 3.2

Update through **Homebrew** or [download the v1.2.6 USB package](https://github.com/ZsomborRajki/iPlayView/releases/download/v1.2.6/iPlayView_v1.2.6.vbf). Version code 14 upgrades v1.2.5 and the 1.2.6 betas. [v1.2.5](https://github.com/ZsomborRajki/iPlayView/releases/tag/v1.2.5) remains available for rollback.

This release uses the [CarPlay Core approach](https://github.com/nis057489/Sensus-CarPlay-Core/pull/5) to keep iPlayView in fullscreen when connecting an iPhone by USB or through a wireless adapter. The factory receiver continues to handle CarPlay.

The reversing camera keeps priority. When Home dismisses the camera and Sensus selects CarPlay again, iPlayView checks the interrupted session before requesting fullscreen. Home during normal playback still exits fullscreen. This return path has passed emulator tests and awaits in-car confirmation. If another interruption leaves the factory screen black, let it finish and reopen iPlayView.

The Homebrew build disables performance monitoring, graphics probes and experimental writes to uncached driver display buffers. See the [diagnostic guide](docs/graphics-diagnostic.md) for separate test builds.

## Driver display development build

This branch leaves the driver display under Volvo control when no separate map is available. The center screen stays on the hardware decoder. **There is no live iPhone map source in this build.** The independent player currently receives H.264 video only in the ARM tests. See [driver map status and verification](docs/driver-map.md) for the setup, limits and remaining work on [#95](https://github.com/ZsomborRajki/iPlayView/issues/95).

## Pinch-to-zoom development

The ARM emulator exercises native two-contact reports for [#96](https://github.com/ZsomborRajki/iPlayView/issues/96). The packaged app offers two contacts through the injected CarPlay library code when the phone connects at the USB prompt, and the library's report hook delivers them on its own thread. This happens automatically, with no switch or two-finger Home gesture. Parked IHU verification is still required. See [touch support and parked verification](docs/pinch.md).

## Features

- **Full-screen launch**: Opening iPlayView requests full screen (`748 x 856` at up to 60 fps) and starts CarPlay when Sensus grants it.
- The 12.3-inch driver display automatically uses a separate map when a provider supplies valid frames. The 8-inch display remains under Volvo control.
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

1. Download [`iPlayView_v1.2.6.vbf`](https://github.com/ZsomborRajki/iPlayView/releases/download/v1.2.6/iPlayView_v1.2.6.vbf). To build this development version locally after [local setup](#build-and-test-locally), run the following command.
   ```sh
   build/tools/bin/python build.py usb CF
   ```
   This creates `build/iplayview/usb/iPlayView_v1.2.6-map-dev.vbf`.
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

Normal and diagnostic builds require a Qt OpenGL ES 3 context. The center display uses a single triangle generated by `gl_VertexID`. The fragment shader reads exact packed NV12 texels from the preserved EGLImage and interpolates chroma at the same sample positions as before. Qt keeps its vertex array and buffer bindings throughout playback. The worker continues to poll EGL fences before returning decoder buffers. The separate map player converts planar YUV to BGRA with NEON.

In the 120-frame emulator benchmark, both cluster sizes went from 4,200 to 2,760 GL calls (35 to 23 per frame, down 34.3%). Both runs uploaded zero frame bytes. These counts measure API work in Unicorn. The [USB graphics diagnostic](docs/graphics-diagnostic.md) checks the ES 3 shaders on the head unit before phone connection.

## Build and test locally

Requires Python 3.13 (the `build/tools` virtual environment is local and gitignored):

```sh
git submodule update --init
python3 -m venv build/tools
build/tools/bin/python -m pip install -r requirements-dev.txt

build/tools/bin/python build.py
build/tools/bin/python build.py usb CF
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_page.py build/iplayview/screens
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_map_rows.py
build/tools/bin/python tests/test_speed_checks.py
build/tools/bin/python tests/test_speed.py
build/tools/bin/python tests/test_diag.py
```

The Unicorn speed test reports work per second while idle and per frame during playback. It compares exact totals in `tests/speed.json` over four seconds of idle time or two seconds of 60 fps playback. The limits allow 2% more bytes copied with `memcpy`, uploads, OpenGL calls and redraws, and 10% more work for the other counters. To record an intentional change, run `build/tools/bin/python tests/test_speed.py --accept` and review the baseline diff.

See [frame scheduling measurements](docs/frame-delay.md) for ring-to-draw latency, skipped pictures and draw cadence under bursts, delayed fences and decoder backlog.

The Homebrew package has no performance monitoring or graphics probes. For playback timings, use `IPLAYVIEW_DIAG=1 build/tools/bin/python build.py usb CG`. The performance build includes a manual **Export report to USB** action. It skips the separate graphics tests even if both build flags are set. See the [diagnostic guide](docs/graphics-diagnostic.md) for collection steps, startup checkpoints and the graphics-only configuration.

Diagnostics use fixed-size in-memory histograms and counters with `QueryPerformanceCounter` (falling back to `GetTickCount`) and write a bounded summary (up to 16 KiB, with no phone content or per-frame writes) to `\HDD3\Qt\0x000000E5\data\diag.txt` once when a session ends or on exit. Reports time center playback, map decoding, conversion and display updates separately. Run `build/tools/bin/python tests/test_diag.py` to check both diagnostic modes and restore the normal build.

Center video playback uses zero-copy OMX-to-EGLImage rendering exclusively. Each OMX output buffer is imported once into a cached `EGLImage` and texture after a one-frame byte-order and fence verification, gated for decoder reuse via per-buffer `EGL_KHR_fence_sync` fences (with zero per-frame `glFinish`), and released on Qt's render thread or scene graph invalidation before freeing OMX storage.

The default build reads the phone’s connection word separately from the display owner. After connection it waits up to five seconds for a nonzero starting value to change. An initial zero allows immediate startup, so a delayed second zero is indistinguishable from an immediate one.

For emulator testing, run `IPLAYVIEW_CONNECT_MARKER=1 build/tools/bin/python build.py` and rerun `build/tools/bin/python tests/test_unit.py`. The suite selects the connection tests for the active build. This experimental mode writes a temporary marker to distinguish repeated values. A simultaneous phone update can be lost because the two processes do not share a lock for this word. Run the normal build again to restore the default.

## License

`iPlayView` application source is licensed under GNU GPL v2 ([LICENSE](LICENSE)). See [NOTICE.txt](NOTICE.txt), [ihu/LICENSE.md](ihu/LICENSE.md), and [ihu/openihu/LICENSE](ihu/openihu/LICENSE) for third-party credits and licenses. The pinned CarPlay Core submodule provides the map decoder, injection helper, FFmpeg sources and test data.
