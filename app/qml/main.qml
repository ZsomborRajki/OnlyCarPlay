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
    property int clusterMode: 0
    property int clusterTrim: 32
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

    function modeName(m) {
        return m === 0 ? "Full" : m === 1 ? "Mid" : m === 2 ? "1:1" : "Tall"
    }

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

                Rectangle {
                    id: clusterView
                    objectName: "clusterView"
                    visible: view.cluster > 0
                    anchors.right: clusterState.left
                    anchors.rightMargin: 18
                    anchors.verticalCenter: parent.verticalCenter
                    width: view.compact ? 136 : 156
                    height: view.compact ? 42 : 48
                    radius: 10
                    color: viewPress.pressed ? "#294d54" : "#0f2327"
                    border.width: 1
                    border.color: "#68d8be"

                    Text {
                        objectName: "clusterViewLabel"
                        anchors.centerIn: parent
                        text: view.modeName(view.clusterMode) + " +" + view.clusterTrim
                        font.pixelSize: view.compact ? 19 : 21
                        font.bold: true
                        color: "#68d8be"
                    }

                    MouseArea {
                        id: viewPress
                        anchors.fill: parent
                        onClicked: view.full ? view.command(8, 1) : view.command(5, (view.clusterMode + 1) % 4)
                    }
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

            Text {
                objectName: "settingsSummary"
                x: 36
                y: 92
                width: parent.width - 72
                text: "Driver HUD: " + view.modeName(view.clusterMode) + " / Trim " + view.clusterTrim + " px"
                font.pixelSize: 24
                color: "#68d8be"
            }

            Rectangle {
                id: modalCluster
                objectName: "modalCluster"
                x: 36
                y: 148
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
                    anchors.right: parent.right
                    anchors.rightMargin: 24
                    anchors.verticalCenter: parent.verticalCenter
                    text: view.cluster > 0 ? "ON" : view.cluster === -2 ? "RETRY" : view.cluster === -1 ? "UNAVAIL" : "OFF"
                    font.pixelSize: 25
                    font.bold: true
                    color: view.cluster > 0 ? "#68d8be" : view.cluster < 0 ? "#e6b87c" : "#8fa3ad"
                }
            }

            Text {
                x: 36
                y: 252
                text: "Full HUD presets"
                font.pixelSize: 24
                color: "#9fb4bd"
            }

            Row {
                x: 36
                y: 292
                spacing: 9
                Repeater {
                    model: [0, 24, 32, 44, 60]
                    Rectangle {
                        objectName: "preset" + modelData
                        width: 128
                        height: 76
                        radius: 14
                        property bool active: view.clusterMode === 0 && view.clusterTrim === modelData
                        color: pArea.pressed ? "#294d54" : active ? "#16353a" : "#121d23"
                        border.width: 2
                        border.color: active ? "#68d8be" : "#2c3d45"

                        Text {
                            anchors.centerIn: parent
                            text: "Full +" + modelData
                            font.pixelSize: 22
                            font.bold: true
                            color: parent.active ? "#68d8be" : "#dce6eb"
                        }

                        MouseArea {
                            id: pArea
                            anchors.fill: parent
                            onClicked: {
                                view.command(5, 0)
                                view.command(7, modelData)
                            }
                        }
                    }
                }
            }

            Text {
                x: 36
                y: 398
                text: "Bottom trim (hide dock edge)"
                font.pixelSize: 24
                color: "#9fb4bd"
            }

            Item {
                x: 36
                y: 438
                width: parent.width - 72
                height: 82

                Rectangle {
                    objectName: "trimMinus"
                    x: 0
                    width: 180
                    height: parent.height
                    radius: 14
                    color: tmPress.pressed ? "#294d54" : "#15232a"
                    border.width: 2
                    border.color: "#2c3d45"

                    Text {
                        anchors.centerIn: parent
                        text: "- 4 px"
                        font.pixelSize: 28
                        font.bold: true
                        color: "#ffffff"
                    }

                    MouseArea {
                        id: tmPress
                        anchors.fill: parent
                        onClicked: view.command(7, Math.max(0, view.clusterTrim - 4))
                    }
                }

                Text {
                    objectName: "trimValue"
                    anchors.centerIn: parent
                    text: view.clusterTrim + " px"
                    font.pixelSize: 34
                    font.bold: true
                    color: "#ffffff"
                }

                Rectangle {
                    objectName: "trimPlus"
                    anchors.right: parent.right
                    width: 180
                    height: parent.height
                    radius: 14
                    color: tpPress.pressed ? "#294d54" : "#15232a"
                    border.width: 2
                    border.color: "#2c3d45"

                    Text {
                        anchors.centerIn: parent
                        text: "+ 4 px"
                        font.pixelSize: 28
                        font.bold: true
                        color: "#ffffff"
                    }

                    MouseArea {
                        id: tpPress
                        anchors.fill: parent
                        onClicked: view.command(7, Math.min(140, view.clusterTrim + 4))
                    }
                }
            }

            Text {
                x: 36
                y: 550
                text: "Framing"
                font.pixelSize: 24
                color: "#9fb4bd"
            }

            Row {
                x: 36
                y: 590
                spacing: 12
                Repeater {
                    model: ["Full", "Mid", "1:1", "Tall"]
                    Rectangle {
                        objectName: "frame" + index
                        width: 160
                        height: 76
                        radius: 14
                        property bool active: view.clusterMode === index
                        color: fArea.pressed ? "#294d54" : active ? "#16353a" : "#121d23"
                        border.width: 2
                        border.color: active ? "#68d8be" : "#2c3d45"

                        Text {
                            anchors.centerIn: parent
                            text: modelData
                            font.pixelSize: 25
                            font.bold: true
                            color: parent.active ? "#68d8be" : "#dce6eb"
                        }

                        MouseArea {
                            id: fArea
                            anchors.fill: parent
                            onClicked: view.command(5, index)
                        }
                    }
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
            enabled: view.showing && !view.modalOpen
            visible: enabled

            MouseArea {
                anchors.fill: parent
                onPressed: view.command(3, 1)
            }
        }

        MouseArea {
            objectName: "settingsButton"
            anchors.horizontalCenter: parent.horizontalCenter
            y: 0
            width: 124
            height: 52
            z: 2
            enabled: view.showing && !view.modalOpen
            visible: enabled
            onClicked: view.command(8, 1)
        }
    }
}
