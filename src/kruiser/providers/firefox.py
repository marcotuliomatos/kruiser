from __future__ import annotations

import configparser
import re
import sqlite3
import struct
import zlib
from collections.abc import Mapping, Sequence
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from kruiser.desktop_entries import ExecParseError
from kruiser.domain import (
    Browser,
    DesktopEntry,
    LaunchCommand,
    Profile,
    ProviderType,
)
from kruiser.providers.base import (
    Installation,
    ProfileReadError,
    ProfileRoot,
    ProviderLaunchError,
    browser_command_prefix,
    discover_from_profile_roots,
    executable_resource_path,
    installation_resource_paths,
    recognize_installation,
)

ID: ProviderType = "firefox"
SUPPORTS_INTERNAL_DEFAULT_PROFILE = True

_RGB_COLOR_PATTERN = re.compile(
    r"rgba?\(\s*(?P<red>\d{1,3})\s*,\s*(?P<green>\d{1,3})\s*,\s*"
    r"(?P<blue>\d{1,3})(?:\s*,\s*(?:0(?:\.\d+)?|1(?:\.0+)?))?\s*\)"
)

INSTALLATIONS = {
    "firefox-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path(".mozilla/firefox")),
            ProfileRoot(Path("mozilla/firefox"), "xdg_config"),
        ),
        executable_names=("firefox", "firefox-esr"),
        resource_paths=(
            Path("/usr/lib/firefox/browser/omni.ja"),
            Path("/usr/lib64/firefox/browser/omni.ja"),
            Path("/usr/lib/firefox-esr/browser/omni.ja"),
        ),
    ),
    "firefox-flatpak": Installation(
        kind="flatpak",
        package_id="org.mozilla.firefox",
        profile_roots=(
            ProfileRoot(Path(".var/app/org.mozilla.firefox/.mozilla/firefox")),
            ProfileRoot(
                Path(".var/app/org.mozilla.firefox/config/mozilla/firefox")
            ),
        ),
        resource_paths=(Path("lib/firefox/browser/omni.ja"),),
    ),
    "firefox-snap": Installation(
        kind="snap",
        package_id="firefox",
        profile_roots=(
            ProfileRoot(Path("snap/firefox/common/.mozilla/firefox")),
        ),
        resource_paths=(
            Path("/snap/firefox/current/usr/lib/firefox/browser/omni.ja"),
        ),
    ),
    "librewolf-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path("librewolf/librewolf"), "xdg_config"),
            ProfileRoot(Path(".librewolf")),
        ),
        executable_names=("librewolf",),
        resource_paths=(
            Path("/usr/lib/librewolf/browser/omni.ja"),
            Path("/usr/lib64/librewolf/browser/omni.ja"),
        ),
    ),
    "librewolf-flatpak": Installation(
        kind="flatpak",
        package_id="io.gitlab.librewolf-community",
        profile_roots=(
            ProfileRoot(
                Path(
                    ".var/app/io.gitlab.librewolf-community/config/"
                    "librewolf/librewolf"
                )
            ),
            ProfileRoot(
                Path(".var/app/io.gitlab.librewolf-community/.librewolf")
            ),
        ),
        resource_paths=(Path("lib/librewolf/browser/omni.ja"),),
    ),
    "floorp-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path(".floorp")),),
        executable_names=("floorp",),
        resource_paths=(
            Path("/usr/lib/floorp/browser/omni.ja"),
            Path("/usr/lib64/floorp/browser/omni.ja"),
        ),
    ),
    "floorp-flatpak": Installation(
        kind="flatpak",
        package_id="one.ablaze.floorp",
        profile_roots=(
            ProfileRoot(Path(".var/app/one.ablaze.floorp/.floorp")),
        ),
        resource_paths=(Path("lib/floorp/browser/omni.ja"),),
    ),
    "zen-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path(".zen")),
            ProfileRoot(Path("zen"), "xdg_config"),
        ),
        executable_names=("zen", "zen-bin"),
    ),
    "zen-flatpak": Installation(
        kind="flatpak",
        package_id="app.zen_browser.zen",
        profile_roots=(
            ProfileRoot(Path(".var/app/app.zen_browser.zen/.zen")),
            ProfileRoot(Path(".var/app/app.zen_browser.zen/config/zen")),
        ),
        resource_paths=(Path("zen/browser/omni.ja"),),
    ),
    "waterfox-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path(".waterfox")),),
        executable_names=("waterfox",),
        resource_paths=(
            Path("/usr/lib/waterfox/browser/omni.ja"),
            Path("/usr/lib64/waterfox/browser/omni.ja"),
        ),
    ),
    "waterfox-flatpak": Installation(
        kind="flatpak",
        package_id="net.waterfox.waterfox",
        profile_roots=(
            ProfileRoot(Path(".var/app/net.waterfox.waterfox/.waterfox")),
        ),
        resource_paths=(Path("opt/waterfox/browser/omni.ja"),),
    ),
}


