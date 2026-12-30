# iPlayView

The simplest, most stable and most efficient CarPlay app for one head unit. It does CarPlay and nothing else.

## Must always work

1. **Full screen.** CarPlay at 748 x 856 with the native feel: 60 pictures a second, immediate touch, pinch to zoom.
2. **Map on the driver display.** The iPhone's own map, on the 12-inch cluster.
3. **Auto connect.** It opens with the car and fills the screen when the iPhone connects, by cable or through a wireless adapter.
4. **Hands free.** It recovers by itself. No button, setting or question stands between the driver and CarPlay.

The car comes first: the reversing camera, calls and the car's own messages take the screen at once, and CarPlay returns after them. On exit or failure the car gets its display, sizes and touch back.

If CarPlay cannot be recovered, the app may relaunch itself. It never reboots the head unit.

## Target

- Sensus IHU 3.2 only: Windows Embedded Compact 7, ARMv7, Qt 5.1, a 768 x 1024 screen.
- `DiPO.exe` with checksum `4971FD1F` only. With anything else, change nothing and say so on the page.
- PowerVR Rogue Hood, OpenGL ES 3.0 build 1.2, EGL 1.4. `EGL_KHR_image` works. The driver does not advertise `EGL_KHR_fence_sync`, but its functions resolve and the app depends on them. There is no `GL_OES_EGL_image_external`, `GL_EXT_texture_rg` or timer query.
- Video is decoded by `OMX.RENESAS.VIDEO.DECODER.H264` and drawn without a copy.

## Code

- **Less is better.** Prefer deleting to adding. Add no layer, option, build flag, callback or helper with a single user.
- One path for one unit. No fallback for hardware that is not the target, and no code for a case that cannot happen.
- **No comments or docstrings**, not even for an unusual trick. No docs folder and no long README. Explanations, measurements and test steps go in the pull request description.
- The code that runs in the car belongs in `src/`, and we understand every line of it. Add no dependency. When code comes from another project, take only what is used, make it ours, and keep its credit and licence in `NOTICE.txt`.
- Nothing from the car's firmware goes into the repository, a pull request or a release. Branches named `local/` are never pushed.

## Stability

- This code writes into the memory of a running car program. Write only to an address whose content was just checked, and check that the write arrived.
- Think of the worst moment for each change: the iPhone unplugged, the camera coming on, `DiPO.exe` ending, the app closing, halfway through.
- Every wait has an end, and every state has a way out that needs no user.
- A bug fix comes with a story in `tests/test_unit.py` that fails without it.
- The emulator knows only what it was taught. Never call something tested in the car when it was not. Name what still has to be checked there.

## Performance

- Live performance decides. Install size does not matter.
- Measure before and after, and put both in the pull request. Do not optimise what was not measured.
- While nothing changes, do nothing: no copy, wake, call into the system or read of `DiPO.exe` that repeats without a reason.
- Nothing may delay the centre picture. The driver map gives way first.
- Never raise a number in `tests/speed.json` to get a change in.

## Build and test

```sh
python3 -m venv build/tools && build/tools/bin/pip install -r requirements-dev.txt
git submodule update --init
build/tools/bin/python build.py
for t in unit page package map_rows speed speed_checks meter; do build/tools/bin/python tests/test_$t.py || break; done
```

`build.py` comes first, because the tests run the built program in an ARM emulator. `tests/test_unit.py <story>` runs one story. `build.py usb <letters>` makes the USB file, and the letters must differ from those of the version in the car.

## Changes

- One subject for each branch and pull request, from `main`. Work in a worktree under `build/`.
- All tests pass before a push. Report a failure as it is.
- Do not merge, change the version, edit `spappstore.json` or make a release unless the user asks for it.
