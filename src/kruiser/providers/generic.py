from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from kruiser.domain import (
    ApplicationLaunch,
    Browser,
    DesktopEntry,
    Profile,
    ProviderType,
    default_profile,
)
from kruiser.providers.base import Installation, command_installation_kind

ID: ProviderType = "generic"
SUPPORTS_INTERNAL_DEFAULT_PROFILE = False
INSTALLATIONS: Mapping[str, Installation] = {
    kind: Installation(kind=kind, profile_roots=())
    for kind in ("native", "flatpak", "snap")
}


def recognize(_entry: DesktopEntry, command: Sequence[str]) -> str:
    return command_installation_kind(command)


def command_prefix(
    _entry: DesktopEntry, _command: Sequence[str]
) -> tuple[str, ...]:
    return ()


def discover_profiles(
    _installation_id: str,
    *,
    command: Sequence[str],
    environment: Mapping[str, str],
    home: Path,
) -> tuple[Profile, ...]:
    del command, environment, home
    return (default_profile(),)


def build_launch_command(
    browser: Browser, _profile: Profile, url: str
) -> ApplicationLaunch:
    return ApplicationLaunch(browser.id, (url,))
