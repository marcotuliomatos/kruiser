from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from importlib import resources
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from kruiser.constants import APP_ID

DESKTOP_FILENAME = f"{APP_ID}.desktop"
DESKTOP_TEMPLATE_RESOURCE = f"{DESKTOP_FILENAME}.in"
MANAGED_KEY = "X-Kruiser-Managed=true"
_EXECUTABLE_PLACEHOLDER = "@KRUISER_EXECUTABLE@"
_DEFAULT_DATA_HOME = Path(".local/share")
_HANDLER_SETTINGS = (
    ("default-web-browser",),
    ("default-url-scheme-handler", "http"),
    ("default-url-scheme-handler", "https"),
)


class DesktopIntegrationError(RuntimeError):
    pass


def _usable_launcher(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def resolve_launcher(
    argv0: str | None = None, *, environment: Mapping[str, str] | None = None
) -> Path:
    """Find the persistent executable to record in the desktop entry."""
    values = os.environ if environment is None else environment
    appdir = Path(values.get("APPDIR", ""))
    # A native Kruiser can inherit APPIMAGE and APPDIR from its caller.
    if appdir.is_absolute() and Path(__file__).resolve().is_relative_to(appdir.resolve()):
        image = Path(values.get("APPIMAGE", ""))
        if image.is_absolute() and _usable_launcher(image):
            return image
        raise DesktopIntegrationError("Could not locate the running Kruiser AppImage.")

    invoked_as = sys.argv[0] if argv0 is None else argv0
    invoked_path = Path(invoked_as)
    candidate: Path | None = None

    if invoked_path.name == "kruiser":
        if invoked_path.is_absolute() or invoked_path.parent != Path("."):
            candidate = Path(os.path.abspath(invoked_path))
        elif located := shutil.which(invoked_as):
            candidate = Path(os.path.abspath(located))
        if candidate is not None and _usable_launcher(candidate):
            return candidate

    try:
        installed_distribution = distribution("kruiser")
    except PackageNotFoundError as error:
        raise DesktopIntegrationError(
            "Could not locate the installed Kruiser launcher."
        ) from error

    for installed_file in installed_distribution.files or ():
        if installed_file.name != "kruiser":
            continue
        candidate = Path(
            os.path.abspath(installed_distribution.locate_file(installed_file))
        )
        if _usable_launcher(candidate):
            return candidate

    raise DesktopIntegrationError(
        "Could not locate the installed Kruiser launcher."
    )


def _desktop_executable(path: Path) -> str:
    value = os.fspath(path)
    if not path.is_absolute():
        raise DesktopIntegrationError("The Kruiser launcher path is not absolute.")
    if any(character in value for character in ("\n", "\r", "=", "%")):
        raise DesktopIntegrationError(
            "The Kruiser launcher path cannot be represented in a desktop file."
        )

    reserved = set(" \t\"'\\><~|&;$*?#()`")
    if not any(character in reserved for character in value):
        return value

    escaped = value.replace("\\", "\\\\\\\\")
    for character in ('"', "`", "$"):
        escaped = escaped.replace(character, f"\\{character}")
    return f'"{escaped}"'


def _desktop_template_text() -> str:
    packaged_template = resources.files("kruiser").joinpath(
        DESKTOP_TEMPLATE_RESOURCE
    )
    try:
        return packaged_template.read_text(encoding="utf-8")
    except FileNotFoundError:
        source_template = (
            Path(__file__).resolve().parents[2]
            / "io.github.marcotuliomatos.kruiser.desktop.in"
        )
        try:
            return source_template.read_text(encoding="utf-8")
        except OSError as error:
            raise DesktopIntegrationError(
                "Could not read the Kruiser desktop template."
            ) from error


def render_desktop(template: str, launcher: Path) -> str:
    occurrence_count = template.count(_EXECUTABLE_PLACEHOLDER)
    if occurrence_count != 2:
        raise DesktopIntegrationError(
            "The Kruiser desktop template does not contain the expected "
            "executable placeholders."
        )
    header = "[Desktop Entry]\n"
    if not template.startswith(header):
        raise DesktopIntegrationError(
            "The Kruiser desktop template has an invalid header."
        )
    rendered = template.replace(
        _EXECUTABLE_PLACEHOLDER, _desktop_executable(launcher)
    )
    return rendered.replace(header, f"{header}{MANAGED_KEY}\n", 1)


def desktop_path(environment: Mapping[str, str] | None = None) -> Path:
    values = os.environ if environment is None else environment
    configured = values.get("XDG_DATA_HOME", "")
    if configured and Path(configured).is_absolute():
        data_home = Path(configured)
    else:
        home = values.get("HOME", "")
        if not home or not Path(home).is_absolute():
            raise DesktopIntegrationError(
                "Could not determine the user's data directory."
            )
        data_home = Path(home) / _DEFAULT_DATA_HOME
    return data_home / "applications" / DESKTOP_FILENAME


def _require_tool(name: str) -> str:
    if executable := shutil.which(name):
        return executable
    raise DesktopIntegrationError(f"Required program '{name}' was not found.")


def _run(command: list[str], *, capture_output: bool = False) -> str:
    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=capture_output,
            text=True,
        )
    except OSError as error:
        raise DesktopIntegrationError(
            f"Could not execute '{command[0]}': {error}"
        ) from error
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "").strip()
        suffix = f": {detail}" if detail else ""
        raise DesktopIntegrationError(
            f"Command '{command[0]}' failed{suffix}"
        ) from error
    return completed.stdout.strip() if completed.stdout else ""


def _write_desktop(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as temporary:
            temporary.write(content)
            temporary_path = Path(temporary.name)
        temporary_path.chmod(0o644)
        temporary_path.replace(path)
    except OSError as error:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise DesktopIntegrationError(
            f"Could not write the desktop file '{path}': {error}"
        ) from error


def register_desktop(
    *,
    argv0: str | None = None,
    environment: Mapping[str, str] | None = None,
) -> Path:
    launcher = resolve_launcher(argv0, environment=environment)
    destination = desktop_path(environment)
    update_database = _require_tool("update-desktop-database")
    xdg_settings = _require_tool("xdg-settings")
    content = render_desktop(_desktop_template_text(), launcher)

    _write_desktop(destination, content)
    _run([update_database, str(destination.parent)])
    for setting in _HANDLER_SETTINGS:
        _run([xdg_settings, "set", *setting, DESKTOP_FILENAME])
    return destination


def unregister_desktop(
    *, environment: Mapping[str, str] | None = None
) -> Path | None:
    destination = desktop_path(environment)
    update_database = _require_tool("update-desktop-database")
    xdg_settings = _require_tool("xdg-settings")

    for setting in _HANDLER_SETTINGS:
        current = _run([xdg_settings, "get", *setting], capture_output=True)
        if current == DESKTOP_FILENAME:
            raise DesktopIntegrationError(
                "Kruiser is still a default handler; choose another default "
                "browser before unregistering it."
            )

    if not destination.exists():
        return None
    try:
        content = destination.read_text(encoding="utf-8")
    except OSError as error:
        raise DesktopIntegrationError(
            f"Could not read the desktop file '{destination}': {error}"
        ) from error
    if MANAGED_KEY not in content.splitlines():
        raise DesktopIntegrationError(
            f"Refusing to remove an unmanaged desktop file: '{destination}'."
        )
    try:
        destination.unlink()
    except OSError as error:
        raise DesktopIntegrationError(
            f"Could not remove the desktop file '{destination}': {error}"
        ) from error
    _run([update_database, str(destination.parent)])
    return destination
