from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from kruiser.domain import Browser, Profile
from kruiser.fast_startup import (
    FastStartupResult,
    _load_fast_state,
    _normalized_http_url,
    _target_for_url,
    build_fast_state,
    fast_state_path,
    file_sha256,
    try_fast_startup,
    write_fast_state,
)
from kruiser.routing import ProfileSelection, RoutingRule


class FastStartupStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.profile_path = self.root / "chromium" / "Profile 1"
        self.profile_path.mkdir(parents=True)
        self.desktop_path = self.root / "chromium.desktop"
        self.desktop_path.write_text("[Desktop Entry]\nName=Chromium\n")
        self.profile = Profile(
            id="Profile 1",
            display_name="Marco",
            directory_name="Profile 1",
            absolute_path=self.profile_path,
        )
        self.browser = Browser(
            id="chromium.desktop",
            display_name="Chromium",
            icon_name="chromium",
            provider_type="chromium",
            command_prefix=("/usr/bin/chromium", "--ozone-platform=wayland"),
            profiles=(self.profile,),
            installation_id="chromium-native",
            desktop_entry_path=self.desktop_path,
            desktop_entry_sha256=file_sha256(self.desktop_path),
        )
        self.browsers = (self.browser,)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def state(self, rules, defaults=None):
        return build_fast_state(
            rules=rules,
            browsers=self.browsers,
            default_browser_id=None,
            default_profile_ids={} if defaults is None else defaults,
        )

    def test_specific_rule_serializes_direct_chromium_command(self) -> None:
        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    self.profile.id,
                ),
            )
        )
        target = state["rules"][0]["target"]
        self.assertEqual(target["program"], "/usr/bin/chromium")
        self.assertEqual(
            target["arguments"],
            ["--ozone-platform=wayland", "--profile-directory=Profile 1"],
        )
        self.assertEqual(target["profilePath"], str(self.profile_path))

    def test_kruiser_default_uses_saved_global_profile(self) -> None:
        state = self.state(
            (RoutingRule("example.com/*", self.browser.id),),
            {self.browser.id: self.profile.id},
        )
        self.assertIsNotNone(state["rules"][0]["target"])

    def test_kruiser_default_without_saved_profile_has_no_fast_target(
        self,
    ) -> None:
        state = self.state(
            (RoutingRule("example.com/*", self.browser.id),)
        )

        self.assertIsNone(state["rules"][0]["target"])

    def test_unsupported_internal_default_has_no_fast_target(self) -> None:
        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.INTERNAL_DEFAULT,
                ),
            )
        )

        self.assertIsNone(state["rules"][0]["target"])

    def test_internal_browser_default_omits_profile_argument(self) -> None:
        self.browser = replace(
            self.browser,
            provider_type="firefox",
            command_prefix=("/usr/bin/firefox", "--safe-mode"),
            supports_internal_default_profile=True,
        )
        self.browsers = (self.browser,)

        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.INTERNAL_DEFAULT,
                ),
            ),
            {self.browser.id: self.profile.id},
        )

        target = state["rules"][0]["target"]
        self.assertEqual(target["arguments"], ["--safe-mode"])
        self.assertIsNone(target["profilePath"])

    def test_last_used_rule_never_gets_fast_target(self) -> None:
        self.profile = replace(self.profile, is_last_used=True)
        self.browser = replace(self.browser, profiles=(self.profile,))
        self.browsers = (self.browser,)

        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.LAST_USED,
                ),
            )
        )

        self.assertIsNone(state["rules"][0]["target"])

    def test_always_ask_rule_never_gets_fast_target(self) -> None:
        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.ALWAYS_ASK,
                ),
            )
        )
        self.assertIsNone(state["rules"][0]["target"])

    def test_ask_if_multiple_rule_never_gets_fast_target(self) -> None:
        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    profile_selection=ProfileSelection.ASK_IF_MULTIPLE,
                ),
            )
        )
        self.assertIsNone(state["rules"][0]["target"])

    def test_alternate_profile_id_builds_target(self) -> None:
        alias_profile = Profile(
            id="path:current",
            display_name="Marco",
            directory_name="Profile 1",
            absolute_path=self.profile_path,
            alternate_ids=("store:legacy",),
        )
        self.browsers = (replace(self.browser, profiles=(alias_profile,)),)

        state = self.state(
            (RoutingRule("example.com/*", self.browser.id, "store:legacy"),)
        )

        self.assertIsNotNone(state["rules"][0]["target"])

    def test_first_matching_unresolved_rule_does_not_skip_to_later_rule(self) -> None:
        state = {
            "rules": [
                {"pattern": "example.com/*", "enabled": True, "target": None},
                {
                    "pattern": "example.com/*",
                    "enabled": True,
                    "target": {"program": "/bin/false", "arguments": []},
                },
            ],
            "defaultTarget": None,
        }
        self.assertIsNone(_target_for_url(state, "https://example.com/a"))

    def test_wrong_state_version_is_ignored(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        path = fast_state_path(environment)
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps({"version": 999, "rules": []}),
            encoding="utf-8",
        )
        self.assertIsNone(_load_fast_state(environment))

    def test_fast_startup_launches_cached_target(self) -> None:
        environment = {
            "XDG_CACHE_HOME": str(self.root / "cache"),
        }
        state = self.state(
            (
                RoutingRule(
                    "example.com/*",
                    self.browser.id,
                    self.profile.id,
                ),
            )
        )
        self.assertTrue(write_fast_state(state, environment))

        application = object()
        with (
            patch(
                "kruiser.fast_startup._modifier_override_context",
                return_value=(False, application),
            ),
            patch(
                "kruiser.fast_startup._target_source_is_current",
                return_value=True,
            ),
            patch("kruiser.fast_startup._launch_target", return_value=True) as launch,
        ):
            result = try_fast_startup(
                ["https://example.com/test"], environment=environment
            )
        self.assertEqual(result, FastStartupResult(exit_code=0))
        launch.assert_called_once()

    def test_modifier_override_reuses_application_in_normal_path(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        state = self.state(
            (RoutingRule("example.com/*", self.browser.id, self.profile.id),)
        )
        self.assertTrue(write_fast_state(state, environment))
        application = object()

        with (
            patch(
                "kruiser.fast_startup._modifier_override_context",
                return_value=(True, application),
            ),
            patch(
                "kruiser.fast_startup._target_source_is_current",
                return_value=True,
            ),
            patch("kruiser.fast_startup._launch_target") as launch,
        ):
            result = try_fast_startup(
                ["https://example.com/test"], environment=environment
            )

        self.assertIsNone(result.exit_code)
        self.assertIs(result.application, application)
        self.assertIs(result.startup_override, True)
        launch.assert_not_called()

    def test_failed_cached_launch_reuses_application_in_normal_path(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        state = self.state(
            (RoutingRule("example.com/*", self.browser.id, self.profile.id),)
        )
        self.assertTrue(write_fast_state(state, environment))
        application = object()

        with (
            patch(
                "kruiser.fast_startup._modifier_override_context",
                return_value=(False, application),
            ),
            patch(
                "kruiser.fast_startup._target_source_is_current",
                return_value=True,
            ),
            patch("kruiser.fast_startup._launch_target", return_value=False),
        ):
            result = try_fast_startup(
                ["https://example.com/test"], environment=environment
            )

        self.assertIsNone(result.exit_code)
        self.assertIs(result.application, application)
        self.assertIs(result.startup_override, False)

    def test_malformed_ipv6_url_falls_back_instead_of_crashing(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        self.assertIsNone(
            try_fast_startup(
                ["https://[invalid"], environment=environment
            ).exit_code
        )

    def test_unicode_url_uses_full_qurl_path(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        self.assertIsNone(
            try_fast_startup(
                ["https://münich.example/"], environment=environment
            ).exit_code
        )

    def test_cached_routes_use_canonical_host_and_path(self) -> None:
        self.assertEqual(
            _normalized_http_url("HTTP://EXAMPLE.COM/%7Euser"),
            "http://example.com/~user",
        )
        self.assertIsNone(_normalized_http_url("https://example.com:invalid"))

    def test_regular_ascii_urls_are_accepted(self) -> None:
        for value in (
            "http://EXAMPLE.com",
            "HTTP://example.com",
            "http://example.com/%7Euser",
            "http://example.com:80/",
        ):
            with self.subTest(value=value):
                self.assertIsNotNone(_normalized_http_url(value))

    def test_canonical_ascii_url_is_accepted(self) -> None:
        self.assertEqual(
            _normalized_http_url("example.com/page?q=a b"),
            "https://example.com/page?q=a%20b",
        )

    def test_changed_desktop_source_disables_fast_startup(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        state = self.state(
            (RoutingRule("example.com/*", self.browser.id, self.profile.id),)
        )
        self.assertTrue(write_fast_state(state, environment))

        self.desktop_path.write_text("[Desktop Entry]\nName=Changed\n")

        with patch(
            "kruiser.fast_startup._modifier_override_context"
        ) as modifier:
            result = try_fast_startup(
                ["https://example.com/test"], environment=environment
            )

        self.assertEqual(result, FastStartupResult())
        modifier.assert_not_called()

    def test_unchanged_fast_state_is_not_rewritten(self) -> None:
        environment = {"XDG_CACHE_HOME": str(self.root / "cache")}
        state = self.state(())
        self.assertTrue(write_fast_state(state, environment))
        path = fast_state_path(environment)
        before = path.stat().st_mtime_ns
        self.assertTrue(write_fast_state(state, environment))
        self.assertEqual(path.stat().st_mtime_ns, before)


if __name__ == "__main__":
    unittest.main()
