# Collect a graphics report on IHU 3.2

The optional **v1.2.2-graphics** prerelease targets Sensus IHU 3.2 and requires OpenGL ES 3. The earlier report from Qt identified a PowerVR Rogue Hood with OpenGL ES 3.0, GLSL ES 3.00 and EGL 1.4. This build uses the new renderer during CarPlay playback and checks its shaders using synthetic pixels before phone connection.

It shares the package ID and numeric application version (10) of stable 1.2.0. Installing it replaces the installed iPlayView app. Keep the stable package available to reinstall after collection.

## Collect with a USB stick

1. While parked, disconnect the iPhone. Copy `iPlayView_v1.2.2-graphics.vbf` to the root of a writable FAT32 USB stick. Save any existing `iPlayView-graphics.txt` elsewhere and remove it from the stick so an old report cannot be mistaken for a new one.
2. Connect only this stick. In Homebrew use **Repositories → Install from USB** and select the diagnostic package. If offered a same-version choice, use **Reinstall**.
3. Leave the stick connected and open iPlayView. Check that the launcher shows **v1.2.2-graphics**. Leave it open for about ten seconds to allow the background write to finish, then press Home. A phone and a playback session are unnecessary.
4. After USB activity stops, remove the stick. Open `iPlayView-graphics.txt` in its root and check that the first line is `iPlayView=1.2.2-graphics` and the last line is `report_complete=1`. Keep the complete file, including any extension lists. If the file or its completion marker is missing, verify free space and write access, then start a fresh iPlayView process with the stick already mounted. Returning to a running tile does not repeat the capture.
5. Restore the stable build using Homebrew rollback if available, or reinstall the stable USB package. Verify the launcher version.

The app takes one snapshot per process in Qt’s first `afterRendering` callback. A worker replaces `\HDD3\Qt\0x000000E5\data\graphics.txt` and exports the same bytes to the first writable `\UH<number>` directory it finds. If the worker cannot start, the app retries on up to two later renders using the same snapshot. There is no polling for a stick inserted later. Each report is limited to 32 KiB. The snapshot contains driver strings and capability checks. Only the synthetic test textures are read back for the report. No pixels are saved. If a required playback function is missing, this build disables CarPlay and active probes but still records the available inventory. A missing graphics DLL or another launch failure before Qt renders prevents capture.

## Interpret the checks

- Check `GL_VERSION`, `GL_SHADING_LANGUAGE_VERSION` and the numeric limits. `extensions.indexed` records whether `glGetStringi` enumerated the GL extension names. The report uses the unindexed string when indexed enumeration is unavailable. Lists are capped at 12 KiB each, other values at 256 bytes. Cut-off fields end in `[truncated]`.
- `resolved` means a DLL or `eglGetProcAddress` supplied an entry point. The core VAO and R8/RG8 tests run independently of ES 2 extension names. They check a temporary VAO binding and its restoration, and one 1 × 1 allocation per format.
- `shader.bgra` and `shader.rgba` check both GLSL ES 3.00 programs. The corresponding `pixels.nv12_*` checks draw an 8 × 16 test image with padded rows into a private framebuffer. They compare every RGB result with the playback reference, allowing up to eight levels per channel. `offscreen.restore` reports whether restoring Qt state produced a GL error. If Qt state cannot be read safely, `offscreen.snapshot=failed` indicates that the offscreen tests were skipped. Native decoder pixmap import and sampling still require a connected phone.
- `gl_sync.poll_zero_timeout` tests core GL sync on the render thread. `fence.poll_zero_timeout` and `fence.destroy` exercise the EGL functions used to protect decoder buffers, even when the EGL extension list omits `EGL_KHR_fence_sync`. If destruction fails, `fence.destroy` records the failure and `fence.destroy_retry` reports the single cleanup retry. Both `pending` and `signaled` are valid zero-timeout responses. The playback worker still uses EGL fences because it has no current GL context.
- Missing renderer functions or an unsupported GL version disable playback. A missing current context, prior GL errors or context loss can skip probes. A failed synthetic test is a reason to keep the report and restore stable 1.2.0.

## Build and verify

Use the repository’s local Python environment. The following produces `build/iplayview/usb/iPlayView_v1.2.2-graphics.vbf` with USB software version AR and runs the emulator tests. The final commands rebuild the normal package and verify the same ES 3 renderer with reporting disabled. The normal build retains the 1.2.0 package label on this branch. Use the published stable VBF for rollback.

```sh
IPLAYVIEW_GRAPHICS_DIAG=1 build/tools/bin/python build.py usb AR
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python build.py
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_speed.py
```

The emulator supplies synthetic driver responses. Only a report from the actual IHU can establish its advertised features and probe outcomes.
