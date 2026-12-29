#!/usr/bin/env python3
import os
import sys
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QPoint, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

PKG = str(Path(__file__).resolve().parents[1] / "build" / "iplayview" / "pkg")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
warnings, failed, commands, full = [], [], [], []


def broken(*what):
    traceback.print_exception(*what)
    sys.stdout.flush()
    os._exit(1)


sys.excepthook = broken


def check(what, ok, seen=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(seen)))
    if not ok:
        failed.append(what)


app = QGuiApplication(sys.argv[:1])
if sys.platform == "darwin":
    app.setFont(QFont("Helvetica Neue"))
qInstallMessageHandler(lambda kind, where, text: warnings.append(text))
view = QQuickView()
view.setResizeMode(QQuickView.SizeRootObjectToView)
view.resize(768, 1024)
view.setColor(Qt.transparent)
view.setSource(QUrl.fromLocalFile(os.path.join(PKG, "qml", "main.qml")))
view.show()
root = view.rootObject()


def part(name, among=None):
    for item in [root] if among is None else among.childItems():
        found = item if item.objectName() == name else part(name, item)
        if found:
            return found


root.command.connect(lambda what, value: commands.append((what, value)))
root.fullScreenAsked.connect(lambda: full.append(1))


def tell(**values):
    for k, v in values.items():
        root.setProperty(k, v)
    QTest.qWait(60)


def place(state):
    x, y, w, h, free = (8, 320, 748, 576, 499) if state == 3 else (10, 56, 748, 856, 56)
    tell(safeX=x, safeY=y, safeWidth=w, safeHeight=h, freeY=free, layoutState=state)


def look(name):
    box, areas = part("box"), []
    inside = box.mapRectToScene(box.boundingRect())

    def walk(item):
        if not item.isVisible():
            return
        text = item.property("text")
        if text or item.property("label"):
            r = item.mapRectToScene(item.boundingRect())
            r.setWidth(min(r.width(), item.property("contentWidth") or r.width()))
            check("%s: inside: %s" % (name, text or item.property("label")), inside.contains(r) and not item.property("truncated"), r)
            areas.append((r, text or item.property("label")))
        if not item.property("label"):
            for c in item.childItems():
                walk(c)

    walk(box)
    for i, (a, s) in enumerate(areas):
        for b, t in areas[i + 1:]:
            if a.intersects(b):
                check("%s: '%s' and '%s' are apart" % (name, s, t), False, (a, b))
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        view.grabWindow().copy(inside.toAlignedRect()).save(os.path.join(SHOTS, name + ".png"))


def tap(name):
    item = part(name)
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, item.mapToScene(QPoint(int(item.width() / 2), int(item.height() / 2))).toPoint())
    QTest.qWait(30)


def did(what, *expected):
    check(what, commands == list(expected), commands)
    commands.clear()


def says():
    return part("message").property("text")


def label():
    return part("label").property("text")


check("no removal help or close or two-finger elements",
      not part("help") and not part("removal") and not part("close") and not part("pairDiag") and not hasattr(root, "closeAsked"))
check("no framing or trim properties or controls remain",
      not hasattr(root, "clusterMode") and not hasattr(root, "clusterTrim") and
      not part("clusterView") and not part("settingsSummary") and
      not part("preset0") and not part("preset32") and
      not part("trimMinus") and not part("trimPlus") and not part("trimValue") and
      not part("frame0") and not part("frame2"))

place(3)
look("checking")
tap("action")
check("disabled while checking", not full and not commands and not part("action").isEnabled())

tell(car=1, launching=1)
look("launching-tile")
check("launching state disables tile button and shows Opening", label() == "Opening..." and not part("action").isEnabled())
check("cluster toggle is visible on compact tile and defaults ON",
      part("cluster").isVisible() and part("clusterState").property("text") == "ON")

tell(launching=0)
look("tile")
check("compact tile offers Open full screen", label() == "Open full screen" and part("action").isEnabled())
tap("cluster")
did("cluster toggle works on compact tile", (4, 0))
tell(cluster=0)
check("cluster shows OFF when disabled", part("clusterState").property("text") == "OFF")
tap("cluster")
did("cluster re-enable works on compact tile", (4, 1))
tell(cluster=1)

tell(covered=1)
check("overlay hides launcher", not part("box").isVisible())
tell(covered=0)
tap("action")
check("compact action asks for full screen", full == [1])
full.clear()

place(4)
tell(size=2, requested=1)
look("waiting")
check("waiting full screen shows USB hint, cluster toggle, and Cancel",
      "USB" in says() and label() == "Cancel" and part("cluster").isVisible())
tap("action")
did("Cancel stops waiting", (2, 0))

tell(size=0, requested=0, car=2)
look("ready")
check("connected phone shows reconnect hint and Open CarPlay", "Reconnect" in says() and label() == "Open CarPlay")
tell(cluster=-1)
check("unavailable cluster shows UNAVAIL", part("clusterState").property("text") == "UNAVAIL")
tap("cluster")
did("tapping UNAVAIL clears to OFF", (4, 0))
tell(cluster=-2)
check("held cluster shows RETRY", part("clusterState").property("text") == "RETRY")
tap("cluster")
did("tapping RETRY enables cluster", (4, 1))
tell(cluster=1)

