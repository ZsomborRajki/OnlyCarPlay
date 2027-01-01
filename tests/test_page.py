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

PKG = str(Path(__file__).resolve().parents[1] / "build" / "onlycarplay" / "pkg")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
warnings, failed, touches, full, slow = [], [], [], [], []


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


root.touched.connect(touches.append)
root.fullScreenAsked.connect(lambda: full.append(1))
root.slowAsked.connect(lambda: slow.append(1))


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
    check(what, touches == list(expected) and not full, (touches, full))
    touches.clear()


def says():
    return part("message").property("text")


def label():
    return part("label").property("text")


def no_button():
    tap("action")
    return not part("action").isVisible() and not full and not touches


check("no removal help or close or two-finger elements",
      not part("help") and not part("removal") and not part("close") and not part("pairDiag") and not hasattr(root, "closeAsked"))
check("no settings or cluster toggle properties or controls remain",
      not hasattr(root, "cluster") and not hasattr(root, "settingsOpen") and
      not hasattr(root, "clusterMode") and not hasattr(root, "clusterTrim") and
      not part("cluster") and not part("clusterState") and
      not part("settings") and not part("settingsButton") and not part("settingsDone") and
      not part("modalCluster") and not part("modalClusterState") and
      not part("clusterView") and not part("settingsSummary") and
      not part("preset0") and not part("preset32") and
      not part("trimMinus") and not part("trimPlus") and not part("trimValue") and
      not part("frame0") and not part("frame2"))

place(3)
look("checking")
tap("action")
check("disabled while checking", not full and not touches and not part("action").isEnabled())

tell(car=1, launching=1)
look("launching-tile")
check("launching state disables tile button and shows Opening", label() == "Opening..." and not part("action").isEnabled())

tell(launching=0)
look("tile")
check("compact tile offers Open full screen", label() == "Open full screen" and part("action").isEnabled())

tell(covered=1)
check("overlay hides launcher", not part("box").isVisible())
tell(covered=0)
tap("action")
check("compact action asks for full screen", full == [1])
full.clear()

place(4)
tell(size=2, requested=1)
look("waiting")
check("waiting full screen shows the USB hint, and no button", "USB" in says() and no_button())
for reconnecting, text in ((3, "Leave your iPhone or adapter plugged in"), (4, "Leave your iPhone or adapter plugged in"), (2, "did not come back")):
    tell(reconnecting=reconnecting)
    look("reconnecting-%d" % reconnecting)
    check("the page says how the reconnection goes (%d)" % reconnecting, text in says() and no_button())
tell(reconnecting=0)


for car, live in ((1, 0), (2, 0), (2, 1)):
    tell(reconnecting=1, car=car, live=live, requested=1, size=2)
    look(f"adapter-wait-{car}-{live}")
    check("adapter startup keeps a connection prompt", says() == "Connecting to CarPlay..." and no_button())
    check("adapter wait does not forward touches", not part("touch").isVisible() or not part("touch").isEnabled())
tell(covered=1)
check("a protected overlay hides the adapter prompt", not part("box").isVisible())
tell(covered=0, reconnecting=0, car=1, live=0)
check("ordinary connection prompt returns after adapter wait", "USB" in says())

tell(size=0, requested=0, car=2)
look("pause")
check("between two tries the page says that CarPlay opens by itself", "opens by itself" in says() and no_button())
tell(requested=1)
check("and during one that it is opening", says() == "Opening CarPlay..." and no_button())
tell(requested=0)
place(3)
look("connected-tile")
check("the tile of a connected phone says that CarPlay reconnects", "reconnects" in says() and label() == "Open full screen")
place(4)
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
did("touch inside stock picture sends single press", (375 << 16) | 240)

tell(size=2, pictureHeight=856)
look("live")
check("full picture uses transparent box with no overlays",
      part("box").property("color").alpha() == 0 and not part("launcher").isVisible() and not part("reconnect").isVisible())
check("touch covers full 748x856 picture",
      part("touch").property("enabled") and part("touch").width() == 748 and part("touch").height() == 856)
tap("touch")
did("touch inside full picture sends single press", (375 << 16) | 428)

