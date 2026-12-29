# iPlayView

Minimal, open-source native full-screen Apple CarPlay viewer and 12.3-inch driver display mirror for Volvo Sensus IHU 3.2 head units.

> **Use at your own risk.** Installing unofficial software can damage your head unit. Requires **Sensus IHU 3.2** with factory wired Apple CarPlay. Not affiliated with Volvo Cars or Apple.

## Features

- **Zero-click launch**: Opening iPlayView automatically expands to full screen (`748 x 856` at up to 60 fps) and starts CarPlay with no extra tap.
- **Driver display map mirroring**: Automatically mirrors CarPlay onto the 12.3-inch driver cluster display (safely skipped on 8-inch clusters). Toggle and framing mode (`Wide`, `Full`, `Low`, `Bottom`) are available on the tile and waiting screen and persisted across runs.
- **Clean Sensus handoff**: Yields cleanly to the reversing camera, calls, popups, and Home, resuming automatically after camera takeover and restoring stock display, touch, and cluster state on exit.
- **Bare-metal native binary**: Compiled with Zig's Clang/LLVM at `-O2 -nostdlib` for Windows CE 7 ARMv7 Thumb-2.

## Install with SPAppstore (Homebrew)

The recommended way to install, update, and remove **iPlayView** is through [SPAppstore](https://github.com/aaayd/SPAppstore/tree/main) (shown on the head unit as **Homebrew**).

### Prerequisites

- A Volvo SPA head unit running **Sensus IHU 3.2** with working factory Apple CarPlay.
- **Homebrew** ([aaayd/SPAppstore](https://github.com/aaayd/SPAppstore/tree/main)) installed on the head unit. If you do not have it yet, follow the install instructions in the [SPAppstore README](https://github.com/aaayd/SPAppstore/tree/main#install) using the latest release.
- A USB stick formatted as **FAT32**.

### Steps

1. Build the deployment VBF package (use any two uppercase letters, e.g. `AE`):
   ```sh
   build/tools/bin/python build.py usb AE
   ```
   This creates `build/iplayview/usb/iPlayVie_v1.0.0.vbf`.
2. Copy the `.vbf` file to the **root** of your FAT32 USB stick (not inside a subfolder).
3. Plug the USB stick into the car and open **Homebrew** on the center display.
4. Open the **Repositories** tab and tap **Install from USB**.
5. Select the `iPlayView` VBF file to install it. Homebrew installs it in seconds and keeps any replaced version so you can roll back or remove it later from the **Installed** tab.
6. Safely remove the USB stick and launch **iPlayView** from your apps list.

> **Note:** `iPlayView` uses PackageID `0x000000CE`. If you previously installed Lysview Lite in that slot, installing `iPlayView` replaces it in place.

## TODO

- [ ] Publish `iPlayView` as a Homebrew-discoverable repository (or submit it to [SPAppstore-Repo](https://github.com/aaayd/SPAppstore-Repo)) so users can install and update it directly from **Homebrew -> Repositories -> Discover** without a USB stick.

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
