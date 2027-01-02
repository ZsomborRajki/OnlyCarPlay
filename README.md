# OnlyCarPlay

Full-screen Apple CarPlay for Volvo head units with Sensus IHU 3.2.

> [!CAUTION]
> **Use at your own risk.** Unofficial software can damage your head unit. OnlyCarPlay is only for **Sensus IHU 3.2** with working factory wired CarPlay and OpenGL ES 3.

Not affiliated with Volvo Cars or Apple.

## Features

| Feature | Worked in a car |
| --- | --- |
| CarPlay on the full screen | Cable and wireless adapter, but not every adapter |
| Full screen without unplugging an iPhone that is already connected | Cable and wireless adapter |
| Pinch to zoom | Yes |
| Opens with the car, if it was the last app in its tile | Yes |
| CarPlay returns after the reversing camera | Yes |
| The iPhone's map on the 12-inch driver display | Cable and Ottocast Mini CP88 |
| Title and artist of the song under that map | Cable and Ottocast Mini CP88 |
| Camera icon in CarPlay that opens the car's camera | Cable and wireless adapter, with a 360° camera |
| CarPlay returns after calls and messages of the car | Not confirmed yet |

| Wireless adapter | CarPlay | Map on the driver display | Song on the driver display |
| --- | --- | --- | --- |
| Ottocast Mini CP88 (CP88-TC2 and CP88-TC3) | Yes | Yes | Yes |
| FEXIER X1 | Yes | No | Yes |
| CarlinKit Mini X, CarlinKit 4.0 (CP2A-T) | Since v1.8.4 | No | Yes |
| CarlinKit Mini Ultra | Yes | No | Not confirmed yet |
| IJEUF GC6 | Does not connect | No | No |

Apple Maps, Google Maps and Waze show their map on the driver display. TomTom does not, not even by cable.

## Install

Install only while parked. You need [Homebrew (SPAppstore)](https://github.com/aaayd/SPAppstore#install) on the head unit.

**Through Homebrew**

1. In Homebrew, open **Repositories**, tap **Add repository** and type `ZsomborRajki/OnlyCarPlay`.
2. Open **Apps** and install **OnlyCarPlay**.
3. Open OnlyCarPlay with your iPhone unplugged. Connect it at the full-screen USB prompt.

**From USB**

1. Make sure that your unit is IHU 3.2. Homebrew may not block a USB package on other units.
2. Copy the `.vbf` from the [latest release](https://github.com/ZsomborRajki/OnlyCarPlay/releases/latest) to the root of a FAT32 USB stick.
3. Plug the stick into the car. In Homebrew, open **Repositories**, tap **Install from USB** and select the file.
4. Open OnlyCarPlay with your iPhone unplugged. Connect it at the full-screen USB prompt.

To remove it, tap **OnlyCarPlay** in Homebrew and choose **Uninstall**.

OnlyCarPlay is licensed under GPL v2, see [LICENSE](LICENSE). [NOTICE.txt](NOTICE.txt) has the third-party credits and licenses.
