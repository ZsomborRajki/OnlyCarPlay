# Center frame scheduling under backlog

Run these stories after the [local build](../README.md#build-and-test-locally).

```sh
build/tools/bin/python tests/test_unit.py frame_delay
build/tools/bin/python tests/test_unit.py frame_delay8
build/tools/bin/python tests/test_unit.py backlog_boundary
```

The first two stories trace each picture from its write to the simulated DiPO ring through OMX input and output to the center `glDrawArrays` call. Each window sends 120 pictures over two seconds with an IDR every 30 pictures and allows 500 ms to drain. Steady playback runs at 60 fps. Bursts deliver four pictures together every 66.67 ms. The fence test withholds swap callbacks and delays completion by 150 ms. The backlog test allows one decoder output every 80 ms until the drain begins.

## Unicorn results

The table compares beta 10 at `38d671d` with the independent 15 fps map fixture on the simulated 12.3-inch cluster. Both runs use the same center workload. Age measures ring write to draw submission. Gap measures consecutive center submissions. Values are p95 in simulated milliseconds. Skips include decoded pictures superseded by newer ones.

| Workload | Beta 10 age | Map age | Beta 10 gap | Map gap | Beta 10 skips | Map skips |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Steady | 3.78 | 4.03 | 20.00 | 20.66 | 0 | 0 |
| Bursts | 4.03 | 4.03 | 70.25 | 70.25 | 90 | 90 |
| Delayed fences | 155.36 | 154.04 | 36.00 | 36.00 | 6 | 6 |
| Backlog | 677.11 | 677.11 | 80.00 | 80.00 | 93 | 91 |

With allocation profiling enabled in both runs, tracked peak storage rose from 14,562,568 to 17,348,615 bytes. The 8-inch run peaked at 12,104,968 bytes. The profiler counts local allocations, OMX payloads, GL texture storage and driver display surfaces. It excludes static data, stacks, allocator overhead, shared mappings and private driver memory.

The separate speed benchmark presents 30 map frames and 120 center frames in two seconds. Executed ARM code rose from about 70.4 million to 338.8 million bytes. The `map_cadence` scenario adds 20 ms of display work per update and checks that the player sustains the requested rate. The new `copied` counter measures explicit `memcpy` bytes only. The previous heap write hook crashes Unicorn during software decoding, so total memory writes cannot be compared.

The simulated clock excludes actual CPU and GPU execution time, OS scheduling and panel scanout. [Matched reports from the parked unit](graphics-diagnostic.md) are needed to measure the cost of the new player on hardware.
