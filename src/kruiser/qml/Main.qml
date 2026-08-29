pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import QtQuick.Window
import org.kde.config as KConfig
import org.kde.ki18n
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import "components" as Components

Kirigami.ApplicationWindow {
    id: root

    required property var controller
    required property var browserModel
    required property var profileModel
    required property var routingRuleModel
    required property var browserSelection
    required property var profileSelection
    required property var aboutData

    readonly property KI18nContext translations: KI18nContext {
        translationDomain: "kruiser"
    }

    readonly property string openTitle: controller.url.length > 0
        ? translations.i18nc("@title", "Open %1", controller.url)
        : translations.i18nc("@title", "Open")
    property FormCard.AboutPage aboutPageItem: null
    property FormCard.AboutPage cachedAboutPageItem: null
    property Components.LinkHandlingRules settingsPageItem: null
    property Kirigami.Page browserPageItem: null
    property Kirigami.Page profilePageItem: null
    // Keep the About page width stable while window focus is restored.
    property bool aboutContentWidthGuard: false
    // Keep PageRow from moving the layers stack before its pop transition ends.
    property bool layerRemovalTopMarginGuard: false
    property real layerRemovalTopMargin: 0
    property bool footerProfilePageActive: false
    property bool footerBrowserOptionHeldVisible: false
    property bool profileNavigationPending: false
    property bool profileFooterSpaceReady: false

    readonly property bool profilePageActive: pageStack.currentIndex === 1
    readonly property bool browserDefaultOptionVisible:
        root.controller.canPersistDefaults
        && (root.footerBrowserOptionHeldVisible
            || root.footerProfilePageActive
            || root.browserSelection.hasSelection)
    readonly property string selectedBrowserName:
        root.browserSelection.hasSelection
            ? root.browserSelection.currentIndex.data(Qt.DisplayRole)
            : root.profileModel.browserName
    readonly property string selectedProfileName:
        root.profileSelection.hasSelection
            ? root.profileSelection.currentIndex.data(Qt.DisplayRole)
            : ""
    readonly property bool aboutPageActive: aboutPageItem !== null
    readonly property bool settingsPageActive: settingsPageItem !== null
    readonly property bool auxiliaryPageActive: pageStack.layers.depth > 1
    readonly property real defaultMinimumHeight:
        Kirigami.Units.gridUnit * 24
    readonly property real browserListSpacing:
        Kirigami.Units.largeSpacing * 2
    readonly property string matchingRuleTooltip: {
        const ruleNumber = root.routingRuleModel.matchingRuleRow + 1
        const browserName = root.routingRuleModel.matchingBrowserName
        const profileName = root.routingRuleModel.matchingProfileName
        const profileSelection =
            root.routingRuleModel.matchingProfileSelection
        const usesKruiserDefault =
            root.routingRuleModel.matchingUsesKruiserDefaultProfile

        if (profileSelection === "last-used") {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it automatically in %2 using its most recently used profile, %3.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName,
                profileName
            )
        }
        if (usesKruiserDefault && profileName.length > 0) {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it automatically in %2 using the %3 profile set as default in Kruiser.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName,
                profileName
            )
        }
        if (usesKruiserDefault
                && root.routingRuleModel.matchingBrowserProfileCount > 1) {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it in %2 after you choose a profile because no available default profile is set in Kruiser.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName
            )
        }
        if (profileName.length > 0) {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it automatically in %2 using the %3 profile.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName,
                profileName
            )
        }
        if (profileSelection === "internal-default") {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it automatically in %2 using its own default profile.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName
            )
        }
        if (profileSelection === "always-ask"
                || root.routingRuleModel.matchingBrowserProfileCount > 1) {
            return translations.i18nc(
                "@info:tooltip",
                "This link matches rule #%1. Kruiser will open it in %2 after you choose a profile.\n\nClick to view or edit the rule.",
                ruleNumber,
                browserName
            )
        }
        return translations.i18nc(
            "@info:tooltip",
            "This link matches rule #%1. Kruiser will open it automatically in %2.\n\nClick to view or edit the rule.",
            ruleNumber,
            browserName
        )
    }

    visible: false
    title: "Kruiser"

    minimumWidth: Kirigami.Units.gridUnit * 30
    width: minimumWidth
    maximumWidth: Screen.desktopAvailableWidth > 0
        ? Math.max(
            minimumWidth,
            Screen.desktopAvailableWidth - Kirigami.Units.largeSpacing * 2
        )
        : Kirigami.Units.gridUnit * 60

    maximumHeight: Screen.desktopAvailableHeight > 0
        ? Math.floor(Screen.desktopAvailableHeight * 0.8)
        : Kirigami.Units.gridUnit * 40
    minimumHeight: Math.min(defaultMinimumHeight, maximumHeight)
    height: Math.min(Kirigami.Units.gridUnit * 32, maximumHeight)

    KConfig.WindowStateSaver {
        configGroupName: "MainWindow"
    }

    pageStack.defaultColumnWidth: width
    pageStack.separatorVisible: false
    pageStack.globalToolBar.style: root.controller.isUrlValid
        ? Kirigami.ApplicationHeaderStyle.ToolBar
        : Kirigami.ApplicationHeaderStyle.None
    pageStack.globalToolBar.showNavigationButtons: Kirigami.ApplicationHeaderStyle.ShowBackButton

    Binding {
        target: root.pageStack.layers
        property: "anchors.topMargin"
        value: root.layerRemovalTopMargin
        when: root.layerRemovalTopMarginGuard
        restoreMode: Binding.RestoreBindingOrValue
    }

    Component.onCompleted: {
        root.browserPageItem = browserPageComponent.createObject(
            root.pageStack
        )
        root.profilePageItem = profilePageComponent.createObject(
            root.pageStack
        )
        if (!root.browserPageItem || !root.profilePageItem) {
            console.error("Could not create Kruiser's main pages.")
            root.close()
            return
        }

        root.pageStack.push(root.browserPageItem)
        const scrollDuration = root.pageStack.columnView.scrollDuration
        root.pageStack.columnView.scrollDuration = 0
        root.pageStack.insertPage(1, root.profilePageItem, null)
        Qt.callLater(function() {
            root.pageStack.columnView.scrollDuration = scrollDuration
        })
        root.show()
    }

    onActiveChanged: {
        if (!root.active && root.aboutPageActive) {
            root.aboutContentWidthGuard = true
        } else if (root.active
                && root.aboutContentWidthGuard
                && root.activeFocusItem !== null) {
            Qt.callLater(root.releaseAboutContentWidthGuard)
        }
    }

    onActiveFocusItemChanged: {
        if (root.active && root.aboutContentWidthGuard) {
            Qt.callLater(root.releaseAboutContentWidthGuard)
        }
    }

    onAboutPageActiveChanged: {
        if (!root.aboutPageActive) {
            root.aboutContentWidthGuard = false
        }
    }

    header: Item {
        implicitHeight: applicationHeader.implicitHeight
        height: root.aboutPageActive ? 0 : implicitHeight
        clip: true
        enabled: !root.aboutPageActive
        Accessible.ignored: !enabled

        Behavior on height {
            NumberAnimation {
                duration: Kirigami.Units.shortDuration
                easing.type: Easing.InOutQuad
            }
        }

        QQC2.ToolBar {
            id: applicationHeader

            anchors {
                left: parent.left
                right: parent.right
                bottom: parent.bottom
            }
            height: implicitHeight
            position: QQC2.ToolBar.Header

            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Heading {
                    id: openLinkUrl

                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.largeSpacing
                    Layout.minimumWidth: 0
                    Layout.topMargin: Kirigami.Units.largeSpacing
                    Layout.bottomMargin: Kirigami.Units.largeSpacing
                    level: 1
                    text: root.controller.url
                    color: Kirigami.Theme.linkColor
                    font.underline: true
                    elide: Text.ElideMiddle
                    maximumLineCount: 1
                    Accessible.name: root.openTitle
                    Accessible.description: root.controller.url

                    HoverHandler {
                        id: openLinkHover
                    }

                    QQC2.ToolTip.visible: openLinkHover.hovered
                        && openLinkUrl.truncated
                    QQC2.ToolTip.text: root.controller.url
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                }

                QQC2.ToolButton {
                    visible: root.controller.url.length > 0
                    text: translations.i18nc(
                        "@action:button", "Edit link…"
                    )
                    icon.name: "document-edit"
                    display: QQC2.AbstractButton.IconOnly
                    Accessible.description: translations.i18nc(
                        "@info:accessible", "Edit the link to be opened"
                    )
                    QQC2.ToolTip.visible: hovered
                    QQC2.ToolTip.text: text
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                    onClicked: editLinkDialog.openForCurrentLink()
                }

                Item {
                    Layout.preferredWidth: applicationMenuButton.implicitHeight
                    Layout.preferredHeight: applicationMenuButton.implicitHeight
                    Layout.alignment: Qt.AlignVCenter
                    visible: root.routingRuleModel.hasMatchingRule

                    Accessible.role: Accessible.Button
                    Accessible.name: root.matchingRuleTooltip
                    Accessible.onPressAction:
                        root.openSettingsPage(true)

                    QQC2.Label {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset:
                            Math.round(font.pixelSize * 0.08)
                        text: "🎯"
                        font.pixelSize: Kirigami.Units.iconSizes.smallMedium
                        textFormat: Text.PlainText
                        Accessible.ignored: true
                    }

                    HoverHandler {
                        id: matchedRuleHover

                        cursorShape: Qt.PointingHandCursor
                    }

                    TapHandler {
                        onTapped: root.openSettingsPage(true)
                    }

                    QQC2.ToolTip.visible: matchedRuleHover.hovered
                    QQC2.ToolTip.text: root.matchingRuleTooltip
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                }

                QQC2.ToolButton {
                    id: applicationMenuButton

                    Layout.rightMargin: Kirigami.Units.largeSpacing
                    text: translations.i18nc("@action:button", "Main menu")
                    icon.name: "application-menu"
                    display: QQC2.AbstractButton.IconOnly
                    Accessible.description: translations.i18nc(
                        "@info:accessible", "Open the application menu"
                    )
                    QQC2.ToolTip.visible: hovered
                    QQC2.ToolTip.text: text
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                    onClicked: applicationMenu.open()

                    QQC2.Menu {
                        id: applicationMenu

                        y: applicationMenuButton.height

                        QQC2.MenuItem {
                            text: translations.i18nc(
                                "@action:inmenu", "Automatic browser selection…"
                            )
                            icon.name: "internet-web-browser"
                            enabled: !root.settingsPageActive
                            onTriggered: root.openSettingsPage()
                        }

                        QQC2.MenuSeparator {}

                        QQC2.Menu {
                            title: translations.i18nc(
                                "@title:menu", "Clear defaults"
                            )
                            icon.name: "edit-clear-history"
                            enabled: root.browserModel.hasSavedDefaults

                            QQC2.MenuItem {
                                text: translations.i18nc(
                                    "@action:inmenu", "Default browser"
                                )
                                enabled: root.browserModel.hasSavedDefault
                                onTriggered:
                                    root.controller.clearDefaultBrowser()
                            }

                            QQC2.MenuItem {
                                text: translations.i18nc(
                                    "@action:inmenu",
                                    "Default profile for selected browser"
                                )
                                enabled: (root.profilePageActive
                                        || root.browserSelection.hasSelection)
                                    && root.profileModel.browserHasSavedDefaultProfile
                                onTriggered:
                                    root.controller.clearDefaultProfile()
                            }

                            QQC2.MenuItem {
                                text: translations.i18nc(
                                    "@action:inmenu", "All defaults"
                                )
                                onTriggered: root.controller.clearAllDefaults()
                            }
                        }

                        QQC2.MenuSeparator {}

                        QQC2.MenuItem {
                            text: translations.i18nc(
                                "@action:inmenu", "About Kruiser…"
                            )
                            icon.name: "help-about"
                            enabled: !root.aboutPageActive
                            onTriggered: root.openAboutPage()
                        }
                    }
                }
            }
        }
    }

    FormCard.FormCardDialog {
        id: editLinkDialog

        property string validationError: ""

        implicitWidth: Math.min(
            parent.width - Kirigami.Units.gridUnit * 2,
            Math.max(Kirigami.Units.gridUnit * 15, header.implicitWidth)
        )
        title: translations.i18nc("@title:window", "Edit link")
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onOpened: {
            editLinkField.forceActiveFocus()
            editLinkField.selectAll()
        }

        footer: Item {
            implicitHeight: editLinkButtons.implicitHeight

            QQC2.DialogButtonBox {
                id: editLinkButtons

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
                    target: editLinkButtons.confirmationButton
                    property: "enabled"
                    value: editLinkField.text.trim().length > 0
                }

                onAccepted: editLinkDialog.save()
                onRejected: editLinkDialog.reject()
            }
        }

        function openForCurrentLink() {
            validationError = ""
            editLinkField.text = root.controller.url
            open()
        }

        function save() {
            validationError = root.controller.updateUrl(editLinkField.text)
            if (validationError.length === 0) {
                close()
            }
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: editLinkDialog.validationError.length > 0
            text: editLinkDialog.validationError
            type: Kirigami.MessageType.Error
        }

        FormCard.FormTextFieldDelegate {
            id: editLinkField

            label: translations.i18nc("@label:textbox", "URL")
            inputMethodHints: Qt.ImhUrlCharactersOnly
                | Qt.ImhNoAutoUppercase
                | Qt.ImhNoPredictiveText
            onAccepted: editLinkDialog.save()
            onTextEdited: editLinkDialog.validationError = ""
        }
    }

    footer: Item {
        property real revealProgress: root.auxiliaryPageActive ? 0 : 1

        implicitHeight: footerControl.implicitHeight
        height: implicitHeight * revealProgress
        clip: true
        enabled: !root.auxiliaryPageActive
        Accessible.ignored: !enabled

        Behavior on revealProgress {
            NumberAnimation {
                duration: Kirigami.Units.shortDuration
                easing.type: Easing.InOutQuad
            }
        }

        QQC2.Control {
            id: footerControl

            anchors {
                top: parent.top
                left: parent.left
                right: parent.right
            }
            height: implicitHeight

            Kirigami.Theme.colorSet: Kirigami.Theme.Window

            leftPadding: Kirigami.Units.largeSpacing * 2
            rightPadding: Kirigami.Units.largeSpacing * 2
            topPadding: Kirigami.Units.largeSpacing * 2
            bottomPadding: Kirigami.Units.largeSpacing * 2

            background: Rectangle {
                color: Kirigami.Theme.backgroundColor
            }

            contentItem: ColumnLayout {
                spacing: 0

                Components.PersistenceOptions {
                    id: persistenceOptionsViewport

                    translator: translations
                    browserVisible: root.browserDefaultOptionVisible
                    profileVisible: root.footerProfilePageActive
                        && root.controller.canPersistDefaults
                        && root.profileSelection.hasSelection
                    domainVisible: root.controller.linkDomain.length > 0
                    browserName: root.selectedBrowserName
                    profileName: root.selectedProfileName
                    domainName: root.controller.linkDomain
                    browserChecked: root.controller.makeBrowserDefault
                    profileChecked: root.controller.makeProfileDefault
                    domainBrowserChecked:
                        root.controller.makeDomainBrowserRule
                    domainProfileChecked:
                        root.controller.makeDomainProfileRule
                    onBrowserToggled: checked =>
                        root.controller.makeBrowserDefault = checked
                    onProfileToggled: checked =>
                        root.controller.makeProfileDefault = checked
                    onDomainBrowserToggled: checked =>
                        root.controller.makeDomainBrowserRule = checked
                    onDomainProfileToggled: checked =>
                        root.controller.makeDomainProfileRule = checked
                    onContentRevealStarted: {
                        if (root.profileNavigationPending) {
                            root.profileFooterSpaceReady = true
                            Qt.callLater(root.continueProfileNavigation)
                        }
                    }
                    onImplicitHeightChanged: {
                        if (root.profileNavigationPending) {
                            Qt.callLater(root.continueProfileNavigation)
                        }
                    }
                }

                QQC2.DialogButtonBox {
                    id: actionButtons

                    Layout.fillWidth: true
                    property var confirmationButton: null
                    property var cancellationButton: null

                    leftPadding: 0
                    rightPadding: 0
                    topPadding: 0
                    bottomPadding: 0
                    standardButtons: QQC2.DialogButtonBox.Ok
                        | QQC2.DialogButtonBox.Cancel

                    Component.onCompleted: {
                        confirmationButton = standardButton(
                            QQC2.DialogButtonBox.Ok
                        )
                        cancellationButton = standardButton(
                            QQC2.DialogButtonBox.Cancel
                        )
                    }

                    Binding {
                        target: actionButtons.confirmationButton
                        property: "enabled"
                        value: root.profilePageActive
                            ? root.profileSelection.hasSelection
                            : root.browserSelection.hasSelection
                    }

                    Binding {
                        target: actionButtons.confirmationButton
                        property: "highlighted"
                        value: true
                    }

                    Binding {
                        target: actionButtons.confirmationButton
                        property: "Accessible.description"
                        value: root.profilePageActive
                            ? translations.i18nc(
                                "@info:accessible",
                                "Open the link with the selected browser profile"
                            )
                            : translations.i18nc(
                                "@info:accessible",
                                "Open the link with the selected browser"
                            )
                    }

                    Binding {
                        target: actionButtons.cancellationButton
                        property: "Accessible.description"
                        value: translations.i18nc(
                            "@info:accessible",
                            "Close Kruiser without opening the link"
                        )
                    }

                    onAccepted: root.controller.openSelected()
                    onRejected: root.controller.cancel()
                }
            }

            Kirigami.Separator {
                anchors {
                    top: parent.top
                    left: parent.left
                    right: parent.right
                }
            }
        }
    }

    function activateBrowser(browserIndex) {
        root.footerBrowserOptionHeldVisible =
            root.browserDefaultOptionVisible
        if (root.controller.chooseBrowser(browserIndex)) {
            Qt.callLater(root.showProfilePage)
        } else {
            root.footerBrowserOptionHeldVisible = false
        }
    }

    function navigateToPage(index) {
        if (root.pageStack.currentIndex === index) {
            root.synchronizeFooterWithPage()
            return
        }
        root.pageStack.currentIndex = index
        Qt.callLater(root.synchronizeFooterWithPage)
    }

    function synchronizeFooterWithPage() {
        root.footerProfilePageActive = root.profilePageActive
        root.footerBrowserOptionHeldVisible = false
    }

    function continueProfileNavigation() {
        if (!root.profileNavigationPending
                || !root.profileFooterSpaceReady
                || Math.abs(persistenceOptionsViewport.implicitHeight
                    - persistenceOptionsViewport.targetImplicitHeight) > 0.5
                || root.pageStack.columnView.moving) {
            return
        }
        root.profileNavigationPending = false
        root.profileFooterSpaceReady = false
        root.navigateToPage(1)
    }

    function showProfilePage() {
        if (root.profilePageActive || root.profileNavigationPending) {
            return
        }
        const currentOptionsHeight =
            persistenceOptionsViewport.implicitHeight
        root.footerProfilePageActive = true
        root.footerBrowserOptionHeldVisible = false
        if (persistenceOptionsViewport.targetImplicitHeight
                > currentOptionsHeight) {
            root.profileFooterSpaceReady = false
            root.profileNavigationPending = true
        } else {
            root.navigateToPage(1)
        }
    }

    function showBrowserPage() {
        if (!root.profilePageActive) {
            return
        }
        root.navigateToPage(0)
    }

    function navigateBack() {
        if (root.auxiliaryPageActive) {
            root.pageStack.goBack()
        } else if (root.profileNavigationPending) {
            root.profileNavigationPending = false
            root.profileFooterSpaceReady = false
            root.footerProfilePageActive = false
        } else if (root.profilePageActive) {
            root.showBrowserPage()
        }
    }

    function handleEscape() {
        if (root.auxiliaryPageActive || root.profilePageActive
                || root.profileNavigationPending) {
            root.navigateBack()
        } else {
            root.controller.cancel()
        }
    }

    Shortcut {
        sequence: "Esc"
        onActivated: root.handleEscape()
    }

    Connections {
        target: root.pageStack.columnView

        function onMovingChanged() {
            if (!root.pageStack.columnView.moving) {
                Qt.callLater(root.continueProfileNavigation)
            }
        }
    }

    Shortcut {
        sequence: "Backspace"
        enabled: root.auxiliaryPageActive || root.profilePageActive
            || root.profileNavigationPending
        onActivated: root.navigateBack()
    }

    pageStack.initialPage: null

    function releaseAboutContentWidthGuard() {
        if (!root.active
                || !root.aboutPageActive
                || !root.aboutContentWidthGuard) {
            return
        }
        root.aboutContentWidthGuard = false
    }

    function prepareLayerTransition() {
        const baseLayer = root.pageStack.layers.get(0)
        baseLayer.anchors.fill = null
        baseLayer.x = 0
        baseLayer.y = -root.pageStack.layers.y
        baseLayer.width = root.pageStack.layers.width
        baseLayer.height = root.pageStack.layers.height
            + root.pageStack.layers.y
    }

    function prepareLayerRemovalTransition() {
        root.layerRemovalTopMargin = root.pageStack.layers.anchors.topMargin
        root.layerRemovalTopMarginGuard = true
        root.prepareLayerTransition()
    }

    function restoreLayerAnchors() {
        const baseLayer = root.pageStack.layers.get(0)
        baseLayer.anchors.left = baseLayer.parent.left
        baseLayer.anchors.top = baseLayer.parent.top
        baseLayer.anchors.right = baseLayer.parent.right
        baseLayer.anchors.bottom = baseLayer.parent.bottom
        baseLayer.anchors.topMargin = -root.pageStack.layers.y
    }

    function finishLayerRemovalTransition() {
        // Restore PageRow's own top-margin binding before using its final
        // geometry to anchor the base layer again.
        root.layerRemovalTopMarginGuard = false
        root.restoreLayerAnchors()
    }

    function openAboutPage() {
        if (root.aboutPageActive) {
            return
        }

        if (!root.cachedAboutPageItem) {
            root.cachedAboutPageItem = aboutPageComponent.createObject(
                root.contentItem,
                {
                    aboutData: root.aboutData,
                    width: root.pageStack.layers.width,
                    height: root.pageStack.layers.height
                }
            )
        }
        if (!root.cachedAboutPageItem) {
            return
        }
        root.cachedAboutPageItem.flickable.contentX =
            root.cachedAboutPageItem.flickable.originX
        root.cachedAboutPageItem.flickable.contentY =
            root.cachedAboutPageItem.flickable.originY
        root.cachedAboutPageItem.width = root.pageStack.layers.width
        root.cachedAboutPageItem.height = root.pageStack.layers.height
        root.prepareLayerTransition()
        root.aboutPageItem = root.pageStack.layers.push(
            root.cachedAboutPageItem
        )
        root.aboutPageItem.width = Qt.binding(function() {
            return root.pageStack.layers.width
        })
        root.aboutPageItem.height = Qt.binding(function() {
            return root.pageStack.layers.height
        })
    }

    function openSettingsPage(revealMatchingRule = false) {
        if (root.settingsPageActive) {
            if (revealMatchingRule) {
                root.settingsPageItem.revealMatchingRule()
            }
            return
        }
        if (root.auxiliaryPageActive) {
            return
        }

        root.prepareLayerTransition()
        const page = root.pageStack.layers.push(
            Qt.resolvedUrl("components/LinkHandlingRules.qml"),
            {
                translator: translations,
                routingRuleModel: root.routingRuleModel,
                browserModel: root.browserModel,
                controller: root.controller,
                revealMatchingRuleOnOpen: revealMatchingRule
            }
        )

        if (page !== null && page !== undefined) {
            root.settingsPageItem = page
        }
    }

    Component {
        id: aboutPageComponent

        FormCard.AboutPage {
            id: aboutPage

            horizontalScrollBarPolicy: QQC2.ScrollBar.AlwaysOff

            onBackRequested: function(event) {
                root.prepareLayerRemovalTransition()
                event.accepted = false
            }

            // The global toolbar is parented to the page, but it is not part
            // of the scrollable content and must not trigger ensureVisible().
            function findAncestor(item: Item, predicate: var): Item {
                let target = item.parent

                while (target && !predicate(target)) {
                    if (target === aboutPage.globalToolBarItem) {
                        return null
                    }
                    target = target.parent
                }

                return target
            }

            Binding {
                // Prevent ensureVisible() from shifting the page on refocus.
                target: aboutPage.flickable
                property: "contentWidth"
                value: aboutPage.flickable.width
                when: root.aboutContentWidthGuard
            }

            QQC2.StackView.onRemoved: {
                if (root.aboutPageItem === aboutPage) {
                    root.aboutPageItem = null
                }
                aboutPage.visible = false
                aboutPage.parent = root.contentItem
                root.finishLayerRemovalTransition()
            }
        }
    }

    Connections {
        target: root.settingsPageItem
        enabled: root.settingsPageActive

        function onLayerRemovalRequested() {
            root.prepareLayerRemovalTransition()
        }

        function onPageRemoved() {
            root.settingsPageItem = null
            root.finishLayerRemovalTransition()
        }
    }

    Connections {
        target: root.controller

        function onRouteSelectionRequested(showProfiles) {
            if (!root.routingRuleModel.automaticRoutingEnabled) {
                return
            }
            if (showProfiles) {
                Qt.callLater(root.showProfilePage)
            } else if (!root.routingRuleModel.hasMatchingRule
                    && root.profilePageActive) {
                root.showBrowserPage()
            }
        }

        function onBrowserPageRequested() {
            Qt.callLater(root.showBrowserPage)
        }

        function onWindowShowRequested() {
            if (!root.visible) {
                root.show()
            }
        }
    }

    Component {
        id: browserPageComponent

        Kirigami.Page {
            Kirigami.Theme.colorSet: Kirigami.Theme.View

            title: translations.i18nc(
                "@title", "Choose a browser to open the link above"
            )
            padding: 0
            flickable: browserList

            onIsCurrentPageChanged: {
                if (isCurrentPage) {
                    browserList.forceActiveFocus()
                }
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.largeSpacing * 2
                    Layout.rightMargin: Kirigami.Units.largeSpacing * 2
                    Layout.topMargin: Kirigami.Units.largeSpacing * 2
                    Layout.bottomMargin: Kirigami.Units.largeSpacing * 2
                    visible: root.controller.errorMessage.length > 0
                        || root.controller.warningMessage.length > 0
                    spacing: Kirigami.Units.smallSpacing

                    Kirigami.InlineMessage {
                        Layout.fillWidth: true
                        visible: root.controller.errorMessage.length > 0
                        text: root.controller.errorMessage
                        type: Kirigami.MessageType.Error
                        Accessible.name: translations.i18nc(
                            "@info:accessible", "Error"
                        )
                        Accessible.description: text
                    }

                    Kirigami.InlineMessage {
                        Layout.fillWidth: true
                        visible: root.controller.warningMessage.length > 0
                        text: root.controller.warningMessage
                        type: Kirigami.MessageType.Warning
                        Accessible.name: text
                    }
                }

                Kirigami.Separator {
                    Layout.fillWidth: true
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ColumnLayout {
                        anchors.centerIn: parent
                        width: parent.width - Kirigami.Units.largeSpacing * 4
                        visible: root.browserModel.loading
                            && browserList.count === 0
                        spacing: Kirigami.Units.smallSpacing

                        QQC2.BusyIndicator {
                            Layout.alignment: Qt.AlignHCenter
                            running: parent.visible
                        }

                        QQC2.Label {
                            Layout.alignment: Qt.AlignHCenter
                            text: translations.i18nc(
                                "@info:placeholder", "Loading browsers…"
                            )
                        }
                    }

                    Kirigami.CardsListView {
                        id: browserList

                        visible: !root.browserModel.loading

                        readonly property real scrollBarReserve:
                            browserScrollBar.visible
                                ? browserScrollBar.width
                                : 0

                        function activateCurrentBrowser() {
                            if (!currentItem) {
                                return
                            }
                            const browserIndex = currentIndex
                            root.activateBrowser(browserIndex)
                        }

                        anchors.fill: parent
                        activeFocusOnTab: true
                        spacing: root.browserListSpacing
                        bottomMargin: spacing
                        rightMargin: spacing + scrollBarReserve
                        clip: true
                        currentIndex: root.browserSelection.currentIndex.row >= 0
                            ? root.browserSelection.currentIndex.row
                            : count > 0 ? 0 : -1
                        focus: true
                        model: root.controller.isUrlValid
                            ? root.browserModel
                            : null

                        moveDisplaced: Transition {
                            YAnimator {
                                duration: Kirigami.Units.longDuration
                                easing.type: Easing.InOutQuad
                            }
                        }

                        QQC2.ScrollBar.vertical: QQC2.ScrollBar {
                            id: browserScrollBar

                            policy: QQC2.ScrollBar.AsNeeded
                        }

                        Keys.onReturnPressed: activateCurrentBrowser()
                        Keys.onEnterPressed: activateCurrentBrowser()
                        Keys.onSpacePressed: activateCurrentBrowser()

                        delegate: Item {
                            id: browserDelegateWrapper

                            required property int index
                            required property string displayName
                            required property string iconName
                            required property string installationKind
                            required property string installationIconName
                            required property int profileCount
                            required property bool savedDefault
                            required property string savedDefaultProfileName
                            required property bool opensProfilePage

                            width: browserList.width
                                - browserList.leftMargin
                                - browserList.rightMargin
                            height: browserDelegate.height

                            Components.BrowserDelegate {
                                id: browserDelegate

                                width: parent.width
                                index: browserDelegateWrapper.index
                                displayName:
                                    browserDelegateWrapper.displayName
                                iconName: browserDelegateWrapper.iconName
                                installationKind:
                                    browserDelegateWrapper.installationKind
                                installationIconName:
                                    browserDelegateWrapper.installationIconName
                                profileCount:
                                    browserDelegateWrapper.profileCount
                                savedDefault:
                                    browserDelegateWrapper.savedDefault
                                savedDefaultProfileName:
                                    browserDelegateWrapper.savedDefaultProfileName
                                opensProfilePage:
                                    browserDelegateWrapper.opensProfilePage
                                translator: translations
                                browserListView: browserList
                                reorderEnabled:
                                    root.controller.canPersistDefaults
                                    && browserList.count > 1
                                selected:
                                    root.browserSelection.currentIndex.row
                                    === browserDelegateWrapper.index
                                current:
                                    browserDelegateWrapper.ListView.isCurrentItem
                                    && browserList.activeFocus
                                onMoveRequested: (oldIndex, newIndex) => {
                                    root.controller.moveBrowser(
                                        oldIndex, newIndex
                                    )
                                }
                                onChosen: {
                                    const browserIndex =
                                        browserDelegateWrapper.index
                                    browserList.currentIndex = browserIndex
                                    root.activateBrowser(browserIndex)
                                }
                                onDoubleChosen: {
                                    browserList.currentIndex =
                                        browserDelegateWrapper.index
                                    root.controller.openBrowser(
                                        browserDelegateWrapper.index
                                    )
                                }
                            }
                        }

                        Kirigami.PlaceholderMessage {
                            anchors.centerIn: parent
                            width: parent.width - Kirigami.Units.largeSpacing * 4
                            visible: browserList.count === 0
                                && !root.browserModel.loading
                            icon.name: root.controller.isUrlValid
                                ? "internet-web-browser"
                                : "dialog-error"
                            text: root.controller.isUrlValid
                                ? translations.i18nc(
                                    "@info:placeholder",
                                    "No compatible browsers found"
                                )
                                : translations.i18nc(
                                    "@info:placeholder", "No link to open"
                                )
                            explanation: root.controller.isUrlValid
                                ? translations.i18nc(
                                    "@info",
                                    "Install or register a browser that handles HTTP or HTTPS links."
                                )
                                : translations.i18nc(
                                    "@info",
                                    "Start Kruiser with one HTTP or HTTPS link."
                                )
                            Accessible.name: text
                            Accessible.description: explanation
                        }
                    }

                }
            }
        }
    }

    Component {
        id: profilePageComponent

        Kirigami.Page {
            Kirigami.Theme.colorSet: Kirigami.Theme.View

            title: translations.i18nc(
                "@title",
                "Select a profile to open the link above with %1",
                root.profileModel.browserName
            )
            padding: 0
            flickable: profileGrid

            onBackRequested: function(event) {
                event.accepted = true
                root.navigateBack()
            }

            onIsCurrentPageChanged: {
                if (isCurrentPage) {
                    profileGrid.forceActiveFocus()
                }
            }

            ColumnLayout {
                anchors.fill: parent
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
                            source: root.profileModel.browserIconName
                            animated: false
                            Accessible.ignored: true
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0

                            Kirigami.Heading {
                                Layout.fillWidth: true
                                level: 2
                                text: root.profileModel.browserName
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            QQC2.Label {
                                Layout.fillWidth: true
                                text: translations.i18ncp(
                                    "@label",
                                    "%1 profile",
                                    "%1 profiles",
                                    root.profileModel.browserProfileCount
                                )
                                opacity: 0.75
                                font: Kirigami.Theme.smallFont
                                textFormat: Text.PlainText
                            }
                        }

                        Kirigami.Badge {
                            Layout.alignment: Qt.AlignVCenter
                            visible: root.profileModel.browserSavedDefault
                            text: translations.i18nc(
                                "@label:badge", "Default browser"
                            )
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.largeSpacing * 2
                    Layout.rightMargin: Kirigami.Units.largeSpacing * 2
                    Layout.topMargin: Kirigami.Units.largeSpacing * 2
                    Layout.bottomMargin: Kirigami.Units.largeSpacing * 2
                    visible: root.controller.errorMessage.length > 0
                        || root.controller.warningMessage.length > 0
                    spacing: Kirigami.Units.smallSpacing

                    Kirigami.InlineMessage {
                        Layout.fillWidth: true
                        visible: root.controller.errorMessage.length > 0
                        text: root.controller.errorMessage
                        type: Kirigami.MessageType.Error
                        Accessible.name: translations.i18nc(
                            "@info:accessible", "Error"
                        )
                        Accessible.description: text
                    }

                    Kirigami.InlineMessage {
                        Layout.fillWidth: true
                        visible: root.controller.warningMessage.length > 0
                        text: root.controller.warningMessage
                        type: Kirigami.MessageType.Warning
                        Accessible.name: text
                    }
                }

                Kirigami.Separator {
                    Layout.fillWidth: true
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    GridView {
                        id: profileGrid

                        readonly property int delegateIconSize: Kirigami.Units.iconSizes.huge
                        readonly property int minimumDelegateWidth: delegateIconSize + Kirigami.Units.gridUnit * 4
                        readonly property int delegateHeight: minimumDelegateWidth + Kirigami.Units.gridUnit
                        readonly property real scrollBarReserve:
                            profileScrollBar.visible
                                ? profileScrollBar.width
                                : 0

                        anchors.fill: parent
                        anchors.leftMargin: Kirigami.Units.largeSpacing
                        anchors.rightMargin:
                            Kirigami.Units.largeSpacing + scrollBarReserve
                        activeFocusOnTab: true
                        clip: true
                        currentIndex: root.profileSelection.currentIndex.row
                        focus: true
                        model: root.profileModel

                        QQC2.ScrollBar.vertical: QQC2.ScrollBar {
                            id: profileScrollBar

                            parent: profileGrid.parent
                            anchors {
                                top: parent.top
                                right: parent.right
                                bottom: parent.bottom
                            }
                            policy: QQC2.ScrollBar.AsNeeded
                        }

                        cellWidth: {
                            const columns = Math.max(
                                Math.floor(width / minimumDelegateWidth),
                                2
                            )
                            return Math.floor(width / columns)
                        }
                        cellHeight: delegateHeight

                        Keys.onSpacePressed: root.controller.selectProfile(currentIndex)
                        Keys.onReturnPressed: root.controller.activateProfile(currentIndex)
                        Keys.onEnterPressed: root.controller.activateProfile(currentIndex)
                        Keys.onDownPressed: event => {
                            if (currentIndex < 0 && count > 0) {
                                currentIndex = 0
                                event.accepted = true
                            } else {
                                event.accepted = false
                            }
                        }
                        Keys.onUpPressed: event => {
                            if (currentIndex < 0 && count > 0) {
                                currentIndex = count - 1
                                event.accepted = true
                            } else {
                                event.accepted = false
                            }
                        }

                        delegate: Components.ProfileDelegate {
                            translator: translations
                            selected: root.profileSelection.currentIndex.row === index
                            width: GridView.view.cellWidth
                            height: GridView.view.cellHeight
                            avatarSize: profileGrid.delegateIconSize
                            current: GridView.isCurrentItem
                                && profileGrid.activeFocus

                            onChosen: {
                                profileGrid.currentIndex = index
                                root.controller.selectProfile(index)
                                profileGrid.forceActiveFocus()
                            }
                            onDoubleChosen: {
                                profileGrid.currentIndex = index
                                root.controller.selectProfile(index)
                                root.controller.openSelected()
                            }
                        }
                    }

                }
            }
        }
    }
}
