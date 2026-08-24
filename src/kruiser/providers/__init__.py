from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from kruiser.domain import (
    Browser,
    DesktopEntry,
    LaunchRequest,
    Profile,
    ProviderType,
)
from kruiser.providers.base import Installation

from . import chromium, firefox, generic


class ProviderModule(Protocol):
    ID: ProviderType
    INSTALLATIONS: Mapping[str, Installation]
    SUPPORTS_INTERNAL_DEFAULT_PROFILE: bool

    def recognize(
        self, entry: DesktopEntry, command: Sequence[str]
    ) -> str | None: ...

    def command_prefix(
        self, entry: DesktopEntry, command: Sequence[str]
    ) -> tuple[str, ...]: ...

    def discover_profiles(
        self,
        installation_id: str,
        *,
        command: Sequence[str],
        environment: Mapping[str, str],
        home: Path,
    ) -> tuple[Profile, ...]: ...

    def build_launch_command(
        self, browser: Browser, profile: Profile, url: str
    ) -> LaunchRequest: ...


PROVIDERS: tuple[ProviderModule, ...] = (firefox, chromium, generic)
PROVIDERS_BY_ID = {provider.ID: provider for provider in PROVIDERS}

__all__ = ["PROVIDERS", "PROVIDERS_BY_ID", "ProviderModule"]
