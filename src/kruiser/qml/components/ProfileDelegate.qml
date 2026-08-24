import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

QQC2.ItemDelegate {
    id: root

    required property int index
    required property string displayName
    required property url imageSource
    required property bool isLastUsed
    required property bool selected
    required property bool savedDefault
    required property var translator
    property bool current: false
    property int avatarSize: Kirigami.Units.iconSizes.huge

    signal chosen()
    signal doubleChosen()

    checkable: true
    checked: selected
    highlighted: selected
    hoverEnabled: true

    Accessible.role: Accessible.RadioButton
    Accessible.name: displayName
    Accessible.description: isLastUsed
        ? translator.i18nc(
            "@info:accessible", "Last used browser profile"
        )
        : translator.i18nc("@info:accessible", "Browser profile")
    Accessible.checked: selected
    Accessible.onPressAction: chosen()

    onClicked: chosen()
    onDoubleClicked: doubleChosen()

    Rectangle {
        anchors {
            fill: parent
            leftMargin: root.leftInset
            rightMargin: root.rightInset
            topMargin: root.topInset
            bottomMargin: root.bottomInset
        }
        z: 1
        visible: root.current
        color: "transparent"
        radius: Kirigami.Units.cornerRadius
        border.width: 1
        border.color: Kirigami.Theme.focusColor
    }

    contentItem: ColumnLayout {
        spacing: Kirigami.Units.smallSpacing

        Item {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: root.avatarSize
            Layout.preferredHeight: root.avatarSize

            ProfileAvatar {
                anchors.fill: parent
                displayName: root.displayName
                source: root.imageSource
                Accessible.ignored: true
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: root.displayName
            color: root.highlighted
                ? root.palette.highlightedText
                : root.palette.text
            font.bold: root.selected
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }

        QQC2.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            visible: root.isLastUsed
            text: root.translator.i18nc("@label", "Last used")
            color: root.highlighted
                ? root.palette.highlightedText
                : root.palette.text
            opacity: 0.75
            font: Kirigami.Theme.smallFont
            elide: Text.ElideRight
        }

        Kirigami.Badge {
            Layout.alignment: Qt.AlignHCenter
            visible: root.savedDefault
            type: Kirigami.Badge.Type.Positive
            text: root.translator.i18nc(
                "@label:badge", "Default profile"
            )
        }
    }
}
