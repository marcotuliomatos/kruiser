from __future__ import annotations

import json
import re
import struct
from collections.abc import Mapping, Sequence
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any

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

ID: ProviderType = "chromium"
SUPPORTS_INTERNAL_DEFAULT_PROFILE = False

_AVATAR_URL_PATTERN = re.compile(
    r"(?:chrome|edge)://theme/IDR_PROFILE_AVATAR_(?P<index>\d+)"
)
_PACKAGED_AVATAR_GROUPS = (
    (0, 26, (38, 31)),
    (27, 55, (96, 96)),
)

INSTALLATIONS = {
    "chromium-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("chromium"), "xdg_config"),),
        executable_names=("chromium", "chromium-browser"),
        resource_paths=(
            Path("/usr/lib/chromium/chrome_100_percent.pak"),
            Path("/usr/lib/chromium-browser/chrome_100_percent.pak"),
        ),
    ),
    "chromium-flatpak": Installation(
        kind="flatpak",
        package_id="org.chromium.Chromium",
        profile_roots=(
            ProfileRoot(Path(".var/app/org.chromium.Chromium/config/chromium")),
        ),
        resource_paths=(Path("chromium/chrome_100_percent.pak"),),
    ),
    "chromium-snap": Installation(
        kind="snap",
        package_id="chromium",
        profile_roots=(
            ProfileRoot(Path("snap/chromium/common/chromium")),
        ),
        resource_paths=(
            Path(
                "/snap/chromium/current/usr/lib/chromium-browser/"
                "chrome_100_percent.pak"
            ),
        ),
    ),
    "google-chrome-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("google-chrome"), "xdg_config"),),
        executable_names=("google-chrome", "google-chrome-stable"),
        resource_paths=(
            Path("/opt/google/chrome/chrome_100_percent.pak"),
        ),
    ),
    "google-chrome-flatpak": Installation(
        kind="flatpak",
        package_id="com.google.Chrome",
        profile_roots=(
            ProfileRoot(Path(".var/app/com.google.Chrome/config/google-chrome")),
        ),
        resource_paths=(Path("extra/chrome_100_percent.pak"),),
    ),
    "brave-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path("BraveSoftware/Brave-Browser"), "xdg_config"),
        ),
        executable_names=("brave", "brave-browser", "brave-browser-stable"),
        resource_paths=(
            Path("/opt/brave.com/brave/chrome_100_percent.pak"),
        ),
    ),
    "brave-flatpak": Installation(
        kind="flatpak",
        package_id="com.brave.Browser",
        profile_roots=(
            ProfileRoot(
                Path(
                    ".var/app/com.brave.Browser/config/"
                    "BraveSoftware/Brave-Browser"
                )
            ),
        ),
        resource_paths=(Path("brave/chrome_100_percent.pak"),),
    ),
    "brave-snap": Installation(
        kind="snap",
        package_id="brave",
        profile_roots=(
            ProfileRoot(Path("snap/brave/common/BraveSoftware/Brave-Browser")),
        ),
        resource_paths=(
            Path(
                "/snap/brave/current/opt/brave.com/brave/"
                "chrome_100_percent.pak"
            ),
        ),
    ),
    "vivaldi-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("vivaldi"), "xdg_config"),),
        executable_names=("vivaldi", "vivaldi-stable"),
        resource_paths=(
            Path("/opt/vivaldi/chrome_100_percent.pak"),
        ),
    ),
    "vivaldi-flatpak": Installation(
        kind="flatpak",
        package_id="com.vivaldi.Vivaldi",
        profile_roots=(
            ProfileRoot(Path(".var/app/com.vivaldi.Vivaldi/config/vivaldi")),
        ),
        resource_paths=(Path("vivaldi/chrome_100_percent.pak"),),
    ),
    "vivaldi-snap": Installation(
        kind="snap",
        package_id="vivaldi",
        profile_roots=(
            ProfileRoot(Path("snap/vivaldi/current/.config/vivaldi")),
        ),
        resource_paths=(
            Path(
                "/snap/vivaldi/current/opt/vivaldi/"
                "chrome_100_percent.pak"
            ),
        ),
    ),
    "microsoft-edge-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path("microsoft-edge"), "xdg_config"),
        ),
        executable_names=("microsoft-edge", "microsoft-edge-stable"),
        resource_paths=(
            Path("/opt/microsoft/msedge/chrome_100_percent.pak"),
        ),
    ),
    "microsoft-edge-beta-flatpak": Installation(
        kind="flatpak",
        package_id="com.microsoft.Edge",
        profile_roots=(
            ProfileRoot(
                Path(".var/app/com.microsoft.Edge/config/microsoft-edge-beta")
            ),
        ),
        resource_paths=(Path("extra/chrome_100_percent.pak"),),
    ),
    "ungoogled-chromium-flatpak": Installation(
        kind="flatpak",
        package_id="io.github.ungoogled_software.ungoogled_chromium",
        profile_roots=(
            ProfileRoot(
                Path(
                    ".var/app/io.github.ungoogled_software."
                    "ungoogled_chromium/config/chromium"
                )
            ),
        ),
        resource_paths=(Path("chromium/chrome_100_percent.pak"),),
    ),
    "opera-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("opera"), "xdg_config"),),
        executable_names=("opera", "opera-stable"),
        resource_paths=(
            Path("/usr/lib/x86_64-linux-gnu/opera-stable/chrome_100_percent.pak"),
        ),
    ),
    "opera-flatpak": Installation(
        kind="flatpak",
        package_id="com.opera.Opera",
        profile_roots=(
            ProfileRoot(Path(".var/app/com.opera.Opera/config/opera")),
        ),
        resource_paths=(Path("opera/chrome_100_percent.pak"),),
    ),
    "opera-snap": Installation(
        kind="snap",
        package_id="opera",
        profile_roots=(
            ProfileRoot(Path("snap/opera/current/.config/opera")),
        ),
        resource_paths=(
            Path(
                "/snap/opera/current/usr/lib/x86_64-linux-gnu/opera/"
                "chrome_100_percent.pak"
            ),
        ),
    ),
    "opera-gx-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("opera-gx"), "xdg_config"),),
        executable_names=("opera-gx",),
        resource_paths=(
            Path(
                "/usr/lib/x86_64-linux-gnu/opera-gx-stable/"
                "chrome_100_percent.pak"
            ),
        ),
    ),
    "opera-gx-flatpak": Installation(
        kind="flatpak",
        package_id="com.opera.opera-gx",
        profile_roots=(
            ProfileRoot(Path(".var/app/com.opera.opera-gx/config/opera-gx")),
        ),
        resource_paths=(Path("opera-gx/chrome_100_percent.pak"),),
    ),
    "opera-gx-snap": Installation(
        kind="snap",
        package_id="opera-gx",
        profile_roots=(
            ProfileRoot(Path("snap/opera-gx/current/.config/opera-gx")),
        ),
    ),
    "thorium-native": Installation(
        kind="native",
        profile_roots=(ProfileRoot(Path("thorium"), "xdg_config"),),
        executable_names=("thorium", "thorium-browser"),
        resource_paths=(
            Path("/opt/chromium.org/thorium/chrome_100_percent.pak"),
        ),
    ),
    "yandex-browser-native": Installation(
        kind="native",
        profile_roots=(
            ProfileRoot(Path("yandex-browser"), "xdg_config"),
        ),
        executable_names=("yandex-browser-stable",),
        resource_paths=(Path("/opt/yandex/browser/chrome_100_percent.pak"),),
    ),
    "yandex-browser-flatpak": Installation(
        kind="flatpak",
        package_id="ru.yandex.Browser",
        profile_roots=(
            ProfileRoot(Path(".var/app/ru.yandex.Browser/config/yandex-browser")),
        ),
        resource_paths=(Path("opt/yandex/browser/chrome_100_percent.pak"),),
    ),
}


