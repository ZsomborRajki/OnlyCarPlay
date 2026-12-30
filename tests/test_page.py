#!/usr/bin/env python3
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QPoint, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

PKG = str(Path(__file__).resolve().parents[1] / "build" / "iplayview" / "pkg")
HAS_REPORT = any((Path(PKG).parent / flag).read_text() == "1" for flag in ("diag", "graphics-diag"))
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
    button = part("exportButton")
    if button and button.isVisible():
        version = part("appVersion")
        status = part("exportLabel")
        rect = button.mapRectToScene(button.boundingRect())
        version_rect = version.mapRectToScene(version.boundingRect())
        check(name + ": report button clears the version", inside.contains(rect) and not rect.intersects(version_rect),
              (rect, version_rect))
        check(name + ": status fits inside the button",
              rect.contains(status.mapRectToScene(status.boundingRect())) and status.property("contentWidth") <= status.width())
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
export_button = part("exportButton")
if HAS_REPORT:
    check("export hidden on tile", export_button and not export_button.isVisible())
else:
    check("ordinary package omits report control", not export_button and not hasattr(root, "reportStatus"))
tap("action")
check("disabled while checking", not full and not commands and not part("action").isEnabled())

if HAS_REPORT:
    tell(car=-1)
    look("unavailable-tile")
    check("unavailable tile offers export in place of disabled action",
          export_button.isVisible() and not part("action").isVisible())
    tap("exportButton")
    did("tile sends only the report command", (9, 1))
    tell(car=1)
    check("working tile returns to launch", not export_button.isVisible() and part("action").isVisible())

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
check("waiting full screen shows USB hint and Cancel",
      "USB" in says() and label() == "Cancel")
if HAS_REPORT:
    check("manual export available without a phone", export_button.isVisible() and export_button.isEnabled())
    tap("exportButton")
    did("export sends only the report command", (9, 1))
    for status, expected in ((1, "Exporting"), (2, "saved"), (3, "No USB"), (4, "not ready"), (5, "failed")):
        tell(reportStatus=status)
        look("export-%d" % status)
        check("export result %d is visible" % status, expected in part("exportLabel").property("text"))
        if status == 1:
            tap("exportButton")
            did("duplicate export disabled while busy")
    tell(reportStatus=0)


def test_startup():
    button = part("startup")
    label_item = part("startupLabel")
    calls = []
    state = {"storeId": "0x000000C1", "autostart": "0x00000000"}
    post_reply = {"status": 200, "body": {"ok": True}}

    class Homebrew(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, obj, status=200):
            calls.append((self.command, self.path))
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(obj).encode())

        def do_GET(self):
            self.respond(state if self.path == "/api/state" else {})

        def do_POST(self):
            self.respond(post_reply["body"], post_reply["status"])

    def choose(expected):
        tap("startup")
        for _ in range(100):
            if expected in button.property("prompt"):
                break
            QTest.qWait(10)
        check(expected, expected in button.property("prompt"), (button.property("prompt"), calls))

    with HTTPServer(("127.0.0.1", 0), Homebrew) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        button.setProperty("homebrew", f"http://127.0.0.1:{server.server_port}/api/")
        choose("Tap to start")
        check("no change before confirmation", calls == [("GET", "/api/state")])
        state["autostart"] = "0x00000023"
        choose("Another app")
        check("respects another selection made before confirmation", len(calls) == 2 and calls[-1][0] == "GET")
        state["autostart"] = "0x00000000"
        choose("Tap to start")
        tell(covered=1)
        tell(covered=0)
        choose("Tap to start")
        check("hiding the launcher cancels confirmation", all(method == "GET" for method, _ in calls))
        choose("is on")
        state["autostart"] = "0x000000E5"
        choose("Tap to turn off")
        choose("is off")
        check("only the confirmed choices were posted", [path for method, path in calls if method == "POST"] ==
              ["/api/autostart?id=0x000000E5", "/api/autostart?id=0"])
        stick_error = "Homebrew's recovery stick is plugged in: nothing of Homebrew starts by itself now. Take it out first."
        post_reply["body"] = {"ok": False, "error": stick_error}
        choose("Tap to turn off")
        choose(stick_error)
        QTest.qWait(30)
        look("startup-error")
        btn_rect = button.mapRectToScene(button.boundingRect())
        txt_rect = label_item.mapRectToScene(label_item.boundingRect())
        check("long Homebrew error wraps cleanly inside startup button",
              label_item.property("lineCount") > 1 and
              not label_item.property("truncated") and
              btn_rect.contains(txt_rect) and
              button.height() > 82,
              (label_item.property("lineCount"), btn_rect, txt_rect))
        markup_error = "<b>Only installed apps</b><br>next"
        post_reply["body"] = {"ok": False, "error": markup_error}
        choose("Tap to turn off")
        choose(markup_error)
        QTest.qWait(30)
        check("HTML-like Homebrew error stays plain text",
              label_item.property("text") == markup_error and
              label_item.property("lineCount") == 1,
              (label_item.property("text"), label_item.property("lineCount")))
        post_reply["body"] = {"ok": False}
        choose("Tap to turn off")
        choose("Could not confirm")
        post_reply["body"] = {"ok": False, "error": "   "}
        choose("Tap to turn off")
        choose("Could not confirm")
        post_reply["status"] = 500
        post_reply["body"] = {"ok": False, "error": "Out of memory."}
        choose("Tap to turn off")
        choose("Could not confirm")
        post_reply["status"] = 200
        state.clear()
        choose("Open Homebrew")
        server.shutdown()
    choose("Open Homebrew")
    did("startup settings do not start or cancel CarPlay")


test_startup()
for car, live in ((1, 0), (2, 0), (2, 1)):
    tell(reconnecting=1, car=car, live=live, requested=1, size=2)
    look(f"adapter-wait-{car}-{live}")
    check("adapter startup keeps a cancellable connection prompt",
          says() == "Connecting to CarPlay..." and label() == "Cancel" and part("action").isEnabled())
    check("adapter wait does not forward touches", not part("touch").isVisible() or not part("touch").isEnabled())
    if HAS_REPORT:
        check("export hidden during adapter reconnection", not export_button.isVisible())
    tap("action")
    did("Cancel ends adapter reconnection", (2, 0))
tell(covered=1)
check("a protected overlay hides the adapter prompt", not part("box").isVisible())
tell(covered=0, reconnecting=0, car=1, live=0)
check("ordinary connection prompt returns after adapter wait", "USB" in says())
tap("action")
did("Cancel stops waiting", (2, 0))

tell(size=0, requested=0, car=2)
look("ready")
check("connected phone shows reconnect hint and Open CarPlay", "Reconnect" in says() and label() == "Open CarPlay")

tap("action")
did("full view action starts CarPlay", (2, 1))
tell(live=1, requested=1, size=1)
look("connecting")
if HAS_REPORT:
    check("export hidden during connection", not export_button.isVisible())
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
if HAS_REPORT:
    check("export hidden during playback", not export_button.isVisible())
check("full picture uses transparent box with no overlays",
      part("box").property("color").alpha() == 0 and not part("launcher").isVisible() and not part("reconnect").isVisible())
check("touch covers full 748x856 picture",
      part("touch").property("enabled") and part("touch").width() == 748 and part("touch").height() == 856)
tap("touch")
did("touch inside full picture sends single press", (3, (375 << 16) | 428))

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
if HAS_REPORT:
    check("restoration failures can be exported", export_button.isVisible() and export_button.isEnabled())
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
