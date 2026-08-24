from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from kruiser.application_registry import (
    ApplicationRegistryError,
    discover_applications,
)
from kruiser.desktop_entries import ExecParseError, tokenize_exec, uses_shell
from kruiser.domain import Browser, DesktopEntry, default_profile
from kruiser.fast_startup import file_sha256
from kruiser.i18n import _
from kruiser.providers.base import ProfileReadError, profile_roots

if TYPE_CHECKING:
    from kruiser.providers import ProviderModule

LOG = logging.getLogger(__name__)


def discover_browsers() -> tuple[tuple[Browser, ...], tuple[str, ...]]:
    """Discover every browser with all of its profiles and images."""
    environment = os.environ
    home_dir = Path.home()
    try:
        entries, registry_warnings = discover_applications()
    except ApplicationRegistryError as error:
        LOG.error("Desktop application registry is unavailable: %s", error)
        return (), (_("Could not access the desktop application registry."),)

    warnings = list(registry_warnings)
    browsers: list[Browser] = []
    for entry in entries:
        provider, installation_id, prefix = _provider_details(entry)
        installation = provider.INSTALLATIONS.get(installation_id)
        installation_kind = (
            "native" if installation is None else installation.kind
        )
        try:
            profiles = provider.discover_profiles(
                installation_id,
                command=prefix,
                environment=environment,
                home=home_dir,
            )
        except (KeyError, ProfileReadError) as error:
            LOG.warning("Could not read profiles for %s: %s", entry.desktop_id, error)
            warnings.append(
                _(
                    "Could not read a browser's profiles. "
                    "Its default profile is still available."
                )
            )
            profiles = ()

        if not profiles:
            if installation is not None:
                LOG.debug(
                    "No profiles found for installation %s in %s",
                    installation_id,
                    profile_roots(
                        installation,
                        environment=environment,
                        home=home_dir,
                    ),
                )
            profiles = (default_profile(),)

        browsers.append(
            Browser(
                id=entry.desktop_id,
                display_name=entry.display_name,
                icon_name=entry.icon_name or "internet-web-browser",
                provider_type=provider.ID,
                command_prefix=prefix,
                profiles=profiles,
                installation_kind=installation_kind,
                installation_id=installation_id,
                desktop_entry_path=entry.path,
                desktop_entry_sha256=(
                    None if entry.path is None else file_sha256(entry.path)
                ),
                supports_internal_default_profile=(
                    provider.SUPPORTS_INTERNAL_DEFAULT_PROFILE
                ),
            )
        )

    browsers.sort(
        key=lambda browser: (browser.display_name.casefold(), browser.id)
    )
    return tuple(browsers), tuple(dict.fromkeys(warnings))


def reconcile_browser_order(
    browsers: tuple[Browser, ...], saved_order: tuple[str, ...]
) -> tuple[Browser, ...]:
    """Apply known positions and append new browsers alphabetically."""
    available = {browser.id: browser for browser in browsers}
    ordered = [
        available.pop(browser_id)
        for browser_id in saved_order
        if browser_id in available
    ]
    ordered.extend(
        sorted(
            available.values(),
            key=lambda browser: (browser.display_name.casefold(), browser.id),
        )
    )
    return tuple(ordered)


def _provider_for(
    entry: DesktopEntry, command: Sequence[str]
) -> tuple[ProviderModule, str]:
    from kruiser.providers import PROVIDERS

    for provider in PROVIDERS:
        installation_id = provider.recognize(entry, command)
        if installation_id is not None:
            return provider, installation_id
    raise RuntimeError("the generic browser provider is not registered")


def _provider_details(
    entry: DesktopEntry,
) -> tuple[ProviderModule, str, tuple[str, ...]]:
    from kruiser.providers import generic

    try:
        command = tokenize_exec(entry.exec_line)
    except ExecParseError as error:
        LOG.debug(
            "Using desktop-managed launch for %s because Exec could not be "
            "tokenized: %s",
            entry.desktop_id,
            error,
        )
        return generic, generic.recognize(entry, ()), ()

    if uses_shell(command):
        LOG.debug(
            "Using desktop-managed launch for shell-backed handler %s",
            entry.desktop_id,
        )
        return generic, generic.recognize(entry, command), ()

    provider, installation_id = _provider_for(entry, command)
    if provider is generic:
        return provider, installation_id, ()
    try:
        return (
            provider,
            installation_id,
            provider.command_prefix(entry, command),
        )
    except ExecParseError as error:
        LOG.debug(
            "Using desktop-managed launch for %s because its profile command "
            "could not be expanded: %s",
            entry.desktop_id,
            error,
        )
        return generic, generic.recognize(entry, command), ()
