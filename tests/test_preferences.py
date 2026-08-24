from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings

from kruiser.domain import Browser, Profile
from kruiser.preferences import Preferences
from kruiser.routing import ProfileSelection, RoutingRule


class RoutingRulePreferencesTests(unittest.TestCase):
    def test_version_one_rules_are_migrated_in_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            settings = QSettings(str(path), QSettings.Format.NativeFormat)
            settings.setValue(
                "RoutingRules/rules",
                json.dumps(
                    {
                        "version": 1,
                        "rules": [
                            {
                                "pattern": "example.com/*",
                                "browserId": "browser.desktop",
                                "profileId": None,
                                "askForProfile": True,
                                "enabled": True,
                            }
                        ],
                    }
                ),
            )
            settings.sync()

            rules = Preferences(path).routing_rules()

        self.assertEqual(len(rules), 1)
        self.assertIs(
            rules[0].profile_selection, ProfileSelection.ALWAYS_ASK
        )

    def test_version_two_round_trip_preserves_conditional_choice(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            preferences = Preferences(path)
            expected = RoutingRule(
                "example.com/*",
                "browser.desktop",
                profile_selection=ProfileSelection.ASK_IF_MULTIPLE,
            )

            self.assertIsNone(preferences.save_routing_rules((expected,)))
            actual = Preferences(path).routing_rules()

        self.assertEqual(actual, (expected,))

    def test_version_two_round_trip_preserves_last_used_choice(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            preferences = Preferences(path)
            expected = RoutingRule(
                "example.com/*",
                "browser.desktop",
                profile_selection=ProfileSelection.LAST_USED,
            )

            self.assertIsNone(preferences.save_routing_rules((expected,)))
            actual = Preferences(path).routing_rules()

        self.assertEqual(actual, (expected,))

    def test_version_two_round_trip_preserves_internal_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            preferences = Preferences(path)
            expected = RoutingRule(
                "example.com/*",
                "browser.desktop",
                profile_selection=ProfileSelection.INTERNAL_DEFAULT,
            )

            self.assertIsNone(preferences.save_routing_rules((expected,)))
            actual = Preferences(path).routing_rules()

        self.assertEqual(actual, (expected,))

    def test_refresh_builds_fast_state_from_discovered_browsers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            preferences = Preferences(Path(directory) / "kruiserrc")
            preferences._fast_startup_enabled = True
            browser = Browser(
                id="browser.desktop",
                display_name="Browser",
                icon_name="browser",
                provider_type="chromium",
                command_prefix=("/usr/bin/browser",),
                profiles=(Profile(id="Default", display_name="Default"),),
            )
            preferences._settings.setValue("Defaults/browser", browser.id)
            preferences._settings.sync()

            with patch(
                "kruiser.preferences.write_fast_state"
            ) as write:
                preferences.refresh_fast_startup_state((browser,))

        write.assert_called_once()
        self.assertEqual(write.call_args.args[0]["version"], 5)

    def test_saving_rules_invalidates_fast_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            preferences = Preferences(Path(directory) / "kruiserrc")
            preferences._fast_startup_enabled = True

            with patch(
                "kruiser.preferences.invalidate_fast_state"
            ) as invalidate:
                preferences.save_routing_rules(())

        invalidate.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