def recognize(entry: DesktopEntry, command: Sequence[str]) -> str | None:
    return recognize_installation(INSTALLATIONS, entry, command)


def command_prefix(
    entry: DesktopEntry, _command: Sequence[str]
) -> tuple[str, ...]:
    prefix = browser_command_prefix(entry)
    unsupported = {"--", "--profile-directory", "--user-data-dir"}
    if any(
        token.casefold() in unsupported
        or token.casefold().startswith(
            ("--profile-directory=", "--user-data-dir=")
        )
        for token in prefix[1:]
    ):
        raise ExecParseError("Exec already selects a Chromium profile")
    return prefix


def _environment_path(
    environment: Mapping[str, str], variable: str
) -> Path | None:
    value = environment.get(variable, "")
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else Path.cwd() / path


def discover_profiles(
    installation_id: str,
    *,
    command: Sequence[str],
    environment: Mapping[str, str],
    home: Path,
) -> tuple[Profile, ...]:
    installation = INSTALLATIONS[installation_id]
    avatar_pack = _find_avatar_pack(
        installation,
        command=command,
        environment=environment,
        home=home,
    )
    if installation.kind == "native":
        user_data_dir = _environment_path(
            environment, "CHROME_USER_DATA_DIR"
        )
        if user_data_dir is not None:
            return _read_profiles(
                user_data_dir,
                avatar_pack=avatar_pack,
            )

        config_home = _environment_path(environment, "CHROME_CONFIG_HOME")
        # Brave resolves its default profile root through XDG directly.
        if config_home is not None and installation_id != "brave-native":
            environment = {
                **environment,
                "XDG_CONFIG_HOME": str(config_home),
            }

    return discover_from_profile_roots(
        installation,
        lambda root: _read_profiles(root, avatar_pack=avatar_pack),
        environment=environment,
        home=home,
    )


