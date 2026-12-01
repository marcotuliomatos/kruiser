from __future__ import annotations

from typing import Protocol

from PySide6.QtCore import QProcess

from kruiser.application_registry import (
    ApplicationRegistryError,
    launch_application,
)
from kruiser.desktop_entries import ExecParseError, forward_local_file
from kruiser.domain import (
    ApplicationLaunch,
    Browser,
    LaunchCommand,
    LaunchRequest,
    Profile,
)
from kruiser.i18n import _
from kruiser.providers.base import ProviderLaunchError


def build_launch_command(
    browser: Browser, profile: Profile, url: str
) -> LaunchRequest:
    # Provider modules pull in browser-specific parsers (SQLite, archive
    # handling, etc.). They are needed only when a launch command is built.
    from kruiser.providers import PROVIDERS_BY_ID

    provider = PROVIDERS_BY_ID.get(browser.provider_type)
    if provider is None:
        raise LaunchError("The selected browser provider is unavailable.")
    try:
        return provider.build_launch_command(browser, profile, url)
    except (ExecParseError, ProviderLaunchError) as error:
        raise LaunchError(str(error)) from error


class ProcessLauncher:
    def launch(self, request: LaunchRequest) -> str | None:
        if isinstance(request, ApplicationLaunch):
            try:
                return launch_application(request.desktop_id, request.uris)
            except ApplicationRegistryError:
                return _("Could not access the desktop application registry.")
        return self._launch_process(request)

    @staticmethod
    def _launch_process(command: LaunchCommand) -> str | None:
        argv = forward_local_file((command.program, *command.arguments))
        started, _process_id = QProcess.startDetached(argv[0], list(argv[1:]))
        return None if started else _("Could not start the selected browser.")


class LaunchError(ValueError):
    pass


class Launcher(Protocol):
    def launch(self, request: LaunchRequest) -> str | None: ...
