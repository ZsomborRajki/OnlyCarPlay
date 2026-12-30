    property int reportStatus: 0
    onReportStatusChanged: {
        exportButton.feedback = reportStatus > 1
        if (exportButton.feedback) clearFeedback.restart()
    }

    Binding {
        target: action
        property: "visible"
        value: !(view.compact && exportButton.visible)
    }

    Rectangle {
        id: exportButton
        objectName: "exportButton"
        parent: box
        visible: !view.stopping && !view.reconnecting && view.live <= 0 && (view.full ||
                 (view.compact && view.car < 0 && !action.enabled))
        enabled: view.reportStatus !== 1
        x: view.compact ? action.x : 36
        y: view.compact ? action.y : 22
        width: view.compact ? action.width : Math.max(0, Math.min(490, appVersion.x - x - 24))
        height: view.compact ? action.height : 82
        radius: 16
        z: 1
        color: exportPress.pressed ? "#3e4e58" : "#1c2b34"

        property bool feedback: false
        Timer {
            id: clearFeedback
            interval: 6000
            onTriggered: exportButton.feedback = false
        }
        Text {
            objectName: "exportLabel"
            anchors.centerIn: parent
            width: Math.max(0, parent.width - 32)
            horizontalAlignment: Text.AlignHCenter
            fontSizeMode: Text.HorizontalFit
            minimumPixelSize: 20
            text: view.reportStatus === 1 ? "Exporting..."
                  : !exportButton.feedback ? "Export report to USB"
                  : view.reportStatus === 2 ? "Report saved to USB"
                  : view.reportStatus === 3 ? "No USB drive found"
                  : view.reportStatus === 4 ? "Report not ready"
                  : "Export failed. Try again."
            font.pixelSize: 28
            color: "#edf3f6"
        }
        MouseArea {
            id: exportPress
            anchors.fill: parent
            onClicked: view.command(9, 1)
        }
    }
