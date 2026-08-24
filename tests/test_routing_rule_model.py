from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from kruiser.domain import Browser, Profile
from kruiser.models.routing_rule_model import RoutingRuleListModel
from kruiser.preferences import Preferences
from kruiser.routing import ProfileSelection


class RoutingRuleBrowserOptionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.last_used = Profile(
            id="Profile 1",
            display_name="Work",
            directory_name="Profile 1",
            is_last_used=True,
        )
        self.firefox = Browser(
            id="firefox.desktop",
            display_name="Firefox",
            icon_name="firefox",
            provider_type="firefox",
            command_prefix=("firefox",),
            profiles=(self.last_used,),
            supports_internal_default_profile=True,
        )
        self.chromium = replace(
            self.firefox,
            id="chromium.desktop",
            display_name="Chromium",
            provider_type="chromium",
            command_prefix=("chromium",),
            supports_internal_default_profile=False,
        )

    def test_options_expose_only_available_browser_policies(self) -> None:
        options = RoutingRuleListModel._make_browser_options(
            (self.firefox, self.chromium)
        )

        self.assertTrue(options[0]["supportsInternalDefaultProfile"])
        self.assertTrue(options[0]["hasLastUsedProfile"])
        self.assertFalse(options[1]["supportsInternalDefaultProfile"])
        self.assertTrue(options[1]["hasLastUsedProfile"])

    def test_ambiguous_last_used_profile_is_not_available(self) -> None:
        browser = replace(
            self.chromium,
            profiles=(self.last_used, replace(self.last_used, id="Profile 2")),
        )

        options = RoutingRuleListModel._make_browser_options((browser,))

        self.assertFalse(options[0]["hasLastUsedProfile"])

    def test_validation_rejects_unsupported_internal_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            model = RoutingRuleListModel(
                (self.chromium,),
                (),
                Preferences(Path(directory) / "kruiserrc"),
            )

            saved = model.addRule(
                "example.com/*",
                self.chromium.id,
                "",
                ProfileSelection.INTERNAL_DEFAULT.value,
                True,
            )

        self.assertFalse(saved)
        self.assertIn("internal default profile", model.errorMessage)

    def test_validation_accepts_kruiser_default_for_chromium(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            model = RoutingRuleListModel(
                (self.chromium,),
                (),
                Preferences(Path(directory) / "kruiserrc"),
            )

            saved = model.addRule(
                "example.com/*",
                self.chromium.id,
                "",
                ProfileSelection.KRUISER_DEFAULT.value,
                True,
            )

        self.assertTrue(saved)

    def test_validation_accepts_available_last_used_profile(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            model = RoutingRuleListModel(
                (self.chromium,),
                (),
                Preferences(Path(directory) / "kruiserrc"),
            )

            saved = model.addRule(
                "example.com/*",
                self.chromium.id,
                "",
                ProfileSelection.LAST_USED.value,
                True,
            )

        self.assertTrue(saved)
        self.assertIs(
            model.rules[0].profile_selection,
            ProfileSelection.LAST_USED,
        )


if __name__ == "__main__":
    unittest.main()
