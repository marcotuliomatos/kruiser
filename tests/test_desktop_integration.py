from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kruiser.__main__ as main_module
from kruiser.constants import APP_ID
from kruiser.desktop_integration import (
    DESKTOP_FILENAME,
    MANAGED_KEY,
    DesktopIntegrationError,
    _desktop_template_text,
    desktop_path,
    register_desktop,
    render_desktop,
    resolve_launcher,
    unregister_desktop,
)

TEMPLATE = """[Desktop Entry]
Type=Application
Exec=@KRUISER_EXECUTABLE@ %u

[Desktop Action Choose]
Exec=@KRUISER_EXECUTABLE@ --choose %u
"""


class DesktopRenderingTests(unittest.TestCase):
    def test_renders_both_commands_with_an_absolute_launcher(self) -> None:
        rendered = render_desktop(TEMPLATE, Path("/opt/Kruiser/bin/kruiser"))

        self.assertIn(f"[Desktop Entry]\n{MANAGED_KEY}\n", rendered)
        self.assertEqual(rendered.count("/opt/Kruiser/bin/kruiser"), 2)
        self.assertNotIn("@KRUISER_EXECUTABLE@", rendered)

    def test_quotes_a_launcher_path_containing_spaces(self) -> None:
        rendered = render_desktop(
            TEMPLATE, Path("/home/Example User/bin/kruiser")
        )

        self.assertIn('Exec="/home/Example User/bin/kruiser" %u', rendered)

    def test_rejects_a_relative_launcher(self) -> None:
        with self.assertRaises(DesktopIntegrationError):
            render_desktop(TEMPLATE, Path("bin/kruiser"))

    @unittest.skipUnless(
        shutil.which("desktop-file-validate"),
        "desktop-file-validate is not installed",
    )
    def test_complete_generated_desktop_file_is_valid(self) -> None:
        validator = shutil.which("desktop-file-validate")
        assert validator is not None
        with tempfile.TemporaryDirectory() as temporary:
            desktop_file = Path(temporary) / DESKTOP_FILENAME
            desktop_file.write_text(
                render_desktop(
                    _desktop_template_text(),
                    Path("/home/Example User/bin/kruiser"),
                ),
                encoding="utf-8",
            )

            subprocess.run(
                [validator, str(desktop_file)],
                check=True,
                capture_output=True,
                text=True,
            )