def recognize(entry: DesktopEntry, command: Sequence[str]) -> str | None:
    return recognize_installation(INSTALLATIONS, entry, command)


def command_prefix(
    entry: DesktopEntry, _command: Sequence[str]
) -> tuple[str, ...]:
    prefix = browser_command_prefix(entry)
    unsupported = {
        "--",
        "-p",
        "--profile",
        "-profile",
        "--profile-manager",
        "--profilemanager",
    }
    if any(
        token.casefold() in unsupported
        or token.casefold().startswith(("--profile=", "-profile="))
        for token in prefix[1:]
    ):
        raise ExecParseError("Exec already selects a Firefox profile")
    return prefix


def discover_profiles(
    installation_id: str,
    *,
    command: Sequence[str],
    environment: Mapping[str, str],
    home: Path,
) -> tuple[Profile, ...]:
    installation = INSTALLATIONS[installation_id]
    avatar_archive = _find_avatar_archive(
        installation,
        command=command,
        environment=environment,
        home=home,
    )
    return discover_from_profile_roots(
        installation,
        lambda root: _read_profiles(
            root,
            avatar_archive=avatar_archive,
        ),
        environment=environment,
        home=home,
    )


def build_launch_command(
    browser: Browser, profile: Profile, url: str
) -> LaunchCommand:
    if not browser.command_prefix:
        raise ProviderLaunchError("The browser launch command is empty.")

    command = browser.command_prefix
    if profile.absolute_path is None:
        command += (url,)
    elif profile.absolute_path.is_dir():
        command += ("--profile", str(profile.absolute_path), url,)
    else:
        raise ProviderLaunchError("The selected profile is no longer available.")
    return LaunchCommand(program=command[0], arguments=command[1:])


def _find_avatar_archive(
    installation: Installation,
    *,
    command: Sequence[str],
    environment: Mapping[str, str],
    home: Path,
) -> Path | None:
    command_resource = executable_resource_path(
        command,
        Path("browser/omni.ja"),
        environment=environment,
    )
    candidates = [
        *(path for path in (command_resource,) if path is not None),
        *installation_resource_paths(installation, home=home),
    ]
    return next((path for path in candidates if path.is_file()), None)


def _central_directory_offset(archive: Path) -> int | None:
    try:
        with archive.open("rb") as stream:
            prefix = stream.read(8)
            if prefix[4:8] == b"PK\x01\x02":
                return 4
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(max(0, size - 65_557))
            tail = stream.read()
    except OSError:
        return None
    end_record = tail.rfind(b"PK\x05\x06")
    if end_record < 0 or len(tail) - end_record < 22:
        return None
    return struct.unpack_from("<I", tail, end_record + 16)[0]


def _omnijar_entries(
    archive: Path,
) -> dict[str, tuple[int, int, int]] | None:
    try:
        stat = archive.stat()
    except OSError:
        return None
    return _cached_omnijar_entries(
        archive, stat.st_mtime_ns, stat.st_size
    )