def build_launch_command(
    browser: Browser, profile: Profile, url: str
) -> LaunchCommand:
    if not browser.command_prefix:
        raise ProviderLaunchError("The browser launch command is empty.")
    if profile.absolute_path is None:
        command = browser.command_prefix + (url,)
    elif profile.directory_name and profile.absolute_path.is_dir():
        command = browser.command_prefix + (
            f"--profile-directory={profile.directory_name}",
            url,
        )
    else:
        raise ProviderLaunchError(
            "The selected profile cannot be launched safely."
        )
    return LaunchCommand(program=command[0], arguments=command[1:])


def _safe_profile_directory(value: object) -> str | None:
    if (
        not isinstance(value, str)
        or not value
        or "\0" in value
        or value in {".", ".."}
    ):
        return None
    path = Path(value)
    if path.is_absolute() or len(path.parts) != 1:
        return None
    return value


def _profile_image_path(
    profile_path: Path, metadata: Mapping[str, Any] | None = None
) -> Path | None:
    file_names: list[str] = []
    if metadata is not None:
        configured_name = _safe_profile_directory(
            metadata.get("gaia_picture_file_name")
        )
        if configured_name is not None:
            file_names.append(configured_name)

    for fallback_name in (
        "Google Profile Picture.png",
        "Edge Profile Picture.png",
    ):
        if fallback_name not in file_names:
            file_names.append(fallback_name)

    return next(
        (
            image_path
            for file_name in file_names
            if (image_path := profile_path / file_name).is_file()
        ),
        None,
    )


def _find_avatar_pack(
    installation: Installation,
    *,
    command: Sequence[str],
    environment: Mapping[str, str],
    home: Path,
) -> Path | None:
    command_resource = executable_resource_path(
        command,
        Path("chrome_100_percent.pak"),
        environment=environment,
    )
    candidates = [
        *(path for path in (command_resource,) if path is not None),
        *installation_resource_paths(installation, home=home),
    ]
    return next((path for path in candidates if path.is_file()), None)


def _png_size(payload: bytes) -> tuple[int, int] | None:
    if len(payload) < 24 or not payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    return struct.unpack_from(">II", payload, 16)


def _pack_resources(pack_path: Path) -> tuple[tuple[int, bytes], ...] | None:
    try:
        stat = pack_path.stat()
    except OSError:
        return None
    return _cached_pack_resources(pack_path, stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=8)
def _cached_pack_resources(
    pack_path: Path, _modified_ns: int, _size: int
) -> tuple[tuple[int, bytes], ...] | None:
    try:
        pack = pack_path.read_bytes()
        version = struct.unpack_from("<I", pack)[0]
        if version == 4:
            resource_count, encoding = struct.unpack_from("<IB", pack, 4)
            alias_count = 0
            header_size = 9
        elif version == 5:
            encoding, resource_count, alias_count = struct.unpack_from(
                "<B3xHH", pack, 4
            )
            header_size = 12
        else:
            return None
        if encoding not in (0, 1, 2):
            return None
        table_end = (
            header_size + (resource_count + 1) * 6 + alias_count * 4
        )
        if table_end > len(pack):
            return None

        entries = [
            struct.unpack_from("<HI", pack, header_size + entry_index * 6)
            for entry_index in range(resource_count + 1)
        ]
        alias_offset = header_size + (resource_count + 1) * 6
        aliases = [
            struct.unpack_from("<HH", pack, alias_offset + index * 4)
            for index in range(alias_count)
        ]
        if entries[0][1] < table_end:
            return None
    except (OSError, struct.error):
        return None

    resources: dict[int, bytes] = {}
    for (resource_id, start), (_, end) in pairwise(entries):
        if not 0 <= start <= end <= len(pack):
            return None
        resources[resource_id] = pack[start:end]

    for resource_id, entry_index in aliases:
        if entry_index >= resource_count:
            return None
        aliased_id = entries[entry_index][0]
        payload = resources.get(aliased_id)
        if payload is None:
            return None
        resources[resource_id] = payload
    return tuple(sorted(resources.items()))