tell(covered=1)
check("overlay disables touch immediately", not part("box").isVisible() and not part("touch").property("enabled"))
tell(covered=0, stopping=1)
check("stopping disables touch", not part("touch").property("enabled"))
tell(stopping=0, live=3, pictureHeight=0)
check("paused hides box and touch", not part("box").isVisible() and not part("touch").property("enabled"))

tell(live=0, requested=0, pictureHeight=0)
for status in (-7, -4, -3, -2, -1):
    tell(live=status)
    look("error%d" % status)
    check("error %d is said, with what the app does about it" % status,
          says().endswith(" Trying again...") and no_button())
place(3)
check("after an error the tile opens full screen as before", label() == "Open full screen" and part("action").isEnabled())

tell(live=-6, car=-1)
for state, name in ((4, "full"), (3, "tile")):
    place(state)
    look("restore-failed-" + name)
    check("a failed restore asks for nothing (%s)" % name,
          says() == "Getting CarPlay back..." and not part("action").isEnabled())

for code, text in ((0x1A2B3C4D, "1A2B3C4D"), (0x00C0FFEE, "00C0FFEE"), (0xE9F4A4E9 - (1 << 32), "E9F4A4E9")):
    tell(live=0, car=2, size=0, requested=0, unknownMenu=code)
    for state in (4, 3):
        place(state)
        look("unknown-menu-%s-%d" % (text, state))
        check("the page shows the code of a menu that is not known (%s, %d)" % (text, state),
              part("camera").isVisible() and part("camera").property("text").endswith(" " + text))
    check("and it stands above the button", part("camera").y() + part("camera").height() <= part("action").y(), part("camera").y())
place(4)
tell(live=2, size=2, requested=1, pictureHeight=856)
check("and never over CarPlay", not part("camera").isVisible())
tell(live=0, requested=0, pictureHeight=0, unknownMenu=0)
check("and nothing for the known one", not part("camera").isVisible())

place(3)
check("no camera switch before the car's menu is known", not part("slow").isVisible())
for car in (1, 2):
    for on in (0, 1):
        tell(car=car, slow=on)
        look("slow-%d-%d" % (car, on))
        check("the tile has the camera switch (%d, %d)" % (car, on), part("slow").isVisible() and
              (part("knob").childItems()[0].x() > 20) == bool(on) and
              part("message").mapRectToScene(part("message").boundingRect()).bottom() <= part("slow").mapRectToScene(part("slow").boundingRect()).top() and
              part("slow").y() + part("slow").height() < part("action").y())
        tap("slow")
        check("a tap on it asks for the other choice, and for nothing else", slow == [1] and not full and not touches, (slow, full, touches))
        slow.clear()
place(4)
tell(live=2, size=2, requested=1, pictureHeight=856)
check("and it is never over CarPlay", not part("slow").isVisible())
tell(live=0, requested=0, pictureHeight=0)
look("slow-full")
check("nor on the full page", not part("slow").isVisible())
tell(slow=-1)

tell(live=0, car=-3)
place(4)
look("rival-full")
check("rival app message in full view", "Another CarPlay app" in says() and no_button())
place(3)
look("rival-tile")
check("rival app message fits cleanly in compact tile", "Another CarPlay app" in says() and not part("action").isEnabled())

tell(live=0, car=-2)
for state in (4, 3):
    place(state)
    look("unsupported-%d" % state)
    check("unsupported unit disables action (%d)" % state, "unsupported" in says() and not part("action").isEnabled())

for fault, text in ((-1, "Opening OnlyCarPlay again..."), (1, "The picture cannot be drawn."),
                    (2, "The video decoder does not respond."), (3, "The driver display does not respond.")):
    tell(live=-6, car=-1, fault=fault)
    for state in (4, 3):
        place(state)
        check("one line says what is wrong, without a button (%d, %d)" % (fault, state),
              says() == text and part("message").property("lineCount") == 1 and not part("action").isEnabled())
tell(live=0, fault=0)

tell(car=1, safeX=10, safeY=56, safeWidth=748, safeHeight=480, freeY=56, layoutState=4)
check("an unexpected layout is said, without a button", "unsupported" in says() and no_button())

check("no warnings from QML", not warnings, warnings)
sys.exit(1 if failed else 0)
