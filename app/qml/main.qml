import QtQuick 2.0

Item {
    id: view
    width: 768
    height: 1024

    property int safeX: 0
    property int safeY: 0
    property int safeWidth: 0
    property int safeHeight: 0
    property int freeY: 0
    property int layoutState: 0
    property int car: 0
    property int size: 0
    property int requested: 0
    property int reconnecting: 0
    property int stopping: 0
    property int covered: 0
    property int live: 0
    property int pictureHeight: 0
    property int launching: 0
    property int fault: 0

    signal fullScreenAsked()
    signal command(int what, int value)

    property bool compact: layoutState === 3
    property bool full: layoutState === 4 && safeX === 10 && safeY === 56 && safeWidth === 748 && safeHeight === 856
    property bool showing: full && !fault && !covered && !stopping && !reconnecting && live === 2 && pictureHeight > 0
    property bool waiting: full && requested === 1

    function activate() {
        if (waiting) command(2, 0)
        else if (compact) fullScreenAsked()
        else if (full) command(2, 1)
    }

    property string message: {
        if (fault === -1) return "Opening OnlyCarPlay again..."
        if (fault === 1) return "The picture cannot be drawn."
        if (fault === 2) return "The video decoder does not respond."
        if (fault === 3) return "The driver display does not respond."
        if (stopping) return "Returning control to Sensus..."
        if (live === -6) return "Getting CarPlay back..."
        if (!compact && !full) return "This display layout is unsupported."
        if (car === -3) return "Another CarPlay app is running. OnlyCarPlay goes on when it is closed."
        if (car === -2) return "This version of Sensus CarPlay is unsupported."
        if (car === -1) return "Sensus CarPlay is unavailable. Trying again..."
        if (!car) return "Connecting to Sensus CarPlay..."
        if (launching && compact) return "Opening full screen..."
        if (full && live < 0) return (live === -7 ? "CarPlay touch input is unavailable."
                                      : live === -4 ? "The video decoder is unavailable."
                                      : live === -3 ? "No picture received."
                                      : live === -2 ? "Sensus CarPlay did not respond."
                                      : "The CarPlay video stream is unavailable.") + " Trying again..."
        if (waiting && reconnecting === 1) return "Connecting to CarPlay..."
        if (waiting && reconnecting === 2) return "CarPlay did not come back. Unplug your iPhone or adapter and plug it in again."
        if (waiting && reconnecting) return "Reconnecting CarPlay for full screen. This takes about 15 seconds. Leave your iPhone or adapter plugged in."
        if (waiting && car === 1) return "Connect your iPhone or wireless adapter by USB to start CarPlay."
        if (waiting) return "Opening CarPlay..."
        if (car === 2 && size !== 2) return "iPhone connected. CarPlay reconnects for full screen when you open it."
        if (car === 2) return "iPhone connected."
        return full ? "Connect your iPhone or wireless adapter by USB, or tap Open CarPlay."
                    : "Tap Open full screen to launch CarPlay."
    }

    Rectangle {
        id: box
        objectName: "box"
        visible: (view.compact || view.layoutState === 4) && width > 0 && height > 0 && view.live !== 3 && !view.covered
        x: view.safeX
        y: view.freeY
        width: view.safeWidth
        height: Math.max(0, view.safeY + view.safeHeight - y)
        clip: !view.showing
        color: view.showing && view.pictureHeight >= 856 ? "transparent" : "#000000"

        Rectangle {
            objectName: "launcher"
            anchors.fill: parent
            visible: !view.showing
            gradient: Gradient {
                GradientStop { position: 0; color: "#121c22" }
                GradientStop { position: 1; color: "#090e12" }
            }

            Image {
                id: mark
                source: "../tile_icon.png"
                width: view.compact ? 82 : 164
                height: width
                x: view.compact ? 28 : (parent.width - width) / 2
                y: view.compact ? 18 : 132
                smooth: true
            }

            Text {
                id: title
                x: view.compact ? 126 : 36
                y: view.compact ? 16 : 324
                width: view.compact ? parent.width - 154 : parent.width - 72
                horizontalAlignment: view.compact ? Text.AlignLeft : Text.AlignHCenter
                text: "OnlyCarPlay"
                font.pixelSize: view.compact ? 38 : 56
                font.bold: true
                color: "#ffffff"
            }

            Text {
                objectName: "message"
                x: view.compact ? 126 : 40
                y: view.compact ? 66 : 414
                width: view.compact ? parent.width - 154 : parent.width - 80
                horizontalAlignment: title.horizontalAlignment
                text: view.message
                color: "#b8cbd4"
                wrapMode: Text.WordWrap
                font.pixelSize: view.compact ? 22 : 29
            }

            Rectangle {
                id: action
                objectName: "action"
                x: view.compact ? 28 : 36
                width: parent.width - (view.compact ? 56 : 72)
                height: view.compact ? 76 : 96
                anchors.bottom: parent.bottom
                anchors.bottomMargin: view.compact ? 20 : 36
                radius: 16
                enabled: !view.fault && !view.stopping && view.car > 0 && view.live !== -6 &&
                         ((view.compact && !view.requested && !view.launching) || view.full)
                color: !enabled ? "#263239"
                       : view.waiting ? (press.pressed ? "#3e4e58" : "#27353e")
                       : press.pressed ? "#cfdce2" : "#edf3f6"

                Text {
                    objectName: "label"
                    anchors.centerIn: parent
                    text: (view.stopping || (view.compact && view.requested)) ? "Stopping..."
                          : view.waiting ? "Cancel"
                          : view.launching && view.compact ? "Opening..."
                          : view.car === 0 ? "Checking..."
                          : !action.enabled ? "Unavailable"
                          : view.live < 0 ? "Try now"
                          : view.full ? "Open CarPlay" : "Open full screen"
                    font.pixelSize: view.compact ? 28 : 32
                    font.bold: true
                    color: !action.enabled ? "#a9b7bf" : view.waiting ? "#ffffff" : "#0b1318"
                }

                MouseArea {
                    id: press
                    anchors.fill: parent
                    onClicked: view.activate()
                }
            }
        }

        Text {
            id: appVersion
            objectName: "appVersion"
            visible: !view.showing
            anchors.right: parent.right
            anchors.rightMargin: view.compact ? 28 : 36
            anchors.top: parent.top
            anchors.topMargin: 20
            text: "v@APP_VERSION@"
            font.pixelSize: view.compact ? 18 : 20
            color: "#b8cbd4"
        }

        Text {
            objectName: "reconnect"
            visible: view.showing && view.pictureHeight <= 480
            x: 36
            width: parent.width - 72
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 46
            text: "Reconnect your iPhone by USB for full screen."
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            font.pixelSize: 28
            color: "#c5d3d9"
        }

        Item {
            objectName: "touch"
            anchors.centerIn: parent
            width: parent.width
            height: view.pictureHeight
            enabled: view.showing
            visible: enabled

            MouseArea {
                anchors.fill: parent
                onPressed: view.command(3, ((mouseX + 1) << 16) | mouseY)
            }
        }
    }
}