tap("action")
did("full view action starts CarPlay", (2, 1))
tell(live=1, requested=1, size=1)
look("connecting")
tell(live=2, pictureHeight=480)
look("reconnect")
check("stock picture keeps black letterbox and reconnect hint",
      part("box").property("color").alpha() == 255 and part("reconnect").isVisible() and
      part("reconnect").y() > part("touch").y() + part("touch").height())
tap("reconnect")
did("reconnect text does not forward touch")
tap("touch")
did("touch inside stock picture sends single press", (3, (375 << 16) | 240))

tell(size=2, pictureHeight=856)
look("live")
check("full picture uses transparent box with no overlays",
      part("box").property("color").alpha() == 0 and not part("launcher").isVisible() and not part("reconnect").isVisible())
check("touch covers full 748x856 picture",
      part("touch").property("enabled") and part("touch").width() == 748 and part("touch").height() == 856)
tap("touch")
did("touch inside full picture sends single press", (3, (375 << 16) | 428))
tap("settingsButton")
did("top-center overlay pill opens settings without forwarding CarPlay touch", (8, 1))
tell(settingsOpen=1)
look("settings")
check("settings modal hides CarPlay touch area and pill",
      part("settings").isVisible() and part("modalCluster").isVisible() and
      part("modalClusterState").property("text") == "ON" and
      not part("touch").property("enabled") and not part("settingsButton").isVisible())
tap("modalCluster")
did("settings toggle turns driver display map off", (4, 0))
tell(cluster=0)
check("settings toggle shows OFF when disabled", part("modalClusterState").property("text") == "OFF")
tap("modalCluster")
did("settings toggle turns driver display map back on", (4, 1))
tell(cluster=1)
check("settings toggle shows ON when re-enabled", part("modalClusterState").property("text") == "ON")
tap("settingsDone")
did("Done closes settings modal", (8, 0))
tell(settingsOpen=2)
check("the closing modal still covers video and releases touch",
      part("settings").isVisible() and not part("settings").property("enabled") and part("touch").property("enabled"))
tap("touch")
did("touch during the final copy goes to CarPlay", (3, (375 << 16) | 428))
tell(settingsOpen=0)

tell(covered=1)
check("overlay disables touch immediately", not part("box").isVisible() and not part("touch").property("enabled"))
tell(covered=0, stopping=1)
check("stopping disables touch", not part("touch").property("enabled"))
tell(stopping=0, live=3, pictureHeight=0)
check("paused hides box and touch", not part("box").isVisible() and not part("touch").property("enabled"))

tell(live=0, requested=0, pictureHeight=0)
for status in range(-5, 0):
    tell(live=status)
    look("error%d" % status)
    check("retry available after error %d" % status, label() == "Try again" and part("action").isEnabled())
    tap("action")
    did("retry sends start", (2, 1))

tell(live=-7)
check("missing touch support is visible and allows a retry",
      "touch input is unavailable" in says() and label() == "Try again" and part("action").isEnabled())
tap("action")
did("touch error retry sends start", (2, 1))

tell(live=-6, car=-1, canRestart=0)
look("restore-failed-full")
check("non-restartable restore failed advises switching apps and disables action",
      "Switch to another app" in says() and "Unplug" not in says() and not part("action").isEnabled())
place(3)
look("restore-failed-tile")
check("non-restartable restore failed fits cleanly in compact tile",
      "Switch to another app" in says() and not part("action").isEnabled())
tell(canRestart=1)
look("restore-restart-tile")
check("restartable restore failed shows Restart button on tile",
      "Tap Restart" in says() and label() == "Restart" and part("action").isEnabled())
tap("action")
did("tapping Restart on tile sends reset command", (6, 1))
place(4)
look("restore-restart-full")
check("restartable restore failed shows Restart button in full view",
      "Tap Restart" in says() and label() == "Restart" and part("action").isEnabled())
tap("action")
did("tapping Restart in full view sends reset command", (6, 1))
tell(canRestart=0)

tell(live=0, car=-3)
place(4)
look("rival-full")
check("rival app message disables action in full view", "Another CarPlay app" in says() and not part("action").isEnabled())
place(3)
look("rival-tile")
check("rival app message fits cleanly in compact tile", "Another CarPlay app" in says() and not part("action").isEnabled())

tell(live=0, car=-2)
place(4)
look("unsupported")
check("unsupported unit disables action", "unsupported" in says() and not part("action").isEnabled())

tell(car=1, safeX=10, safeY=56, safeWidth=748, safeHeight=480, freeY=56, layoutState=4)
check("unexpected layout disables action", "unsupported" in says() and not part("action").isEnabled())

check("no warnings from QML", not warnings, warnings)
sys.exit(1 if failed else 0)
