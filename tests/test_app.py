from __future__ import annotations

import contextlib
import io
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, call, patch

from PySide6.QtCore import Qt

from kruiser.app import (
    _demo_mode_enabled,
    _effective_startup_url,
    _route_decision,
    _startup_override_requested,
    _watch_profile_choice_override,
    build_argument_parser,
)
from kruiser.controller import Controller
from kruiser.domain import Browser, Profile
from kruiser.routing import ProfileSelection, RoutingRule


class StartupOverrideTests(TestCase):
    def test_precomputed_result_is_not_read_again(self) -> None:
        for precomputed in (False, True):
            with (
                self.subTest(precomputed=precomputed),
                patch("kruiser.app.read_startup_override") as read_override,
            ):
                result = _startup_override_requested(
                    Mock(), precomputed, Mock()
                )

            self.assertIs(result, precomputed)
            read_override.assert_not_called()

    def test_missing_result_is_read_once(self) -> None:
        application = Mock()
        modifier_info = Mock()
        with patch(
            "kruiser.app.read_startup_override",
            return_value=True,
        ) as read_override:
            result = _startup_override_requested(
                application, None, modifier_info
            )

        self.assertTrue(result)
        read_override.assert_called_once_with(application, modifier_info)

    def test_altgr_updates_profile_choice_while_held(self) -> None:
        modifier_info = Mock()
        browser_model = Mock()
        _watch_profile_choice_override(modifier_info, browser_model)
        modifier_changed = modifier_info.keyPressed.connect.call_args.args[0]

        modifier_changed(Qt.Key.Key_Control, True)
        browser_model.set_force_profile_choice.assert_not_called()

        modifier_changed(Qt.Key.Key_AltGr, True)
        modifier_changed(Qt.Key.Key_AltGr, False)

        self.assertEqual(
            browser_model.set_force_profile_choice.call_args_list,
            [call(True), call(False)],
        )


class DemoModeTests(TestCase):
    def test_enabled_only_by_one_value(self) -> None:
        for value in ("1", " 1 "):
            with self.subTest(value=value):
                self.assertTrue(_demo_mode_enabled({"KRUISER_DEMO": value}))

        for value in ("", "0", "true", "TRUE", "yes", "false"):
            with self.subTest(value=value):
                self.assertFalse(_demo_mode_enabled({"KRUISER_DEMO": value}))

    def test_demo_command_line_option_no_longer_exists(self) -> None:
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            build_argument_parser().parse_args(["--demo"])

    def test_demo_mode_ignores_a_url(self) -> None:
        self.assertEqual(
            _effective_startup_url("example.com", demo_mode=True),
            "https://invent.kde.org/",
        )

    def test_demo_mode_ignores_an_invalid_url(self) -> None:
        self.assertEqual(
            _effective_startup_url("not a URL", demo_mode=True),
            "https://invent.kde.org/",
        )

    def test_normal_mode_preserves_the_command_line_url(self) -> None:
        self.assertEqual(
            _effective_startup_url("example.com", demo_mode=False),
            "example.com",
        )
        self.assertEqual(
            _effective_startup_url(None, demo_mode=False),
            "",
        )


