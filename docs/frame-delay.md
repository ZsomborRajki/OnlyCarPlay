# Center frame scheduling under backlog

Run these stories after the [local build](../README.md#build-and-test-locally).

```sh
build/tools/bin/python tests/test_unit.py frame_delay
build/tools/bin/python tests/test_unit.py frame_delay8
build/tools/bin/python tests/test_unit.py backlog_boundary
```

The first two stories trace each picture from its write to the simulated DiPO ring through OMX input and output to the center `glDrawArrays` call. Each window sends 120 pictures over two seconds with an IDR every 30 pictures and allows 500 ms to drain. Steady playback runs at 60 fps. Bursts deliver four pictures together every 66.67 ms. The fence test withholds swap callbacks and delays completion by 150 ms. The backlog test allows one decoder output every 80 ms until the drain begins.

## Unicorn results

Each pair gives p50 / p95 in simulated milliseconds. Age covers ring write through draw submission for drawn frames. Gap measures consecutive center draw submissions. Skips count pictures from the 120 inputs that never reached a center draw, including superseded decoded pictures. The baseline uses `ddfd7ba` with the same test harness. Mirroring uses the 12.3-inch cluster. The 8-inch cluster bypasses the mirror.

| Workload | Mirror | Age before | Age after | Gap before | Gap after | Skips before → after |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Steady | On | 1.72 / 4.03 | 1.72 / 4.03 | 16 / 20 | 16 / 20 | 0 → 0 |
| Steady | Off | 1.72 / 3.72 | 1.72 / 3.72 | 16 / 20 | 16 / 20 | 0 → 0 |
| Bursts | On | 1.36 / 3.72 | 1.36 / 3.72 | 66 / 70 | 66 / 70 | 90 → 90 |
| Bursts | Off | 1.36 / 4.03 | 1.36 / 4.03 | 64.31 / 69.65 | 64.31 / 69.65 | 90 → 90 |
| Delayed fences | Both | 134.70 / 200.03 | 101.36 / 155.36 | 16 / 48 | 16 / 36 | 9 → 6 |
| Backlog | On | 505.36 / 758.70 | 425.36 / 678.70 | 80 / 80 | 80 / 80 | 93 → 93 |
| Backlog | Off | 462.03 / 758.70 | 418.70 / 678.70 | 80 / 80 | 80 / 80 | 91 → 91 |

## Where frames waited

The simulated output-to-draw delay stayed at 0.03 ms. Selecting the latest decoded frame still left two earlier waits.

- When every output buffer was pinned by GPU fences, the capture thread waited up to 16 ms between checks. Checking every 4 ms only while all slots are busy costs more wakeups during saturation. Buffers still require confirmed completion and release by all readers. In the delayed-fence runs, p95 ring-to-feed time fell from 111.33 to 78 ms and p95 feed-to-output time fell from 96 to 88 ms.
- The decoder could be waiting for an input buffer when a new IDR arrived. It now rechecks the queue before taking the first buffer. It can skip a delta frame immediately followed by an IDR if the delta carries no parameter sets. Partially submitted pictures finish. Under backlog, p95 ring-to-feed time fell from 438.67 to 358.67 ms. Four queued inputs still account for 320 ms at 80 ms per output.

The simulated clock excludes GPU execution costs, actual OS scheduling and panel scanout. Compare matched [diagnostic runs](https://github.com/ZsomborRajki/iPlayView/issues/70) on a parked IHU before drawing conclusions about device latency. Device diagnostics start at ring processing, while the emulator can timestamp the producer write.
