# GPU conversion for the 12.3-inch driver display

**Decision for [#71](https://github.com/ZsomborRajki/iPlayView/issues/71) — keep NEON as the default.** The opt-in prototype can render directly into simulated display buffers. Actual IHU 3.2 render-target support, cache coherence, scanout and timings remain unverified. The experimental build also exceeds the current OpenGL call budget. No factory receiver, pairing, audio, Siri, call or steering-wheel logic changes.

## What the driver must support

The center display already imports an OMX NV12 buffer as a packed BGRA8888 native pixmap and samples it through an EGLImage. The additional capability needed here is **writing to the same storage that DTD1 scans out**. A successful texture import alone provides no evidence of that capability.

The prototype wraps each 16-byte-aligned GraphicsLib mapping in a preserved native-pixmap EGLImage. It tries a GLES2 texture color attachment, then an EGLImage-backed renderbuffer when the relevant driver exports exist. Each framebuffer must be complete. Before the first flip of **each** back buffer, it draws a gradient, waits for a fence and checks 16 mapped pixels for orientation and channel order. It then checks a converted frame at those positions against the source NV12 values. It repeats these checks on replacement targets and after context loss. The probe samples CPU mappings and never submits the gradient to DTD1. Steady-state conversion uses no CPU pixel conversion, upload or framebuffer readback. The existing center display startup test still uses glReadPixels.

Sampling can detect some tiled layouts, private copies and stale data. It cannot prove coherent scanout, exclude internal driver copies or verify that the driver accepts these mappings safely. Unicorn models GLES and EGL calls in Python. It does not compile the shader or emulate GPU execution time.

## Ownership and synchronization

- Only a confirmed 12.3-inch cluster can allocate the two private 640 × 480 pixmaps. The 8-inch path bypasses DTD1 and cluster GPU work.
- The worker requests one back buffer at a time. Qt draws the center image and mirror from the same cached decoder texture. The decoder slot fence follows both draws. A separate mirror fence gates presentation, with nonblocking polling and a one-second request timeout.
- The worker retains the existing generation, cover and visibility checks before writing either display register. The crop starts at x = 54 for a 748-pixel source and y = 338 for 856 lines or y = 0 for 480 lines. The shader uses one chroma sample per 2 × 2 block and the NEON coefficients.
- Import, probe or fence failure disables the experiment for the session. A clean detach allows CPU conversion to resume. On camera takeover or stop the worker restores the car's addresses before freeing the surfaces. Qt drains outstanding work during teardown. If cleanup cannot be confirmed, the worker retains the mappings and stops mirroring to avoid freeing or writing live GPU storage.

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

## Reproduce locally

Run from the repository root with the development environment described in the README. The speed stories print the raw counters. The first speed budget check should flag the GLES call increase. Keep the existing baseline.

```sh
IPLAYVIEW_GPU_CLUSTER=1 build/tools/bin/python build.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_unit.py speed
build/tools/bin/python tests/test_speed.py

build/tools/bin/python build.py
build/tools/bin/python tests/test_unit.py
build/tools/bin/python tests/test_unit.py speed
build/tools/bin/python tests/test_speed.py
```

## Before enabling on a vehicle

On an IHU bench, first verify native pixmap import, fences and coherent linear writes to both private targets with presentation disabled. Then compare framing, color bars, motion, camera takeover and return, context recreation and exit restoration against NEON. Verify both original DTD1 addresses after teardown and confirm the 8-inch bypass separately. Reject any path requiring a per-frame readback or a CPU copy.

Use [#70](https://github.com/ZsomborRajki/iPlayView/issues/70) for matched baseline runs with mirroring on and off. Build diagnostics and this experiment separately. A device comparison still needs GPU-path timing from draw submission to observed fence completion and from decoder output to successful flip, alongside NEON conversion duration, frame counts, median and p95. No IHU timing was collected here.