@lru_cache(maxsize=8)
def _cached_omnijar_entries(
    archive: Path, _modified_ns: int, _size: int
) -> dict[str, tuple[int, int, int]] | None:
    central_offset = _central_directory_offset(archive)
    if central_offset is None:
        return None
    entries: dict[str, tuple[int, int, int]] = {}
    try:
        with archive.open("rb") as stream:
            stream.seek(central_offset)
            while stream.read(4) == b"PK\x01\x02":
                header = stream.read(42)
                if len(header) != 42:
                    return None
                values = struct.unpack("<6H3I5H2I", header)
                compression = values[3]
                compressed_size = values[7]
                name_size, extra_size, comment_size = values[9:12]
                local_offset = values[-1]
                name = stream.read(name_size).decode("utf-8")
                stream.seek(extra_size + comment_size, 1)
                entries[name] = (
                    local_offset,
                    compressed_size,
                    compression,
                )
    except (OSError, UnicodeError, struct.error):
        return None
    return entries


def _omnijar_entry(archive: Path | None, name: str) -> bytes | None:
    if archive is None or (entries := _omnijar_entries(archive)) is None:
        return None
    entry = entries.get(name)
    if entry is None:
        return None
    local_offset, compressed_size, compression = entry
    try:
        with archive.open("rb") as stream:
            stream.seek(local_offset)
            header = stream.read(30)
            if len(header) != 30 or header[:4] != b"PK\x03\x04":
                return None
            values = struct.unpack("<4s5H3I2H", header)
            name_size, extra_size = values[-2:]
            stream.seek(name_size + extra_size, 1)
            payload = stream.read(compressed_size)
    except (OSError, struct.error):
        return None
    if len(payload) != compressed_size:
        return None
    if compression == 0:
        return payload
    if compression == 8:
        try:
            return zlib.decompress(payload, -zlib.MAX_WBITS)
        except zlib.error:
            return None
    return None


def _standard_avatar_data(
    avatar_archive: Path | None,
    avatar: object,
    foreground: object = None,
    background: object = None,
) -> bytes | None:
    if (
        not isinstance(avatar, str)
        or not avatar
        or Path(avatar).name != avatar
    ):
        return None
    image_data = _omnijar_entry(
        avatar_archive,
        "chrome/browser/content/browser/profiles/assets/80_"
        f"{avatar}.svg",
    )
    if image_data is None:
        return None
    foreground_color = _svg_color(foreground, "#fbfbfe")
    background_color = _svg_color(background, "#2b2a33")
    return image_data.replace(
        b"context-fill", background_color.encode("ascii")
    ).replace(b"context-stroke", foreground_color.encode("ascii"))


