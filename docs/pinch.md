# Native pinch-to-zoom on IHU 3.2

**Status** — The package binds a live touch provider to the injected CarPlay library code from [CarPlay Core](https://github.com/nis057489/Sensus-CarPlay-Core). While waiting for USB on build `4971FD1F`, that provider offers the two-contact descriptor and notes where the picture is. After the phone accepts two fingers, each library report is sent on the library's own thread. A posted 12-byte app report is used when one is waiting; otherwise the injected hook adds the second finger from DiPO's touch list. The ARM emulator still supplies its own provider for the gesture checks. No parked head unit or iPhone has been tested with this implementation.

The goal is for the phone to zoom the map under the fingers while labels and CarPlay controls keep their normal size. The app leaves the center video and driver display unchanged. Both fingers can travel sideways together without invoking Home, following the [CarPlay Core change](https://github.com/nis057489/Sensus-CarPlay-Core/commit/a62ac742bca98ed83584305b17cd41362e021b88). The pinned submodule already contains that change. The live provider installs that injection helper and uses it for negotiation and report delivery.

## Touch provider

The packaged app fills `multitouch` from [pinch.h](../src/pinch.h) before startup unless a provider is already present. The live provider owns the phone-facing negotiation and delivery through the injected code, following CarPlay Core's pinch path: set `pinch`, note the picture place, and send reports from the library's `deviceEvent` hook. It must keep the agreed format valid for the entire connection, including when Sensus takes control. If injection is unavailable, the offer is declined and factory touch stays in place.

1. While waiting for USB on build `4971FD1F`, iPlayView calls `offer` with the 119-byte HID descriptor and the current poll time from `GetTickCount`. Reserve the descriptor for the next connection only. Return a unique nonzero token or zero if unavailable. Decline if connection setup has already started or the receiver cannot guarantee the report format.
2. At phone connection, `accepted` must return 1 only if the current phone negotiated the supplied descriptor for that token. When iPlayView regains ownership from another app it can call `accepted` again. Confirm the same connection, and reject a token if the phone disconnected or was replaced. A phone already connected at launch, a declined offer, an incomplete provider or build `0F5D5C05` keeps factory touch. Unrecognized builds retain the existing launch guard.
3. For an accepted connection, `report` receives the token and exactly 12 bytes. Each six-byte contact carries its fixed ID (0 or 1), a down byte and little-endian X and Y in the range 0–32767. Read or copy the bytes before returning. Return 1 on success. Reject expired tokens. A failed send triggers an all-up report in the same format.
4. `close` retires the token on disconnection, aborted setup, loss of the receiver or shutdown. Cancel pending offers and discard queued input for that token. A new setup observed without an idle USB prompt ends the previous connection and keeps factory touch. The control worker handles negotiation and close. Reports normally come from the touch worker and can also accompany handoff or close.

Qt confirms the initial press. The existing swipe fallback also works if Qt misses the press. The worker follows at most 64 recent samples, groups motion at the same timestamp and releases a missing contact after 150 ms. Either finger can lift first. The surviving finger keeps its ID. Popups, camera, calls and Home release both contacts. No control or preference changes the format mid-connection.

## Verification

After the [local build](../README.md#build-and-test-locally), run the touch scenarios with the normal package.

```sh
for story in pinch pinch_history pinch_cancel pinch_fallback pinch_failure pinch_incomplete pinch_stock \
             pinch_reconnect pinch_handoff pinch_press touchorder touchhistory swipes
do
  build/tools/bin/python tests/test_unit.py "$story" || exit 1
done
```

The emulator checks the reports the stub provider receives. Actual zoom and app support still require a parked IHU 3.2.

1. Record the IHU build, iOS version, map app and version, and whether the connection is wired or through an adapter. Start with Apple Maps on iOS 26 as suggested in [issue #96](https://github.com/ZsomborRajki/iPlayView/issues/96). Record each other app separately.
2. Open iPlayView with the phone disconnected. Connect at the USB prompt. Pinch inward and outward at the center and near each edge. Check the center of the zoom, label and control sizes, parallel motion and both lift orders.
3. Interrupt separate gestures with a popup, camera, call, Home and unplug. Check for immediate release, correct Sensus control and a clean first tap on return. Repeat one-finger drags and swipes.
4. To check single touch, disconnect, connect the phone to factory CarPlay first and then open iPlayView. Confirm normal one-finger input. To negotiate again, unplug and reconnect at the iPlayView USB prompt.
