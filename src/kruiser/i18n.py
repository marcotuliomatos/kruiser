from __future__ import annotations

import gettext
import logging
import os
from pathlib import Path

from kruiser.constants import TRANSLATION_DOMAIN

LOG = logging.getLogger(__name__)


def locale_directories() -> tuple[Path, ...]:
    configured_home = os.environ.get("XDG_DATA_HOME", "")
    data_home = (
        Path(configured_home)
        if Path(configured_home).is_absolute()
        else Path.home() / ".local/share"
    )

    configured_dirs = os.environ.get("XDG_DATA_DIRS", "")
    data_dirs = configured_dirs.split(":") if configured_dirs else [
        "/usr/local/share",
        "/usr/share",
    ]

    directories: list[Path] = []
    for base in (data_home, *(Path(value) for value in data_dirs if value)):
        if not base.is_absolute():
            continue
        locale_dir = base / "locale"
        if locale_dir not in directories:
            directories.append(locale_dir)
    return tuple(directories)


def _languages_from_environment() -> tuple[str, ...] | None:
    language = os.environ.get("LANGUAGE", "")
    if language:
        return tuple(value for value in language.split(":") if value)

    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(variable, "")
        if value:
            return (value,)
    return None


def load_translation() -> gettext.NullTranslations:
    for locale_dir in locale_directories():
        try:
            translation = gettext.translation(
                TRANSLATION_DOMAIN,
                localedir=locale_dir,
                languages=_languages_from_environment(),
            )
        except FileNotFoundError:
            continue
        except OSError as error:
            LOG.warning("Could not load translations from %s: %s", locale_dir, error)
            continue
        return translation
    return gettext.NullTranslations()


_translation = load_translation()
_ = _translation.gettext
ngettext = _translation.ngettext
