from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from kruiser.domain import (
    Browser,
    Profile,
    last_used_profile,
    profile_has_id,
)
from kruiser.routing_patterns import link_matches


class ProfileSelection(StrEnum):
    KRUISER_DEFAULT = "browser-default"
    INTERNAL_DEFAULT = "internal-default"
    LAST_USED = "last-used"
    ALWAYS_ASK = "always-ask"
    ASK_IF_MULTIPLE = "ask-if-multiple"


@dataclass(frozen=True, slots=True)
class RoutingRule:
    pattern: str
    browser_id: str
    profile_id: str | None = None
    profile_selection: ProfileSelection = ProfileSelection.KRUISER_DEFAULT
    enabled: bool = True


def find_matching_rule_definition(
    rules: tuple[RoutingRule, ...],
    url: str,
    *,
    start_row: int = 0,
) -> tuple[int, RoutingRule] | None:
    """Return the first semantic rule match without consulting the system."""
    for row in range(max(start_row, 0), len(rules)):
        rule = rules[row]
        if rule.enabled and link_matches(rule.pattern, url):
            return row, rule
    return None


def find_enabled_domain_rule(
    rules: tuple[RoutingRule, ...], pattern: str
) -> tuple[int, RoutingRule] | None:
    return next(
        (
            (row, rule)
            for row, rule in enumerate(rules)
            if rule.enabled and rule.pattern == pattern
        ),
        None,
    )


def reconcile_domain_rule(
    rules: tuple[RoutingRule, ...],
    pattern: str,
    browser_id: str,
    profile_id: str | None,
    *,
    enabled: bool,
) -> tuple[RoutingRule, ...]:
    matching_rows = tuple(
        row for row, rule in enumerate(rules) if rule.pattern == pattern
    )
    if not enabled:
        return tuple(rule for rule in rules if rule.pattern != pattern)

    replacement = RoutingRule(
        pattern=pattern,
        browser_id=browser_id,
        profile_id=profile_id,
        enabled=True,
    )
    if not matching_rows:
        return rules + (replacement,)

    first_row = matching_rows[0]
    insertion_row = len(
        [rule for rule in rules[:first_row] if rule.pattern != pattern]
    )
    updated = [rule for rule in rules if rule.pattern != pattern]
    updated.insert(insertion_row, replacement)
    return tuple(updated)


def resolve_rule_target(
    rule: RoutingRule, browsers: tuple[Browser, ...]
) -> tuple[Browser, Profile | None] | None:
    browser = next(
        (candidate for candidate in browsers if candidate.id == rule.browser_id),
        None,
    )
    if browser is None:
        return None
    if rule.profile_id is None:
        if rule.profile_selection is ProfileSelection.INTERNAL_DEFAULT:
            return (
                (browser, None)
                if browser.supports_internal_default_profile
                else None
            )
        if rule.profile_selection is ProfileSelection.LAST_USED:
            profile = last_used_profile(browser)
            return None if profile is None else (browser, profile)
        return browser, None
    profile = next(
        (
            candidate
            for candidate in browser.profiles
            if profile_has_id(candidate, rule.profile_id)
        ),
        None,
    )
    return None if profile is None else (browser, profile)
