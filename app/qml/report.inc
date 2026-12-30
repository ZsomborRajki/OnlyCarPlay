    property int reportStatus: 0
    onReportStatusChanged: {
        exportButton.feedback = reportStatus > 1
        if (exportButton.feedback) clearFeedback.restart()
    }

    Rectangle {
        id: exportButton
        objectName: "exportButton"
        parent: box
        visible: view.full && !view.stopping && view.live <= 0
        enabled: view.reportStatus !== 1
        x: 36
        y: 22
        width: 490
        height: 82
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
