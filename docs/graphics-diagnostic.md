# Collect a diagnostic report on IHU 3.2

Homebrew installs v1.2.6 with diagnostics disabled. Build the performance package using the [commands below](#build-and-verify) to collect playback data. It shares the same package ID and version code 14 as the regular build and skips synthetic graphics probes. Installing a diagnostic package replaces the regular app.

## Check the return from the reversing camera

Use `iPlayView_v1.2.6-perf.vbf` while parked. Wait for the full-screen USB prompt, then connect the phone or adapter. Confirm that iPlayView shows live video before checking the camera.

If the camera picture is still visible after leaving Reverse, press Home once to dismiss it. Note whether iPlayView returns with fresh video and working touch, the factory page appears, or the picture stays black. If iPlayView returns, check that a separate Home press during playback exits normally. If the factory page appears, note whether audio continues and whether reopening iPlayView restores video.

Save the `session`, `handoff` and startup lines for the affected launch. Keep a separate report for each connection type. Record whether the phone was already connected when iPlayView opened and whether the stream was 748 × 856 or 748 × 480.

The optional `-perf-uncached` build permits direct conversion for otherwise eligible buffers with protection 0x204. Compare `cluster_bgra`, `mirror_convert`, flip intervals and center latency with `-perf` using the same phone, changing content and resolution for about 90 seconds per build. A higher direct count alone does not demonstrate a speedup.

## Collect playback data

1. While parked, copy the chosen performance VBF to the root of a writable FAT32 USB stick. Save any existing reports elsewhere. In Homebrew, choose **Repositories → Install from USB** and select the file. Choose **Reinstall** if prompted.
2. Remove the stick after installation. Open iPlayView with the phone disconnected. Check the version label and wait for the full-screen USB prompt before connecting the iPhone. If the phone connected early, Sensus may have negotiated 748 × 480 instead of 748 × 856.
3. When finished, press Home, switch to another Sensus app, then disconnect the phone. If documenting a problem, note whether you pressed Home first and what appeared on the display. Avoid deliberately repeating a restart.
4. Insert the stick and let Sensus recognize it. Reopen iPlayView. From the full-screen launcher, tap **Export report to USB**. If Sensus CarPlay is unavailable and the tile action is disabled, use the export button in the tile. Wait for confirmation and for USB activity to stop before removing the stick. If the drive was unavailable, check that it is mounted and writable, then tap again. Launching the app and ending a session do not export anything automatically.
5. On your computer, open `iPlayView-performance.txt` at the root of the stick. Check the version and session duration because the rolling log can include older runs. Save each export under its own name before the next test. After collection, reinstall the normal Homebrew package and check that its label reads **v1.2.6**.

## Read the performance report

Check for `report_complete=1` at the end of the file. The report includes up to 16 KiB of session history plus up to 8 KiB of handoff history and two startup records.

- A confirmed phone disconnect can appear as `reason=disconnected`. A normal return to the launcher can appear as `reason=idle`.
- For `reason=restore_failed`, keep the entire `restore_failures` line. More than one step can fail. For example, `thread_read` means the app could not verify the touch thread, while `display_stream` means the stream had not stopped by the deadline.
- Under `previous startup` and `current startup`, read the stages in file order. The tick values are device uptime in milliseconds, not wall-clock timestamps. The current process normally has no exit marker at export time.

### Check for a factory takeover

If Sensus switches to the factory page, note what was visible immediately before the switch and whether audio continued. Reopen iPlayView manually if needed. Save the handoff lines for the failed launch and the next one.

The rolling `handoff` lines survive normal app restarts independently of the two startup records. Group them by version and launch tick. Times are milliseconds of device uptime. A sudden process termination can lose events since the last save.

| Event | From | To | Reason |
| --- | --- | --- | --- |
| 10 | Previous menu | Current menu | Display owner |
| 11 | Wait in ms | Observed owner | Stream stop result |
| 12 | Release mode | Elapsed ms | Connected release result |
| 20 | Reserved | Shader preparation in ms | 1 succeeded, 0 deferred to first draw |
| 30 | Layout before Will | App visibility flag | Reserved |
| 31 | Layout before Did | Layout after Did | App visibility flag |
| 32 | X | Y | Layout |
| 33 | Width | Height | Layout |
| 34 | Secondary X | Secondary Y | Layout |
| 35 | Old visibility flag | New visibility flag | Layout |
| 36 | Playback requested | Busy flag | Qt event loop return code |
| 37 | Old layout | New layout observed without Will | Previous app visibility flag |
| 38 | Phone session state at playback start | Menu status | Stream flag |
| 39 | Owner before display claim | Menu status | Stream flag |
| 50 | Phone session | Menu status | Stream flag |
| 51 | Display owner | Stream flag | Layout and busy flags |
| 52 | Client changed | Screen changed | Input changed |
| 53 | Phone session | Minimum settling time in ms | Stream flag |
| 61 | Phone session | Menu status | Protection phase |
| 62 | Phone session | Menu status | Phase that ended |
| 63 | Phone session | Menu status | Phase when video was adopted |
| 64 | Phone session | Observed layout | 1 if the factory notification was delivered, 0 otherwise |
| 65 | Camera return state | Menu status | Display owner |
| 66 | Phone session | Picture height | 1 if iPlayView reserved the display for the returning phone video, 0 otherwise |
| 67 | Layout before the request | Requested fullscreen layout (4) | App visibility flag |

Event 61 marks the display as belonging to the phone. For events 61–63, phase 1 covers initial connection before iPlayView asks for video, phase 2 covers the wait for video after a request, and phase 3 covers the gap after the adapter loading picture. Event 62 ends protection without adopting a spontaneous stream. Event 63 means the worker adopted an incoming stream. Check the decoded and drawn frame counts and what appeared on the display to confirm playback.

For an adapter, look for event 61 with `reason=3` after the splash, followed by event 63 with `reason=3` when the iPhone starts video. Event 64 covers a different case. If the factory page opened while iPlayView had marked the display as belonging to the phone, Sensus may have skipped its own video request. After giving the display back, iPlayView can notify that page once. Delivery alone cannot confirm a visible factory picture.

Events 50–52 record changes observed by the worker during USB startup. Compare their tick values with the first layout notification (event 30). Short transitions between polls may be missed. Session 4 means connected. Menu 6 is the other page and 3 is CarPlay. Owner 0 means the car, 1 means lent, 2 means call and 3 means the phone. The value 4294967295 marks an unavailable owner or status. Event 51 adds 1 for fullscreen, 2 for a pending layout or cover and 4 for busy. Event 52 uses 1 for each identity that changed and omits the addresses.

On the test unit, `event=31 from=4 to=7` appeared as Sensus left fullscreen. A layout change observed by polling can appear as event 37. The exact platform meaning of layout 7 is unconfirmed. Compare those events with 61–63 for the same launch. Event 36 marks an orderly return from the Qt event loop. Earlier betas used events 1–4, 40–45 and 54–60 for automatic recovery. Ignore those when reading a v1.2.6 report.

### Read a camera return

Event 65 records camera state changes observed by the playback worker. State 1 means the camera interrupted playback. State 2 means Sensus has cleared the camera and selected CarPlay again. State 3 means the wait before a fullscreen request has elapsed. State 0 means no camera return is pending. Menu 0 is the camera, and owner 2 can also appear during a camera interruption.

For a 748 × 856 session, look for event 66 with `reason=1` after the camera clears. This can happen between events 30 and 31 while Home is still changing the layout. iPlayView waits until the layout settles and the camera has been clear for at least 500 ms before it requests fullscreen. Event 67 records that request. Check the subsequent layout, video and touch to confirm the return succeeded. If playback stayed fullscreen or used a 748 × 480 stream, a reservation may be unnecessary.

If a call or another camera view starts during the return, note its timing. A popup that keeps the phone stream open can cause a restore warning in the emulator. Preserve any `restore_failures` line along with the events from that launch.

### Read startup timing

The startup section records the first occurrence of each stage per process. `discovery` marks the early read-only startup step before Qt. `early_phone` indicates a connected phone was observed during that step. Its absence is normal when the phone connects later. `worker` marks the point when normal processing can begin after QML setup.

### Read center display timings

Compare `first_swap` to `fullscreen_request` in the same startup section. The 350 ms minimum starts when the tile appears or finishes a transition. A fresh tile swap and a validated ES 3 context allow the shorter wait. If either is missing, the 700 ms fallback applies. Sensus still decides when to grant fullscreen.

`callback_wait` measures delivery of a queued frame notification to Qt. `render_wait` measures the time from the window update request to the rendering callback. One request can cover multiple decoded frames. A watchdog retry discards the abandoned wait. Timing resumes with the next frame-driven update. `decode_to_enter` measures how old a drawn frame was when drawing began. These distributions can describe different frames, so do not sum their percentiles. Use `first_draw_call` and `steady_draw_call` to distinguish initialization from later draws.

`gl_superseded` groups replaced frames by whether a callback or render was pending. `before_first_draw` overlaps those counts. A replaced frame can be the expected result of keeping the newest picture when several frames arrive before a render.

### Understand the driver display results

`cluster_bgra` counts successful flips. `direct` uses the destination buffer directly and `staged` copies converted rows. Check `cluster_buffer_0` and `cluster_buffer_1` separately. Each records the number of probes and the **latest** result for that buffer. Both counters can be zero if the mirror never started. A missing buffer line means that buffer was never checked during the session.

With `enabled=1`, a zero in any of these fields explains why the direct path was unavailable.

| Field | Requirement |
| --- | --- |
| `alignment_ok` | Valid 16-byte alignment. `mod16` is the offset within a 16-byte block. |
| `query_ok` | The memory query returned the full structure. A short query can leave other fields unavailable. |
| `mapping_ok` | A committed private or mapped region has at least 1,228,800 bytes remaining for 640 × 480 BGRA pixels. |
| `protection_ok` | The region has standard read/write permissions without additional flags. |

A staged copy still requires `writable=1`. The app rejects an unsafe destination. The report includes numeric flags and sizes without recording buffer addresses.

An interrupted launch may leave no completed playback session. Export the report on the next launch to capture the previous process’s last recorded checkpoint. A checkpoint identifies how far startup progressed. It cannot establish why the interface restarted.

## Collect a graphics report

For a separate graphics investigation, build `iPlayView_v1.2.6-graphics.vbf` locally using the graphics command below. Keep the phone disconnected. The first Qt render captures the device inventory and, if the renderer is available, tests synthetic images. No phone pixels are saved. The local report is limited to 32 KiB. Tap **Export report to USB** on the full-screen launcher or, if CarPlay is unavailable, in the tile. After confirmation, open `iPlayView-graphics.txt` on the stick. Check that the first line reads `iPlayView=1.2.6-graphics` and the last reads `report_complete=1`.

## Read a graphics report

- Check `GL_VERSION`, `GL_SHADING_LANGUAGE_VERSION` and the numeric limits. `extensions.indexed` records whether `glGetStringi` enumerated the GL extension names. The report uses the unindexed string when indexed enumeration is unavailable. Lists are capped at 12 KiB each, other values at 256 bytes. Cut-off fields end in `[truncated]`.
- `resolved` means a DLL or `eglGetProcAddress` supplied an entry point. The core VAO and R8/RG8 tests run independently of ES 2 extension names. They check a temporary VAO binding and its restoration, and one 1 × 1 allocation per format.
- `shader.bgra` and `shader.rgba` check both GLSL ES 3.00 programs. The corresponding `pixels.nv12_*` checks draw an 8 × 16 test image with padded rows into a private framebuffer. They compare every RGB result with the playback reference, allowing up to eight levels per channel. `offscreen.restore` reports whether restoring Qt state produced a GL error. If Qt state cannot be read safely, `offscreen.snapshot=failed` indicates that the offscreen tests were skipped. Native decoder pixmap import and sampling still require a connected phone.
- `gl_sync.poll_zero_timeout` tests core GL sync on the render thread. `fence.poll_zero_timeout` and `fence.destroy` exercise the EGL functions used to protect decoder buffers, even when the EGL extension list omits `EGL_KHR_fence_sync`. If destruction fails, `fence.destroy` records the failure and `fence.destroy_retry` reports the single cleanup retry. Both `pending` and `signaled` are valid zero-timeout responses. The playback worker still uses EGL fences because it has no current GL context.
- Missing renderer functions or an unsupported GL version disable playback. A missing current context, prior GL errors or context loss can skip probes. A failed synthetic test is a reason to keep the report and reinstall the last known working package.

## Build and verify

Choose one command. Each build replaces the USB output in `build/iplayview/usb/`. If both flags are set, performance mode takes precedence.

```sh
IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_DIAG=1 build/tools/bin/python build.py usb CG
IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_GRAPHICS_DIAG=1 build/tools/bin/python build.py usb CH
```

Run the emulator tests for the selected package, then rebuild and check the normal configuration.

```sh
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
IPLAYVIEW_DIRECT_BGRA=1 build/tools/bin/python build.py usb CF
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_speed.py
```

The emulator supplies synthetic driver responses. Only a report from the actual IHU can establish its advertised features and probe outcomes.
