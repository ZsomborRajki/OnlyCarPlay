# Driver display refresh timing

[Issue #74](https://github.com/ZsomborRajki/iPlayView/issues/74) keeps the 66 ms mirror schedule. When the active mirror finds no new decoder output, it now waits up to one period instead of polling every 20 ms. The decoder registers the waiter while holding its frame lock, so the next picture can wake the worker immediately. Startup and the fallback without a worker event retain 20 ms polling. Identical pixels in a new decoder frame still count as activity for scheduling.

A longer timeout would extend the delay if a signal were missed. One period keeps this bound within the existing wait during playback. After a failed owner read, the recheck wakes the mirror worker only if playback stays interrupted. This lets a camera takeover release the display before the timeout while a successful recheck avoids an unnecessary handoff. The decoder generation and visibility checks still guard every submission.

## ARM emulator comparison

Each row covers two simulated seconds after warmup. Wakeups count returns from the mirror worker's event wait. Flip intervals measure writes to the two display addresses, and center intervals measure consecutive draw submissions.

| Input | Wait returns, old → new | Flips, old → new | Flip interval, both | Center draws, both | Center p95 interval, both |
| --- | ---: | ---: | ---: | ---: | ---: |
| No decoder output | 100 → 30 | 0 → 0 | — | 0 | — |
| 60 fps | 30 → 30 | 30 → 30 | 66 ms | 120 | 20.35 ms |
| 60 fps with 95 ms added per mirror frame | 15 → 15 | 15 → 15 | 132 ms | 120 | 20.46 ms |

The injected delay occurs on the first display register read after conversion. Skipping expired deadlines already halves the mirror rate in this workload. No extra overload delay was added. Both builds resumed at 66 ms and showed the first new pixel in the same simulated tick as the first decoder output in five idle-to-motion transitions. The emulator charges no elapsed time for conversion or driver work unless a delay is injected.

Run these checks after a default build. For the original measurements, build revision `ddfd7ba` with the same test file and append `--legacy-idle` to the first command. That flag changes only the expected number of idle wakeups.

```sh
build/tools/bin/python tests/test_unit.py clusteridle
build/tools/bin/python tests/test_unit.py clusterfallback
build/tools/bin/python tests/test_unit.py clustercadence
```

The timing tests also cover 32-bit tick rollover, late timers, a 150 ms stall, the 20 ms minimum flip spacing, camera takeover and stop. These results do not establish energy savings or latency on a head unit. For a parked comparison, alternate matching builds with [diagnostics](https://github.com/ZsomborRajki/iPlayView/issues/70) enabled. Compare `mirror_flip_interval`, `mirror_decode_to_flip`, `draw_interval` and dropped frames for the same phone and content. Check the first update after a pause and the camera handoff separately, since session histograms cannot isolate a single transition.
