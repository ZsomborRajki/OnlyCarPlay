# Independent driver map on IHU 3.2

**Development status** — The player works with a recorded H.264 map in the ARM emulator. This build has no supported source of live second-display video on the IHU. The car keeps control of the driver display. The app does not copy center screen pixels to it. No setting, file or reconnect can add the missing feed.

The target is PowerVR Rogue Hood, OpenGL ES 3.0 build `1.2.WINEC7@2829345`. The player accepts the 12.3-inch cluster on build `4971FD1F`. The emulator also checks the 8-inch cluster and `0F5D5C05` stay under factory control. No physical unit, iOS version, wired connection or wireless adapter has been verified for this feature.

## Player behavior

With a provider, the app requests a 640 × 384 map at 15 fps automatically while waiting for the phone. The center screen continues to request 60 fps through OMX. The map uses FFmpeg on a lower-priority worker. NEON converts planar 4:2:0 to BGRA in pairs of rows at offset 40 in a 640 × 480 surface. Only the latest eligible image is presented.

The app waits for an independently decodable frame and a visible factory map layer before taking the display. Home, camera, calls, a discontinuity, disconnect or a 1.5 second stall return the layer to Volvo. After a silent stall, a fresh IDR can reuse a matching SPS/PPS pair from a successfully decoded picture on the same open feed. If more than ten center pictures queue for 100 ms, drawing stops. Another 300 ms of sustained pressure stops decoding. A new phone connection clears the suspension.

If a previous run left a display ownership record, recovery waits for the supported firmware and cluster size even without a video provider. After three seconds it checks an unknown cluster size every 1.5 seconds. A failed driver open or restore gets up to three retries at the same interval. Recovery restores only addresses that still match the app's saved buffers and checks both after the write. A pending recovery blocks map playback. The driver accepts both addresses in a single write, so concurrent changes by another display owner still need hardware testing.

## Input contract

A trusted provider must supply all three callbacks in `map_source` before cluster initialization. The normal executable leaves them unset. The test harness supplies a recorded stream from the pinned [CarPlay Core revision](https://github.com/nis057489/Sensus-CarPlay-Core/tree/3af7ee71da7107512d27d4cacdf362418efec1b7/tests/data) and checks the rendered pixels against its luminance reference. The package excludes the recording.

- `open` returns success when ready and receives the requested dimensions, rate and an event to signal when data arrives.
- Supply 8-bit 4:2:0 video with limited range and a BT.601 matrix. The player assumes these values when metadata is missing or unspecified. Full range, a different matrix, or multiple SPS units in one access unit return the display to Volvo until a compatible keyframe arrives.
- `read` must return immediately. Return zero for no data or a negative value on route end, lost data or discontinuity. Otherwise return the size in bytes of one complete Annex B access unit, up to 256 KiB. Supply its local capture timestamp in milliseconds on the same clock as `GetTickCount`. Drop obsolete data at its source.
- Send SPS, PPS and IDR together on open and after a discontinuity. A partial or rejected parameter update invalidates the saved pair. If the player lacks matching sets after a stall, it waits for a complete keyframe.
- `close` stops notifications and discards queued video. Callbacks run on the map worker and must allow prompt shutdown.

See [NOTICE.txt](../NOTICE.txt) for decoder and fixture credits. The build uses the pinned software decoder, its dependencies and CarPlay Core's map injection helper; the rest of the CarPlay Core application and transport are excluded.

## Parked IHU verification still required

1. Enable **Settings → My Car → Displays → Driver Display Information → Show Map** so the factory map layer is visible without a Volvo route. Starting factory navigation may end phone guidance and vice versa, as described in [CarPlay Core’s setup notes](https://github.com/nis057489/Sensus-CarPlay-Core/blob/3af7ee71da7107512d27d4cacdf362418efec1b7/docs/how-it-works.md#L194-L197). The app never changes that setting.
2. Once a live provider is available, open iPlayView with the phone unplugged. Connect at the USB prompt. Repeat with the phone already connected. If the second display was unavailable during negotiation, disconnect and reconnect at the prompt.
3. Start an Apple Maps route, switch the center screen to Music, reroute and end guidance. Verify independent updates and the return to Volvo. Check camera, calls, Home, unplug, reconnect and exit. Stop testing if factory controls or the reversing camera fail to return.
4. Save [diagnostics](graphics-diagnostic.md) for each build and connection type. Compare center intervals, skipped frames, map decode time and memory under the same workload. Keep [#95](https://github.com/ZsomborRajki/iPlayView/issues/95) open until live video and recovery are verified.
