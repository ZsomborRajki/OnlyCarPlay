# Collect a diagnostic report on IHU 3.2

The [beta.8 USB packages](https://github.com/ZsomborRajki/iPlayView/releases/tag/v1.2.6-beta.8) share the same package ID and numeric version as stable v1.2.5. Install one at a time. Only performance packages record playback data. They skip synthetic graphics probes.

## Compare the beta builds

Start with `-perf`. While parked, let the connection prompt appear, then connect the phone or adapter. Note whether a first picture appears, whether the factory screen takes over and whether the app returns on its own. A camera, call or deliberate Home action should take priority. If needed, reopen the app manually. Save a separate report for each connection method.

For the adapter, keep it powered when its loading screen disappears. Note whether the connecting message stays visible and whether video returns without a tap. If the factory page opens, note its appearance and wait about 10 seconds before reopening iPlayView manually. For a separate cold-start check, open iPlayView with the phone already connected. Record the negotiated resolution for that run.

The optional `-perf-uncached` build permits direct conversion for otherwise eligible buffers with protection 0x204. Compare `cluster_bgra`, `mirror_convert`, flip intervals and center latency with `-perf` using the same phone, changing content and resolution for about 90 seconds per build. A higher direct count alone does not demonstrate a speedup.

## Collect playback data

1. While parked, copy the chosen performance VBF to the root of a writable FAT32 USB stick. Save any existing reports elsewhere. In Homebrew, choose **Repositories → Install from USB** and select the file. Choose **Reinstall** if prompted.
2. Remove the stick after installation. Open iPlayView with the phone disconnected. Check the version label and wait for the full-screen USB prompt before connecting the iPhone. If the phone connected early, Sensus may have negotiated 748 × 480 instead of 748 × 856.
3. When finished, press Home, switch to another Sensus app, then disconnect the phone. If documenting a problem, note whether you pressed Home first and what appeared on the display. Avoid deliberately repeating a restart.
4. Insert the stick and let Sensus recognize it. Reopen iPlayView. From the full-screen launcher, tap **Export report to USB**. If Sensus CarPlay is unavailable and the tile action is disabled, use the export button in the tile. Wait for confirmation and for USB activity to stop before removing the stick. If the drive was unavailable, check that it is mounted and writable, then tap again. Launching the app and ending a session do not export anything automatically.
5. On your computer, open `iPlayView-performance.txt` at the root of the stick. Check the version and session duration because the rolling log can include older runs. Save each export under its own name before the next test. After collection, reinstall the normal Homebrew package and check that its label reads **v1.2.5**.

## Read the performance report

Check for `report_complete=1` at the end of the file. The report includes up to 16 KiB of session history plus up to 8 KiB of handoff history and two startup records.

- A confirmed phone disconnect can appear as `reason=disconnected`. A normal return to the launcher can appear as `reason=idle`.
- For `reason=restore_failed`, keep the entire `restore_failures` line. More than one step can fail. For example, `thread_read` means the app could not verify the touch thread, while `display_stream` means the stream had not stopped by the deadline.
- Under `previous startup` and `current startup`, read the stages in file order. The tick values are device uptime in milliseconds, not wall-clock timestamps. The current process normally has no exit marker at export time.

### If factory CarPlay stays open

If the factory screen opens, wait 10 seconds before reopening iPlayView. Note whether the factory picture is normal, black or discolored, whether the music keeps playing and whether fullscreen returns on its own. If needed, reopen iPlayView from the app browser while parked. Save the handoff lines for the failed launch as well as the new one.

The rolling `handoff` lines survive normal app restarts independently of the two startup records. Group them by version and launch tick. Times are milliseconds of device uptime. A sudden process termination can lose events since the last save.

| Event | From | To | Reason |
| --- | --- | --- | --- |
| 1 | Previous layout | New layout | Fullscreen departure |
| 2 | New layout | Proposed recovery state | Decision |
| 3 | Previous state | New state | Transition |
| 4 | Request state | Accepted flag | Grant decision |
| 10 | Previous menu | Current menu | Display owner |
| 11 | Wait in ms | Observed owner | Stream stop result |
| 12 | Release mode | Elapsed ms | Connected release result |
| 20 | Reserved | Shader preparation in ms | 1 succeeded, 0 deferred to first draw |
| 30 | Layout before Will | App visibility flag | Pending recovery state |
| 31 | Layout before Did | Layout after Did | App visibility flag |
| 32 | X | Y | Layout |
| 33 | Width | Height | Layout |
| 34 | Secondary X | Secondary Y | Layout |
| 35 | Old visibility flag | New visibility flag | Layout |
| 36 | Playback requested | Busy flag | Qt event loop return code |
| 37 | Old layout | New layout observed without Will | Previous app visibility flag |
| 38 | Phone session state at playback start | Menu status | Stream flag |
| 39 | Owner before display claim | Menu status | Stream flag |
| 40 | Session at start of reconnection wait | Menu status | Stream flag |
| 41 | Replacement session observed | Menu status | Stream flag |
| 42 | Milliseconds since release | Confirmed fullscreen layout | Reserved |
| 43 | Session before resuming | Menu status | Stream flag |
| 44 | Milliseconds since release | New video height | Reserved |
| 45 | Milliseconds since release | Session | Reason the wait ended without video |
| 50 | Phone session | Menu status | Stream flag |
| 51 | Display owner | Stream flag | Layout and busy flags |
| 52 | Client changed | Screen changed | Input changed |
| 53 | Phone session | Minimum settling time in ms | Stream flag |
| 54 | Decoded picture count | Time since the last picture in ms | Eligible for early retry |
| 55 | Milliseconds since release | Phone session | Stream flag |
| 56 | Milliseconds since release | Phone session | Early retry skipped |
| 57 | Buffer origin | Available bytes | Saved position valid |
| 58 | Milliseconds since release | Display claim succeeded | Claim result |
| 59 | Milliseconds since release | Display owner | Stream flag |
| 60 | Encoded width | Encoded height | Sequence header available |

After the loading picture, look for event 40. Event 41 means the worker saw a possible replacement stream or display request opportunity. Event 42 confirms the fullscreen layout. At event 43, a stream flag of 1 means the app is trying to use an existing stream. A flag of 0 means it is preparing to request video. Event 44 confirms that a fresh picture reached the app. If event 45 appears instead, keep its reason and the nearby layout events. Continuous adapter power alone cannot tell us whether the CarPlay session changed.

Event 53 marks the start of the one-second wait for a newly connected phone. Event 54 checks for three to five full-height pictures within 500 ms followed by at least three seconds of silence. For exactly four pictures, a pause of at least 1.5 seconds also qualifies if at least three seconds have passed since the initial display claim. A reason of 1 makes the session a candidate for one retry. The worker must confirm release and check fullscreen, identity and ownership again. The retry window opens 950 ms after release for four pictures or 500 ms for three or five pictures. It closes at 1,250 ms. Event 55 records the attempt. Compare its tick with the first event 30.

Event 58 records the result of that attempt. Reason 0 means the display claim completed, 1 means it did not complete, 2 means another viewer appeared and 3 means another error occurred. The claim itself can briefly set the owner to 3. Event 59 means iPlayView retired the retry before displaying a picture. Owner 0 with stream 0 marks a silent return to the car. Owner 3 marks a handoff to the factory CarPlay page, even if the worker missed the ownership change. Look for event 44 to confirm that fresh video reached iPlayView. Sensus can still change the layout or close the app without granting fullscreen.

Event 56 explains a skipped retry. Reason 1 means the state, owner or identity changed, 2 means the retry window expired, 3 means the final display checks failed, 4 means a layout transition or graphics pause and 5 means another viewer appeared.

Event 57 reports buffered video. Origin 0 marks a stream release and 1 marks an early retry. Origin 2 samples the buffer during a layout 7 handoff after event 59. With `reason=1`, `to` gives the number of bytes observed since the saved position. With `reason=0`, the position is invalid and the byte count is unknown. A positive count alone cannot confirm that either player displayed a picture. The original reconnect deadline still applies.

Event 60 follows origin 2. A reason of 1 gives the encoded width and height from the first buffered H.264 sequence header. This distinguishes a 748 × 480 factory stream from a 748 × 856 fullscreen stream. Zeroes mean no readable first header was available when the worker left fullscreen. A picture arriving later can still reach the factory player. Neither result confirms what appeared on the screen.

Events 50–52 record changes observed by the worker during USB startup. Compare their tick values with the first layout notification (event 30). Short transitions between polls may be missed. Session 4 means connected. Menu 6 is the other page and 3 is CarPlay. Owner 0 means the car, 1 means lent, 2 means call and 3 means the phone. The value 4294967295 marks an unavailable owner or status. Event 51 adds 1 for fullscreen, 2 for a pending layout or cover and 4 for busy. Event 52 uses 1 for each identity that changed and omits the addresses.

Layout 7 was observed when Sensus left fullscreen on the test unit. Its platform meaning is unconfirmed. Geometry is captured on entry, change and departure. Values use unsigned 32-bit encoding. Visibility is the app's window setting. Event 36 marks an orderly return from the Qt event loop. Compare it with the most recent layout and recovery events from the same launch.

Recovery states are 0 inactive, 1 waiting, 2 connecting, 3 early video, 4 native streaming, 5 requested, 6 stale and 7 native page without a stream. Reasons for events 2–4 are 0 allowed, 1 no request, 2 watch inactive, 3 busy, 4 unavailable, 5 established playback, 6 read failed, 7 protected status, 8 disconnected, 9 unsupported layout, 10 expired, 11 cancelled, 12 lost native state, 13 stale, 14 reopened and 15 Home. Release results include 0 success, 8 identity changed, 9 read failed, 10 owner active, 11 stream active, 12 handoff failed, 13 grant timeout and 14 grant changed.

For a layout 7 handoff, find `event=1 from=4 to=7` and the following decision in event 2. A transition to recovery state 5 in event 3 means the app asked Sensus for fullscreen. Event 4 with `to=1` means the app accepted a fullscreen grant. If event 36 follows a request with no grant, the app left the event loop before recording a grant. Layout numbers and recovery states are separate, so a layout of 7 alone says nothing about whether video was streaming.

The startup section records the first occurrence of each stage per process. `discovery` marks the early read-only startup step before Qt. `early_phone` indicates a connected phone was observed during that step. Its absence is normal when the phone connects later. `worker` marks the point when normal processing can begin after QML setup. `usb_wait` means the app became hidden before it saw a connection. `usb_connecting` records connection progress. `usb_early_live` means a brief first picture preceded the handoff. Look for `usb_native`, then `usb_request` and `usb_grant` to see whether native video started, iPlayView asked for fullscreen and Sensus granted it. A recovery can also end with `usb_expired` or `usb_cancel`. These markers describe the handoff and do not diagnose the factory decoder’s colors.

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

For a separate graphics investigation, build `iPlayView_v1.2.6-beta.8-graphics.vbf` locally using the graphics command below. Keep the phone disconnected. The first Qt render captures the device inventory and, if the renderer is available, tests synthetic images. No phone pixels are saved. The local report is limited to 32 KiB. Tap **Export report to USB** on the full-screen launcher or, if CarPlay is unavailable, in the tile. After confirmation, open `iPlayView-graphics.txt` on the stick. Check that the first line reads `iPlayView=1.2.6-beta.8-graphics` and the last reads `report_complete=1`.

## Read a graphics report

- Check `GL_VERSION`, `GL_SHADING_LANGUAGE_VERSION` and the numeric limits. `extensions.indexed` records whether `glGetStringi` enumerated the GL extension names. The report uses the unindexed string when indexed enumeration is unavailable. Lists are capped at 12 KiB each, other values at 256 bytes. Cut-off fields end in `[truncated]`.
- `resolved` means a DLL or `eglGetProcAddress` supplied an entry point. The core VAO and R8/RG8 tests run independently of ES 2 extension names. They check a temporary VAO binding and its restoration, and one 1 × 1 allocation per format.
- `shader.bgra` and `shader.rgba` check both GLSL ES 3.00 programs. The corresponding `pixels.nv12_*` checks draw an 8 × 16 test image with padded rows into a private framebuffer. They compare every RGB result with the playback reference, allowing up to eight levels per channel. `offscreen.restore` reports whether restoring Qt state produced a GL error. If Qt state cannot be read safely, `offscreen.snapshot=failed` indicates that the offscreen tests were skipped. Native decoder pixmap import and sampling still require a connected phone.
- `gl_sync.poll_zero_timeout` tests core GL sync on the render thread. `fence.poll_zero_timeout` and `fence.destroy` exercise the EGL functions used to protect decoder buffers, even when the EGL extension list omits `EGL_KHR_fence_sync`. If destruction fails, `fence.destroy` records the failure and `fence.destroy_retry` reports the single cleanup retry. Both `pending` and `signaled` are valid zero-timeout responses. The playback worker still uses EGL fences because it has no current GL context.
- Missing renderer functions or an unsupported GL version disable playback. A missing current context, prior GL errors or context loss can skip probes. A failed synthetic test is a reason to keep the report and reinstall the last known working package.

## Build and verify

Choose one command. Each build replaces the USB output in `build/iplayview/usb/`. If both flags are set, performance mode takes precedence.

```sh
IPLAYVIEW_DIRECT_BGRA=1 IPLAYVIEW_DIAG=1 build/tools/bin/python build.py usb BX
IPLAYVIEW_GRAPHICS_DIAG=1 build/tools/bin/python build.py usb BA
```

Run the emulator tests for the selected package, then rebuild and check the normal configuration.

```sh
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python build.py
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_speed.py
```

The emulator supplies synthetic driver responses. Only a report from the actual IHU can establish its advertised features and probe outcomes.
