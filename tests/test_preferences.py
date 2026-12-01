from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import QSettings

from kruiser.domain import Browser, Profile
from kruiser.fast_startup import file_sha256
from kruiser.preferences import Preferences
from kruiser.routing import ProfileSelection, RoutingRule


class RoutingRulePreferencesTests(unittest.TestCase):
    @staticmethod
    def _fast_browser(directory: Path) -> Browser:
        profile_path = directory / "chromium" / "Default"
        profile_path.mkdir(parents=True)
        desktop_path = directory / "chromium.desktop"
        desktop_path.write_text("[Desktop Entry]\nName=Browser\n")
        return Browser(
            id="browser.desktop",
            display_name="Browser",
            icon_name="browser",
            provider_type="chromium",
            command_prefix=("/usr/bin/browser",),
            profiles=(
                Profile(
                    id="Default",
                    display_name="Default",
                    directory_name="Default",
                    absolute_path=profile_path,
                ),
            ),
            desktop_entry_path=desktop_path,
            desktop_entry_sha256=file_sha256(desktop_path),
        )

    def test_malformed_version_reports_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            settings = QSettings(str(path), QSettings.Format.NativeFormat)
            settings.setValue("RoutingRules/rules", '{"version":[], "rules":[]}')
            settings.sync()
            preferences = Preferences(path)
            self.assertEqual(preferences.routing_rules(), ())
            self.assertTrue(preferences.read_error)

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
        self.assertEqual(write.call_args.args[0]["version"], 6)

    def test_saving_rules_invalidates_fast_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            preferences = Preferences(Path(directory) / "kruiserrc")
            preferences._fast_startup_enabled = True

            with patch(
                "kruiser.preferences.invalidate_fast_state"
            ) as invalidate:
                preferences.save_routing_rules(())

        invalidate.assert_called_once_with()

    def test_saving_rule_immediately_refreshes_known_fast_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            preferences = Preferences(root / "kruiserrc")
            preferences._fast_startup_enabled = True
            browser = self._fast_browser(root)

            with patch("kruiser.preferences.write_fast_state") as write:
                preferences.refresh_fast_startup_state((browser,))
                write.reset_mock()

                rule = RoutingRule(
                    "*.example.com/*",
                    browser.id,
                    profile_id="Default",
                )
                error = preferences.save_routing_rules((rule,))

            self.assertIsNone(error)
            write.assert_called_once()
            state = write.call_args.args[0]
            self.assertIsNotNone(state["rules"][0]["target"])

    def test_clearing_profile_immediately_refreshes_known_fast_state(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            preferences = Preferences(root / "kruiserrc")
            preferences._fast_startup_enabled = True
            browser = self._fast_browser(root)
            rule = RoutingRule("*.example.com/*", browser.id)
            preferences._settings.setValue(
                "Profiles/browser.desktop", "Default"
            )
            preferences._settings.setValue(
                "RoutingRules/rules",
                preferences._serialize_routing_rules((rule,)),
            )
            preferences._settings.sync()

            with patch("kruiser.preferences.write_fast_state") as write:
                preferences.refresh_fast_startup_state((browser,))
                write.reset_mock()

                error = preferences.clear_default_profile(browser.id)

            self.assertIsNone(error)
            write.assert_called_once()
            state = write.call_args.args[0]
            self.assertIsNone(state["rules"][0]["target"])

    def test_failed_save_does_not_rebuild_fast_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            preferences = Preferences(root / "kruiserrc")
            preferences._fast_startup_enabled = True
            preferences._fast_startup_browsers = (
                self._fast_browser(root),
            )
            settings = Mock()
            settings.status.return_value = QSettings.Status.AccessError
            preferences._settings = settings

            with (
                patch("kruiser.preferences.invalidate_fast_state"),
                patch("kruiser.preferences.write_fast_state") as write,
            ):
                error = preferences.save_routing_rules(())

            self.assertIsNotNone(error)
            write.assert_not_called()

    def test_launch_preferences_save_defaults_and_rules_together(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            preferences = Preferences(path)
            rule = RoutingRule("*.example.com/*", "browser.desktop")

            error = preferences.save_launch_preferences(
                "browser.desktop",
                "Profile 1",
                save_browser=True,
                save_profile=True,
                routing_rules=(rule,),
            )
            restored = Preferences(path)

            self.assertIsNone(error)
            self.assertEqual(
                restored.default_browser_id(), "browser.desktop"
            )
            self.assertEqual(
                restored.default_profile_id("browser.desktop"),
                "Profile 1",
            )
            self.assertEqual(restored.routing_rules(), (rule,))


if __name__ == "__main__":
    unittest.main()
