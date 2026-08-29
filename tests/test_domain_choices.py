from __future__ import annotations

import unittest
from unittest.mock import Mock

from PySide6.QtCore import QItemSelectionModel

from kruiser.controller import Controller
from kruiser.domain import Browser, Profile
from kruiser.domains import DomainRuleScope
from kruiser.models import (
    BrowserListModel,
    ProfileListModel,
    RoutingRuleListModel,
)
from kruiser.routing import RoutingRule
from kruiser.validation import validate_url


class _Resolver:
    def scope_for_url(self, _url):
        return DomainRuleScope("example.com", "*.example.com/*")


class DomainChoiceTests(unittest.TestCase):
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
            id="browser.desktop",
            display_name="Browser",
            icon_name="browser",
            provider_type="chromium",
            command_prefix=("browser",),
            profiles=(self.personal, self.work),
        )

    def controller(self, rules=()):
        preferences = Mock()
        preferences.save_launch_preferences.return_value = None
        launcher = Mock()
        launcher.launch.return_value = None
        browser_model = BrowserListModel((self.browser,))
        profile_model = ProfileListModel((self.browser,))
        routing_model = RoutingRuleListModel(
            (self.browser,), rules, preferences
        )
        controller = Controller(
            validate_url("https://shop.example.com/item"),
            "https://shop.example.com/item",
            browser_model,
            profile_model,
            QItemSelectionModel(browser_model),
            QItemSelectionModel(profile_model),
            launcher,
            preferences,
            routing_rule_model=routing_model,
            domain_resolver=_Resolver(),
        )
        return controller, preferences, launcher, routing_model

    def test_existing_profile_rule_checks_both_options(self) -> None:
        controller, _preferences, _launcher, _model = self.controller(
            (
                RoutingRule(
                    "*.example.com/*",
                    self.browser.id,
                    profile_id=self.work.id,
                ),
            )
        )

        controller.select_route((self.browser, self.work))

        self.assertTrue(controller.makeDomainBrowserRule)
        self.assertTrue(controller.makeDomainProfileRule)

    def test_browser_option_controls_profile_option(self) -> None:
        controller, _preferences, _launcher, _model = self.controller()
        controller.select_route((self.browser, self.work))

        controller.makeDomainBrowserRule = True
        controller.makeDomainProfileRule = True
        controller.makeDomainBrowserRule = False

        self.assertFalse(controller.makeDomainBrowserRule)
        self.assertFalse(controller.makeDomainProfileRule)
        controller.makeDomainProfileRule = True
        self.assertFalse(controller.makeDomainProfileRule)

    def test_selected_profile_rule_is_saved_before_launch(self) -> None:
        controller, preferences, launcher, routing_model = self.controller()
        controller.select_route((self.browser, self.work))
        controller.makeDomainBrowserRule = True
        controller.makeDomainProfileRule = True

        self.assertTrue(controller.launch_selected())

        preferences.save_launch_preferences.assert_called_once_with(
            self.browser.id,
            self.work.id,
            save_browser=False,
            save_profile=False,
            routing_rules=(
                RoutingRule(
                    "*.example.com/*",
                    self.browser.id,
                    profile_id=self.work.id,
                ),
            ),
        )
        self.assertEqual(
            routing_model.rules,
            (
                RoutingRule(
                    "*.example.com/*",
                    self.browser.id,
                    profile_id=self.work.id,
                ),
            ),
        )
        launcher.launch.assert_called_once()

    def test_save_failure_does_not_launch_or_update_model(self) -> None:
        controller, preferences, launcher, routing_model = self.controller()
        controller.select_route((self.browser, self.work))
        controller.makeDomainBrowserRule = True
        preferences.save_launch_preferences.return_value = "save failed"

        self.assertFalse(controller.launch_selected())

        self.assertEqual(routing_model.rules, ())
        self.assertEqual(controller.errorMessage, "save failed")
        launcher.launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
