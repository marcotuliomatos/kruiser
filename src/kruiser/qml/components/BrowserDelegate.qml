import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigami.delegates as KirigamiDelegates

Kirigami.AbstractCard {
    id: root

    required property int index
    required property string displayName
    required property string iconName
    required property string installationKind
    required property string installationIconName
    required property int profileCount
    required property bool selected
    required property bool savedDefault
    required property string savedDefaultProfileName
    required property bool opensProfilePage
    required property var browserListView
    required property bool reorderEnabled
    required property var translator
    property bool current: false
    readonly property string installationLabel:
        installationKind === "flatpak"
            ? translator.i18nc("@info", "Flatpak installation")
            : installationKind === "snap"
                ? translator.i18nc("@info", "Snap installation")
                : ""
    readonly property string profileCountDescription: translator.i18ncp(
        "@info:accessible",
        "%1 profile.",
        "%1 profiles.",
        profileCount
    )

    signal chosen()
    signal doubleChosen()
    signal moveRequested(int oldIndex, int newIndex)

    implicitHeight: Math.max(
        implicitBackgroundHeight + topInset + bottomInset,
        implicitContentHeight + topPadding + bottomPadding
    )
    showClickFeedback: true
    highlighted: selected
    activeFocusOnTab: false

    Accessible.role: Accessible.ListItem
    Accessible.name: displayName
    Accessible.description: [
        profileCountDescription,
        installationLabel,
        savedDefaultProfileName.length > 0
            ? translator.i18nc(
                "@info:accessible",
                "Default profile: %1",
                savedDefaultProfileName
            )
            : ""
    ].filter(description => description.length > 0).join(" ")
    Accessible.selected: selected
    Accessible.onPressAction: chosen()

    onClicked: chosen()
    onDoubleClicked: doubleChosen()

    Rectangle {
        anchors.fill: parent
        z: 1
        visible: root.current
        color: "transparent"
        radius: Kirigami.Units.cornerRadius
        border.width: 1
        border.color: Kirigami.Theme.focusColor
    }

    contentItem: RowLayout {
        spacing: Kirigami.Units.largeSpacing

        Kirigami.ListItemDragHandle {
            objectName: "browserDragHandle"
            listItem: root
            listView: root.browserListView
            enabled: root.reorderEnabled
            Accessible.ignored: true
            onMoveRequested: (oldIndex, newIndex) => {
                root.moveRequested(oldIndex, newIndex)
            }
        }

        Item {
            Layout.preferredWidth: Kirigami.Units.iconSizes.large
            Layout.preferredHeight: Kirigami.Units.iconSizes.large

            Kirigami.Icon {
                id: browserIcon

                anchors.fill: parent
                source: root.iconName
                animated: false
                Accessible.ignored: true
            }

            Item {
                anchors {
                    right: browserIcon.right
                    bottom: browserIcon.bottom
                }
                width: Kirigami.Units.iconSizes.small
                height: Kirigami.Units.iconSizes.small
                z: 1
                visible: root.installationIconName.length > 0
                Accessible.ignored: true

                Rectangle {
                    anchors.fill: parent
                    color: Kirigami.Theme.backgroundColor
                    radius: Kirigami.Units.cornerRadius
                }

                Kirigami.Icon {
                    anchors.fill: parent
                    source: root.installationIconName
                    animated: false
                    Accessible.ignored: true
                }

                HoverHandler {
                    id: installationIconHover
                }

                QQC2.ToolTip.visible: installationIconHover.hovered
                QQC2.ToolTip.text: root.installationLabel
                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            }
        }

        KirigamiDelegates.TitleSubtitle {
            Layout.fillWidth: true
            title: root.displayName
            subtitle: root.translator.i18ncp(
                "@label",
                "%1 profile",
                "%1 profiles",
                root.profileCount
            )
            selected: root.selected
            elide: Text.ElideRight
        }

        Kirigami.Badge {
            Layout.alignment: Qt.AlignVCenter
            visible: root.savedDefault
            text: root.translator.i18nc(
                "@label:badge", "Default browser"
            )
        }

        Kirigami.Badge {
            Layout.alignment: Qt.AlignVCenter
            visible: root.savedDefaultProfileName.length > 0
            type: Kirigami.Badge.Type.Positive
            text: root.translator.i18nc(
                "@label:badge",
                "Default profile: %1",
                root.savedDefaultProfileName
            )
        }

        Kirigami.Icon {
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: Kirigami.Units.iconSizes.smallMedium
            implicitHeight: Kirigami.Units.iconSizes.smallMedium
            source: "go-next"
            visible: root.opensProfilePage
            Accessible.ignored: true
        }

    }
}
