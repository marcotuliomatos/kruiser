pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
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

            Layout.fillWidth: true
            model: controlRoot.model
            delegate: controlRoot.comboBoxDelegate
            displayText: ""
            onActivated: index => controlRoot.activated(index)
            popup.width: comboBox.width
            popup.contentItem.clip: true

            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing

                ProfileAvatar {
                    Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                    visible: controlRoot.currentIndex >= 0
                        && controlRoot.currentIsAvatar
                    displayName: controlRoot.currentText
                    source: controlRoot.currentImageSource
                    Accessible.ignored: true
                }

                Kirigami.Icon {
                    Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                    visible: controlRoot.currentIndex >= 0
                        && !controlRoot.currentIsAvatar
                        && controlRoot.currentIconName.length > 0
                    source: controlRoot.currentIconName
                    animated: false
                    Accessible.ignored: true
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    text: controlRoot.currentText
                    color: comboBox.enabled
                        ? comboBox.palette.buttonText
                        : comboBox.palette.disabled.buttonText
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }
        }
    }
}
