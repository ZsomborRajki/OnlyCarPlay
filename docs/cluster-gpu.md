# GPU conversion for the 12.3-inch driver display

**[Issue #71](https://github.com/ZsomborRajki/iPlayView/issues/71) decision — no-go. Keep NEON.** The historical prototype is for Unicorn only. **Never install it on hardware.** It could delay camera takeover indefinitely or release memory still in use by the GPU. The app has no GPU cluster build option. The 8-inch bypass, factory receiver, pairing, audio, Siri, calls and steering-wheel controls remain unchanged.

## What the driver must support

The center display already imports an OMX NV12 buffer as a packed BGRA8888 native pixmap and samples it through an EGLImage. The additional capability needed here is **writing to the same storage that DTD1 scans out**. A successful texture import alone provides no evidence of that capability.

The historical prototype wraps each 16-byte-aligned GraphicsLib mapping in a preserved native-pixmap EGLImage. It tries a GLES2 texture color attachment, then an EGLImage-backed renderbuffer when the relevant driver exports exist. Each framebuffer must be complete. Before the first flip of **each** back buffer, it draws a gradient, waits for a fence and checks 16 mapped pixels for orientation and channel order. It then checks a converted frame at those positions against the source NV12 values. It repeats these checks on replacement targets and after context loss. The probe samples CPU mappings and never submits the gradient to DTD1. Steady-state conversion uses no CPU pixel conversion, upload or framebuffer readback. The existing center display startup test still uses glReadPixels.

Sampling can detect some tiled layouts, private copies and stale data. It cannot prove coherent scanout, exclude internal driver copies or verify that the driver accepts these mappings safely. Unicorn models GLES and EGL calls in Python. It does not compile the shader or emulate GPU execution time.

## Ownership and synchronization in the prototype

- Only a confirmed 12.3-inch cluster can allocate the two private 640 × 480 pixmaps. The 8-inch path bypasses DTD1 and cluster GPU work.
- The worker requests one back buffer at a time. Qt draws the center image and mirror from the same cached decoder texture. The decoder slot fence follows both draws. A separate mirror fence gates presentation, with nonblocking polling and a one-second request timeout.
- The worker retains the existing generation, cover and visibility checks before writing either display register. The crop starts at x = 54 for a 748-pixel source and y = 338 for 856 lines or y = 0 for 480 lines. The shader uses one chroma sample per 2 × 2 block and the NEON coefficients.

## Why the design failed review

- Qt can invalidate the scene graph with a live GL context and queued work. The emulator erased GL objects before this callback, masking a bug. Discarding names and destroying EGLImages and fences does not establish that GPU writes have stopped.
- Combined teardown assumed that direct texture cleanup drained the GPU whenever direct work existed. An early error before `glFinish` could skip both drains. A replacement must confirm completion, delete GL objects on the owning context and retain mappings whenever cleanup is uncertain.
- A stalled fence led the worker to detach before restoring DTD1. Even after the timeout, it could wait indefinitely for a lock held across `glFinish`. Restoration must proceed independently of GPU progress.
- When cleanup failed after DTD1 restoration, retained mappings kept `surfaces_in_use` set and blocked handoff. A replacement must track display ownership separately from deferred buffer cleanup. It must also test these failure cases with live objects and stalled GPU work.

## Emulated cost

Matched two-second full-view windows after warm-up, with 120 center frames at 748 × 856 and 30 cluster flips. Counts include the entire app. GPU writes and driver work are outside the ARM counters.

| Counter | Default NEON | GPU experiment |
| --- | ---: | ---: |
| BGRA row-pair copies | 7,200 | 0 |
| Mirror conversion draws | 0 | 31 |
| ARM code bytes executed | 70,109,104 | 2,457,218 |
| Counted memory writes in bytes | 38,901,260 | 2,037,272 |
| GLES calls | 4,800 | 5,048 |
| Thread wakeups | 1,497 | 1,613 |

The default render_nv12 path converts 240 row pairs per flip and copies 1,228,800 bytes of staged BGRA into the display mapping per flip. The GPU path can submit a draw whose flip lands outside the measurement window. GLES calls rose 5.2%, above the 2% budget. The 8-inch runs recorded zero cluster flips and 4,800 GLES calls in both builds. These counts cannot establish a latency or power benefit.

## Reproduce in Unicorn only

From the repository root with the README development environment, run

```sh
build/tools/bin/python tests/compare_cluster_gpu.py
```

The script needs historical [commit f859758](https://github.com/ZsomborRajki/iPlayView/commit/f8597580e19d13eda350d26973c39d49e79034df) in the local Git object database. If missing from a shallow or squashed checkout, run `git fetch origin f8597580e19d13eda350d26973c39d49e79034df` first. The script exports that revision to a temporary directory, builds both variants there, runs the two speed stories for each and removes the temporary files. It leaves the app build and speed baseline untouched. The comparison reports the expected budget miss. A completed run verifies the simulated workload only.

## Evidence needed to reconsider

Any future implementation needs a new teardown design. A separate bench probe would need to establish native pixmap import, fences and coherent linear writes to both private targets with presentation disabled. A subsequent evaluation would have to compare framing, color bars, motion, camera takeover and return, context recreation and exit restoration against NEON, verify both original DTD1 addresses and confirm the 8-inch bypass. Reject any path requiring a per-frame readback or CPU copy.

Use [#70](https://github.com/ZsomborRajki/iPlayView/issues/70) for matched NEON baseline runs with mirroring on and off. A device comparison still needs GPU timing from draw submission to observed fence completion and from decoder output to successful flip, alongside NEON conversion duration, frame counts, median and p95. No IHU timing was collected here.
