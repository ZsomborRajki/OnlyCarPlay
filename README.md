# OnlyCarPlay

Full-screen Apple CarPlay for Volvo head units with Sensus IHU 3.2.

> [!CAUTION]
> **Use at your own risk.** Unofficial software can damage your head unit. OnlyCarPlay is only for **Sensus IHU 3.2** with working factory wired CarPlay and OpenGL ES 3.

Not affiliated with Volvo Cars or Apple.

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