def _packaged_avatar(pack_path: Path | None, index: int) -> bytes | None:
    if pack_path is None or (resources := _pack_resources(pack_path)) is None:
        return None

    for first_index, last_index, expected_size in _PACKAGED_AVATAR_GROUPS:
        if not first_index <= index <= last_index:
            continue
        group_size = last_index - first_index + 1
        for start in range(len(resources) - group_size + 1):
            group = resources[start : start + group_size]
            first_resource_id = group[0][0]
            if all(
                resource_id == first_resource_id + offset
                and _png_size(payload) == expected_size
                for offset, (resource_id, payload) in enumerate(group)
            ):
                return group[index - first_index][1]
    return None


def _profile_avatar_data(
    metadata: Mapping[str, Any], avatar_pack: Path | None
) -> bytes | None:
    avatar_url = metadata.get("avatar_icon")
    if not isinstance(avatar_url, str):
        return None
    match = _AVATAR_URL_PATTERN.fullmatch(avatar_url)
    if match is None:
        return None
    return _packaged_avatar(avatar_pack, int(match.group("index")))


def _profiles_from_cache(
    user_data_dir: Path,
    local_state: dict[str, Any],
    avatar_pack: Path | None = None,
) -> tuple[Profile, ...] | None:
    profile_state = local_state.get("profile")
    if not isinstance(profile_state, dict):
        return None
    info_cache = profile_state.get("info_cache")
    if not isinstance(info_cache, dict):
        return None

    last_used = profile_state.get("last_used")
    profiles: list[Profile] = []
    profile_items = sorted(
        info_cache.items(),
        key=lambda item: (item[0] != "Default", str(item[0]).casefold()),
    )
    for raw_directory, raw_metadata in profile_items:
        directory = _safe_profile_directory(raw_directory)
        if directory is None or not isinstance(raw_metadata, dict):
            continue
        profile_path = user_data_dir / directory
        if not profile_path.is_dir():
            continue
        raw_name = raw_metadata.get("name")
        display_name = (
            raw_name if isinstance(raw_name, str) and raw_name else directory
        )
        image_path = _profile_image_path(profile_path, raw_metadata)
        profiles.append(
            Profile(
                id=directory,
                display_name=display_name,
                directory_name=directory,
                absolute_path=profile_path,
                image_path=image_path,
                image_data=(
                    None
                    if image_path is not None
                    else _profile_avatar_data(raw_metadata, avatar_pack)
                ),
                is_last_used=directory == last_used,
            )
        )
    return tuple(profiles)


def _fallback_profiles(user_data_dir: Path) -> tuple[Profile, ...]:
    candidates: list[Path] = []
    default = user_data_dir / "Default"
    if default.is_dir():
        candidates.append(default)
    if user_data_dir.is_dir():
        candidates.extend(
            path
            for path in sorted(user_data_dir.glob("Profile *"))
            if path.is_dir()
        )

    return tuple(
        Profile(
            id=path.name,
            display_name=path.name,
            directory_name=path.name,
            absolute_path=path,
            image_path=_profile_image_path(path),
        )
        for path in candidates
    )


def _read_profiles(
    user_data_dir: Path,
    avatar_pack: Path | None = None,
) -> tuple[Profile, ...]:
    local_state_path = user_data_dir / "Local State"
    if not local_state_path.is_file():
        return _fallback_profiles(user_data_dir)

    try:
        parsed = json.loads(local_state_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        fallback = _fallback_profiles(user_data_dir)
        if fallback:
            return fallback
        raise ProfileReadError(f"could not read Local State: {error}") from error

    if not isinstance(parsed, dict):
        fallback = _fallback_profiles(user_data_dir)
        if fallback:
            return fallback
        raise ProfileReadError("Local State does not contain a JSON object")

    cached_profiles = _profiles_from_cache(
        user_data_dir,
        parsed,
        avatar_pack=avatar_pack,
    )
    if cached_profiles is None:
        fallback = _fallback_profiles(user_data_dir)
        if fallback:
            return fallback
        raise ProfileReadError("Local State has no valid profile.info_cache")
    if cached_profiles:
        return cached_profiles
    return _fallback_profiles(user_data_dir)
