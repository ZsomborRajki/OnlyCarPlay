# Checking the visible driver display crop

[Issue #73](https://github.com/ZsomborRajki/iPlayView/issues/73) stays opt-in with `IPLAYVIEW_CROP_CHECK=1`. The experiment saves work on repeated crops. Continuous scrolling adds work and the larger staging buffers could increase cache pressure on the head unit. The default keeps row-pair staging.

## ARM emulator results

Each window covers two seconds after startup, with 120 new 748 × 856 frames decoded and drawn on the center display. The mirror samples every 66 ms. The table shows default → experiment. Each conversion covers the full 640 × 480 image.

| Visible content | Samples | Conversions | Flips | ARM code bytes executed | Mirror pixel traffic in bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Static | 30 | 30 → 0 | 30 → 0 | 70,156,462 → 24,652,402 | 152,236,800 → 55,468,800 |
| Eight luma samples change every 12 frames | 30 | 30 → 11 | 30 → 11 | 70,153,688 → 43,547,100 | 152,236,800 → 94,343,680 |
| Horizontal scrolling | 31 | 31 → 31 | 31 → 31 | 72,414,744 → 72,683,514 | 157,311,360 → 157,351,040 |

Unicorn counts executed code across the app. Pixel traffic is a calculation of logical reads and writes, excluding scanout, cache effects, stack and driver activity. The standard speed counter for writes omits static staging arrays.

- Both builds read 720 × 644 bytes from the decoder and write that much to staging per sample. The four alignment bytes per row sit outside the comparison.
- A conversion reads 460,800 staged bytes, writes 1,228,800 BGRA bytes and copies them to the display mapping, adding one read and one write of the BGRA image.
- The check reads 1,280 bytes per compared row across the two snapshots. Equal crops visit 720 rows, changed map samples visit 241 and scrolling visits one. A change in the last chroma row costs the full comparison and conversion.
- The experiment reserves two 463,692-byte snapshots in static storage. The linked data section grew by 925,248 bytes relative to the default build. The allocation profiler excludes this storage.

## Refresh and ownership

The sequence check still runs first. The experiment releases the decoder slot immediately after staging. It compares all visible Y and UV bytes until a difference appears. A match can skip a conversion only after the 30 successful startup flips that clear `plane.try`, with the same decoder and cover generation, both display registers pointing to the expected front buffer and the correct plane order. A displaced plane triggers normal validation and refresh. Reopening starts with a fresh conversion. The 8-inch path bypasses mirroring.

## Reproduce

Run from the root with the development environment in the README. Use the standard staged BGRA path for conversion counts.

```sh
for check in 0 1; do
  IPLAYVIEW_CROP_CHECK=$check build/tools/bin/python build.py &&
  build/tools/bin/python tests/test_unit.py clusteridentical &&
  build/tools/bin/python tests/test_unit.py clustercost &&
  build/tools/bin/python tests/test_speed.py || exit 1
done
build/tools/bin/python build.py
```

These results establish emulator work only. Before enabling the check by default, measure memory and playback on IHU 3.2 with matching static, map and scrolling runs. Use [playback diagnostics](https://github.com/ZsomborRajki/iPlayView/issues/70) for center pacing, drops and median and p95 conversion and flip times. Conversion timings include staging and comparison on frames that flip. Skipped checks contribute no timing sample, so measure total CPU separately.
