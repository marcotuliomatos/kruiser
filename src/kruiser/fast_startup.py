from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.parse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from kruiser.domain import default_profile
from kruiser.routing_patterns import link_matches

if TYPE_CHECKING:
    from kruiser.domain import Browser, Profile
    from kruiser.routing import RoutingRule

_FAST_STATE_VERSION = 5
_FAST_STATE_FILE_NAME = "fast-startup.json"
_DEMO_ENV = "KRUISER_DEMO"


def file_sha256(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(64 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def fast_state_path(
    environment: Mapping[str, str] | None = None,
    *,
    home: Path | None = None,
) -> Path:
    values = os.environ if environment is None else environment
    cache_home = values.get("XDG_CACHE_HOME", "").strip()
    if cache_home and Path(cache_home).is_absolute():
        base = Path(cache_home)
    else:
        base = (Path.home() if home is None else home) / ".cache"
    return base / "kruiser" / _FAST_STATE_FILE_NAME


def invalidate_fast_state(
    environment: Mapping[str, str] | None = None,
    *,
    home: Path | None = None,
) -> None:
    try:
        fast_state_path(environment, home=home).unlink(missing_ok=True)
    except OSError:
        pass


def _profile_with_id(
    browser: Browser | None, profile_id: str | None
) -> Profile | None:
    if browser is None or profile_id is None:
        return None
    return next(
        (
            profile
            for profile in browser.profiles
            if profile.id == profile_id
            or profile_id in profile.alternate_ids
        ),
        None,
    )


def _command_target(
    browser: Browser | None, profile: Profile | None
) -> dict[str, Any] | None:
    if (
        browser is None
        or profile is None
        or not browser.command_prefix
        or browser.desktop_entry_path is None
        or browser.desktop_entry_sha256 is None
    ):
        return None

    prefix = tuple(browser.command_prefix)
    profile_path = (
        None if profile.absolute_path is None else str(profile.absolute_path)
    )

    if browser.provider_type == "chromium":
        if profile.absolute_path is None:
            arguments = prefix[1:]
        elif profile.directory_name:
            arguments = prefix[1:] + (
                f"--profile-directory={profile.directory_name}",
            )
        else:
            return None
    elif browser.provider_type == "firefox":
        if profile.absolute_path is None:
            arguments = prefix[1:]
        else:
            arguments = prefix[1:] + (
                "--profile",
                str(profile.absolute_path),
            )
    else:
        # Generic browsers are intentionally left to GIO in the normal path.
        return None

    return {
        "program": prefix[0],
        "arguments": list(arguments),
        "profilePath": profile_path,
        "desktopEntryPath": str(browser.desktop_entry_path),
        "desktopEntrySha256": browser.desktop_entry_sha256,
    }


def build_fast_state(
    *,
    rules: Sequence[RoutingRule],
    browsers: Sequence[Browser],
    default_browser_id: str | None,
    default_profile_ids: Mapping[str, str],
) -> dict[str, Any]:
    browsers_by_id = {browser.id: browser for browser in browsers}
    rule_payloads: list[dict[str, Any]] = []
    for rule in rules:
        target = None
        if rule.enabled:
            browser = browsers_by_id.get(rule.browser_id)
            if rule.profile_id is not None:
                profile = _profile_with_id(browser, rule.profile_id)
            elif (
                rule.profile_selection == "internal-default"
                and browser is not None
                and browser.supports_internal_default_profile
            ):
                profile = default_profile()
            elif rule.profile_selection == "browser-default":
                profile = _profile_with_id(
                    browser, default_profile_ids.get(rule.browser_id)
                )
            else:
                profile = None
            target = _command_target(browser, profile)
        rule_payloads.append(
            {
                "pattern": rule.pattern,
                "enabled": rule.enabled,
                "target": target,
            }
        )

    default_target = None
    if default_browser_id is not None:
        browser = browsers_by_id.get(default_browser_id)
        profile = _profile_with_id(
            browser, default_profile_ids.get(default_browser_id)
        )
        default_target = _command_target(browser, profile)

    return {
        "version": _FAST_STATE_VERSION,
        "rules": rule_payloads,
        "defaultTarget": default_target,
    }


def write_fast_state(
    state: Mapping[str, Any],
    environment: Mapping[str, str] | None = None,
    *,
    home: Path | None = None,
) -> bool:
    destination = fast_state_path(environment, home=home)
    temporary: Path | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(
            state,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        try:
            if destination.read_text(encoding="utf-8") == serialized:
                return True
        except (OSError, UnicodeError):
            pass

        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        assert temporary is not None
        temporary.replace(destination)
    except OSError:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        invalidate_fast_state(environment, home=home)
        return False
    return True


def _load_fast_state(
    environment: Mapping[str, str] | None = None,
    *,
    home: Path | None = None,
) -> dict[str, Any] | None:
    path = fast_state_path(environment, home=home)
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(parsed, dict)
        or parsed.get("version") != _FAST_STATE_VERSION
        or not isinstance(parsed.get("rules"), list)
    ):
        return None

    return parsed


def _normalized_http_url(value: str | None) -> str | None:
    candidate = "" if value is None else value.strip()
    if not candidate:
        return None
    if candidate.startswith("//"):
        candidate = "https:" + candidate

    if not candidate.isascii():
        return None
    try:
        parsed = urllib.parse.urlsplit(candidate)
        if not parsed.scheme:
            candidate = "https://" + candidate
            parsed = urllib.parse.urlsplit(candidate)
        hostname = parsed.hostname
    except ValueError:
        return None
    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or any(character.isspace() for character in hostname)
    ):
        return None

    return urllib.parse.quote(
        candidate,
        safe=":/?#[]@!$&'()*+,;=%",
    )


def _target_source_is_current(target: Mapping[str, Any]) -> bool:
    path = target.get("desktopEntryPath")
    digest = target.get("desktopEntrySha256")
    if not isinstance(path, str) or not isinstance(digest, str):
        return False
    return file_sha256(Path(path)) == digest


def _target_for_url(state: Mapping[str, Any], url: str) -> dict[str, Any] | None:
    rules = state.get("rules")
    if not isinstance(rules, list):
        return None
    for item in rules:
        if not isinstance(item, dict):
            return None
        enabled = item.get("enabled")
        pattern = item.get("pattern")
        if not isinstance(enabled, bool) or not isinstance(pattern, str):
            return None
        if not enabled or not link_matches(pattern, url):
            continue
        target = item.get("target")
        return target if isinstance(target, dict) else None

    target = state.get("defaultTarget")
    return target if isinstance(target, dict) else None


@dataclass(slots=True)
class FastStartupResult:
    exit_code: int | None = None
    application: object | None = None
    startup_override: bool | None = None


def _modifier_override_context() -> tuple[bool, object]:
    # Imported only after a cached target has been found. This keeps the
    # common no-target path free of Qt/KDE startup cost.
    from KGuiAddons import KModifierKeyInfo
    from PySide6.QtGui import QGuiApplication

    from kruiser.modifier_state import read_startup_override

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    application = QGuiApplication.instance()
    if application is None:
        application = QGuiApplication([sys.argv[0]])
    modifier_info = KModifierKeyInfo(application)
    override = read_startup_override(application, modifier_info)
    return override, application


def _launch_target(target: Mapping[str, Any], url: str) -> bool:
    program = target.get("program")
    arguments = target.get("arguments")
    profile_path = target.get("profilePath")
    if (
        not isinstance(program, str)
        or not program
        or not isinstance(arguments, list)
        or not all(isinstance(argument, str) for argument in arguments)
        or (profile_path is not None and not isinstance(profile_path, str))
    ):
        return False
    if profile_path is not None and not os.path.isdir(profile_path):
        return False

    try:
        import subprocess

        subprocess.Popen(
            [program, *arguments, url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        return False
    return True


def try_fast_startup(
    argv: Sequence[str] | None = None,
    *,
    environment: Mapping[str, str] | None = None,
) -> FastStartupResult:
    """Try a cached launch before importing the full Kruiser application.

    State validation is stdlib-only. Qt/KGuiAddons are imported lazily only
    after a valid target is found, to honor the AltGr override.
    """
    values = os.environ if environment is None else environment
    if values.get(_DEMO_ENV, "").strip() == "1":
        return FastStartupResult()

    arguments = list(sys.argv[1:] if argv is None else argv)
    if "--choose" in arguments or any(
        argument.startswith("-") for argument in arguments
    ):
        return FastStartupResult()
    if len(arguments) != 1:
        return FastStartupResult()

    url = _normalized_http_url(arguments[0])
    if url is None:
        return FastStartupResult()
    state = _load_fast_state(values)
    if state is None:
        return FastStartupResult()
    target = _target_for_url(state, url)
    if target is None or not _target_source_is_current(target):
        return FastStartupResult()

    override, application = _modifier_override_context()
    if override:
        return FastStartupResult(
            application=application,
            startup_override=True,
        )

    if _launch_target(target, url):
        return FastStartupResult(exit_code=0)
    return FastStartupResult(
        application=application,
        startup_override=False,
    )
