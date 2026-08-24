from __future__ import annotations

import argparse
import ctypes
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from KGuiAddons import KModifierKeyInfo
from PySide6.QtCore import (
    QCoreApplication,
    QItemSelectionModel,
    QObject,
    Qt,
    QTemporaryDir,
    QTimer,
    QUrl,
)
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from shiboken6 import getCppPointer, wrapInstance

from kruiser.browsers import reconcile_browser_order
from kruiser.constants import (
    APP_ICON_NAME,
    APP_ID,
    APP_NAME,
    TRANSLATION_DOMAIN,
    VERSION,
)
from kruiser.controller import Controller
from kruiser.discovery import BrowserDiscoveryThread
from kruiser.domain import (
    Browser,
    InstallationKind,
    LaunchRequest,
    Profile,
    ProviderType,
    last_used_profile,
    profile_has_id,
)
from kruiser.i18n import _
from kruiser.launcher import ProcessLauncher
from kruiser.models import (
    BrowserListModel,
    ProfileListModel,
    RoutingRuleListModel,
)
from kruiser.modifier_state import read_startup_override
from kruiser.preferences import Preferences
from kruiser.routing import (
    ProfileSelection,
    RoutingRule,
    find_matching_rule_definition,
)
from kruiser.validation import (
    UrlValidationError,
    encoded_url,
    normalize_url,
    validate_url,
)

_DEMO_URL = "https://invent.kde.org/"
_DEMO_ENVIRONMENT_VARIABLE = "KRUISER_DEMO"
_LICENSE_FILE_NAME = "LICENSE"
_I18N_HELPER_ENVIRONMENT_VARIABLE = "KRUISER_I18N_HELPER"


def _load_i18n_helper() -> ctypes.CDLL:
    configured_path = os.environ.get(
        _I18N_HELPER_ENVIRONMENT_VARIABLE, ""
    )
    candidates = [
        Path(configured_path) if configured_path else None,
        Path(__file__).with_name("_kruiser_i18n.so"),
        Path(__file__).resolve().parents[2]
        / "build"
        / "bin"
        / "_kruiser_i18n.so",
    ]
    for candidate in candidates:
        if candidate is None or not candidate.is_file():
            continue
        return ctypes.CDLL(str(candidate))
    raise RuntimeError(
        "Could not find the Kruiser KI18n helper. Build Kruiser with CMake "
        "before running it."
    )


def _set_translation_domain(i18n_helper: ctypes.CDLL) -> None:
    setter = i18n_helper.kruiser_set_translation_domain
    setter.argtypes = [ctypes.c_char_p]
    setter.restype = None
    setter(TRANSLATION_DOMAIN.encode())


def _setup_localized_context(
    i18n_helper: ctypes.CDLL,
    engine: QQmlApplicationEngine,
) -> QObject:
    setup = i18n_helper.kruiser_setup_localized_context
    setup.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    setup.restype = ctypes.c_void_p
    context_pointer = setup(
        getCppPointer(engine)[0],
        TRANSLATION_DOMAIN.encode(),
    )
    if not context_pointer:
        raise RuntimeError("Could not create the KI18n QML context.")
    return wrapInstance(context_pointer, QObject)


class _DemoLauncher:
    def launch(self, request: LaunchRequest) -> str | None:
        del request
        return None


def _demo_browser(
    browser_id: str,
    name: str,
    icon_name: str,
    provider_type: ProviderType,
    profile_names: tuple[str, ...],
    installation_kind: InstallationKind = "native",
) -> Browser:
    profiles = tuple(
        Profile(
            id=f"profile-{index}",
            display_name=profile_name,
            directory_name=(
                profile_name if provider_type == "chromium" else None
            ),
            absolute_path=None,
            is_last_used=index == 0,
        )
        for index, profile_name in enumerate(profile_names)
    )
    return Browser(
        id=browser_id,
        display_name=name,
        icon_name=icon_name,
        provider_type=provider_type,
        command_prefix=(browser_id,),
        profiles=profiles,
        installation_kind=installation_kind,
        supports_internal_default_profile=provider_type == "firefox",
    )


