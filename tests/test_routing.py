from __future__ import annotations

import unittest

from kruiser.domain import Browser, Profile
from kruiser.routing import (
    ProfileSelection,
    RoutingRule,
    find_enabled_domain_rule,
    find_matching_rule_definition,
    link_matches,
    reconcile_domain_rule,
)


class LinkMatchesTests(unittest.TestCase):
    def test_wildcard_root_path_matches_with_or_without_slash(self) -> None:
        pattern = "*://*instagram.com/*"

        self.assertTrue(link_matches(pattern, "https://www.instagram.com/"))
        self.assertTrue(link_matches(pattern, "https://www.instagram.com"))

    def test_literal_root_path_is_equivalent_in_both_directions(self) -> None:
        self.assertTrue(link_matches("instagram.com/", "https://instagram.com"))
        self.assertTrue(link_matches("instagram.com", "https://instagram.com/"))

    def test_explicit_scheme_preserves_root_path_equivalence(self) -> None:
        self.assertTrue(
            link_matches("https://instagram.com/", "https://instagram.com")
        )
        self.assertFalse(
            link_matches("https://instagram.com/", "http://instagram.com/")
        )

    def test_query_and_fragment_are_preserved(self) -> None:
        self.assertTrue(
            link_matches(
                "*://instagram.com/*?source=kruiser#result",
                "https://instagram.com?source=kruiser#result",
            )
        )
        self.assertFalse(
            link_matches(
                "*://instagram.com/*?source=other#result",
                "https://instagram.com?source=kruiser#result",
            )
        )

    def test_non_root_paths_are_not_normalized(self) -> None:
        self.assertFalse(
            link_matches("instagram.com/", "https://instagram.com/reel/123")
        )
        self.assertTrue(
            link_matches("instagram.com/*", "https://instagram.com/reel/123")
        )

    def test_root_wildcard_does_not_expand_host_boundary(self) -> None:
        pattern = "*://*instagram.com/*"

        self.assertFalse(link_matches(pattern, "https://instagram.com.evil/"))

    def test_optional_domain_levels_at_start_of_host(self) -> None:
        pattern = "*://*.instagram.com/*"

        self.assertTrue(link_matches(pattern, "https://instagram.com/"))
        self.assertTrue(link_matches(pattern, "https://www.instagram.com/"))
        self.assertTrue(
            link_matches(pattern, "https://photos.cdn.instagram.com/")
        )
        self.assertFalse(link_matches(pattern, "https://evilinstagram.com/"))
        self.assertFalse(link_matches(pattern, "https://instagram.com.evil/"))

    def test_required_domain_levels_at_start_of_host(self) -> None:
        pattern = "*://*..instagram.com/*"

        self.assertFalse(link_matches(pattern, "https://instagram.com/"))
        self.assertTrue(link_matches(pattern, "https://www.instagram.com/"))
        self.assertTrue(
            link_matches(pattern, "https://photos.cdn.instagram.com/")
        )

    def test_optional_domain_levels_in_middle_of_host(self) -> None:
        pattern = "*://meu.*.dominio.com/*"

        self.assertTrue(link_matches(pattern, "https://meu.dominio.com/"))
        self.assertTrue(
            link_matches(pattern, "https://meu.lindo.dominio.com/")
        )
        self.assertTrue(
            link_matches(pattern, "https://meu.muito.lindo.dominio.com/")
        )

    def test_required_domain_levels_in_middle_of_host(self) -> None:
        pattern = "*://meu.*..dominio.com/*"

        self.assertFalse(link_matches(pattern, "https://meu.dominio.com/"))
        self.assertTrue(
            link_matches(pattern, "https://meu.lindo.dominio.com/")
        )
        self.assertTrue(
            link_matches(pattern, "https://meu.muito.lindo.dominio.com/")
        )

    def test_domain_level_tokens_work_without_explicit_scheme(self) -> None:
        self.assertTrue(
            link_matches("meu.*.dominio.com/*", "https://meu.dominio.com/")
        )
        self.assertFalse(
            link_matches("meu.*..dominio.com/*", "https://meu.dominio.com/")
        )

    def test_domain_tokens_cannot_consume_the_path_query_or_fragment(self) -> None:
        for prefix in ("", "*://"):
            for token in ("*.", "*.."):
                pattern = prefix + token + "example.org/*"
                for delimiter in ("/", "?", "#"):
                    url = "https://unrelated.test" + delimiter + "a.example.org/page"
                    with self.subTest(pattern=pattern, url=url):
                        self.assertFalse(link_matches(pattern, url))

    def test_ordinary_star_after_domain_can_match_the_rest_of_the_url(self) -> None:
        self.assertTrue(link_matches("*.example.org*", "https://a.example.org/a/b"))

    def test_domain_tokens_with_credentials_port_and_multiple_levels(self) -> None:
        pattern = "https://user@*.example.*..org:8443/*"
        self.assertTrue(link_matches(pattern, "https://user@example.co.org:8443/a"))
        self.assertTrue(link_matches(pattern, "https://user@a.b.example.co.org:8443/a"))
        self.assertFalse(link_matches(pattern, "https://user@example.org:8443/a"))
        self.assertFalse(link_matches(pattern, "https://user@example.co.org:8080/a"))

    def test_domain_level_tokens_are_special_only_in_host(self) -> None:
        self.assertFalse(
            link_matches(
                "example.com/meu.*.dominio",
                "https://example.com/meu.dominio",
            )
        )
        self.assertFalse(
            link_matches(
                "example.com/*?target=meu.*.dominio",
                "https://example.com/?target=meu.dominio",
            )
        )


class RoutingRuleProfileChoiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = Profile(
            id="Default",
            display_name="Personal",
            directory_name="Default",
        )
        self.browser = Browser(
            id="chromium",
            display_name="Chromium",
            icon_name="chromium",
            provider_type="chromium",
            command_prefix=("chromium",),
            profiles=(self.profile,),
        )

    def test_semantic_match_does_not_skip_unavailable_target(self) -> None:
        rules = (
            RoutingRule(
                pattern="example.com/*",
                browser_id="missing.desktop",
            ),
            RoutingRule(
                pattern="example.com/*",
                browser_id=self.browser.id,
            ),
        )

        match = find_matching_rule_definition(
            rules, "https://example.com/page"
        )

        self.assertEqual(match, (0, rules[0]))

    def test_semantic_match_preserves_profile_selection(self) -> None:
        rule = RoutingRule(
            pattern="example.com/*",
            browser_id=self.browser.id,
            profile_selection=ProfileSelection.ASK_IF_MULTIPLE,
        )

        match = find_matching_rule_definition(
            (rule,), "https://example.com/page"
        )

        self.assertEqual(match, (0, rule))


class DomainRuleReconciliationTests(unittest.TestCase):
    def test_finds_only_enabled_canonical_rule(self) -> None:
        disabled = RoutingRule(
            "*.example.com/*", "disabled", enabled=False
        )
        enabled = RoutingRule("*.example.com/*", "enabled")

        self.assertEqual(
            find_enabled_domain_rule(
                (disabled, enabled), "*.example.com/*"
            ),
            (1, enabled),
        )

    def test_adds_new_rule_at_end(self) -> None:
        existing = RoutingRule("other.example/*", "other")

        actual = reconcile_domain_rule(
            (existing,),
            "*.example.com/*",
            "browser",
            None,
            enabled=True,
        )

        self.assertEqual(
            actual,
            (
                existing,
                RoutingRule("*.example.com/*", "browser"),
            ),
        )

    def test_replaces_in_place_and_removes_duplicates(self) -> None:
        before = RoutingRule("before/*", "before")
        after = RoutingRule("after/*", "after")
        rules = (
            before,
            RoutingRule("*.example.com/*", "old"),
            after,
            RoutingRule("*.example.com/*", "duplicate", enabled=False),
        )

        actual = reconcile_domain_rule(
            rules,
            "*.example.com/*",
            "browser",
            "Profile 1",
            enabled=True,
        )

        self.assertEqual(
            actual,
            (
                before,
                RoutingRule(
                    "*.example.com/*",
                    "browser",
                    profile_id="Profile 1",
                ),
                after,
            ),
        )

    def test_unchecked_rule_is_removed_without_touching_other_patterns(self) -> None:
        expected = RoutingRule("other.example/*", "other")

        actual = reconcile_domain_rule(
            (
                RoutingRule("*.example.com/*", "browser"),
                expected,
                RoutingRule("*.example.com/*", "duplicate"),
            ),
            "*.example.com/*",
            "browser",
            None,
            enabled=False,
        )

        self.assertEqual(actual, (expected,))


if __name__ == "__main__":
    unittest.main()
