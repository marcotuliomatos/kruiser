pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

QQC2.CheckBox {
    id: root

    property bool interactive: true
    property bool textAnimationEnabled: true

    property string displayedText: text
    property string incomingText: text
    property bool ready: false

    checkable: interactive
    activeFocusOnTab: interactive
    focusPolicy: interactive ? Qt.StrongFocus : Qt.NoFocus

    function updateText() {
        if (!ready || displayedText === text) {
            displayedText = text
            incomingText = text
            return
        }

        if (!textAnimationEnabled) {
            textTransition.stop()
            displayedText = text
            incomingText = text
            labelViewport.resetPositions()
            return
        }

        if (textTransition.running) {
            textTransition.complete()
        }
        incomingText = text
        labelViewport.resetPositions()
        textTransition.restart()
    }

    Component.onCompleted: {
        displayedText = text
        incomingText = text
        ready = true
    }

    onTextChanged: updateText()
    onTextAnimationEnabledChanged: {
        if (!textAnimationEnabled && textTransition.running) {
            textTransition.complete()
        }
    }

    contentItem: Item {
        id: labelViewport

        readonly property real indicatorSpace: root.indicator
            ? root.indicator.width + root.spacing
            : 0

        implicitWidth: Math.max(
            displayedLabel.implicitWidth,
            incomingLabel.implicitWidth
        ) + indicatorSpace
        implicitHeight: Math.max(
            root.implicitIndicatorHeight,
            displayedLabel.implicitHeight,
            incomingLabel.implicitHeight
        )
        clip: true

        function resetPositions() {
            displayedLabel.y = 0
            incomingLabel.y = -height
        }

        component OptionLabel: QQC2.Label {
            x: root.mirrored ? 0 : labelViewport.indicatorSpace
            width: labelViewport.width - labelViewport.indicatorSpace
            height: labelViewport.height
            font: root.font
            color: root.palette.windowText
            opacity: root.enabled ? 1 : 0.6
            horizontalAlignment: root.mirrored
                ? Text.AlignRight
                : Text.AlignLeft
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap
            elide: Text.ElideRight
            Accessible.ignored: true
        }

        OptionLabel {
            id: displayedLabel

            text: root.displayedText
        }

        OptionLabel {
            id: incomingLabel

            y: -height
            text: root.incomingText
        }
    }

    ParallelAnimation {
        id: textTransition

        NumberAnimation {
            target: displayedLabel
            property: "y"
            to: labelViewport.height
            duration: Kirigami.Units.longDuration
            easing.type: Easing.InOutCubic
        }

        NumberAnimation {
            target: incomingLabel
            property: "y"
            to: 0
            duration: Kirigami.Units.longDuration
            easing.type: Easing.InOutCubic
        }

        onFinished: {
            root.displayedText = root.incomingText
            labelViewport.resetPositions()
        }
    }
}
