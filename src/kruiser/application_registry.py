from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from kruiser.constants import APP_ID
from kruiser.domain import DesktopEntry
from kruiser.i18n import _

LOG = logging.getLogger(__name__)
_HANDLER_TYPES = (
    "x-scheme-handler/http",
    "x-scheme-handler/https",
)


class ApplicationRegistryError(RuntimeError):
    pass


def _gio() -> tuple[Any, Any]:
    try:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError) as error:
        raise ApplicationRegistryError(
            "PyGObject/GIO is required to discover and launch applications."
        ) from error
    return Gio, GLib


def _desktop_app_info_type() -> Any:
    try:
        import gi

        gi.require_version("GioUnix", "2.0")
        from gi.repository import GioUnix
    except (ImportError, ValueError):
        Gio, _GLib = _gio()
        legacy_type = getattr(Gio, "DesktopAppInfo", None)
        if legacy_type is None:
            raise ApplicationRegistryError(
                "GIO DesktopAppInfo support is unavailable."
            )
        return legacy_type
    else:
        return GioUnix.DesktopAppInfo


def _icon_name(app_info: Any) -> str:
    icon = app_info.get_icon()
    if icon is None:
        return ""
    serialized = icon.to_string()
    return "" if serialized is None else serialized


def _entry_from_app_info(
    app_info: Any, *, desktop_id: str | None = None
) -> DesktopEntry | None:
    app_id = desktop_id or app_info.get_id()
    if not app_id or app_id == f"{APP_ID}.desktop" or not app_info.should_show():
        return None

    # Generic launch is performed through GIO, so a command line is needed
    # only when Kruiser recognizes a browser family and adds profile flags.
    commandline = app_info.get_commandline() or app_info.get_executable() or ""

    filename_getter = getattr(app_info, "get_filename", None)
    filename = filename_getter() if callable(filename_getter) else None
    return DesktopEntry(
        desktop_id=app_id,
        display_name=(
            app_info.get_name() or app_info.get_display_name() or app_id
        ),
        icon_name=_icon_name(app_info),
        exec_line=commandline,
        path=Path(filename) if filename else None,
    )


def discover_applications() -> tuple[tuple[DesktopEntry, ...], tuple[str, ...]]:
    Gio, GLib = _gio()
    app_infos: list[Any] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()

    for handler_type in _HANDLER_TYPES:
        try:
            candidates = Gio.AppInfo.get_all_for_type(handler_type)
        except GLib.Error as error:
            LOG.warning(
                "Could not query handlers for %s: %s", handler_type, error
            )
            warnings.append(_("Could not query registered web browsers."))
            continue
        for app_info in candidates:
            app_id = app_info.get_id()
            if not app_id or app_id in seen_ids:
                continue
            seen_ids.add(app_id)
            app_infos.append(app_info)

    entries = tuple(
        entry
        for app_info in app_infos
        if (entry := _entry_from_app_info(app_info)) is not None
    )
    return entries, tuple(dict.fromkeys(warnings))


def current_desktop_entry_path(desktop_id: str) -> Path | None:
    """Return the desktop file currently selected by GIO for an ID."""
    _Gio, GLib = _gio()
    try:
        app_info = _desktop_app_info_type().new(desktop_id)
    except (GLib.Error, TypeError):
        return None
    if app_info is None:
        return None
    filename_getter = getattr(app_info, "get_filename", None)
    filename = filename_getter() if callable(filename_getter) else None
    return Path(filename) if filename else None


def launch_application(desktop_id: str, uris: Sequence[str]) -> str | None:
    _Gio, GLib = _gio()
    try:
        app_info = _desktop_app_info_type().new(desktop_id)
    except (GLib.Error, TypeError) as error:
        LOG.warning("Could not load desktop entry %s: %s", desktop_id, error)
        return _("The selected application is no longer registered.")
    if app_info is None:
        return _("The selected application is no longer registered.")
    try:
        launched = app_info.launch_uris(list(uris), None)
    except GLib.Error as error:
        LOG.warning("Could not launch %s through GIO: %s", desktop_id, error)
        return _("Could not start the selected browser.")
    return None if launched else _("Could not start the selected browser.")