def demo_browsers() -> tuple[Browser, ...]:
    return tuple(
        _demo_browser(
            f"browser-{browser_number}",
            _("Browser {number}").format(number=browser_number),
            "internet-web-browser",
            "chromium",
            tuple(
                _("Profile {number}").format(number=profile_number)
                for profile_number in range(1, browser_number + 1)
            ),
            (
                "snap"
                if browser_number % 7 == 0
                else "flatpak"
                if browser_number % 5 == 0
                else "native"
            ),
        )
        for browser_number in range(1, 26)
    )


def _seed_demo_defaults(
    preferences: Preferences, browsers: tuple[Browser, ...]
) -> None:
    flatpak_browser = browsers[4]
    preferences.save_defaults(
        flatpak_browser.id,
        flatpak_browser.profiles[1].id,
        save_browser=True,
        save_profile=True,
    )
    snap_browser = browsers[6]
    preferences.save_defaults(
        snap_browser.id,
        snap_browser.profiles[2].id,
        save_browser=False,
        save_profile=True,
    )
    demo_patterns = (
        "invent.kde.org*",
        "github.com/*",
        "gitlab.com/*",
        "codeberg.org/*",
        "bugs.kde.org/*",
        "discuss.kde.org/*",
        "planet.kde.org/*",
        "apps.kde.org/*",
        "develop.kde.org/*",
        "community.kde.org/*",
        "userbase.kde.org/*",
        "techbase.kde.org/*",
        "store.kde.org/*",
        "flathub.org/*",
        "invent.kde.org/teams/*",
    )
    preferences.save_routing_rules(
        tuple(
            RoutingRule(
                pattern=pattern,
                browser_id=browsers[index].id,
                profile_id=(
                    browsers[index].profiles[0].id
                    if index % 2 == 0
                    else None
                ),
                enabled=True,
            )
            for index, pattern in enumerate(demo_patterns)
        )
    )


def _license_text() -> str:
    candidates: list[Path] = []
    try:
        package_distribution = distribution("kruiser")
    except PackageNotFoundError:
        pass
    else:
        for package_path in package_distribution.files or ():
            if package_path.name == _LICENSE_FILE_NAME:
                candidates.append(
                    Path(package_distribution.locate_file(package_path))
                )

    candidates.append(
        Path(__file__).resolve().parents[2]
        / _LICENSE_FILE_NAME
    )
    for candidate in dict.fromkeys(candidates):
        try:
            return candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue

    return (
        "GNU General Public License, version 3 only\n"
        "https://www.gnu.org/licenses/gpl-3.0.html"
    )


def _demo_mode_enabled(
    environment: Mapping[str, str] | None = None,
) -> bool:
    values = os.environ if environment is None else environment
    return values.get(_DEMO_ENVIRONMENT_VARIABLE, "").strip() == "1"


def _effective_startup_url(
    command_line_url: str | None, *, demo_mode: bool
) -> str:
    return _DEMO_URL if demo_mode else (command_line_url or "")


def _about_data() -> dict[str, object]:
    return {
        "displayName": APP_NAME,
        "productName": "kruiser",
        "componentName": APP_ID,
        "shortDescription": _(
            "A KDE-native browser and profile chooser that handles "
            "requests to open URLs"
        ),
        "homepage": "https://github.com/marcotuliomatos/kruiser",
        "bugAddress": "https://github.com/marcotuliomatos/kruiser/issues",
        "version": VERSION,
        "otherText": "",
        "authors": [
            {
                "name": "Marco Matos",
                "task": _("Development"),
                "emailAddress": "pessoal@marcomatos.com.br",
                "webAddress": "",
                "ocsUsername": "",
            }
        ],
        "credits": [],
        "translators": [],
        "licenses": [
            {
                "name": "GPL-3.0-only",
                "text": _license_text(),
                "spdx": "GPL-3.0-only",
            }
        ],
        "copyrightStatement": "© 2026 Kruiser contributors",
        "desktopFileName": APP_ID,
        "components": [],
        "programLogo": APP_ICON_NAME,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kruiser",
        description=_(
            "Choose which browser profile opens an HTTP or HTTPS link."
        ),
    )
    parser.add_argument(
        "url",
        nargs="?",
        help=_("URL to open; HTTPS is assumed when the scheme is omitted"),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {VERSION}"
    )
    parser.add_argument(
        "--choose",
        action="store_true",
        help=_("always show the browser choice"),
    )
    return parser


def _validated_or_error(raw_url: str) -> tuple[QUrl | None, str]:
    try:
        return validate_url(raw_url), ""
    except UrlValidationError as error:
        return None, str(error)