def _svg_color(value: object, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    if re.fullmatch(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?", value):
        return value[:7]
    match = _RGB_COLOR_PATTERN.fullmatch(value)
    if match is None:
        return fallback
    components = tuple(
        int(match.group(name)) for name in ("red", "green", "blue")
    )
    if any(component > 255 for component in components):
        return fallback
    return "#{:02x}{:02x}{:02x}".format(*components)


def _read_profiles(
    profile_root: Path,
    avatar_archive: Path | None = None,
) -> tuple[Profile, ...]:
    profiles_file = profile_root / "profiles.ini"
    if not profiles_file.is_file():
        return ()

    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    try:
        parser.read_string(profiles_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, configparser.Error) as error:
        raise ProfileReadError(
            f"could not read {profiles_file.name}: {error}"
        ) from error

    if parser.defaults():
        raise ProfileReadError("profiles.ini contains unsupported default values")
    install_defaults = {
        parser[name]["Default"]
        for name in parser.sections()
        if name.startswith("Install")
        and parser[name].get("Default")
    }
    profile_sections = [
        (name, parser[name])
        for name in parser.sections()
        if name.startswith("Profile")
    ]
    selectable_paths = install_defaults or {
        section.get("Path", "")
        for _, section in profile_sections
        if section.get("ShowSelector") == "1"
    }
    selectable_groups = {
        section.get("StoreID", ""): section.get("Path", "")
        for _, section in profile_sections
        if section.get("StoreID")
        and section.get("Path", "") in selectable_paths
    }
    # Selectable Profiles rewrites the group's Path to the most recently
    # activated profile; legacy Default entries do not provide that guarantee.
    try:
        selectable_profiles = _read_selectable_profiles(
            profile_root,
            selectable_groups,
            avatar_archive=avatar_archive,
        )
    except ProfileReadError:
        selectable_profiles = ()
    if selectable_profiles:
        return selectable_profiles

    profiles: list[Profile] = []
    for _, section in profile_sections:
        try:
            raw_path = section["Path"]
            is_relative = section.getboolean("IsRelative", fallback=True)
        except (KeyError, ValueError):
            continue
        path = Path(raw_path)
        if not raw_path or is_relative == path.is_absolute():
            continue
        absolute_path = profile_root / path if is_relative else path
        if not absolute_path.is_dir():
            continue
        profiles.append(
            Profile(
                id=f"path:{path.as_posix()}",
                display_name=section.get("Name") or path.name,
                absolute_path=absolute_path,
            )
        )
    return tuple(profiles)


def _read_selectable_profiles(
    profile_root: Path,
    groups: Mapping[str, str],
    avatar_archive: Path | None = None,
) -> tuple[Profile, ...]:
    profiles: list[Profile] = []
    last_error: ProfileReadError | None = None
    for store_id, last_used_path in groups.items():
        if (
            not store_id
            or Path(store_id).name != store_id
            or not re.fullmatch(r"[A-Za-z0-9_-]+", store_id)
        ):
            last_error = ProfileReadError(
                "profiles.ini contains an invalid StoreID"
            )
            continue

        database = profile_root / "Profile Groups" / f"{store_id}.sqlite"
        if not database.is_file():
            continue
        try:
            with closing(
                sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
            ) as connection:
                columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(Profiles)")
                }
                avatar_expression = (
                    "avatar" if "avatar" in columns else "NULL"
                )
                foreground_expression = (
                    "themeFg" if "themeFg" in columns else "NULL"
                )
                background_expression = (
                    "themeBg" if "themeBg" in columns else "NULL"
                )
                for (
                    profile_id,
                    raw_path,
                    display_name,
                    avatar,
                    foreground,
                    background,
                ) in connection.execute(
                    "SELECT id, path, name, "
                    f"{avatar_expression}, {foreground_expression}, "
                    f"{background_expression} FROM Profiles "
                    "ORDER BY name COLLATE NOCASE, id"
                ):
                    if not isinstance(raw_path, str) or not raw_path:
                        continue
                    absolute_path = profile_root / raw_path
                    if not absolute_path.is_dir():
                        continue
                    if not isinstance(display_name, str) or not display_name:
                        display_name = Path(raw_path).name
                    image_path = (
                        profile_root
                        / "Profile Groups"
                        / "avatars"
                        / avatar
                        if isinstance(avatar, str)
                        and avatar
                        and Path(avatar).name == avatar
                        else None
                    )
                    if image_path is not None and not image_path.is_file():
                        image_path = None
                    image_data = (
                        None
                        if image_path is not None
                        else _standard_avatar_data(
                            avatar_archive,
                            avatar,
                            foreground,
                            background,
                        )
                    )
                    profiles.append(
                        Profile(
                            id=f"path:{Path(raw_path).as_posix()}",
                            display_name=display_name,
                            absolute_path=absolute_path,
                            alternate_ids=(f"{store_id}:{profile_id}",),
                            image_path=image_path,
                            image_data=image_data,
                            image_mime_type=(
                                "image/svg+xml"
                                if image_data is not None
                                else None
                            ),
                            is_last_used=raw_path == last_used_path,
                        )
                    )
        except (OSError, TypeError, sqlite3.Error) as error:
            last_error = ProfileReadError(
                f"could not read selectable profiles: {error}"
            )
    if profiles:
        return tuple(
            {profile.absolute_path: profile for profile in profiles}.values()
        )
    if last_error is not None:
        raise last_error
    return ()
