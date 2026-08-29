from __future__ import annotations

from enum import IntEnum
from typing import ClassVar

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Qt,
    Signal,
    Slot,
)

from kruiser.domain import (
    Browser,
    Profile,
    last_used_profile,
    profile_has_id,
)
from kruiser.i18n import _
from kruiser.models.profile_images import profile_image_source
from kruiser.preferences import Preferences
from kruiser.routing import (
    ProfileSelection,
    RoutingRule,
    find_matching_rule_definition,
    resolve_rule_target,
)

_INVALID_INDEX = QModelIndex()


class _RoutingRuleRole(IntEnum):
    Pattern = Qt.ItemDataRole.UserRole + 1
    BrowserId = Pattern + 1
    BrowserName = BrowserId + 1
    BrowserIconName = BrowserName + 1
    ProfileId = BrowserIconName + 1
    ProfileName = ProfileId + 1
    ProfileSelection = ProfileName + 1
    RuleEnabled = ProfileSelection + 1
    TargetAvailable = RuleEnabled + 1


class RoutingRuleListModel(QAbstractListModel):
    countChanged = Signal()
    errorMessageChanged = Signal()
    matchingRuleChanged = Signal()
    automaticRoutingEnabledChanged = Signal()
    browserOptionsChanged = Signal()
    rulesChanged = Signal()

    _ROLE_NAMES: ClassVar[dict[int, QByteArray]] = {
        int(_RoutingRuleRole.Pattern): QByteArray(b"pattern"),
        int(_RoutingRuleRole.BrowserId): QByteArray(b"browserId"),
        int(_RoutingRuleRole.BrowserName): QByteArray(b"browserName"),
        int(_RoutingRuleRole.BrowserIconName): QByteArray(b"browserIconName"),
        int(_RoutingRuleRole.ProfileId): QByteArray(b"profileId"),
        int(_RoutingRuleRole.ProfileName): QByteArray(b"profileName"),
        int(_RoutingRuleRole.ProfileSelection): QByteArray(
            b"profileSelection"
        ),
        int(_RoutingRuleRole.RuleEnabled): QByteArray(b"ruleEnabled"),
        int(_RoutingRuleRole.TargetAvailable): QByteArray(b"targetAvailable"),
    }

    def __init__(
        self,
        browsers: tuple[Browser, ...],
        rules: tuple[RoutingRule, ...],
        preferences: Preferences | None,
        parent: QObject | None = None,
        *,
        current_url: str = "",
        automatic_routing_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self._browsers = browsers
        self._browser_options = self._make_browser_options(browsers)
        self._rules = list(rules)
        self._preferences = preferences
        self._current_url = current_url
        self._automatic_routing_enabled = automatic_routing_enabled
        self._error_message = ""
        self._matching_rule_start_row = 0
        self._matching_rule = self._find_matching_rule()

    def roleNames(self) -> dict[int, QByteArray]:
        return self._ROLE_NAMES

    def rowCount(self, parent: QModelIndex = _INVALID_INDEX) -> int:
        return 0 if parent.isValid() else len(self._rules)

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._rules)

    @Property(bool, constant=True)
    def available(self) -> bool:
        return self._preferences is not None

    @Property(bool, notify=automaticRoutingEnabledChanged)
    def automaticRoutingEnabled(self) -> bool:
        return self._automatic_routing_enabled

    def set_automatic_routing_enabled(self, enabled: bool) -> None:
        if enabled == self._automatic_routing_enabled:
            return
        self._automatic_routing_enabled = enabled
        self.automaticRoutingEnabledChanged.emit()

    @property
    def matching_rule(self) -> tuple[int, RoutingRule] | None:
        return self._matching_rule

    @property
    def rules(self) -> tuple[RoutingRule, ...]:
        return tuple(self._rules)

    @property
    def current_url(self) -> str:
        return self._current_url

    @property
    def matching_route(self) -> tuple[Browser, Profile | None] | None:
        if self._matching_rule is None:
            return None
        _row, rule = self._matching_rule
        return resolve_rule_target(rule, self._browsers)

    @Property(bool, notify=matchingRuleChanged)
    def hasMatchingRule(self) -> bool:
        return self._matching_rule is not None

    @Property(int, notify=matchingRuleChanged)
    def matchingRuleRow(self) -> int:
        return -1 if self._matching_rule is None else self._matching_rule[0]

    @Property(str, notify=matchingRuleChanged)
    def matchingBrowserName(self) -> str:
        if self._matching_rule is None:
            return ""
        _row, rule = self._matching_rule
        browser = self._browser(rule.browser_id)
        return rule.browser_id if browser is None else browser.display_name

    @Property(str, notify=matchingRuleChanged)
    def matchingProfileSelection(self) -> str:
        if self._matching_rule is None:
            return ""
        return self._matching_rule[1].profile_selection.value

    @Property(bool, notify=matchingRuleChanged)
    def matchingUsesKruiserDefaultProfile(self) -> bool:
        if self._matching_rule is None:
            return False
        rule = self._matching_rule[1]
        return (
            rule.profile_id is None
            and rule.profile_selection is ProfileSelection.KRUISER_DEFAULT
        )

    @Property(str, notify=matchingRuleChanged)
    def matchingProfileName(self) -> str:
        if self._matching_rule is None:
            return ""
        _row, rule = self._matching_rule
        browser = self._browser(rule.browser_id)
        if browser is None:
            return ""
        profile = self._profile(browser, rule.profile_id)
        if rule.profile_selection is ProfileSelection.LAST_USED:
            profile = last_used_profile(browser)
        elif (
            rule.profile_id is None
            and rule.profile_selection is ProfileSelection.KRUISER_DEFAULT
        ):
            profile = self._default_profile(browser)
        return "" if profile is None else profile.display_name

    @Property(int, notify=matchingRuleChanged)
    def matchingBrowserProfileCount(self) -> int:
        if self._matching_rule is None:
            return 0
        _row, rule = self._matching_rule
        browser = self._browser(rule.browser_id)
        return 0 if browser is None else len(browser.profiles)

    @Property(str, notify=errorMessageChanged)
    def errorMessage(self) -> str:
        return self._error_message

    @Property("QVariantList", notify=browserOptionsChanged)
    def browserOptions(self) -> list[dict[str, object]]:
        return self._browser_options

    @Slot(str, result=bool)
    def setCurrentUrl(self, url: str) -> bool:
        if url == self._current_url:
            return False
        self._current_url = url
        self._matching_rule_start_row = 0
        self._update_matching_rule()
        return True

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        rule = self._rule_at(index.row()) if index.isValid() else None
        if rule is None:
            return None

        browser = self._browser(rule.browser_id)
        profile = self._profile(browser, rule.profile_id)

        if role == Qt.ItemDataRole.DisplayRole:
            return rule.pattern
        if role == _RoutingRuleRole.Pattern:
            return rule.pattern
        if role == _RoutingRuleRole.BrowserId:
            return rule.browser_id
        if role == _RoutingRuleRole.BrowserName:
            return "" if browser is None else browser.display_name
        if role == _RoutingRuleRole.BrowserIconName:
            return "" if browser is None else browser.icon_name
        if role == _RoutingRuleRole.ProfileId:
            return (
                profile.id
                if profile is not None
                else rule.profile_id or ""
            )
        if role == _RoutingRuleRole.ProfileName:
            return "" if profile is None else profile.display_name
        if role == _RoutingRuleRole.ProfileSelection:
            return rule.profile_selection.value
        if role == _RoutingRuleRole.RuleEnabled:
            return rule.enabled
        if role == _RoutingRuleRole.TargetAvailable:
            if browser is None:
                return False
            if rule.profile_id is not None:
                return profile is not None
            if rule.profile_selection is ProfileSelection.INTERNAL_DEFAULT:
                return browser.supports_internal_default_profile
            if rule.profile_selection is ProfileSelection.LAST_USED:
                return last_used_profile(browser) is not None
            return True
        return None

    @staticmethod
    def _make_browser_options(
        browsers: tuple[Browser, ...],
    ) -> list[dict[str, object]]:
        return [
            {
                "id": browser.id,
                "text": browser.display_name,
                "iconName": browser.icon_name,
                "supportsInternalDefaultProfile": (
                    browser.supports_internal_default_profile
                ),
                "hasLastUsedProfile": last_used_profile(browser) is not None,
                "profiles": [
                    {
                        "id": profile.id,
                        "text": profile.display_name,
                        "imageSource": profile_image_source(profile),
                    }
                    for profile in browser.profiles
                    if profile.absolute_path is not None
                    or profile.directory_name is not None
                ],
            }
            for browser in browsers
        ]

    def set_browsers(self, browsers: tuple[Browser, ...]) -> None:
        if browsers == self._browsers:
            return
        self._browsers = browsers
        self._browser_options = self._make_browser_options(browsers)
        self.browserOptionsChanged.emit()
        if self._rules:
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._rules) - 1),
                list(self._ROLE_NAMES),
            )
        self.matchingRuleChanged.emit()

    def _set_error(self, message: str) -> None:
        if message == self._error_message:
            return
        self._error_message = message
        self.errorMessageChanged.emit()

    def _find_matching_rule(self) -> tuple[int, RoutingRule] | None:
        if not self._current_url:
            return None
        return find_matching_rule_definition(
            tuple(self._rules),
            self._current_url,
            start_row=self._matching_rule_start_row,
        )

    def skip_matching_rule(self, row: int) -> None:
        if row < self._matching_rule_start_row:
            return
        self._matching_rule_start_row = row + 1
        self._update_matching_rule()

    def _reset_matching_rule_start(self) -> None:
        self._matching_rule_start_row = 0

    def _update_matching_rule(self) -> None:
        matching_rule = self._find_matching_rule()
        if matching_rule == self._matching_rule:
            return
        self._matching_rule = matching_rule
        self.matchingRuleChanged.emit()

    def _rule_at(self, row: int) -> RoutingRule | None:
        return self._rules[row] if 0 <= row < len(self._rules) else None

    def _browser(self, browser_id: str) -> Browser | None:
        return next(
            (browser for browser in self._browsers if browser.id == browser_id),
            None,
        )

    @staticmethod
    def _profile(
        browser: Browser | None, profile_id: str | None
    ) -> Profile | None:
        if browser is None or profile_id is None:
            return None
        return next(
            (
                profile
                for profile in browser.profiles
                if profile_has_id(profile, profile_id)
            ),
            None,
        )

    def _default_profile(self, browser: Browser) -> Profile | None:
        if self._preferences is None:
            return None
        return self._profile(
            browser, self._preferences.default_profile_id(browser.id)
        )

    @Slot()
    def clearError(self) -> None:
        self._set_error("")

    def _validated_rule(
        self,
        pattern: str,
        browser_id: str,
        profile_id: str,
        profile_selection: str,
        enabled: bool,
    ) -> RoutingRule | None:
        normalized_pattern = pattern.strip()
        if not normalized_pattern:
            self._set_error(_("Enter a URL pattern."))
            return None

        browser = self._browser(browser_id)
        if browser is None:
            self._set_error(_("Select an available browser."))
            return None

        normalized_profile_id = profile_id or None
        try:
            selection = ProfileSelection(profile_selection)
        except ValueError:
            self._set_error(_("Select how Kruiser should choose a profile."))
            return None
        if (
            normalized_profile_id is not None
            and self._profile(browser, normalized_profile_id) is None
        ):
            self._set_error(_("Select an available browser profile."))
            return None
        if (
            normalized_profile_id is None
            and selection is ProfileSelection.INTERNAL_DEFAULT
            and not browser.supports_internal_default_profile
        ):
            self._set_error(
                _("This browser has no internal default profile.")
            )
            return None
        if (
            normalized_profile_id is None
            and selection is ProfileSelection.LAST_USED
            and last_used_profile(browser) is None
        ):
            self._set_error(
                _("This browser's most recently used profile is unavailable.")
            )
            return None

        return RoutingRule(
            pattern=normalized_pattern,
            browser_id=browser.id,
            profile_id=normalized_profile_id,
            profile_selection=(
                ProfileSelection.KRUISER_DEFAULT
                if normalized_profile_id is not None
                else selection
            ),
            enabled=enabled,
        )

    def _save(self, rules: list[RoutingRule]) -> bool:
        if self._preferences is None:
            self._set_error(_("Kruiser settings are unavailable."))
            return False
        error = self._preferences.save_routing_rules(tuple(rules))
        if error is not None:
            self._set_error(error)
            return False
        self._set_error("")
        return True

    def replace_rules(self, rules: tuple[RoutingRule, ...]) -> None:
        if rules == tuple(self._rules):
            return
        count_changed = len(rules) != len(self._rules)
        self.beginResetModel()
        self._rules = list(rules)
        self.endResetModel()
        if count_changed:
            self.countChanged.emit()
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()

    @Slot(str, str, str, str, bool, result=bool)
    def addRule(
        self,
        pattern: str,
        browser_id: str,
        profile_id: str,
        profile_selection: str,
        enabled: bool,
    ) -> bool:
        rule = self._validated_rule(
            pattern, browser_id, profile_id, profile_selection, enabled
        )
        if rule is None:
            return False
        updated = [*self._rules, rule]
        if not self._save(updated):
            return False

        row = len(self._rules)
        self.beginInsertRows(QModelIndex(), row, row)
        self._rules.append(rule)
        self.endInsertRows()
        self.countChanged.emit()
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()
        return True

    @Slot(int, str, str, str, str, bool, result=bool)
    def updateRule(
        self,
        row: int,
        pattern: str,
        browser_id: str,
        profile_id: str,
        profile_selection: str,
        enabled: bool,
    ) -> bool:
        if self._rule_at(row) is None:
            return False
        rule = self._validated_rule(
            pattern, browser_id, profile_id, profile_selection, enabled
        )
        if rule is None:
            return False
        updated = self._rules.copy()
        updated[row] = rule
        if not self._save(updated):
            return False

        self._rules[row] = rule
        index = self.index(row)
        self.dataChanged.emit(index, index, list(self._ROLE_NAMES))
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()
        return True

    @Slot(int, bool, result=bool)
    def setRuleEnabled(self, row: int, enabled: bool) -> bool:
        current = self._rule_at(row)
        if current is None or current.enabled == enabled:
            return current is not None
        replacement = RoutingRule(
            pattern=current.pattern,
            browser_id=current.browser_id,
            profile_id=current.profile_id,
            profile_selection=current.profile_selection,
            enabled=enabled,
        )
        updated = self._rules.copy()
        updated[row] = replacement
        if not self._save(updated):
            return False

        self._rules[row] = replacement
        index = self.index(row)
        self.dataChanged.emit(
            index, index, [int(_RoutingRuleRole.RuleEnabled)]
        )
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()
        return True

    @Slot(int)
    def removeRule(self, row: int) -> None:
        if self._rule_at(row) is None:
            return
        updated = self._rules.copy()
        del updated[row]
        if not self._save(updated):
            return

        self.beginRemoveRows(QModelIndex(), row, row)
        del self._rules[row]
        self.endRemoveRows()
        self.countChanged.emit()
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()

    @Slot(int, int)
    def moveRule(self, row: int, destination: int) -> None:
        if (
            self._rule_at(row) is None
            or not 0 <= destination < len(self._rules)
            or row == destination
        ):
            return

        updated = self._rules.copy()
        rule = updated.pop(row)
        updated.insert(destination, rule)
        if not self._save(updated):
            return

        destination_child = (
            destination if destination < row else destination + 1
        )
        self.beginMoveRows(
            QModelIndex(), row, row, QModelIndex(), destination_child
        )
        rule = self._rules.pop(row)
        self._rules.insert(destination, rule)
        self.endMoveRows()
        self._reset_matching_rule_start()
        self._update_matching_rule()
        self.rulesChanged.emit()
