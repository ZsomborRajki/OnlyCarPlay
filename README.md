# iPlayView

Minimal, open-source native full-screen Apple CarPlay viewer and 12.3-inch driver display mirror for Volvo Sensus IHU 3.2 head units.

> **Use at your own risk.** Installing unofficial software can damage your head unit. Requires **Sensus IHU 3.2** with factory wired Apple CarPlay. Not affiliated with Volvo Cars or Apple.

## Features

- **Zero-click launch**: Opening iPlayView automatically expands to full screen (`748 x 856` at up to 60 fps) and starts CarPlay with no extra tap.
- **Driver display map mirroring**: Automatically mirrors CarPlay onto the 12.3-inch driver cluster display in 1:1 framing with a 38 px bottom trim (safely skipped on 8-inch clusters). Tap the subtle top-center settings pill over live CarPlay (or use the launcher toggle) to turn the driver display map on or off; the preference persists across runs.
- **Clean Sensus handoff**: Yields cleanly to the reversing camera, calls, popups, and Home, resuming automatically after camera takeover and restoring stock display, touch, and cluster state on exit.
- **Bare-metal native binary**: Compiled with Zig's Clang/LLVM at `-O2 -nostdlib` for Windows CE 7 ARMv7 Thumb-2.

## Install with SPAppstore (Homebrew)

The recommended way to install, update, and remove **iPlayView** is through [SPAppstore](https://github.com/aaayd/SPAppstore/tree/main) (shown on the head unit as **Homebrew**).

### Prerequisites

- A Volvo SPA head unit running **Sensus IHU 3.2** with working factory Apple CarPlay.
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

1. Download `iPlayView_v1.0.6.vbf` from [Releases](https://github.com/ZsomborRajki/iPlayView/releases/latest), or build it locally:
   ```sh
   build/tools/bin/python build.py usb AK
   ```
   This creates `build/iplayview/usb/iPlayView_v1.0.6.vbf`.
2. Copy `iPlayView_v1.0.6.vbf` to the **root** of a **FAT32** USB stick (not inside a subfolder).
3. Plug the USB stick into the car and open **Homebrew** -> **Repositories** -> **Install from USB**.
4. Select `iPlayView_v1.0.6.vbf` to install. Homebrew keeps any replaced version so you can roll back or remove it later from **Installed**.

> **Note:** `iPlayView` uses its own PackageID (`0x000000E5`) and PartNumber (`49000229AA`), so it does not conflict with other apps in Homebrew.

## Stop, recover, or remove iPlayView

- While parked, press **Home** to end a session or **Cancel** while iPlayView is waiting for CarPlay. Wait for any **Returning control to Sensus** message to clear before starting another session.
- If iPlayView reports that it could not confirm recovery, disconnect the iPhone. Use **Restart** if the launcher offers it. If the warning persists, leave iPlayView closed and check that Sensus and factory wired CarPlay work normally. Seek service if Sensus controls or the reversing camera remain affected.
- For an installation managed by Homebrew, open **Installed**, select **iPlayView**, and choose **Remove**. Confirm that the tile is gone, then check factory wired CarPlay again.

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
build/tools/bin/python tests/test_speed_checks.py
build/tools/bin/python tests/test_speed.py
```

The Unicorn speed test reports work per second while idle and per frame during playback. It compares exact totals in `tests/speed.json` over four seconds of idle time or two seconds of 60 fps playback. The limits allow 2% more memory writes, uploads, OpenGL calls and redraws, and 10% more work for the other counters. To record an intentional change, run `build/tools/bin/python tests/test_speed.py --accept` and review the baseline diff.

The default build uses packed video uploads. To test experimental zero-copy EGLImage rendering, rebuild and rerun the tests. The unit runner selects the stories for the last build automatically.

```sh
IPLAYVIEW_DIRECT_VIDEO=1 build/tools/bin/python build.py
build/tools/bin/python tests/test_package.py
build/tools/bin/python tests/test_page.py build/iplayview/screens
build/tools/bin/python tests/test_unit.py
```

Direct playback requires a unique byte order in the pixel test and a working `glFinish`. Each draw imports one decoder buffer, waits for GPU completion and releases its texture and EGLImage while Qt still owns the context. Measure frame timing and decoder reuse on the target hardware before enabling this for distribution.

The default build only reads the phone’s ownership word. After connection it waits up to five seconds for a nonzero starting value to change. An initial zero allows immediate startup, so a delayed second zero is indistinguishable from an immediate one.

For emulator testing, run `IPLAYVIEW_CONNECT_MARKER=1 build/tools/bin/python build.py` and rerun `build/tools/bin/python tests/test_unit.py`. The suite selects the connection tests for the active build. This experimental mode writes a temporary marker to distinguish repeated values. A simultaneous phone update can be lost because the two processes do not share a lock for this word. Run the normal build again to restore the default.

## License

`iPlayView` application source is licensed under GNU GPL v2 ([LICENSE](LICENSE)). See [NOTICE.txt](NOTICE.txt), [ihu/LICENSE.md](ihu/LICENSE.md), and [ihu/openihu/LICENSE](ihu/openihu/LICENSE) for third-party tooling licenses.
