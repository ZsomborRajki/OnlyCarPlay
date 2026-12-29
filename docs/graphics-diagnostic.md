# Collect a graphics report on IHU 3.2

The optional **v1.2.1-graphics** prerelease checks what the Qt renderer can use on the head unit. It shares the package ID and numeric application version (10) of stable 1.2.0. Installing it replaces the installed iPlayView app. Keep the stable package available to reinstall after collection. The diagnostic does not change the playback renderer or enable a new video path.

## Collect with a USB stick

1. While parked, disconnect the iPhone. Copy `iPlayView_v1.2.1-graphics.vbf` to the root of a writable FAT32 USB stick. Save any existing `iPlayView-graphics.txt` elsewhere and remove it from the stick so an old report cannot be mistaken for a new one.
2. Connect only this stick. In Homebrew use **Repositories → Install from USB** and select the diagnostic package. If offered a same-version choice, use **Reinstall**.
3. Leave the stick connected and open iPlayView. Check that the launcher shows **v1.2.1-graphics**. Leave it open for about ten seconds to allow the background write to finish, then press Home. A phone and a playback session are unnecessary.
4. After USB activity stops, remove the stick. Open `iPlayView-graphics.txt` in its root and check that the first line is `iPlayView=1.2.1-graphics` and the last line is `report_complete=1`. Keep the complete file, including any extension lists. If the file or its completion marker is missing, verify free space and write access, then start a fresh iPlayView process with the stick already mounted. Returning to a running tile does not repeat the capture.
5. Restore the stable build using Homebrew rollback if available, or reinstall the stable USB package. Verify the launcher version.

The app takes one snapshot per process in Qt’s first `afterRendering` callback. A worker replaces `\HDD3\Qt\0x000000E5\data\graphics.txt` and exports the same bytes to the first writable `\UH<number>` directory it finds. If the worker cannot start, the app retries on up to two later renders using the same snapshot. There is no polling for a stick inserted later. Each report is limited to 32 KiB. It contains driver strings and capability checks only. The diagnostic never reads phone frames or records pixels. If a required playback function is missing, this build disables CarPlay and active probes but still records the available inventory. A missing graphics DLL or another launch failure before Qt renders prevents capture.

## Interpret the checks

- **Advertised** means the exact token appeared in the corresponding GL or EGL string. Each list is capped at 12 KiB, other values at 256 bytes. Cut-off fields end in `[truncated]`. Unavailable or incomplete lists yield `unknown` for tokens that could not be found.
- **Resolved** means the app found an entry point in a driver DLL or via `eglGetProcAddress`. A symbol can resolve even when the extension is absent. Probes require the matching tokens and the functions used by that check.
- **VAO** tests a temporary vertex array and verifies restoration of the previous binding. **Texture RG** tries a 1 × 1 RG allocation on ES 2 and restores the current texture binding. Framebuffer discard is inventory-only to preserve Qt’s rendered frame.
- **Timer** starts and ends an empty elapsed-time query if none is active. It checks availability once. Pending is valid. It does not retrieve a duration or establish timer accuracy.
- **External image** compiles and links a fragment shader using `samplerExternalOES`. Native NV12 import, sampling and color correctness remain untested.
- **Fence** creates a temporary EGL fence, polls with zero timeout and destroys it. Where available, it also submits a server-side wait on that same fence. `accepted` describes submission only. There is no blocking client wait or GPU finish.
- **Skipped** indicates missing prerequisites, an active query, a prior GL error or context loss. The checks use the renderer’s GL error drain. A missing current context yields a short status report.

## Build and verify

Use the repository’s local Python environment. The following produces `build/iplayview/usb/iPlayView_v1.2.1-graphics.vbf` with USB software version AQ and runs the emulator tests. The last two commands restore the normal package and verify that the diagnostic strings are absent.

```sh
IPLAYVIEW_GRAPHICS_DIAG=1 build/tools/bin/python build.py usb AQ
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python build.py
build/tools/bin/python tests/test_package.py
```

The emulator supplies synthetic driver responses. Only a report from the actual IHU can establish its advertised features and probe outcomes.
