# iPlayView

Minimal, open-source native full-screen Apple CarPlay viewer and 12.3-inch driver display mirror for Volvo Sensus IHU 3.2 head units.

> **Use at your own risk.** Installing unofficial software can damage your head unit. Requires **Sensus IHU 3.2** with factory wired Apple CarPlay. Not affiliated with Volvo Cars or Apple.

## Features

- **Zero-click launch**: Opening iPlayView automatically expands to full screen (`748 x 856` at up to 60 fps) and starts CarPlay with no extra tap.
- **Driver display map mirroring**: Automatically mirrors CarPlay onto the 12.3-inch driver cluster display (safely skipped on 8-inch clusters). Tap the subtle top-center settings pill over live CarPlay to open the **iPlayView Settings** modal and tune bottom trim (`0–140 px`), Full HUD presets, and framing (`Full`, `Mid`, `1:1`, `Tall`) live while watching the cluster update in real time. All preferences persist across runs.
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

1. Download `iPlayView_v1.0.3.vbf` from [Releases](https://github.com/ZsomborRajki/iPlayView/releases/latest), or build it locally:
   ```sh
   build/tools/bin/python build.py usb AH
   ```
   This creates `build/iplayview/usb/iPlayView_v1.0.3.vbf`.
2. Copy `iPlayView_v1.0.3.vbf` to the **root** of a **FAT32** USB stick (not inside a subfolder).
3. Plug the USB stick into the car and open **Homebrew** -> **Repositories** -> **Install from USB**.
4. Select `iPlayView_v1.0.3.vbf` to install. Homebrew keeps any replaced version so you can roll back or remove it later from **Installed**.

> **Note:** `iPlayView` uses its own PackageID (`0x000000E5`) and PartNumber (`49000229AA`), so it does not conflict with other apps in Homebrew.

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
```

## License

`iPlayView` application source is licensed under GNU GPL v2 ([LICENSE](LICENSE)). See [NOTICE.txt](NOTICE.txt), [ihu/LICENSE.md](ihu/LICENSE.md), and [ihu/openihu/LICENSE](ihu/openihu/LICENSE) for third-party tooling licenses.