class LauncherResolutionTests(unittest.TestCase):
    def test_appimage_registration_uses_the_external_image(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = root / "Kruiser Portable.AppImage"
            image.touch(mode=0o755)
            mount = root / "mount"
            environment = {"APPDIR": str(mount), "APPIMAGE": str(image)}
            launcher = mount / "usr/bin/kruiser"
            with patch("kruiser.desktop_integration.__file__", str(mount / "usr/lib/kruiser/desktop_integration.py")):
                self.assertEqual(resolve_launcher(str(launcher), environment=environment), image)
                image.unlink()
                with self.assertRaises(DesktopIntegrationError):
                    resolve_launcher(str(launcher), environment=environment)

    def test_native_launcher_ignores_another_appimages_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            launcher = root / "kruiser"
            launcher.touch(mode=0o755)
            image = root / "Editor.AppImage"
            image.touch(mode=0o755)
            environment = {"APPDIR": str(root / "mount"), "APPIMAGE": str(image)}
            self.assertEqual(resolve_launcher(str(launcher), environment=environment), launcher)

    def test_preserves_an_absolute_launcher_symlink_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "environment" / "bin" / "kruiser"
            target.parent.mkdir(parents=True)
            target.write_text("#!/bin/sh\n", encoding="utf-8")
            target.chmod(0o755)
            link = root / "bin" / "kruiser"
            link.parent.mkdir()
            link.symlink_to(target)

            self.assertEqual(resolve_launcher(str(link)), link)

    def test_finds_the_recorded_launcher_for_module_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            launcher = Path(temporary) / "bin" / "kruiser"
            launcher.parent.mkdir()
            launcher.write_text("#!/bin/sh\n", encoding="utf-8")
            launcher.chmod(0o755)
            installed_file = type(
                "InstalledFile", (), {"name": "kruiser"}
            )()
            installed_distribution = type(
                "InstalledDistribution",
                (),
                {
                    "files": (installed_file,),
                    "locate_file": staticmethod(lambda _file: launcher),
                },
            )()

            with patch(
                "kruiser.desktop_integration.distribution",
                return_value=installed_distribution,
            ):
                resolved = resolve_launcher("/prefix/kruiser/__main__.py")

            self.assertEqual(resolved, launcher)


class DesktopRegistrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.environment = {
            "HOME": str(self.root / "home"),
            "XDG_DATA_HOME": str(self.root / "data"),
        }
        self.launcher = self.root / "prefix with spaces" / "bin" / "kruiser"
        self.commands: list[tuple[list[str], bool]] = []

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def completed_process(
        self,
        command: list[str],
        *,
        check: bool,
        capture_output: bool,
        text: bool,
    ) -> subprocess.CompletedProcess[str]:
        del check, text
        self.commands.append((command, capture_output))
        return subprocess.CompletedProcess(command, 0, stdout="firefox.desktop\n")

    def register(self) -> Path:
        with (
            patch(
                "kruiser.desktop_integration.resolve_launcher",
                return_value=self.launcher,
            ),
            patch(
                "kruiser.desktop_integration._desktop_template_text",
                return_value=TEMPLATE,
            ),
            patch(
                "kruiser.desktop_integration._require_tool",
                side_effect=lambda name: f"/usr/bin/{name}",
            ),
            patch(
                "kruiser.desktop_integration.subprocess.run",
                side_effect=self.completed_process,
            ),
        ):
            return register_desktop(environment=self.environment)

    def test_registers_an_absolute_launcher_and_all_handler_types(self) -> None:
        destination = self.register()
        content = destination.read_text(encoding="utf-8")

        self.assertEqual(destination, desktop_path(self.environment))
        self.assertIn(f"[Desktop Entry]\n{MANAGED_KEY}\n", content)
        self.assertEqual(content.count(str(self.launcher)), 2)
        self.assertEqual(
            [command for command, _capture in self.commands],
            [
                ["/usr/bin/update-desktop-database", str(destination.parent)],
                [
                    "/usr/bin/xdg-settings",
                    "set",
                    "default-web-browser",
                    DESKTOP_FILENAME,
                ],
                [
                    "/usr/bin/xdg-settings",
                    "set",
                    "default-url-scheme-handler",
                    "http",
                    DESKTOP_FILENAME,
                ],
                [
                    "/usr/bin/xdg-settings",
                    "set",
                    "default-url-scheme-handler",
                    "https",
                    DESKTOP_FILENAME,
                ],
            ],
        )

    def test_registration_is_idempotent(self) -> None:
        destination = self.register()
        first_content = destination.read_text(encoding="utf-8")

        self.commands.clear()
        second_destination = self.register()

        self.assertEqual(second_destination, destination)
        self.assertEqual(
            second_destination.read_text(encoding="utf-8"), first_content
        )

    def test_unregister_removes_only_a_managed_desktop_file(self) -> None:
        destination = desktop_path(self.environment)
        destination.parent.mkdir(parents=True)
        destination.write_text(
            f"[Desktop Entry]\n{MANAGED_KEY}\n", encoding="utf-8"
        )
        with (
            patch(
                "kruiser.desktop_integration._require_tool",
                side_effect=lambda name: f"/usr/bin/{name}",
            ),
            patch(
                "kruiser.desktop_integration.subprocess.run",
                side_effect=self.completed_process,
            ),
        ):
            removed = unregister_desktop(environment=self.environment)

        self.assertEqual(removed, destination)
        self.assertFalse(destination.exists())

    def test_unregister_refuses_while_kruiser_is_the_default(self) -> None:
        destination = desktop_path(self.environment)
        destination.parent.mkdir(parents=True)
        destination.write_text(
            f"[Desktop Entry]\n{MANAGED_KEY}\n", encoding="utf-8"
        )
        current = subprocess.CompletedProcess(
            ["xdg-settings"], 0, stdout=f"{APP_ID}.desktop\n"
        )
        with (
            patch(
                "kruiser.desktop_integration._require_tool",
                side_effect=lambda name: f"/usr/bin/{name}",
            ),
            patch(
                "kruiser.desktop_integration.subprocess.run",
                return_value=current,
            ),
            self.assertRaises(DesktopIntegrationError),
        ):
            unregister_desktop(environment=self.environment)

        self.assertTrue(destination.exists())


class DesktopIntegrationCommandTests(unittest.TestCase):
    def test_register_command_uses_the_lightweight_registration_path(self) -> None:
        destination = Path("/tmp/kruiser.desktop")
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["kruiser", "--register"]),
            patch(
                "kruiser.desktop_integration.register_desktop",
                return_value=destination,
            ) as register,
            contextlib.redirect_stdout(output),
        ):
            main_module.main()

        register.assert_called_once_with()
        self.assertIn(str(destination), output.getvalue())

    def test_registration_options_must_be_used_alone(self) -> None:
        error = io.StringIO()
        with (
            patch.object(
                sys,
                "argv",
                ["kruiser", "--register", "https://example.com"],
            ),
            contextlib.redirect_stderr(error),
            self.assertRaises(SystemExit) as raised,
        ):
            main_module.main()

        self.assertEqual(raised.exception.code, 2)
        self.assertIn("must be used alone", error.getvalue())


if __name__ == "__main__":
    unittest.main()