class MatchingRouteTests(TestCase):
    def setUp(self) -> None:
        self.personal = Profile(
            id="Default",
            display_name="Personal",
            directory_name="Default",
        )
        self.work = Profile(
            id="Profile 1",
            display_name="Work",
            directory_name="Profile 1",
        )
        self.browser = Browser(
            id="chromium",
            display_name="Chromium",
            icon_name="chromium",
            provider_type="chromium",
            command_prefix=("chromium",),
            profiles=(self.personal, self.work),
        )
        self.preferences = Mock()
        self.preferences.default_browser_id.return_value = self.browser.id
        self.preferences.default_profile_id.return_value = self.personal.id

    def decision(self, rule: RoutingRule):
        return _route_decision(
            (self.browser,),
            (rule,),
            "https://example.com/path",
            self.preferences,
        )

    def test_specific_profile_is_selected(self) -> None:
        decision = self.decision(
            RoutingRule(
                "example.com/*",
                self.browser.id,
                profile_id=self.work.id,
            )
        )

        self.assertEqual(decision.route, (self.browser, self.work))
        self.assertFalse(decision.show_profiles)

    def test_internal_browser_default_is_delegated_to_browser(self) -> None:
        browser = replace(
            self.browser,
            provider_type="firefox",
            supports_internal_default_profile=True,
        )
        decision = _route_decision(
            (browser,),
            (
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_selection=ProfileSelection.INTERNAL_DEFAULT,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (browser, None))
        self.assertFalse(decision.show_profiles)
        self.assertEqual(decision.rule_row, 0)

    def test_unsupported_internal_default_falls_through(self) -> None:
        decision = _route_decision(
            (self.browser,),
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.INTERNAL_DEFAULT,
                ),
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_id=self.work.id,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (self.browser, self.work))
        self.assertEqual(decision.rule_row, 1)

    def test_kruiser_default_profile_is_selected(self) -> None:
        decision = self.decision(
            RoutingRule("example.com/*", self.browser.id)
        )

        self.assertEqual(decision.route, (self.browser, self.personal))
        self.assertFalse(decision.show_profiles)

    def test_missing_kruiser_default_shows_profiles(self) -> None:
        self.preferences.default_profile_id.return_value = "missing"

        decision = self.decision(
            RoutingRule("example.com/*", self.browser.id)
        )

        self.assertEqual(decision.route, (self.browser, None))
        self.assertTrue(decision.show_profiles)

    def test_last_used_profile_is_selected(self) -> None:
        browser = replace(
            self.browser,
            profiles=(self.personal, replace(self.work, is_last_used=True)),
        )

        decision = _route_decision(
            (browser,),
            (
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_selection=ProfileSelection.LAST_USED,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (browser, browser.profiles[1]))
        self.assertFalse(decision.show_profiles)

    def test_ambiguous_last_used_profile_falls_through(self) -> None:
        browser = replace(
            self.browser,
            profiles=(
                replace(self.personal, is_last_used=True),
                replace(self.work, is_last_used=True),
            ),
        )

        decision = _route_decision(
            (browser,),
            (
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_selection=ProfileSelection.LAST_USED,
                ),
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_id=self.work.id,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (browser, browser.profiles[1]))
        self.assertEqual(decision.rule_row, 1)

    def test_always_ask_shows_one_profile(self) -> None:
        browser = Browser(
            id=self.browser.id,
            display_name=self.browser.display_name,
            icon_name=self.browser.icon_name,
            provider_type=self.browser.provider_type,
            command_prefix=self.browser.command_prefix,
            profiles=(self.personal,),
        )

        decision = _route_decision(
            (browser,),
            (
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_selection=ProfileSelection.ALWAYS_ASK,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (browser, None))
        self.assertTrue(decision.show_profiles)

    def test_conditional_ask_launches_one_profile(self) -> None:
        browser = Browser(
            id=self.browser.id,
            display_name=self.browser.display_name,
            icon_name=self.browser.icon_name,
            provider_type=self.browser.provider_type,
            command_prefix=self.browser.command_prefix,
            profiles=(self.personal,),
        )

        decision = _route_decision(
            (browser,),
            (
                RoutingRule(
                    "example.com/*",
                    browser.id,
                    profile_selection=ProfileSelection.ASK_IF_MULTIPLE,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (browser, self.personal))
        self.assertFalse(decision.show_profiles)

    def test_conditional_ask_shows_multiple_profiles(self) -> None:
        decision = self.decision(
            RoutingRule(
                "example.com/*",
                self.browser.id,
                profile_selection=ProfileSelection.ASK_IF_MULTIPLE,
            )
        )

        self.assertEqual(decision.route, (self.browser, None))
        self.assertTrue(decision.show_profiles)

    def test_invalid_rule_falls_through_to_next_match(self) -> None:
        decision = _route_decision(
            (self.browser,),
            (
                RoutingRule("example.com/*", "missing.desktop"),
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_id=self.work.id,
                ),
            ),
            "https://example.com/path",
            self.preferences,
        )

        self.assertEqual(decision.route, (self.browser, self.work))
        self.assertEqual(decision.rule_row, 1)

    def test_dynamic_always_ask_forces_profile_choice(self) -> None:
        controller = Mock()
        controller.select_route.return_value = False

        Controller.synchronize_route_selection(
            controller,
            (self.browser, self.personal),
            show_profile_choice=True,
        )

        controller.routeSelectionRequested.emit.assert_called_once_with(True)

    def test_dynamic_conditional_ask_can_hide_profile_choice(self) -> None:
        controller = Mock()
        controller.select_route.return_value = True

        Controller.synchronize_route_selection(
            controller,
            (self.browser, None),
            show_profile_choice=False,
        )

        controller.routeSelectionRequested.emit.assert_called_once_with(False)


if __name__ == "__main__":
    import unittest

    unittest.main()
