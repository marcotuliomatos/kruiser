pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: root

    required property var translator
    required property bool browserVisible
    required property bool profileVisible
    required property bool domainVisible
    required property string browserName
    required property string profileName
    required property string domainName
    required property bool browserChecked
    required property bool profileChecked
    required property bool domainBrowserChecked
    required property bool domainProfileChecked

    signal browserToggled(bool checked)
    signal profileToggled(bool checked)
    signal domainBrowserToggled(bool checked)
    signal domainProfileToggled(bool checked)
    signal contentRevealStarted()

    property bool ready: false

    Layout.fillWidth: true
    Layout.preferredHeight: implicitHeight
    implicitHeight: optionsColumn.implicitHeight
    state: browserVisible
        ? profileVisible ? "both" : "browser"
        : profileVisible ? "profile" : "none"
    readonly property real targetImplicitHeight: {
        const bottomSpacing = state === "none"
            ? 0 : Kirigami.Units.smallSpacing
        const browserHeight = state === "browser" || state === "both"
            ? browserOptionsContent.implicitHeight : 0
        const profileHeight = state === "profile" || state === "both"
            ? profileOptionsContent.implicitHeight : 0
        const betweenSpacing = state === "both"
            ? Kirigami.Units.smallSpacing : 0
        return browserHeight + profileHeight
            + betweenSpacing + bottomSpacing
    }

    Component.onCompleted: ready = true

    component ResizeAnimation: NumberAnimation {
        properties: "animatedHeight"
        duration: Kirigami.Units.shortDuration
        easing.type: Easing.InOutQuad
    }

    component FadeAnimation: NumberAnimation {
        properties: "opacity"
        duration: Kirigami.Units.shortDuration
        easing.type: Easing.InOutQuad
    }

    states: [
        State {
            name: "none"

            PropertyChanges {
                browserOptionRow.animatedHeight: 0
                profileOptionRow.animatedHeight: 0
                optionsBottomSpacer.animatedHeight: 0
                browserOptionsContent.opacity: 0
                profileOptionsContent.opacity: 0
            }
        },
        State {
            name: "browser"

            PropertyChanges {
                browserOptionRow.animatedHeight:
                    browserOptionsContent.implicitHeight
                profileOptionRow.animatedHeight: 0
                optionsBottomSpacer.animatedHeight:
                    Kirigami.Units.smallSpacing
                browserOptionsContent.opacity: 1
                profileOptionsContent.opacity: 0
            }
        },
        State {
            name: "profile"

            PropertyChanges {
                browserOptionRow.animatedHeight: 0
                profileOptionRow.animatedHeight:
                    profileOptionsContent.implicitHeight
                optionsBottomSpacer.animatedHeight:
                    Kirigami.Units.smallSpacing
                browserOptionsContent.opacity: 0
                profileOptionsContent.opacity: 1
            }
        },
        State {
            name: "both"

            PropertyChanges {
                browserOptionRow.animatedHeight:
                    browserOptionsContent.implicitHeight
                profileOptionRow.animatedHeight:
                    profileOptionsContent.implicitHeight
                        + Kirigami.Units.smallSpacing
                optionsBottomSpacer.animatedHeight:
                    Kirigami.Units.smallSpacing
                browserOptionsContent.opacity: 1
                profileOptionsContent.opacity: 1
            }
        }
    ]

    transitions: [
        Transition {
            enabled: root.ready
            from: "none"
            to: "browser,profile,both"
            reversible: true

            SequentialAnimation {
                ResizeAnimation {}
                ScriptAction {
                    script: root.contentRevealStarted()
                }
                FadeAnimation {}
            }
        },
        Transition {
            enabled: root.ready
            from: "browser,profile"
            to: "both"
            reversible: true

            SequentialAnimation {
                ResizeAnimation {}
                ScriptAction {
                    script: root.contentRevealStarted()
                }
                FadeAnimation {}
            }
        },
        Transition {
            enabled: root.ready
            from: "browser"
            to: "profile"
            reversible: true

            SequentialAnimation {
                NumberAnimation {
                    target: browserOptionsContent
                    property: "opacity"
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
                ResizeAnimation {}
                ScriptAction {
                    script: root.contentRevealStarted()
                }
                NumberAnimation {
                    target: profileOptionsContent
                    property: "opacity"
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
            }
        }
    ]

    ColumnLayout {
        id: optionsColumn

        anchors {
            left: parent.left
            right: parent.right
        }
        spacing: 0

        Item {
            id: browserOptionRow

            property real animatedHeight: 0

            Layout.fillWidth: true
            Layout.preferredHeight: animatedHeight
            clip: true

            Behavior on animatedHeight {
                enabled: root.ready

                NumberAnimation {
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
            }

            ColumnLayout {
                id: browserOptionsContent

                anchors {
                    top: parent.top
                    left: parent.left
                    right: parent.right
                }
                spacing: Kirigami.Units.smallSpacing

                AnimatedCheckBox {
                    id: browserCheckBox

                    Layout.fillWidth: true
                    textAnimationEnabled:
                        browserOptionsContent.opacity === 1
                    interactive: root.browserVisible
                        && browserOptionsContent.opacity === 1
                    text: root.translator.i18nc(
                        "@option:check",
                        "Always open links with %1",
                        root.browserName
                    )
                    checked: root.browserChecked
                    Accessible.ignored: !interactive
                    Accessible.description: root.translator.i18nc(
                        "@info:accessible",
                        "Always use %1 for future links",
                        root.browserName
                    )
                    onToggled: root.browserToggled(checked)
                }

                AnimatedCheckBox {
                    id: domainBrowserCheckBox

                    Layout.fillWidth: true
                    visible: root.domainVisible
                    textAnimationEnabled:
                        browserOptionsContent.opacity === 1
                    interactive: root.browserVisible
                        && root.domainVisible
                        && browserOptionsContent.opacity === 1
                    text: root.translator.i18nc(
                        "@option:check",
                        "Always open links from %1 with %2",
                        root.domainName,
                        root.browserName
                    )
                    checked: root.domainBrowserChecked
                    Accessible.ignored: !interactive
                    Accessible.description: text
                    onToggled: root.domainBrowserToggled(checked)
                }
            }
        }

        Item {
            id: profileOptionRow

            property real animatedHeight: 0

            Layout.fillWidth: true
            Layout.preferredHeight: animatedHeight
            clip: true

            Behavior on animatedHeight {
                enabled: root.ready

                NumberAnimation {
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
            }

            ColumnLayout {
                id: profileOptionsContent

                anchors {
                    left: parent.left
                    right: parent.right
                    bottom: parent.bottom
                }
                spacing: Kirigami.Units.smallSpacing

                AnimatedCheckBox {
                    id: profileCheckBox

                    Layout.fillWidth: true
                    textAnimationEnabled:
                        profileOptionsContent.opacity === 1
                    interactive: root.profileVisible
                        && profileOptionsContent.opacity === 1
                    text: root.translator.i18nc(
                        "@option:check",
                        "Always use the %1 profile to open links with %2",
                        root.profileName,
                        root.browserName
                    )
                    checked: root.profileChecked
                    Accessible.ignored: !interactive
                    Accessible.description: root.translator.i18nc(
                        "@info:accessible",
                        "Always open links with %2 using the %1 profile",
                        root.profileName,
                        root.browserName
                    )
                    onToggled: root.profileToggled(checked)
                }

                AnimatedCheckBox {
                    id: domainProfileCheckBox

                    Layout.fillWidth: true
                    visible: root.domainVisible
                    enabled: root.domainBrowserChecked
                    textAnimationEnabled:
                        profileOptionsContent.opacity === 1
                    interactive: root.profileVisible
                        && root.domainVisible
                        && root.domainBrowserChecked
                        && profileOptionsContent.opacity === 1
                    text: root.translator.i18nc(
                        "@option:check",
                        "Always use the %1 profile to open links from %2 with %3",
                        root.profileName,
                        root.domainName,
                        root.browserName
                    )
                    checked: root.domainProfileChecked
                    Accessible.ignored: !interactive
                    Accessible.description: text
                    onToggled: root.domainProfileToggled(checked)
                }
            }
        }

        Item {
            id: optionsBottomSpacer

            property real animatedHeight: 0

            Layout.fillWidth: true
            Layout.preferredHeight: animatedHeight

            Behavior on animatedHeight {
                enabled: root.ready

                NumberAnimation {
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
            }
        }
    }
}
