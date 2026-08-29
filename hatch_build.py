# SPDX-FileCopyrightText: 2026 Marco Matos <pessoal@marcomatos.com.br>
# SPDX-License-Identifier: GPL-3.0-only

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    """Build KDE translations and metadata into the wheel data directory."""

    _temporary_directory: tempfile.TemporaryDirectory[str] | None = None

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        del version
        if self.target_name != "wheel":
            return

        self._cleanup()
        self._temporary_directory = tempfile.TemporaryDirectory(
            prefix="kruiser-wheel-data-"
        )
        staging_root = Path(self._temporary_directory.name)

        try:
            self._compile_translations(staging_root / "locale")
            self._render_metadata(staging_root)
        except Exception:
            self._cleanup()
            raise

        shared_data = build_data.setdefault("shared_data", {})
        shared_data[str(staging_root / "locale")] = "share/locale"
        shared_data[str(staging_root / "applications")] = (
            "share/applications"
        )
        shared_data[str(staging_root / "metainfo")] = "share/metainfo"

    def finalize(
        self,
        version: str,
        build_data: dict[str, Any],
        artifact_path: str,
    ) -> None:
        del version, build_data, artifact_path
        self._cleanup()

    def _compile_translations(self, locale_root: Path) -> None:
        msgfmt = shutil.which("msgfmt")
        if msgfmt is None:
            raise RuntimeError(
                "GNU gettext's msgfmt is required to build a Kruiser wheel."
            )

        catalogs = sorted((Path(self.root) / "po").glob("*/kruiser.po"))
        if not catalogs:
            raise RuntimeError("No po/<locale>/kruiser.po catalogs were found.")

        for catalog in catalogs:
            destination = (
                locale_root
                / catalog.parent.name
                / "LC_MESSAGES"
                / "kruiser.mo"
            )
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [
                    msgfmt,
                    "--check",
                    "--check-format",
                    "--output-file",
                    str(destination),
                    str(catalog),
                ],
                check=True,
            )

    def _render_metadata(self, staging_root: Path) -> None:
        self._render_template(
            "io.github.marcotuliomatos.kruiser.desktop.in",
            staging_root
            / "applications"
            / "io.github.marcotuliomatos.kruiser.desktop",
            "@KRUISER_EXECUTABLE@",
            "kruiser",
            expected_occurrences=2,
        )
        self._render_template(
            "io.github.marcotuliomatos.kruiser.metainfo.xml.in",
            staging_root
            / "metainfo"
            / "io.github.marcotuliomatos.kruiser.metainfo.xml",
            "@PROJECT_VERSION@",
            str(self.metadata.version),
            expected_occurrences=1,
        )

    def _render_template(
        self,
        source_name: str,
        destination: Path,
        placeholder: str,
        value: str,
        *,
        expected_occurrences: int,
    ) -> None:
        source = Path(self.root) / source_name
        content = source.read_text(encoding="utf-8")
        occurrence_count = content.count(placeholder)
        if occurrence_count != expected_occurrences:
            raise RuntimeError(
                f"{source_name} contains {occurrence_count} occurrences of "
                f"{placeholder}; expected {expected_occurrences}."
            )
        rendered = content.replace(placeholder, value)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")

    def _cleanup(self) -> None:
        if self._temporary_directory is not None:
            self._temporary_directory.cleanup()
            self._temporary_directory = None
