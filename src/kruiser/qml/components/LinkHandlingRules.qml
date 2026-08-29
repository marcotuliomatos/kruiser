pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.delegates as KirigamiAddonsDelegates
import org.kde.kirigamiaddons.formcard as FormCard

Kirigami.Page {
    id: settingsPage

    required property var translator
    required property var routingRuleModel
    required property var browserModel
    required property var controller

    readonly property bool discoveryPending: settingsPage.browserModel.loading

    property bool revealMatchingRuleOnOpen: false

    signal layerRemovalRequested()
    signal pageRemoved()

    TextMetrics {
        id: ruleNumberMetrics

        text: Math.max(settingsPage.routingRuleModel.count, 1).toString()
        font.pixelSize: Kirigami.Units.iconSizes.medium / 2
        font.bold: true
    }

    title: translator.i18nc("@title", "Automatic browser selection")
    padding: 0

    actions: Kirigami.Action {
        text: settingsPage.translator.i18nc(
            "@action:button", "Add rule…"
        )
        icon.name: "list-add"
        enabled: settingsPage.routingRuleModel.available
            && !settingsPage.discoveryPending
            && settingsPage.routingRuleModel.browserOptions.length > 0
        onTriggered: ruleEditor.openForAdd()
    }

    onBackRequested: function(event) {
        if (ruleEditor.visible) {
            ruleEditor.reject()
            event.accepted = true
        } else if (removeDialog.visible) {
            removeDialog.reject()
            event.accepted = true
        } else {
            settingsPage.layerRemovalRequested()
        }
    }

    function revealMatchingRule() {
        const row = settingsPage.routingRuleModel.matchingRuleRow
        if (row < 0) {
            return
        }

        ruleList.forceLayout()
        ruleList.positionViewAtIndex(row, ListView.Contain)
    }

    Component {
        id: ruleListHeader

        ColumnLayout {
            width: ruleList.width
                - ruleList.leftMargin
                - ruleList.rightMargin
            height: implicitHeight
            spacing: 0

            QQC2.ToolBar {
                Layout.fillWidth: true
                leftPadding: Kirigami.Units.largeSpacing * 2
                rightPadding: Kirigami.Units.largeSpacing * 2
                topPadding: Kirigami.Units.largeSpacing * 2
                bottomPadding: Kirigami.Units.largeSpacing * 2

                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing

                    Kirigami.Icon {
                        Layout.preferredWidth: Kirigami.Units.iconSizes.large
                        Layout.preferredHeight: Kirigami.Units.iconSizes.large
                        source: "internet-web-browser"
                        animated: false
                        Accessible.ignored: true
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0

                        Kirigami.Heading {
                            Layout.fillWidth: true
                            level: 2
                            text: settingsPage.translator.i18nc(
                                "@info",
                                "Rules for opening links automatically"
                            )
                            elide: Text.ElideRight
                            maximumLineCount: 1
                        }

                        QQC2.Label {
                            Layout.fillWidth: true
                            text: settingsPage.translator.i18nc(
                                "@info",
                                "Links that match a rule open automatically in the selected browser, optionally using the chosen profile."
                            )
                            opacity: 0.75
                            font: Kirigami.Theme.smallFont
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }

            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: settingsPage.discoveryPending
                text: settingsPage.translator.i18nc(
                    "@info:status", "Loading browsers and profiles…"
                )
                type: Kirigami.MessageType.Information
            }

            Kirigami.InlineMessage {
                id: settingsErrorMessage

                Layout.fillWidth: true
                text: settingsPage.routingRuleModel.errorMessage
                type: Kirigami.MessageType.Error
                showCloseButton: true
                onVisibleChanged: {
                    if (!visible) {
                        settingsPage.routingRuleModel.clearError()
                    }
                }

                Binding {
                    target: settingsErrorMessage
                    property: "visible"
                    value:
                        settingsPage.routingRuleModel.errorMessage.length > 0
                }
            }

            FormCard.FormCard {
                visible: settingsPage.routingRuleModel.count === 0
                    && !settingsPage.discoveryPending

                FormCard.FormTextDelegate {
                    text: !settingsPage.routingRuleModel.available
                        ? settingsPage.translator.i18nc(
                            "@info:placeholder",
                            "Automatic browser selection unavailable"
                        )
                        : settingsPage.translator.i18nc(
                            "@info:placeholder",
                            "No automatic browser selection rules"
                        )
                    description: !settingsPage.routingRuleModel.available
                        ? settingsPage.translator.i18nc(
                            "@info",
                            "Kruiser settings are unavailable, so automatic browser selection rules cannot be changed."
                        )
                        : settingsPage.routingRuleModel.browserOptions.length > 0
                            ? settingsPage.translator.i18nc(
                                "@info",
                                "Add a rule to open matching links with a specific browser and profile."
                            )
                            : settingsPage.translator.i18nc(
                                "@info",
                                "Install or register a compatible browser before adding rules."
                            )
                    leading: Kirigami.Icon {
                        source: !settingsPage.routingRuleModel.available
                            ? "dialog-warning"
                            : settingsPage.routingRuleModel.browserOptions.length > 0
                                ? "view-list-details"
                                : "internet-web-browser"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                        Accessible.ignored: true
                    }
                }

                FormCard.FormButtonDelegate {
                    visible: settingsPage.routingRuleModel.available
                        && !settingsPage.discoveryPending
                        && settingsPage.routingRuleModel.browserOptions.length > 0
                    text: settingsPage.translator.i18nc(
                        "@action:button", "Add rule…"
                    )
                    icon.name: "list-add"
                    onClicked: ruleEditor.openForAdd()
                }
            }
        }
    }

    ListView {
        id: ruleList

        readonly property real scrollBarReserve:
            ruleScrollBar.visible
                ? ruleScrollBar.width
                : 0

        anchors.fill: parent
        rightMargin: scrollBarReserve
        activeFocusOnTab: true
        clip: true
        focus: true
        model: settingsPage.routingRuleModel
        header: ruleListHeader

        QQC2.ScrollBar.vertical: QQC2.ScrollBar {
            id: ruleScrollBar

            policy: QQC2.ScrollBar.AsNeeded
        }

        moveDisplaced: Transition {
            YAnimator {
                duration: Kirigami.Units.longDuration
                easing.type: Easing.InOutQuad
            }
        }

        delegate: Item {
            id: ruleDelegate

            required property int index
            required property string pattern
            required property string browserId
            required property string browserName
            required property string browserIconName
            required property string profileId
            required property string profileName
            required property string profileSelection
            required property bool ruleEnabled
            required property bool targetAvailable
            readonly property bool matchesCurrentUrl:
                index === settingsPage.routingRuleModel.matchingRuleRow
            property real inactiveContentOpacity: ruleEnabled ? 1 : 0.5

            Behavior on inactiveContentOpacity {
                NumberAnimation {
                    duration: Kirigami.Units.shortDuration
                    easing.type: Easing.InOutQuad
                }
            }

            width: ruleList.width
                - ruleList.leftMargin
                - ruleList.rightMargin
            height: draggableRule.height

            Item {
                id: draggableRule

                width: parent.width
                height: ruleCard.implicitHeight
                readonly property bool hovered: ruleHover.hovered

                HoverHandler {
                    id: ruleHover
                }

                FormCard.FormCard {
                    id: ruleCard

                    width: parent.width
                    maximumWidth: width

                    FormCard.FormTextDelegate {
                        text: ruleDelegate.pattern
                        textItem.textFormat: Text.PlainText
                        textItem.wrapMode: Text.WrapAnywhere
                        textItem.opacity:
                            ruleDelegate.inactiveContentOpacity
                        descriptionItem.textFormat: Text.PlainText
                        descriptionItem.opacity:
                            ruleDelegate.inactiveContentOpacity
                        description: ruleDelegate.targetAvailable
                            ? ruleDelegate.profileId.length > 0
                                ? settingsPage.translator.i18nc(
                                    "@info",
                                    "Open with %1 using the %2 profile",
                                    ruleDelegate.browserName,
                                    ruleDelegate.profileName
                                )
                                : ruleDelegate.profileSelection === "always-ask"
                                    ? settingsPage.translator.i18nc(
                                        "@info",
                                        "Open with %1 and always ask which profile to use",
                                        ruleDelegate.browserName
                                    )
                                    : ruleDelegate.profileSelection === "ask-if-multiple"
                                        ? settingsPage.translator.i18nc(
                                            "@info",
                                            "Open with %1 and ask when more than one profile is available",
                                            ruleDelegate.browserName
                                        )
                                        : ruleDelegate.profileSelection === "last-used"
                                            ? settingsPage.translator.i18nc(
                                                "@info",
                                                "Open with %1 using its most recently used profile",
                                                ruleDelegate.browserName
                                            )
                                            : ruleDelegate.profileSelection === "internal-default"
                                                ? settingsPage.translator.i18nc(
                                                    "@info",
                                                    "Open with %1 using the profile set as default in the browser",
                                                    ruleDelegate.browserName
                                                )
                                                : settingsPage.translator.i18nc(
                                                    "@info",
                                                    "Open with %1 using the profile set as default in Kruiser",
                                                    ruleDelegate.browserName
                                                )
                            : settingsPage.translator.i18nc(
                                "@info",
                                "The selected browser or profile is no longer available."
                            )

                        leading: RowLayout {
                            spacing: Kirigami.Units.smallSpacing
                            opacity: ruleDelegate.inactiveContentOpacity

                            Kirigami.ListItemDragHandle {
                                listItem: draggableRule
                                listView: ruleList
                                enabled: settingsPage.routingRuleModel.available
                                    && ruleList.count > 1
                                Accessible.ignored: true
                                onMoveRequested: (oldIndex, newIndex) => {
                                    settingsPage.routingRuleModel.moveRule(
                                        oldIndex, newIndex
                                    )
                                }
                            }

                            QQC2.Label {
                                Layout.preferredWidth:
                                    ruleNumberMetrics.advanceWidth
                                    + Kirigami.Units.smallSpacing * 2
                                Layout.alignment: Qt.AlignVCenter
                                text: ruleDelegate.index + 1
                                font.pixelSize:
                                    Kirigami.Units.iconSizes.medium / 2
                                font.bold: true
                                horizontalAlignment: Text.AlignHCenter
                                color: Kirigami.Theme.textColor
                                opacity: 0.75
                                Accessible.ignored: true
                            }

                            Kirigami.Icon {
                                Layout.leftMargin:
                                    Kirigami.Units.smallSpacing / 2
                                source: ruleDelegate.targetAvailable
                                    ? ruleDelegate.browserIconName
                                    : "dialog-warning"
                                implicitWidth: Kirigami.Units.iconSizes.medium
                                implicitHeight: Kirigami.Units.iconSizes.medium
                                Accessible.ignored: true
                            }
                        }

                        trailing: RowLayout {
                            spacing: Kirigami.Units.smallSpacing

                            Item {
                                visible: ruleDelegate.matchesCurrentUrl
                                opacity: ruleDelegate.inactiveContentOpacity
                                Layout.preferredWidth:
                                    matchingRuleIcon.implicitWidth
                                Layout.preferredHeight:
                                    enabledSwitch.implicitHeight
                                Layout.alignment: Qt.AlignVCenter

                                QQC2.Label {
                                    id: matchingRuleIcon

                                    anchors.centerIn: parent
                                    anchors.verticalCenterOffset: 1
                                    width: parent.width
                                    height: parent.height
                                    text: "🎯"
                                    font.pixelSize:
                                        Kirigami.Units.iconSizes.smallMedium
                                    textFormat: Text.PlainText
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                    Accessible.name:
                                        settingsPage.translator.i18nc(
                                            "@info:tooltip",
                                            "This rule matches the link being opened."
                                        )

                                    HoverHandler {
                                        id: matchingRuleIconHover
                                    }

                                    QQC2.ToolTip.visible:
                                        matchingRuleIconHover.hovered
                                    QQC2.ToolTip.text:
                                        matchingRuleIcon.Accessible.name
                                    QQC2.ToolTip.delay:
                                        Kirigami.Units.toolTipDelay
                                }
                            }

                            QQC2.Switch {
                                id: enabledSwitch

                                enabled: settingsPage.routingRuleModel.available
                                Accessible.name:
                                    settingsPage.translator.i18nc(
                                        "@option:check",
                                        "Enable rule %1",
                                        ruleDelegate.pattern
                                    )
                                onToggled: {
                                    if (checked === ruleDelegate.ruleEnabled) {
                                        return
                                    }
                                    if (!settingsPage.routingRuleModel.setRuleEnabled(
                                            ruleDelegate.index, checked)) {
                                        checked = ruleDelegate.ruleEnabled
                                    }
                                }

                                Binding {
                                    target: enabledSwitch
                                    property: "checked"
                                    value: ruleDelegate.ruleEnabled
                                }
                            }

                            QQC2.ToolButton {
                                enabled: settingsPage.routingRuleModel.available
                                opacity: ruleDelegate.inactiveContentOpacity
                                text: settingsPage.translator.i18nc(
                                    "@action:button", "Edit…"
                                )
                                icon.name: "document-edit"
                                display: QQC2.AbstractButton.IconOnly
                                Accessible.description:
                                    settingsPage.translator.i18nc(
                                        "@info:accessible",
                                        "Edit rule %1",
                                        ruleDelegate.pattern
                                    )
                                QQC2.ToolTip.visible: hovered
                                QQC2.ToolTip.text: text
                                QQC2.ToolTip.delay:
                                    Kirigami.Units.toolTipDelay
                                onClicked: ruleEditor.openForEdit(
                                    ruleDelegate.index,
                                    ruleDelegate.pattern,
                                    ruleDelegate.browserId,
                                    ruleDelegate.profileId,
                                    ruleDelegate.profileSelection,
                                    ruleDelegate.ruleEnabled
                                )
                            }

                            QQC2.ToolButton {
                                enabled: settingsPage.routingRuleModel.available
                                opacity: ruleDelegate.inactiveContentOpacity
                                text: settingsPage.translator.i18nc(
                                    "@action:button", "Remove"
                                )
                                icon.name: "edit-delete"
                                display: QQC2.AbstractButton.IconOnly
                                Accessible.description:
                                    settingsPage.translator.i18nc(
                                        "@info:accessible",
                                        "Remove rule %1",
                                        ruleDelegate.pattern
                                    )
                                QQC2.ToolTip.visible: hovered
                                QQC2.ToolTip.text: text
                                QQC2.ToolTip.delay:
                                    Kirigami.Units.toolTipDelay
                                onClicked: removeDialog.openForRule(
                                    ruleDelegate.index
                                )
                            }
                        }
                    }
                }

                Rectangle {
                    anchors.fill: ruleCard
                    z: 1
                    visible: ruleDelegate.matchesCurrentUrl
                    color: "transparent"
                    radius: Kirigami.Units.cornerRadius
                    border.width: 2
                    border.color: Kirigami.Theme.positiveTextColor
                }
            }
        }
    }

    FormCard.FormCardDialog {
        id: ruleEditor

        property int editedRow: -1
        readonly property real naturalDialogHeight: Math.max(
            implicitBackgroundHeight + topInset + bottomInset,
            ruleEditorContent.implicitHeight + topPadding + bottomPadding
                + (implicitHeaderHeight > 0
                    ? implicitHeaderHeight + spacing
                    : 0)
                + (implicitFooterHeight > 0
                    ? implicitFooterHeight + spacing
                    : 0)
        )
        implicitWidth: Math.min(
            parent.width - Kirigami.Units.gridUnit * 2,
            Math.max(Kirigami.Units.gridUnit * 15, header.implicitWidth)
        )
        implicitHeight: Math.min(
            naturalDialogHeight,
            Math.max(0, parent.height - Kirigami.Units.gridUnit * 2)
        )
        closePolicy: QQC2.Popup.CloseOnEscape

        title: editedRow < 0
            ? settingsPage.translator.i18nc(
                "@title:window", "Add automatic browser selection rule"
            )
            : settingsPage.translator.i18nc(
                "@title:window", "Edit automatic browser selection rule"
            )
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onClosed: settingsPage.routingRuleModel.clearError()
        onOpened: {
            patternField.forceActiveFocus()
            if (editedRow >= 0) {
                patternField.selectAll()
            }
        }

        footer: Item {
            implicitHeight: ruleEditorButtons.implicitHeight

            QQC2.DialogButtonBox {
                id: ruleEditorButtons

                property var confirmationButton: null

                anchors.fill: parent
                leftPadding: Kirigami.Units.largeSpacing * 2
                rightPadding: Kirigami.Units.largeSpacing * 2
                topPadding: Kirigami.Units.smallSpacing
                bottomPadding: Kirigami.Units.largeSpacing * 2
                spacing: Kirigami.Units.mediumSpacing
                standardButtons: QQC2.DialogButtonBox.Ok
                    | QQC2.DialogButtonBox.Cancel

                Component.onCompleted: confirmationButton = standardButton(
                    QQC2.DialogButtonBox.Ok
                )

                Binding {
                    target: ruleEditorButtons.confirmationButton
                    property: "enabled"
                    value: patternField.text.trim().length > 0
                        && browserChooser.currentValue !== undefined
                        && browserChooser.currentValue !== null
                        && String(browserChooser.currentValue).length > 0
                }

                onAccepted: ruleEditor.save()
                onRejected: ruleEditor.reject()
            }
        }

        function indexOfValue(items, value) {
            for (let index = 0; index < items.length; ++index) {
                if (items[index].id === value) {
                    return index
                }
            }
            return -1
        }

        function updateProfiles(selectedProfileId, profileSelection) {
            const browserId = browserChooser.currentValue ?? ""
            const browserIndex = indexOfValue(
                settingsPage.routingRuleModel.browserOptions,
                browserId
            )
            const browserOption = browserIndex < 0
                ? null
                : settingsPage.routingRuleModel.browserOptions[browserIndex]
            const browserProfiles = browserOption?.profiles ?? []

            profileChoiceModel.clear()
            profileChoiceModel.append({
                profileId: "",
                displayName: settingsPage.translator.i18nc(
                    "@item:inlistbox",
                    "Profile set as default in Kruiser"
                ),
                imageSource: "",
                iconName: "meeting-organizer",
                noSpecificProfile: true,
                profileSelection: "browser-default"
            })
            if (Boolean(browserOption?.supportsInternalDefaultProfile)) {
                profileChoiceModel.append({
                    profileId: "",
                    displayName: settingsPage.translator.i18nc(
                        "@item:inlistbox",
                        "Profile set as default in %1",
                        String(browserOption?.text ?? "")
                    ),
                    imageSource: "",
                    iconName: "user",
                    noSpecificProfile: true,
                    profileSelection: "internal-default"
                })
            }
            if (Boolean(browserOption?.hasLastUsedProfile)) {
                profileChoiceModel.append({
                    profileId: "",
                    displayName: settingsPage.translator.i18nc(
                        "@item:inlistbox",
                        "%1's most recently used profile",
                        String(browserOption?.text ?? "")
                    ),
                    imageSource: "",
                    iconName: "system-user-list",
                    noSpecificProfile: true,
                    profileSelection: "last-used"
                })
            }
            profileChoiceModel.append({
                profileId: "",
                displayName: settingsPage.translator.i18nc(
                    "@item:inlistbox",
                    "Always ask when opening the link"
                ),
                imageSource: "",
                iconName: "tag-people",
                noSpecificProfile: true,
                profileSelection: "always-ask"
            })
            profileChoiceModel.append({
                profileId: "",
                displayName: settingsPage.translator.i18nc(
                    "@item:inlistbox",
                    "Ask when more than one profile is available"
                ),
                imageSource: "",
                iconName: "system-users",
                noSpecificProfile: true,
                profileSelection: "ask-if-multiple"
            })
            for (const profile of browserProfiles) {
                profileChoiceModel.append({
                    profileId: String(profile.id ?? ""),
                    displayName: String(profile.text ?? ""),
                    imageSource: String(profile.imageSource ?? ""),
                    iconName: "",
                    noSpecificProfile: false,
                    profileSelection: "browser-default"
                })
            }

            let profileIndex = -1
            if (selectedProfileId.length > 0) {
                for (let index = 0;
                        index < profileChoiceModel.count; ++index) {
                    if (profileChoiceModel.get(index).profileId
                            === selectedProfileId) {
                        profileIndex = index
                        break
                    }
                }
            } else {
                for (let index = 0;
                        index < profileChoiceModel.count; ++index) {
                    const choice = profileChoiceModel.get(index)
                    if (choice.noSpecificProfile
                            && choice.profileSelection === profileSelection) {
                        profileIndex = index
                        break
                    }
                }
            }
            if (profileIndex < 0) {
                for (let index = 0;
                        index < profileChoiceModel.count; ++index) {
                    if (profileChoiceModel.get(index).profileSelection
                            === "ask-if-multiple") {
                        profileIndex = index
                        break
                    }
                }
            }
            profileChooser.currentIndex = profileIndex
        }

        function openForAdd() {
            settingsPage.routingRuleModel.clearError()
            editedRow = -1
            patternField.text = ""
            browserChooser.currentIndex = browserChooser.count > 0 ? 0 : -1
            updateProfiles("", "browser-default")
            enabledChooser.checked = true
            open()
        }

        function openForEdit(
                row, pattern, browserId, profileId,
                profileSelection, enabled) {
            settingsPage.routingRuleModel.clearError()
            editedRow = row
            patternField.text = pattern
            browserChooser.currentIndex = indexOfValue(
                settingsPage.routingRuleModel.browserOptions,
                browserId
            )
            updateProfiles(profileId, profileSelection)
            enabledChooser.checked = enabled
            open()
        }

        function save() {
            const browserId = browserChooser.currentValue ?? ""
            const profileChoice = profileChooser.currentIndex >= 0
                ? profileChoiceModel.get(profileChooser.currentIndex)
                : null
            const profileId = String(profileChoice?.profileId ?? "")
            const profileSelection = String(
                profileChoice?.profileSelection ?? "browser-default"
            )
            const saved = editedRow < 0
                ? settingsPage.routingRuleModel.addRule(
                    patternField.text,
                    browserId,
                    profileId,
                    profileSelection,
                    enabledChooser.checked
                )
                : settingsPage.routingRuleModel.updateRule(
                    editedRow,
                    patternField.text,
                    browserId,
                    profileId,
                    profileSelection,
                    enabledChooser.checked
                )
            if (saved) {
                close()
            }
        }

        contentItem: QQC2.ScrollView {
            id: ruleEditorScrollView

            clip: true
            contentWidth: availableWidth
            contentHeight: ruleEditorContent.implicitHeight
            QQC2.ScrollBar.horizontal.policy: QQC2.ScrollBar.AlwaysOff
            QQC2.ScrollBar.vertical.policy: QQC2.ScrollBar.AsNeeded

            ColumnLayout {
                id: ruleEditorContent

                width: ruleEditorScrollView.availableWidth
                spacing: 0

                ListModel {
                    id: profileChoiceModel
                }

                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible:
                        settingsPage.routingRuleModel.errorMessage.length > 0
                    text: settingsPage.routingRuleModel.errorMessage
                    type: Kirigami.MessageType.Error
                }

                FormCard.FormTextFieldDelegate {
                    id: patternField

                    label: settingsPage.translator.i18nc(
                        "@label:textbox", "URL pattern"
                    )
                    description: settingsPage.translator.i18nc(
                        "@info:whatsthis",
                        "Use * to match any text. In the host, *. matches zero or more domain levels and *.. matches one or more."
                    )
                    placeholderText: settingsPage.translator.i18nc(
                        "@info:placeholder", "*://*.example.com/*"
                    )
                    inputMethodHints: Qt.ImhNoAutoUppercase
                        | Qt.ImhNoPredictiveText
                    onAccepted: ruleEditor.save()
                    onTextEdited:
                        settingsPage.routingRuleModel.clearError()
                }

                FormCard.FormDelegateSeparator {}

                FormIconComboBoxDelegate {
                    id: browserChooser

                    text: settingsPage.translator.i18nc(
                        "@label:listbox", "Browser"
                    )
                    model: settingsPage.routingRuleModel.browserOptions
                    textRole: "text"
                    valueRole: "id"
                    currentIconName: currentIndex < 0
                        ? ""
                        : String(model[currentIndex]?.iconName ?? "")
                    comboBoxDelegate:
                        KirigamiAddonsDelegates.RoundedItemDelegate {
                        required property int index
                        required property var model

                        implicitWidth: ListView.view
                            ? ListView.view.width
                            : Kirigami.Units.gridUnit * 16
                        text: String(
                            model[browserChooser.textRole] ?? ""
                        )
                        icon.name: String(model.iconName ?? "")
                        icon.width: Kirigami.Units.iconSizes.medium
                        icon.height: Kirigami.Units.iconSizes.medium
                        highlighted:
                            browserChooser.highlightedIndex === index
                    }
                    onActivated: {
                        settingsPage.routingRuleModel.clearError()
                        ruleEditor.updateProfiles("", "browser-default")
                    }
                }

                FormCard.FormDelegateSeparator {}

                FormIconComboBoxDelegate {
                    id: profileChooser

                    readonly property bool currentNoSpecificProfile:
                        currentIndex < 0
                        || Boolean(
                            profileChoiceModel.get(
                                currentIndex
                            ).noSpecificProfile
                        )

                    text: settingsPage.translator.i18nc(
                        "@label:listbox", "Profile"
                    )
                    model: profileChoiceModel
                    textRole: "displayName"
                    valueRole: "profileId"
                    currentIsAvatar: currentIndex >= 0
                        && !currentNoSpecificProfile
                    currentIconName: currentIndex >= 0
                        ? String(
                            profileChoiceModel.get(currentIndex).iconName ?? ""
                        )
                        : ""
                    currentImageSource: currentIndex >= 0
                            && !currentNoSpecificProfile
                        ? profileChoiceModel.get(currentIndex).imageSource
                            ?? ""
                        : ""
                    comboBoxDelegate:
                        KirigamiAddonsDelegates.RoundedItemDelegate {
                        id: profileChoiceDelegate

                        required property int index
                        required property var model

                        readonly property string profileDisplayName:
                            String(model[profileChooser.textRole] ?? "")
                        readonly property bool noSpecificProfile:
                            Boolean(model.noSpecificProfile)
                        readonly property url profileImageSource:
                            model.imageSource ?? ""
                        readonly property string profileIconName:
                            String(model.iconName ?? "")

                        implicitWidth: ListView.view
                            ? ListView.view.width
                            : Kirigami.Units.gridUnit * 16
                        text: profileDisplayName
                        highlighted:
                            profileChooser.highlightedIndex === index

                        contentItem: RowLayout {
                            spacing: Kirigami.Units.smallSpacing

                            ProfileAvatar {
                                Layout.preferredWidth:
                                    Kirigami.Units.iconSizes.medium
                                Layout.preferredHeight:
                                    Kirigami.Units.iconSizes.medium
                                visible:
                                    !profileChoiceDelegate.noSpecificProfile
                                displayName:
                                    profileChoiceDelegate.profileDisplayName
                                source:
                                    profileChoiceDelegate.profileImageSource
                                Accessible.ignored: true
                            }

                            Kirigami.Icon {
                                Layout.preferredWidth:
                                    Kirigami.Units.iconSizes.medium
                                Layout.preferredHeight:
                                    Kirigami.Units.iconSizes.medium
                                visible:
                                    profileChoiceDelegate.noSpecificProfile
                                source:
                                    profileChoiceDelegate.profileIconName
                                Accessible.ignored: true
                            }

                            QQC2.Label {
                                Layout.fillWidth: true
                                text:
                                    profileChoiceDelegate.profileDisplayName
                                color: profileChoiceDelegate.highlighted
                                    ? profileChoiceDelegate.palette.highlightedText
                                    : profileChoiceDelegate.palette.text
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                FormCard.FormDelegateSeparator {}

                FormCard.FormSwitchDelegate {
                    id: enabledChooser

                    text: settingsPage.translator.i18nc(
                        "@option:check", "Enabled"
                    )
                }
            }
        }
    }

    Kirigami.PromptDialog {
        id: removeDialog

        property int ruleRow: -1

        title: settingsPage.translator.i18nc(
            "@title:window", "Remove automatic browser selection rule?"
        )
        subtitle: settingsPage.translator.i18nc(
            "@info",
            "This automatic browser selection rule will be permanently removed."
        )
        dialogType: Kirigami.PromptDialog.Warning
        standardButtons: QQC2.Dialog.NoButton
        customFooterActions: [
            Kirigami.Action {
                enabled: settingsPage.routingRuleModel.available
                text: settingsPage.translator.i18nc(
                    "@action:button", "Remove"
                )
                icon.name: "edit-delete"
                onTriggered: {
                    settingsPage.routingRuleModel.removeRule(
                        removeDialog.ruleRow
                    )
                    removeDialog.close()
                }
            },
            Kirigami.Action {
                text: settingsPage.translator.i18nc(
                    "@action:button", "Cancel"
                )
                icon.name: "dialog-cancel"
                onTriggered: removeDialog.reject()
            }
        ]

        function openForRule(row) {
            ruleRow = row
            open()
        }
    }

    QQC2.StackView.onActivated: {
        if (settingsPage.revealMatchingRuleOnOpen) {
            settingsPage.revealMatchingRuleOnOpen = false
            Qt.callLater(settingsPage.revealMatchingRule)
        }
    }

    QQC2.StackView.onRemoved: settingsPage.pageRemoved()
}