def _default_route(
    browsers: tuple[Browser, ...],
    preferences: Preferences | None,
) -> tuple[Browser, Profile | None] | None:
    browser: Browser | None = None
    if preferences is not None:
        default_browser_id = preferences.default_browser_id()
        browser = next(
            (
                candidate
                for candidate in browsers
                if candidate.id == default_browser_id
            ),
            None,
        )

    if browser is None:
        if len(browsers) != 1:
            return None
        browser = browsers[0]

    if len(browser.profiles) == 1:
        return browser, browser.profiles[0]

    default_profile_id = (
        None
        if preferences is None
        else preferences.default_profile_id(browser.id)
    )
    profile = next(
        (
            candidate
            for candidate in browser.profiles
            if profile_has_id(candidate, default_profile_id)
        ),
        None,
    )
    return browser, profile


@dataclass(frozen=True, slots=True)
class _RouteDecision:
    route: tuple[Browser, Profile | None] | None
    show_profiles: bool
    rule_row: int = -1


def _saved_profile(
    browser: Browser, preferences: Preferences | None
) -> Profile | None:
    if preferences is None:
        return None
    profile_id = preferences.default_profile_id(browser.id)
    return next(
        (
            profile
            for profile in browser.profiles
            if profile_has_id(profile, profile_id)
        ),
        None,
    )


def _route_decision(
    browsers: tuple[Browser, ...],
    rules: tuple[RoutingRule, ...],
    url: str,
    preferences: Preferences | None,
) -> _RouteDecision:
    start_row = 0
    while url and (
        match := find_matching_rule_definition(
            rules, url, start_row=start_row
        )
    ) is not None:
        row, rule = match
        start_row = row + 1
        browser = next(
            (
                candidate
                for candidate in browsers
                if candidate.id == rule.browser_id
            ),
            None,
        )
        if browser is None:
            continue

        if rule.profile_id is not None:
            profile = next(
                (
                    candidate
                    for candidate in browser.profiles
                    if profile_has_id(candidate, rule.profile_id)
                ),
                None,
            )
            if profile is None:
                continue
            return _RouteDecision((browser, profile), False, row)

        if rule.profile_selection is ProfileSelection.ALWAYS_ASK:
            return _RouteDecision((browser, None), True, row)

        if rule.profile_selection is ProfileSelection.ASK_IF_MULTIPLE:
            if len(browser.profiles) == 1:
                return _RouteDecision(
                    (browser, browser.profiles[0]), False, row
                )
            return _RouteDecision((browser, None), True, row)

        if rule.profile_selection is ProfileSelection.LAST_USED:
            if (profile := last_used_profile(browser)) is None:
                continue
            return _RouteDecision((browser, profile), False, row)

        if rule.profile_selection is ProfileSelection.INTERNAL_DEFAULT:
            if not browser.supports_internal_default_profile:
                continue
            return _RouteDecision((browser, None), False, row)

        profile = _saved_profile(browser, preferences)
        if profile is None and len(browser.profiles) == 1:
            profile = browser.profiles[0]
        return _RouteDecision((browser, profile), profile is None, row)

    route = _default_route(browsers, preferences)
    return _RouteDecision(
        route,
        route is not None and route[1] is None,
    )


def _restore_default_options(
    route: tuple[Browser, Profile | None] | None,
    controller: Controller,
    preferences: Preferences | None,
) -> None:
    if route is None or preferences is None:
        return
    browser, profile = route
    controller.makeBrowserDefault = (
        preferences.default_browser_id() == browser.id
    )
    controller.makeProfileDefault = (
        profile is not None
        and profile_has_id(
            profile, preferences.default_profile_id(browser.id)
        )
    )


def _align_matching_rule(
    model: RoutingRuleListModel, rule_row: int
) -> None:
    while (
        (matching := model.matching_rule) is not None
        and matching[0] != rule_row
    ):
        model.skip_matching_rule(matching[0])


def _synchronize_decision(
    decision: _RouteDecision,
    controller: Controller,
    routing_rule_model: RoutingRuleListModel,
    preferences: Preferences | None,
) -> None:
    _align_matching_rule(routing_rule_model, decision.rule_row)
    controller.synchronize_route_selection(
        decision.route,
        show_profile_choice=decision.show_profiles,
    )
    if decision.rule_row < 0:
        _restore_default_options(
            decision.route, controller, preferences
        )


