from __future__ import annotations

import logging

from PySide6.QtCore import (
    Property,
    QItemSelectionModel,
    QObject,
    QUrl,
    Signal,
    Slot,
)

from kruiser.domain import (
    Browser,
    Profile,
    default_profile,
    profile_has_id,
)
from kruiser.domains import DomainResolver, DomainRuleScope
from kruiser.i18n import _
from kruiser.launcher import Launcher, LaunchError, build_launch_command
from kruiser.models import (
    BrowserListModel,
    ProfileListModel,
    RoutingRuleListModel,
)
from kruiser.preferences import Preferences
from kruiser.routing import (
    find_enabled_domain_rule,
    reconcile_domain_rule,
)
from kruiser.validation import (
    UrlValidationError,
    encoded_url,
    normalize_url,
    validate_url,
)

LOG = logging.getLogger(__name__)
_SELECTION_FLAGS = (
    QItemSelectionModel.SelectionFlag.ClearAndSelect
    | QItemSelectionModel.SelectionFlag.Rows
)


class Controller(QObject):
    errorMessageChanged = Signal()
    quitRequested = Signal()
    warningMessageChanged = Signal()
    persistenceOptionsChanged = Signal()
    routeSelectionRequested = Signal(bool, arguments=["showProfiles"])
    browserPageRequested = Signal()
    windowShowRequested = Signal()
    urlChanged = Signal()

    def __init__(
        self,
        validated_url: QUrl | None,
        raw_url: str,
        browser_model: BrowserListModel,
        profile_model: ProfileListModel,
        browser_selection: QItemSelectionModel,
        profile_selection: QItemSelectionModel,
        launcher: Launcher,
        preferences: Preferences | None = None,
        *,
        routing_rule_model: RoutingRuleListModel | None = None,
        domain_resolver: DomainResolver | None = None,
        initial_error: str = "",
        initial_warning: str = "",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._validated_url = validated_url
        self._raw_url = raw_url
        self._browser_model = browser_model
        self._profile_model = profile_model
        self._browser_selection = browser_selection
        self._profile_selection = profile_selection
        self._launcher = launcher
        self._preferences = preferences
        self._routing_rule_model = routing_rule_model
        self._domain_resolver = domain_resolver
        self._domain_scope = self._resolve_domain_scope(validated_url)
        self._error_message = initial_error
        self._warning_message = initial_warning
        self._make_browser_default = False
        self._make_profile_default = False
        self._make_domain_browser_rule = False
        self._make_domain_profile_rule = False
        self._domain_options_dirty = False

        for owned in (
            browser_model,
            profile_model,
            browser_selection,
            profile_selection,
        ):
            owned.setParent(self)
        profile_model.modelAboutToBeReset.connect(profile_selection.clear)
        if routing_rule_model is not None:
            routing_rule_model.rulesChanged.connect(
                self._routing_rules_changed
            )

    @Property(str, notify=urlChanged)
    def url(self) -> str:
        return self._raw_url

    @Property(bool, notify=urlChanged)
    def isUrlValid(self) -> bool:
        return self._validated_url is not None

    @property
    def normalized_url(self) -> str:
        return (
            ""
            if self._validated_url is None
            else encoded_url(self._validated_url)
        )

    @Property(str, notify=urlChanged)
    def linkDomain(self) -> str:
        return (
            "" if self._domain_scope is None
            else self._domain_scope.display_domain
        )

    @Property(str, notify=errorMessageChanged)
    def errorMessage(self) -> str:
        return self._error_message

    @Property(str, notify=warningMessageChanged)
    def warningMessage(self) -> str:
        return self._warning_message

    @Property(bool, constant=True)
    def canPersistDefaults(self) -> bool:
        return self._preferences is not None

    @Property(bool, notify=persistenceOptionsChanged)
    def makeBrowserDefault(self) -> bool:
        return self._make_browser_default

    @makeBrowserDefault.setter
    def makeBrowserDefault(self, enabled: bool) -> None:
        if enabled == self._make_browser_default:
            return
        self._make_browser_default = enabled
        self.persistenceOptionsChanged.emit()

    @Property(bool, notify=persistenceOptionsChanged)
    def makeProfileDefault(self) -> bool:
        return self._make_profile_default

    @makeProfileDefault.setter
    def makeProfileDefault(self, enabled: bool) -> None:
        if enabled == self._make_profile_default:
            return
        self._make_profile_default = enabled
        self.persistenceOptionsChanged.emit()

    @Property(bool, notify=persistenceOptionsChanged)
    def makeDomainBrowserRule(self) -> bool:
        return self._make_domain_browser_rule

    @makeDomainBrowserRule.setter
    def makeDomainBrowserRule(self, enabled: bool) -> None:
        profile_enabled = self._make_domain_profile_rule and enabled
        if (
            enabled == self._make_domain_browser_rule
            and profile_enabled == self._make_domain_profile_rule
        ):
            return
        self._make_domain_browser_rule = enabled
        self._make_domain_profile_rule = profile_enabled
        self._domain_options_dirty = True
        self.persistenceOptionsChanged.emit()

    @Property(bool, notify=persistenceOptionsChanged)
    def makeDomainProfileRule(self) -> bool:
        return self._make_domain_profile_rule

    @makeDomainProfileRule.setter
    def makeDomainProfileRule(self, enabled: bool) -> None:
        effective_enabled = enabled and self._make_domain_browser_rule
        if effective_enabled == self._make_domain_profile_rule:
            return
        self._make_domain_profile_rule = effective_enabled
        self._domain_options_dirty = True
        self.persistenceOptionsChanged.emit()

    def _resolve_domain_scope(
        self, url: QUrl | None
    ) -> DomainRuleScope | None:
        if self._domain_resolver is None:
            return None
        return self._domain_resolver.scope_for_url(url)

    def _current_browser(self) -> Browser | None:
        if (browser := self._profile_model.current_browser) is not None:
            return browser
        browser_index = self._browser_selection.currentIndex()
        if not browser_index.isValid():
            return None
        return self._browser_model.browser_at(browser_index.row())

    def _current_profile(self) -> Profile | None:
        profile_index = self._profile_selection.currentIndex()
        if not profile_index.isValid():
            return None
        return self._profile_model.profile_at(profile_index.row())

    def _set_domain_options(
        self,
        browser_enabled: bool,
        profile_enabled: bool,
        *,
        dirty: bool,
    ) -> None:
        profile_enabled = profile_enabled and browser_enabled
        changed = (
            browser_enabled != self._make_domain_browser_rule
            or profile_enabled != self._make_domain_profile_rule
        )
        self._make_domain_browser_rule = browser_enabled
        self._make_domain_profile_rule = profile_enabled
        self._domain_options_dirty = dirty
        if changed:
            self.persistenceOptionsChanged.emit()

    def _restore_domain_options(self) -> None:
        if self._domain_options_dirty:
            return
        scope = self._domain_scope
        model = self._routing_rule_model
        browser = self._current_browser()
        if scope is None or model is None or browser is None:
            self._set_domain_options(False, False, dirty=False)
            return

        found = find_enabled_domain_rule(model.rules, scope.pattern)
        rule = None if found is None else found[1]
        browser_enabled = (
            rule is not None and rule.browser_id == browser.id
        )
        profile = self._current_profile()
        profile_enabled = (
            browser_enabled
            and profile is not None
            and profile_has_id(profile, rule.profile_id)
        )
        self._set_domain_options(
            browser_enabled, profile_enabled, dirty=False
        )

    def _routing_rules_changed(self) -> None:
        self._restore_domain_options()

    def _set_error(self, message: str) -> None:
        if message == self._error_message:
            return
        self._error_message = message
        self.errorMessageChanged.emit()

    def show_error(self, message: str) -> None:
        self._set_error(message)

    def add_warning(self, message: str) -> None:
        if not message:
            return
        existing = [item for item in self._warning_message.split("\n") if item]
        if message in existing:
            return
        existing.append(message)
        self._warning_message = "\n".join(existing)
        self.warningMessageChanged.emit()

    def request_browser_page(self) -> None:
        self.browserPageRequested.emit()

    def request_window_show(self) -> None:
        self.windowShowRequested.emit()

    @Slot(str, result=str)
    def updateUrl(self, value: str) -> str:
        candidate = normalize_url(value)
        try:
            validated_url = validate_url(candidate)
        except UrlValidationError as error:
            return str(error)

        if (
            candidate == self._raw_url
            and validated_url == self._validated_url
        ):
            return ""

        self._raw_url = candidate
        self._validated_url = validated_url
        self._domain_scope = self._resolve_domain_scope(validated_url)
        self._domain_options_dirty = False
        self._restore_domain_options()
        self._set_error("")
        self.urlChanged.emit()
        return ""

    @staticmethod
    def _select_row(
        selection: QItemSelectionModel,
        model: BrowserListModel | ProfileListModel,
        row: int,
    ) -> bool:
        index = model.index(row, 0)
        if not index.isValid():
            return False
        selection.setCurrentIndex(index, _SELECTION_FLAGS)
        return True

    def select_browser_row(self, row: int) -> bool:
        selected = self._select_row(
            self._browser_selection, self._browser_model, row
        )
        if selected:
            self._restore_domain_options()
        return selected

    @Slot(int, result=bool)
    def selectProfile(self, row: int) -> bool:
        selected = self._select_row(
            self._profile_selection, self._profile_model, row
        )
        if selected:
            self._restore_domain_options()
        return selected

    def select_route(
        self, route: tuple[Browser, Profile | None] | None
    ) -> bool:
        self._browser_selection.clear()
        self._profile_selection.clear()
        self.makeBrowserDefault = False
        self.makeProfileDefault = False
        self._set_domain_options(False, False, dirty=False)
        if route is None:
            return False

        browser, profile = route
        browser_row = next(
            (
                row
                for row in range(self._browser_model.rowCount())
                if (
                    candidate := self._browser_model.browser_at(row)
                ) is not None
                and candidate.id == browser.id
            ),
            None,
        )
        if (
            browser_row is None
            or not self._profile_model.choose_browser_id(browser.id)
        ):
            self._restore_domain_options()
            return False

        if profile is None and len(browser.profiles) > 1:
            self._restore_domain_options()
            return True

        profile_row = next(
            (
                row
                for row in range(self._profile_model.rowCount())
                if (
                    candidate := self._profile_model.profile_at(row)
                ) is not None
                and (
                    profile is None
                    or candidate.id == profile.id
                )
            ),
            None,
        )
        if profile_row is None or not self.selectProfile(profile_row):
            self._restore_domain_options()
            return False
        self.select_browser_row(browser_row)
        self._restore_domain_options()
        return False

    def synchronize_route_selection(
        self,
        route: tuple[Browser, Profile | None] | None,
        *,
        show_profile_choice: bool | None = None,
    ) -> None:
        show_profiles = self.select_route(route)
        self.routeSelectionRequested.emit(
            show_profiles
            if show_profile_choice is None
            else show_profile_choice
        )

    def _selected_items(self) -> tuple[Browser, Profile] | None:
        browser = self._profile_model.current_browser
        profile_index = self._profile_selection.currentIndex()
        if browser is None or not profile_index.isValid():
            return None
        profile = self._profile_model.profile_at(profile_index.row())
        return None if profile is None else (browser, profile)

    def _launch_browser(
        self, browser: Browser, profile: Profile | None
    ) -> bool:
        if self._validated_url is None:
            return False

        effective_profile = profile or default_profile()
        normalized_url = encoded_url(self._validated_url)
        try:
            request = build_launch_command(
                browser, effective_profile, normalized_url
            )
        except LaunchError as error:
            LOG.warning(
                "Could not prepare the launch command for %s: %s",
                browser.id,
                error,
            )
            self._set_error(_("Could not prepare the browser command."))
            return False

        LOG.info(
            "Opening %s link for host %s with browser %s and profile %s",
            self._validated_url.scheme(),
            self._validated_url.host(),
            browser.id,
            effective_profile.id,
        )
        error_message = self._launcher.launch(request)
        if error_message is not None:
            self._set_error(error_message)
            return False
        self._set_error("")
        return True

    def launch_route(
        self, browser: Browser, profile: Profile | None
    ) -> bool:
        return self._launch_browser(browser, profile)

    def launch_selected(self) -> bool:
        selected = self._selected_items()
        if selected is None:
            return False
        browser, profile = selected
        if self._preferences is not None:
            routing_rules = None
            if (
                self._domain_options_dirty
                and self._domain_scope is not None
                and self._routing_rule_model is not None
            ):
                updated_rules = reconcile_domain_rule(
                    self._routing_rule_model.rules,
                    self._domain_scope.pattern,
                    browser.id,
                    (
                        profile.id
                        if self._make_domain_profile_rule
                        else None
                    ),
                    enabled=self._make_domain_browser_rule,
                )
                if updated_rules != self._routing_rule_model.rules:
                    routing_rules = updated_rules

            preference_error = self._preferences.save_launch_preferences(
                browser.id,
                profile.id,
                save_browser=self._make_browser_default,
                save_profile=self._make_profile_default,
                routing_rules=routing_rules,
            )
            if preference_error is not None:
                self._set_error(preference_error)
                return False
            if routing_rules is not None:
                self._routing_rule_model.replace_rules(routing_rules)
            self._domain_options_dirty = False
            self._browser_model.record_saved_defaults(
                browser.id,
                profile.id,
                save_browser=self._make_browser_default,
                save_profile=self._make_profile_default,
            )
            self._profile_model.record_saved_defaults(
                browser.id,
                profile.id,
                save_browser=self._make_browser_default,
                save_profile=self._make_profile_default,
            )
        return self._launch_browser(browser, profile)

    @Slot()
    def openSelected(self) -> None:
        if self.launch_selected():
            self.quitRequested.emit()

    @Slot(int, result=bool)
    def chooseBrowser(self, row: int) -> bool:
        browser = self._browser_model.browser_at(row)
        if browser is None:
            return False
        previous_browser_id = self._profile_model.current_browser_id
        if not self._profile_model.choose_browser_id(browser.id):
            return False
        if self._profile_model.current_browser_id != previous_browser_id:
            self.makeProfileDefault = False
            self._domain_options_dirty = False
        self._profile_selection.clear()

        if self._browser_model.opens_profile_page(row):
            self._browser_selection.clear()
            self._restore_domain_options()
            return True

        profile_row = self._profile_model.saved_or_only_profile_row()
        if profile_row is None or not self.selectProfile(profile_row):
            self._restore_domain_options()
            return False
        self.select_browser_row(row)
        self._restore_domain_options()
        return False

    @Slot(int, int, result=bool)
    def moveBrowser(self, row: int, destination: int) -> bool:
        if self._preferences is None:
            return False
        if row == destination:
            return True
        browser_order = self._browser_model.browser_order_after_move(
            row, destination
        )
        if browser_order is None:
            return False
        error = self._preferences.save_browser_order(browser_order)
        if error is not None:
            self._set_error(error)
            return False
        if not self._browser_model.move_browser(row, destination):
            return False
        self._set_error("")
        return True

    @Slot(int)
    def openBrowser(self, row: int) -> None:
        if (
            self.chooseBrowser(row)
            or not self._browser_selection.hasSelection()
        ):
            return
        self.openSelected()

    @Slot(int)
    def activateProfile(self, row: int) -> None:
        current = self._profile_selection.currentIndex()
        if current.isValid() and current.row() == row:
            self.openSelected()
        else:
            self.selectProfile(row)

    @Slot()
    def clearDefaultBrowser(self) -> None:
        if self._preferences is None:
            return
        error = self._preferences.clear_default_browser()
        if error is not None:
            self._set_error(error)
            return
        self._browser_model.clear_saved_default_browser()
        self._profile_model.clear_saved_default_browser()
        self._make_browser_default = False
        self._set_error("")
        self.persistenceOptionsChanged.emit()

    @Slot()
    def clearDefaultProfile(self) -> None:
        if self._preferences is None:
            return
        browser_id = self._profile_model.current_browser_id
        if browser_id is None:
            return
        error = self._preferences.clear_default_profile(browser_id)
        if error is not None:
            self._set_error(error)
            return
        self._browser_model.clear_saved_default_profile(browser_id)
        self._profile_model.clear_saved_default_profile()
        self._make_profile_default = False
        self._set_error("")
        self.persistenceOptionsChanged.emit()

    @Slot()
    def clearAllDefaults(self) -> None:
        if self._preferences is None:
            return
        error = self._preferences.clear_all_defaults()
        if error is not None:
            self._set_error(error)
            return
        self._browser_model.clear_all_saved_defaults()
        self._profile_model.clear_all_saved_defaults()
        self._make_browser_default = False
        self._make_profile_default = False
        self._set_error("")
        self.persistenceOptionsChanged.emit()

    @Slot()
    def cancel(self) -> None:
        self.quitRequested.emit()
