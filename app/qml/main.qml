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
    property int unknownMenu: 0
    property int slow: -1

    signal fullScreenAsked()
    signal touched(int at)
    signal slowAsked()

    property bool compact: layoutState === 3
    property bool full: layoutState === 4 && safeX === 10 && safeY === 56 && safeWidth === 748 && safeHeight === 856
    property bool showing: full && !fault && !covered && !stopping && !reconnecting && live === 2 && pictureHeight > 0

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
        if (full && reconnecting === 1) return "Connecting to CarPlay..."
        if (full && reconnecting === 2) return "CarPlay did not come back. Unplug your iPhone or adapter and plug it in again."
        if (full && reconnecting) return "Reconnecting CarPlay for full screen. This takes about 15 seconds. Leave your iPhone or adapter plugged in."
        if (full && car === 1) return "Connect your iPhone or wireless adapter by USB to start CarPlay."
        if (full) return requested ? "Opening CarPlay..." : "iPhone connected. CarPlay opens by itself within two minutes."
        if (car === 2 && size !== 2) return "iPhone connected. CarPlay reconnects for full screen when you open it."
        if (car === 2) return "iPhone connected."
        return "Tap Open full screen to launch CarPlay."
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
                y: view.compact ? 18 : 212
                smooth: true
            }

            Text {
                id: title
                x: view.compact ? 126 : 36
                y: view.compact ? 16 : 404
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
                y: view.compact ? 66 : 494
                width: view.compact ? parent.width - 154 : parent.width - 80
                horizontalAlignment: title.horizontalAlignment
                text: view.message
                color: "#b8cbd4"
                wrapMode: Text.WordWrap
                font.pixelSize: view.compact ? 22 : 29
            }

            Text {
                objectName: "camera"
                visible: view.unknownMenu !== 0
                x: view.compact ? 28 : 40
                width: parent.width - 2 * x
                anchors.bottom: parent.bottom
                anchors.bottomMargin: view.compact ? 112 : 46
                horizontalAlignment: title.horizontalAlignment
                text: "The Camera icon does not support this version of Sensus: " + ("0000000" + (view.unknownMenu >>> 0).toString(16).toUpperCase()).slice(-8)
                color: "#b8cbd4"
                wrapMode: Text.WordWrap
                font.pixelSize: view.compact ? 20 : 24
            }

            Item {
                objectName: "slow"
                visible: view.compact && view.slow >= 0
                x: 28
                width: parent.width - 56
                height: 76
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 108

                Text {
                    anchors.left: parent.left
                    anchors.right: knob.left
                    anchors.rightMargin: 20
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Open the camera when I slow down"
                    color: "#ffffff"
                    wrapMode: Text.WordWrap
                    font.pixelSize: 26
                }

                Rectangle {
                    id: knob
                    objectName: "knob"
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 92
                    height: 52
                    radius: 26
                    color: view.slow === 1 ? "#edf3f6" : "#263239"

                    Rectangle {
                        x: view.slow === 1 ? parent.width - width - 6 : 6
                        anchors.verticalCenter: parent.verticalCenter
                        width: 40
                        height: 40
                        radius: 20
                        color: view.slow === 1 ? "#0b1318" : "#a9b7bf"
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    onClicked: view.slowAsked()
                }
            }

            Rectangle {
                id: action
                objectName: "action"
                visible: view.compact
                x: 28
                width: parent.width - 56
                height: 76
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 20
                radius: 16
                enabled: !view.fault && !view.stopping && view.car > 0 && view.live !== -6 && !view.launching
                color: !enabled ? "#263239" : press.pressed ? "#cfdce2" : "#edf3f6"

                Text {
                    objectName: "label"
                    anchors.centerIn: parent
                    text: view.stopping ? "Stopping..."
                          : view.launching ? "Opening..."
                          : view.car === 0 ? "Checking..."
                          : action.enabled ? "Open full screen" : "Unavailable"
                    font.pixelSize: 28
                    font.bold: true
                    color: action.enabled ? "#0b1318" : "#a9b7bf"
                }

                MouseArea {
                    id: press
                    anchors.fill: parent
                    onClicked: view.fullScreenAsked()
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
                onPressed: view.touched(((mouseX + 1) << 16) | mouseY)
            }
        }
    }
}
