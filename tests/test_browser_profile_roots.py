from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from kruiser.providers import chromium, firefox


class BrowserProfileRootTests(TestCase):
    def test_brave_uses_xdg_config_home(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            config = home / "config"
            chrome_config = home / "chrome-config"
            for base in (config, chrome_config):
                (base / "BraveSoftware/Brave-Browser/Default").mkdir(parents=True)
            profiles = chromium.discover_profiles(
                "brave-native",
                command=("brave",),
                environment={
                    "XDG_CONFIG_HOME": str(config),
                    "CHROME_CONFIG_HOME": str(chrome_config),
                },
                home=home,
            )
            self.assertEqual(
                [p.absolute_path for p in profiles],
                [config / "BraveSoftware/Brave-Browser/Default"],
            )

    def test_zen_finds_xdg_profiles_and_prefers_existing_legacy_profiles(self):
        for installation in ("zen-native", "zen-flatpak"):
            with self.subTest(installation=installation), TemporaryDirectory() as directory:
                home = Path(directory)
                xdg = home / "custom-config"
                base = home / ".var/app/app.zen_browser.zen"
                config = xdg if installation == "zen-native" else base / "config"
                legacy = home / ".zen" if installation == "zen-native" else base / ".zen"
                for root in (config / "zen", legacy):
                    (root / "personal").mkdir(parents=True)
                    (root / "profiles.ini").write_text(
                        "[Profile0]\nName=Personal\nIsRelative=1\nPath=personal\n",
                        encoding="utf-8",
                    )
                    with patch.object(firefox, "_find_avatar_archive", return_value=None):
                        profiles = firefox.discover_profiles(
                            installation,
                            command=("zen",),
                            environment={"XDG_CONFIG_HOME": str(xdg)},
                            home=home,
                        )
                    self.assertEqual([p.absolute_path for p in profiles], [root / "personal"])
