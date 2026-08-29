pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import QtQuick.Templates as T
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.delegates as KirigamiAddonsDelegates
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.AbstractFormDelegate {
    id: controlRoot

    signal activated(int index)

    property var model
    property alias count: comboBox.count
    property alias currentIndex: comboBox.currentIndex
    property alias currentText: comboBox.currentText
    property alias currentValue: comboBox.currentValue
    property alias highlightedIndex: comboBox.highlightedIndex
    property alias textRole: comboBox.textRole
    property alias valueRole: comboBox.valueRole
    property string currentIconName: ""
    property url currentImageSource: ""
    property bool currentIsAvatar: false
    property Component comboBoxDelegate: KirigamiAddonsDelegates.RoundedItemDelegate {
        required property int index
        required property var model

        implicitWidth: ListView.view
            ? ListView.view.width
            : Kirigami.Units.gridUnit * 16
        text: String(model[controlRoot.textRole] ?? "")
        highlighted: controlRoot.highlightedIndex === index
    }

    focusPolicy: Qt.NoFocus
    background: null

    contentItem: ColumnLayout {
        spacing: Kirigami.Units.smallSpacing

        QQC2.Label {
            Layout.fillWidth: true
            text: controlRoot.text
            color: controlRoot.enabled
                ? Kirigami.Theme.textColor
                : Kirigami.Theme.disabledTextColor
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            Accessible.ignored: true
        }

        QQC2.ComboBox {
            id: comboBox

            readonly property bool hasCurrentAvatar:
                controlRoot.currentIndex >= 0
                && controlRoot.currentIsAvatar
            readonly property bool hasCurrentIcon:
                controlRoot.currentIndex >= 0
                && !controlRoot.currentIsAvatar
                && controlRoot.currentIconName.length > 0
            readonly property bool hasCurrentVisual:
                hasCurrentAvatar || hasCurrentIcon
            readonly property real leadingVisualPadding:
                hasCurrentVisual
                    ? Kirigami.Units.iconSizes.medium
                        + Kirigami.Units.smallSpacing
                    : 0
            readonly property real indicatorPadding:
                Kirigami.Units.iconSizes.smallMedium

            Layout.fillWidth: true
            model: controlRoot.model
            delegate: controlRoot.comboBoxDelegate
            displayText: ""
            onActivated: index => controlRoot.activated(index)
            popup.width: comboBox.width
            popup.contentItem.clip: true
            Accessible.name: controlRoot.currentText

            contentItem: T.TextField {
                id: selectedItemContent

                anchors.fill: parent
                anchors.leftMargin: comboBox.leftPadding
                anchors.rightMargin: comboBox.rightPadding
                anchors.topMargin: comboBox.topPadding
                anchors.bottomMargin: comboBox.bottomPadding
                leftPadding: comboBox.mirrored
                    ? comboBox.indicatorPadding
                    : comboBox.leadingVisualPadding
                rightPadding: comboBox.mirrored
                    ? comboBox.leadingVisualPadding
                    : comboBox.indicatorPadding
                topPadding: 0
                bottomPadding: 0
                text: selectedFontMetrics.elidedText(
                    controlRoot.currentText,
                    Text.ElideRight,
                    Math.max(0, width - leftPadding - rightPadding)
                )
                color: comboBox.enabled
                    ? comboBox.palette.buttonText
                    : comboBox.palette.disabled.buttonText
                font: comboBox.font
                horizontalAlignment: Text.AlignLeft
                verticalAlignment: Text.AlignVCenter
                readOnly: true
                autoScroll: false
                activeFocusOnPress: false
                selectByMouse: false
                cursorVisible: false
                focus: false
                enabled: false
                opacity: comboBox.enabled ? 1 : 0.3
                clip: true
                background: null
                Accessible.ignored: true

                FontMetrics {
                    id: selectedFontMetrics

                    font: selectedItemContent.font
                }
            }

            ProfileAvatar {
                width: Kirigami.Units.iconSizes.medium
                height: Kirigami.Units.iconSizes.medium
                anchors.left: comboBox.mirrored
                    ? undefined
                    : selectedItemContent.left
                anchors.right: comboBox.mirrored
                    ? selectedItemContent.right
                    : undefined
                anchors.verticalCenter:
                    selectedItemContent.verticalCenter
                visible: comboBox.hasCurrentAvatar
                opacity: comboBox.enabled ? 1 : 0.3
                displayName: controlRoot.currentText
                source: controlRoot.currentImageSource
                Accessible.ignored: true
            }

            Kirigami.Icon {
                width: Kirigami.Units.iconSizes.medium
                height: Kirigami.Units.iconSizes.medium
                anchors.left: comboBox.mirrored
                    ? undefined
                    : selectedItemContent.left
                anchors.right: comboBox.mirrored
                    ? selectedItemContent.right
                    : undefined
                anchors.verticalCenter:
                    selectedItemContent.verticalCenter
                visible: comboBox.hasCurrentIcon
                opacity: comboBox.enabled ? 1 : 0.3
                source: controlRoot.currentIconName
                animated: false
                Accessible.ignored: true
            }
        }
    }
}