def _startup_override_requested(
    application: QGuiApplication,
    startup_override: bool | None,
    modifier_info: KModifierKeyInfo,
) -> bool:
    if startup_override is not None:
        return startup_override
    return read_startup_override(application, modifier_info)


def _watch_profile_choice_override(
    modifier_info: KModifierKeyInfo,
    browser_model: BrowserListModel,
) -> None:
    def modifier_changed(key: Qt.Key, pressed: bool) -> None:
        if key == Qt.Key.Key_AltGr:
            browser_model.set_force_profile_choice(pressed)

    modifier_info.keyPressed.connect(modifier_changed)


def run(
    argv: Sequence[str] | None = None,
    *,
    application: QGuiApplication | None = None,
    startup_override: bool | None = None,
) -> int:
    parser = build_argument_parser()
    arguments = parser.parse_args(argv)
    demo_mode = _demo_mode_enabled()

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    if application is None:
        application = QGuiApplication([sys.argv[0]])
    QCoreApplication.setOrganizationName("marcotuliomatos")
    QCoreApplication.setOrganizationDomain("marcotuliomatos.github.io")
    QCoreApplication.setApplicationName("kruiser")
    QCoreApplication.setApplicationVersion(VERSION)
    QGuiApplication.setDesktopFileName(APP_ID)
    QGuiApplication.setWindowIcon(QIcon.fromTheme(APP_ICON_NAME))
    i18n_helper = _load_i18n_helper()
    _set_translation_domain(i18n_helper)

    supplied_url = _effective_startup_url(arguments.url, demo_mode=demo_mode)
    raw_url = normalize_url(supplied_url)
    if raw_url:
        validated_url, validation_error = _validated_or_error(raw_url)
    else:
        validated_url, validation_error = None, ""

    launcher: ProcessLauncher | _DemoLauncher
    if demo_mode:
        launcher = _DemoLauncher()
        demo_config = QTemporaryDir()
        preferences = (
            Preferences(Path(demo_config.path()) / "kruiser.conf")
            if demo_config.isValid()
            else None
        )
        discovered_browsers = demo_browsers()
        if preferences is not None:
            _seed_demo_defaults(preferences, discovered_browsers)
    else:
        launcher = ProcessLauncher()
        preferences = Preferences()
        discovered_browsers = ()

    routing_rules = () if preferences is None else preferences.routing_rules()
    automatic_routing_enabled = (
        not arguments.choose
        and not demo_mode
        and validated_url is not None
    )
    normalized_url = (
        "" if validated_url is None else encoded_url(validated_url)
    )

    browser_model = BrowserListModel((), loading=True)
    profile_model = ProfileListModel(())
    routing_rule_model = RoutingRuleListModel(
        (),
        routing_rules,
        preferences,
        current_url=normalized_url,
        automatic_routing_enabled=automatic_routing_enabled,
    )
    browser_selection = QItemSelectionModel(browser_model)
    profile_selection = QItemSelectionModel(profile_model)
    controller = Controller(
        validated_url,
        raw_url,
        browser_model,
        profile_model,
        browser_selection,
        profile_selection,
        launcher,
        preferences,
        initial_error=validation_error,
        initial_warning=(
            "" if preferences is None else preferences.read_error
        ),
    )
    routing_rule_model.setParent(controller)

    modifier_info = KModifierKeyInfo(application)
    if _startup_override_requested(
        application, startup_override, modifier_info
    ):
        browser_model.set_force_profile_choice(True)
        routing_rule_model.set_automatic_routing_enabled(False)
    _watch_profile_choice_override(modifier_info, browser_model)

    browsers: tuple[Browser, ...] = ()
    synchronizing_selection = False

    def current_decision() -> _RouteDecision:
        return _route_decision(
            browsers,
            routing_rule_model.rules,
            routing_rule_model.current_url,
            preferences,
        )

    def synchronize_resolved_selection() -> None:
        nonlocal synchronizing_selection
        if (
            synchronizing_selection
            or browser_model.loading
            or not routing_rule_model.automaticRoutingEnabled
        ):
            return
        synchronizing_selection = True
        try:
            _synchronize_decision(
                current_decision(),
                controller,
                routing_rule_model,
                preferences,
            )
        finally:
            synchronizing_selection = False

    def update_current_url() -> None:
        if routing_rule_model.setCurrentUrl(controller.normalized_url):
            synchronize_resolved_selection()

    controller.urlChanged.connect(update_current_url)
    routing_rule_model.matchingRuleChanged.connect(
        synchronize_resolved_selection
    )

    engine = QQmlApplicationEngine()
    i18n_context = _setup_localized_context(i18n_helper, engine)
    engine.setInitialProperties(
        {
            "controller": controller,
            "browserModel": browser_model,
            "profileModel": profile_model,
            "routingRuleModel": routing_rule_model,
            "browserSelection": browser_selection,
            "profileSelection": profile_selection,
            "translations": i18n_context,
            "aboutData": _about_data(),
        }
    )
    qml_path = Path(__file__).parent / "qml/Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        return 1

    discovery_thread: BrowserDiscoveryThread | None = None
    quit_requested = False
    application.setQuitOnLastWindowClosed(False)

    def finish_quit() -> None:
        if discovery_thread is not None and discovery_thread.isRunning():
            return
        application.setQuitOnLastWindowClosed(True)
        QCoreApplication.quit()

    def request_quit() -> None:
        nonlocal quit_requested
        quit_requested = True
        if discovery_thread is not None and discovery_thread.isRunning():
            for window in application.allWindows():
                window.hide()
            return
        finish_quit()

    application.lastWindowClosed.connect(request_quit)
    controller.quitRequested.connect(request_quit)

    def complete_discovery(
        found_browsers: tuple[Browser, ...],
        warnings: tuple[str, ...],
    ) -> None:
        nonlocal browsers
        if quit_requested:
            finish_quit()
            return

        saved_order = () if preferences is None else preferences.browser_order()
        browsers = reconcile_browser_order(found_browsers, saved_order)
        if preferences is not None:
            effective_order = tuple(browser.id for browser in browsers)
            if effective_order != saved_order and (
                error := preferences.save_browser_order(effective_order)
            ):
                controller.add_warning(error)

        default_browser_id = (
            None if preferences is None else preferences.default_browser_id()
        )
        default_profile_ids = (
            {}
            if preferences is None
            else {
                browser.id: profile_id
                for browser in browsers
                if (
                    profile_id := preferences.default_profile_id(browser.id)
                )
                is not None
            }
        )
        browser_model.set_saved_defaults(
            default_browser_id, default_profile_ids
        )
        profile_model.set_saved_defaults(
            default_browser_id, default_profile_ids
        )
        browser_model.set_browsers(browsers)
        profile_model.set_browsers(browsers)
        routing_rule_model.set_browsers(browsers)
        for warning in warnings:
            controller.add_warning(warning)
        if preferences is not None:
            if preferences.read_error:
                controller.add_warning(preferences.read_error)
            QTimer.singleShot(
                0,
                lambda: preferences.refresh_fast_startup_state(browsers),
            )
        browser_model.set_loading(False)

        if not routing_rule_model.automaticRoutingEnabled:
            return
        decision = current_decision()
        if (
            decision.route is not None
            and not decision.show_profiles
        ):
            controller.select_route(decision.route)
            browser, profile = decision.route
            if controller.launch_route(browser, profile):
                request_quit()
                return
        _synchronize_decision(
            decision,
            controller,
            routing_rule_model,
            preferences,
        )

    def discovery_finished() -> None:
        if discovery_thread is None:
            return
        result = discovery_thread.result
        if result is None:
            result = (
                (),
                (_("Could not discover compatible browsers."),),
            )
        complete_discovery(*result)
        if quit_requested:
            finish_quit()

    if demo_mode:
        QTimer.singleShot(
            0, lambda: complete_discovery(discovered_browsers, ())
        )
    else:
        discovery_thread = BrowserDiscoveryThread(application)
        discovery_thread.finished.connect(discovery_finished)
        QTimer.singleShot(0, discovery_thread.start)

    application_exit_code = application.exec()
    application.setQuitOnLastWindowClosed(True)
    if application_exit_code:
        return application_exit_code
    return 0 if controller.isUrlValid else 2


def main(
    application: QGuiApplication | None = None,
    startup_override: bool | None = None,
) -> None:
    raise SystemExit(
        run(
            application=application,
            startup_override=startup_override,
        )
    )
