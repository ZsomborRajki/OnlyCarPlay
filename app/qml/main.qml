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
    property int stopping: 0
    property int covered: 0
    property int live: 0
    property int pictureHeight: 0
    property int cluster: 1
    property int launching: 0
    property int canRestart: 0
    property int settingsOpen: 0

    signal fullScreenAsked()
    signal command(int what, int value)

    property bool compact: layoutState === 3
    property bool full: layoutState === 4 && safeX === 10 && safeY === 56 && safeWidth === 748 && safeHeight === 856
    property bool showing: full && !covered && !stopping && live === 2 && pictureHeight > 0
    property bool waiting: full && requested === 1
    property bool modalOpen: full && settingsOpen !== 0 && !covered && !stopping

    function activate() {
        if (live === -6 && canRestart) command(6, 1)
        else if (waiting) command(2, 0)
        else if (compact) fullScreenAsked()
        else if (full) command(2, 1)
    }

    property string message: {
        if (stopping) return "Returning control to Sensus..."
        if (live === -6) return canRestart ? "Could not confirm Sensus recovery. Tap Restart to try again."
                                           : "Could not confirm Sensus recovery. Switch to another app, then reopen iPlayView."
        if (!compact && !full) return "This display layout is unsupported."
        if (car === -3) return "Another CarPlay app is already running. Close it and try again."
        if (car === -2) return "This version of Sensus CarPlay is unsupported."
        if (car === -1) return "Sensus CarPlay is unavailable."
        if (!car) return "Connecting to Sensus CarPlay..."
        if (launching && compact) return "Opening full screen..."
        if (live === -7) return "CarPlay touch input is unavailable."
        if (live === -5) return "The last start was interrupted. Try again when parked."
        if (live === -4) return "The video decoder is unavailable."
        if (live === -3) return "No picture received. Check the USB cable."
        if (live === -2) return "Sensus CarPlay did not respond."
        if (live === -1) return "The CarPlay video stream is unavailable."
        if (waiting && car === 1) return "Connect your iPhone by USB to start CarPlay."
        if (waiting) return "Opening CarPlay..."
        if (car === 2 && size !== 2) return "iPhone connected. Reconnect USB for full screen."
        if (car === 2) return "iPhone connected."
        return full ? "Connect your iPhone by USB or tap Open CarPlay."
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
        clip: !view.showing || view.modalOpen
        color: view.showing && !view.modalOpen && view.pictureHeight >= 856 ? "transparent" : "#000000"

        Rectangle {
            objectName: "launcher"
            anchors.fill: parent
            visible: !view.showing && !view.modalOpen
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
                text: "iPlayView"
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
                id: clusterToggle
                objectName: "cluster"
                visible: (view.full || view.compact) && view.car > 0 && !view.stopping && view.live !== -6
                x: view.compact ? 28 : 36
                width: parent.width - (view.compact ? 56 : 72)
                height: view.compact ? 64 : 76
                anchors.bottom: action.top
                anchors.bottomMargin: view.compact ? 14 : 18
                radius: 14
                color: clusterPress.pressed ? "#22343d" : view.cluster > 0 ? "#162d32" : "#121d23"
                border.width: 2
                border.color: view.cluster > 0 ? "#68d8be" : view.cluster < 0 ? "#c9975b" : "#2c3d45"

                MouseArea {
                    id: clusterPress
                    anchors.fill: parent
                    onClicked: view.command(4, (view.cluster > 0 || view.cluster === -1) ? 0 : 1)
                }

                Text {
                    x: 22
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Driver display map"
                    font.pixelSize: view.compact ? 24 : 27
                    color: "#e6eff2"
                }

                Text {
                    id: clusterState
                    objectName: "clusterState"
                    anchors.right: parent.right
                    anchors.rightMargin: 22
                    anchors.verticalCenter: parent.verticalCenter
                    text: view.cluster > 0 ? "ON" : view.cluster === -2 ? "RETRY" : view.cluster === -1 ? "UNAVAIL" : "OFF"
                    font.pixelSize: view.compact ? 22 : 25
                    font.bold: true
                    color: view.cluster > 0 ? "#68d8be" : view.cluster < 0 ? "#e6b87c" : "#8fa3ad"
                }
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
                enabled: !view.stopping && (
                    (view.live === -6 && view.canRestart !== 0 && (view.compact || view.full)) ||
                    (view.car > 0 && view.live !== -6 && ((view.compact && !view.requested && !view.launching) || view.full))
                )
                color: !enabled ? "#263239"
                       : view.waiting ? (press.pressed ? "#3e4e58" : "#27353e")
                       : press.pressed ? "#cfdce2" : "#edf3f6"

                Text {
                    objectName: "label"
                    anchors.centerIn: parent
                    text: (view.stopping || (view.compact && view.requested)) ? "Stopping..."
                          : (view.live === -6 && view.canRestart !== 0) ? "Restart"
                          : view.waiting ? "Cancel"
                          : view.launching && view.compact ? "Opening..."
                          : view.car === 0 ? "Checking..."
                          : !action.enabled ? "Unavailable"
                          : view.live < 0 ? "Try again"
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

        Rectangle {
            id: settingsModal
            objectName: "settings"
            anchors.fill: parent
            visible: view.modalOpen
            enabled: view.settingsOpen === 1
            gradient: Gradient {
                GradientStop { position: 0; color: "#121c22" }
                GradientStop { position: 1; color: "#090e12" }
            }

            Text {
                id: settingsTitle
                x: 36
                y: 36
                width: parent.width - 72
                text: "iPlayView Settings"
                font.pixelSize: 42
                font.bold: true
                color: "#ffffff"
            }

            Rectangle {
                id: modalCluster
                objectName: "modalCluster"
                x: 36
                y: 124
                width: parent.width - 72
                height: 76
                radius: 14
                color: modalClusterPress.pressed ? "#22343d" : view.cluster > 0 ? "#162d32" : "#121d23"
                border.width: 2
                border.color: view.cluster > 0 ? "#68d8be" : view.cluster < 0 ? "#c9975b" : "#2c3d45"

                MouseArea {
                    id: modalClusterPress
                    anchors.fill: parent
                    onClicked: view.command(4, (view.cluster > 0 || view.cluster === -1) ? 0 : 1)
                }

                Text {
                    x: 24
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Driver display map"
                    font.pixelSize: 27
                    color: "#e6eff2"
                }

                Text {
                    objectName: "modalClusterState"
                    anchors.right: parent.right
                    anchors.rightMargin: 24
                    anchors.verticalCenter: parent.verticalCenter
                    text: view.cluster > 0 ? "ON" : view.cluster === -2 ? "RETRY" : view.cluster === -1 ? "UNAVAIL" : "OFF"
                    font.pixelSize: 25
                    font.bold: true
                    color: view.cluster > 0 ? "#68d8be" : view.cluster < 0 ? "#e6b87c" : "#8fa3ad"
                }
            }

            Rectangle {
                id: settingsDone
                objectName: "settingsDone"
                x: 36
                width: parent.width - 72
                height: 92
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 36
                radius: 16
                color: donePress.pressed ? "#cfdce2" : "#edf3f6"

                Text {
                    anchors.centerIn: parent
                    text: "Done"
                    font.pixelSize: 32
                    font.bold: true
                    color: "#0b1318"
                }

                MouseArea {
                    id: donePress
                    anchors.fill: parent
                    onClicked: view.command(8, 0)
                }
            }
        }

        Text {
            objectName: "appVersion"
            visible: !view.showing || view.modalOpen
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
            visible: view.showing && !view.modalOpen && view.pictureHeight <= 480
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
            enabled: view.showing && view.settingsOpen !== 1
            visible: enabled

            MouseArea {
                anchors.fill: parent
                onPressed: view.command(3, ((mouseX + 1) << 16) | mouseY)
            }
        }

        MouseArea {
            objectName: "settingsButton"
            anchors.horizontalCenter: parent.horizontalCenter
            y: 0
            width: 124
            height: 52
            z: 2
            enabled: view.showing && view.settingsOpen !== 1
            visible: enabled
            onClicked: view.command(8, 1)
        }
    }
}
