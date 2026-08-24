from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypeAlias

from kruiser.i18n import _

ProviderType = Literal["firefox", "chromium", "generic"]
InstallationKind = Literal["native", "flatpak", "snap"]


@dataclass(frozen=True, slots=True)
class DesktopEntry:
    desktop_id: str
    display_name: str
    icon_name: str
    exec_line: str
    path: Path | None = None


@dataclass(frozen=True, slots=True)
class Profile:
    id: str
    display_name: str
    directory_name: str | None = None
    absolute_path: Path | None = None
    is_last_used: bool = False
    image_path: Path | None = None
    image_data: bytes | None = None
    image_mime_type: str | None = None
    alternate_ids: tuple[str, ...] = ()


def default_profile() -> Profile:
    return Profile(id="default", display_name=_("Default"))


def profile_has_id(profile: Profile, profile_id: str | None) -> bool:
    return profile_id == profile.id or profile_id in profile.alternate_ids


@dataclass(frozen=True, slots=True)
class Browser:
    id: str
    display_name: str
    icon_name: str
    provider_type: ProviderType
    command_prefix: tuple[str, ...]
    profiles: tuple[Profile, ...]
    installation_kind: InstallationKind = "native"
    installation_id: str = ""
    desktop_entry_path: Path | None = None
    desktop_entry_sha256: str | None = None
    supports_internal_default_profile: bool = False


def last_used_profile(browser: Browser) -> Profile | None:
    profiles = tuple(
        profile for profile in browser.profiles if profile.is_last_used
    )
    return profiles[0] if len(profiles) == 1 else None


@dataclass(frozen=True, slots=True)
class LaunchCommand:
    program: str
    arguments: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ApplicationLaunch:
    desktop_id: str
    uris: tuple[str, ...]


LaunchRequest: TypeAlias = LaunchCommand | ApplicationLaunch
