from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kruiser.desktop_entries import command_executable, command_prefix
from kruiser.domain import DesktopEntry, InstallationKind, Profile

ProfileBase = Literal["home", "xdg_config"]


@dataclass(frozen=True, slots=True)
class ProfileRoot:
    path: Path
    base: ProfileBase = "home"


@dataclass(frozen=True, slots=True)
class Installation:
    kind: InstallationKind
    profile_roots: tuple[ProfileRoot, ...]
    package_id: str | None = None
    executable_names: tuple[str, ...] = ()
    resource_paths: tuple[Path, ...] = ()


class ProfileReadError(ValueError):
    pass


class ProviderLaunchError(ValueError):
    pass


def command_installation_kind(command: Sequence[str]) -> InstallationKind:
    executable = Path(command_executable(command))
    if executable.name == "flatpak" and "run" in command:
        return "flatpak"
    if _snap_command_id(command) is not None:
        return "snap"
    return "native"


def recognize_installation(
    installations: Mapping[str, Installation],
    entry: DesktopEntry,
    command: Sequence[str],
) -> str | None:
    executable_name = Path(command_executable(command)).name.lower()
    kind = command_installation_kind(command)

    if kind in {"flatpak", "snap"}:
        package_id = (
            _known_package_id(installations, kind, command)
            if kind == "flatpak"
            else _snap_command_id(command)
        )
        return _packaged_installation(installations, kind, package_id)

    snap_desktop_id = _known_snap_desktop_id(installations, entry)
    if snap_desktop_id is not None:
        return _packaged_installation(installations, "snap", snap_desktop_id)

    matches = {
        installation_id
        for installation_id, installation in installations.items()
        if installation.kind == "native"
        and executable_name in installation.executable_names
    }
    return _only_match(matches)


def profile_roots(
    installation: Installation,
    *,
    environment: Mapping[str, str],
    home: Path,
) -> tuple[Path, ...]:
    configured = environment.get("XDG_CONFIG_HOME", "")
    config_home = Path(configured) if configured else home / ".config"
    if not config_home.is_absolute():
        config_home = home / ".config"

    return tuple(
        dict.fromkeys(
            (config_home if root.base == "xdg_config" else home) / root.path
            for root in installation.profile_roots
        )
    )


def installation_resource_paths(
    installation: Installation, *, home: Path
) -> tuple[Path, ...]:
    candidates = [
        path for path in installation.resource_paths if path.is_absolute()
    ]
    if installation.kind != "flatpak" or installation.package_id is None:
        return tuple(candidates)

    deployments = _flatpak_deployments(installation.package_id)
    if deployments is None:
        deployments = tuple(
            root / installation.package_id / "current/active"
            for root in (
                home / ".local/share/flatpak/app",
                Path("/var/lib/flatpak/app"),
            )
        )
    candidates.extend(
        deployment / "files" / path
        for deployment in deployments
        for path in installation.resource_paths
        if not path.is_absolute()
    )
    return tuple(dict.fromkeys(candidates))


def executable_resource_path(
    command: Sequence[str],
    relative_path: Path,
    *,
    environment: Mapping[str, str],
) -> Path | None:
    executable = command_executable(command)
    if not executable or Path(executable).name == "flatpak":
        return None
    executable_path = Path(executable)
    if not executable_path.is_absolute():
        resolved = shutil.which(executable, path=environment.get("PATH"))
        if resolved is None:
            return None
        executable_path = Path(resolved)
    try:
        return executable_path.resolve().parent / relative_path
    except OSError:
        return None


def _flatpak_deployments(package_id: str) -> tuple[Path, ...] | None:
    try:
        import gi

        gi.require_version("Flatpak", "1.0")
        from gi.repository import Flatpak, GLib
    except (ImportError, ValueError):
        return None

    installations = []
    try:
        installations.append(Flatpak.Installation.new_user(None))
    except GLib.Error:
        pass
    try:
        installations.extend(Flatpak.get_system_installations(None))
    except GLib.Error:
        pass

    deployments: list[Path] = []
    for flatpak_installation in installations:
        try:
            installed = flatpak_installation.get_current_installed_app(
                package_id, None
            )
        except GLib.Error:
            continue
        deploy_dir = None if installed is None else installed.get_deploy_dir()
        if deploy_dir:
            deployments.append(Path(deploy_dir))
    return tuple(dict.fromkeys(deployments))


def discover_from_profile_roots(
    installation: Installation,
    reader: Callable[[Path], tuple[Profile, ...]],
    *,
    environment: Mapping[str, str],
    home: Path,
) -> tuple[Profile, ...]:
    last_error: ProfileReadError | None = None
    for root in profile_roots(
        installation, environment=environment, home=home
    ):
        try:
            profiles = reader(root)
        except ProfileReadError as error:
            last_error = error
            continue
        if profiles:
            return profiles
    if last_error is not None:
        raise last_error
    return ()


def browser_command_prefix(entry: DesktopEntry) -> tuple[str, ...]:
    prefix = command_prefix(entry)
    if Path(command_executable(prefix)).name != "flatpak":
        return prefix
    forwarding_tokens = {"--file-forwarding", "@@u", "@@U", "@@"}
    return tuple(token for token in prefix if token not in forwarding_tokens)


def _packaged_installation(
    installations: Mapping[str, Installation],
    kind: InstallationKind,
    package_id: str | None,
) -> str | None:
    if package_id is None:
        return None
    matches = {
        installation_id
        for installation_id, installation in installations.items()
        if installation.kind == kind and installation.package_id == package_id
    }
    return _only_match(matches)


def _only_match(matches: set[str]) -> str | None:
    if len(matches) > 1:
        raise RuntimeError("ambiguous browser installation metadata")
    return next(iter(matches), None)


def _known_package_id(
    installations: Mapping[str, Installation],
    kind: InstallationKind,
    command: Sequence[str],
) -> str | None:
    package_ids = {
        installation.package_id
        for installation in installations.values()
        if installation.kind == kind and installation.package_id is not None
    }
    return next((token for token in command if token in package_ids), None)


def _snap_command_id(command: Sequence[str]) -> str | None:
    executable_path = Path(command_executable(command))
    if executable_path.parent == Path("/snap/bin"):
        return executable_path.name.split(".", 1)[0]

    if executable_path.name == "snap" and "run" in command:
        run_index = command.index("run")
        return next(
            (
                token.split(".", 1)[0]
                for token in command[run_index + 1 :]
                if not token.startswith("-")
            ),
            None,
        )
    return None


def _known_snap_desktop_id(
    installations: Mapping[str, Installation], entry: DesktopEntry
) -> str | None:
    desktop_id = entry.desktop_id.lower()
    return next(
        (
            installation.package_id
            for installation in installations.values()
            if installation.kind == "snap"
            and installation.package_id is not None
            and desktop_id.startswith(f"{installation.package_id.lower()}_")
        ),
        None,
    )
