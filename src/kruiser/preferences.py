from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QSettings

from kruiser.domain import Browser
from kruiser.fast_startup import (
    build_fast_state,
    invalidate_fast_state,
    write_fast_state,
)
from kruiser.i18n import _
from kruiser.routing import ProfileSelection, RoutingRule

_BROWSER_KEY = "Defaults/browser"
_BROWSER_ORDER_KEY = "BrowserOrder/ids"
_PROFILE_GROUP = "Profiles"
_ROUTING_RULES_KEY = "RoutingRules/rules"
_ROUTING_RULES_VERSION = 2


class Preferences:
    def __init__(self, path: Path | None = None) -> None:
        self._browser_order_read_failed = False
        self._routing_rules_read_failed = False
        self._fast_startup_enabled = path is None
        self._fast_startup_browsers: tuple[Browser, ...] | None = None
        if path is None:
            self._settings = QSettings()
            self.path = Path(self._settings.fileName())
        else:
            self.path = path
            self._settings = QSettings(
                str(path), QSettings.Format.NativeFormat
            )

    def _invalidate_fast_startup_state(self) -> None:
        if self._fast_startup_enabled:
            invalidate_fast_state()

    def refresh_fast_startup_state(
        self, browsers: Sequence[Browser]
    ) -> None:
        if not self._fast_startup_enabled:
            return
        browser_snapshot = tuple(browsers)
        self._fast_startup_browsers = browser_snapshot
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            self._invalidate_fast_startup_state()
            return
        rules = self.routing_rules()
        default_browser_id = self.default_browser_id()
        browser_ids = {browser.id for browser in browsers}
        browser_ids.update(rule.browser_id for rule in rules)
        if default_browser_id is not None:
            browser_ids.add(default_browser_id)
        default_profile_ids = {
            browser_id: profile_id
            for browser_id in browser_ids
            if (profile_id := self.default_profile_id(browser_id)) is not None
        }
        write_fast_state(
            build_fast_state(
                rules=rules,
                browsers=browser_snapshot,
                default_browser_id=default_browser_id,
                default_profile_ids=default_profile_ids,
            )
        )

    def _refresh_known_fast_startup_state(self) -> None:
        if self._fast_startup_browsers is not None:
            self.refresh_fast_startup_state(self._fast_startup_browsers)

    def browser_order(self) -> tuple[str, ...]:
        self._browser_order_read_failed = False
        values = self._settings.value(_BROWSER_ORDER_KEY, [], type=list)
        if (
            self._settings.status() != QSettings.Status.NoError
            or not isinstance(values, list)
        ):
            self._browser_order_read_failed = True
            return ()

        order: list[str] = []
        seen: set[str] = set()
        for value in values:
            if not isinstance(value, str) or not value or value in seen:
                self._browser_order_read_failed = True
                continue
            order.append(value)
            seen.add(value)
        return tuple(order)

    def save_browser_order(self, browser_ids: tuple[str, ...]) -> str | None:
        self._settings.setValue(_BROWSER_ORDER_KEY, list(browser_ids))
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            return _("Could not save Kruiser's browser order.")
        self._browser_order_read_failed = False
        return None

    def default_browser_id(self) -> str | None:
        return self._string_value(_BROWSER_KEY)

    def default_profile_id(self, browser_id: str) -> str | None:
        return self._string_value(f"{_PROFILE_GROUP}/{browser_id}")

    def _string_value(self, key: str) -> str | None:
        value = self._settings.value(key, "", type=str)
        if (
            self._settings.status() != QSettings.Status.NoError
            or not isinstance(value, str)
        ):
            return None
        return value or None

    @property
    def read_error(self) -> str:
        if (
            self._settings.status() == QSettings.Status.NoError
            and not self._browser_order_read_failed
            and not self._routing_rules_read_failed
        ):
            return ""
        return _("Could not read Kruiser settings.")

    def routing_rules(self) -> tuple[RoutingRule, ...]:
        self._routing_rules_read_failed = False
        raw_rules = self._settings.value(_ROUTING_RULES_KEY, "", type=str)
        if self._settings.status() != QSettings.Status.NoError:
            self._routing_rules_read_failed = True
            return ()
        if not raw_rules:
            return ()
        if not isinstance(raw_rules, str):
            self._routing_rules_read_failed = True
            return ()

        try:
            parsed = json.loads(raw_rules)
        except (TypeError, json.JSONDecodeError):
            self._routing_rules_read_failed = True
            return ()
        version = parsed.get("version") if isinstance(parsed, dict) else None
        if (
            type(version) is int
            and version in {1, _ROUTING_RULES_VERSION}
            and isinstance(parsed.get("rules"), list)
        ):
            serialized_rules = parsed["rules"]
        else:
            self._routing_rules_read_failed = True
            return ()

        rules: list[RoutingRule] = []
        for item in serialized_rules:
            if not isinstance(item, dict):
                self._routing_rules_read_failed = True
                continue
            pattern = item.get("pattern")
            browser_id = item.get("browserId")
            profile_id = item.get("profileId")
            if version == 1:
                profile_selection = (
                    ProfileSelection.ALWAYS_ASK
                    if item.get("askForProfile", False)
                    else ProfileSelection.KRUISER_DEFAULT
                )
            else:
                try:
                    profile_selection = ProfileSelection(
                        item.get(
                            "profileSelection",
                            ProfileSelection.KRUISER_DEFAULT,
                        )
                    )
                except (TypeError, ValueError):
                    self._routing_rules_read_failed = True
                    continue
            enabled = item.get("enabled", True)
            if (
                not isinstance(pattern, str)
                or not pattern.strip()
                or not isinstance(browser_id, str)
                or not browser_id
                or (
                    profile_id is not None
                    and not isinstance(profile_id, str)
                )
                or (
                    version == 1
                    and not isinstance(item.get("askForProfile", False), bool)
                )
                or (
                    profile_id
                    and profile_selection is not ProfileSelection.KRUISER_DEFAULT
                )
                or not isinstance(enabled, bool)
            ):
                self._routing_rules_read_failed = True
                continue
            rules.append(
                RoutingRule(
                    pattern=pattern.strip(),
                    browser_id=browser_id,
                    profile_id=profile_id or None,
                    profile_selection=profile_selection,
                    enabled=enabled,
                )
            )
        return tuple(rules)

    def save_routing_rules(
        self, rules: tuple[RoutingRule, ...]
    ) -> str | None:
        return self.save_launch_preferences(
            "",
            "",
            save_browser=False,
            save_profile=False,
            routing_rules=rules,
        )

    @staticmethod
    def _serialize_routing_rules(rules: tuple[RoutingRule, ...]) -> str:
        return json.dumps(
            {
                "version": _ROUTING_RULES_VERSION,
                "rules": [
                    {
                        "pattern": rule.pattern,
                        "browserId": rule.browser_id,
                        "profileId": rule.profile_id,
                        "profileSelection": rule.profile_selection.value,
                        "enabled": rule.enabled,
                    }
                    for rule in rules
                ],
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def save_defaults(
        self,
        browser_id: str,
        profile_id: str,
        *,
        save_browser: bool,
        save_profile: bool,
    ) -> str | None:
        return self.save_launch_preferences(
            browser_id,
            profile_id,
            save_browser=save_browser,
            save_profile=save_profile,
        )

    def save_launch_preferences(
        self,
        browser_id: str,
        profile_id: str,
        *,
        save_browser: bool,
        save_profile: bool,
        routing_rules: tuple[RoutingRule, ...] | None = None,
    ) -> str | None:
        if (
            not save_browser
            and not save_profile
            and routing_rules is None
        ):
            return None

        self._invalidate_fast_startup_state()
        if save_browser:
            self._settings.setValue(_BROWSER_KEY, browser_id)
        if save_profile:
            self._settings.setValue(
                f"{_PROFILE_GROUP}/{browser_id}", profile_id
            )
        if routing_rules is not None:
            self._settings.setValue(
                _ROUTING_RULES_KEY,
                self._serialize_routing_rules(routing_rules),
            )
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            if routing_rules is not None:
                return _(
                    "Could not save Kruiser automatic browser selection rules."
                )
            return _("Could not save Kruiser's default selection.")
        if routing_rules is not None:
            self._routing_rules_read_failed = False
        self._refresh_known_fast_startup_state()
        return None

    def clear_default_browser(self) -> str | None:
        return self._remove(_BROWSER_KEY)

    def clear_default_profile(self, browser_id: str) -> str | None:
        return self._remove(f"{_PROFILE_GROUP}/{browser_id}")

    def clear_all_defaults(self) -> str | None:
        return self._remove(_BROWSER_KEY, _PROFILE_GROUP)

    def _remove(self, *keys: str) -> str | None:
        self._invalidate_fast_startup_state()
        for key in keys:
            self._settings.remove(key)
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            return _("Could not clear Kruiser's saved defaults.")
        self._refresh_known_fast_startup_state()
        return None
