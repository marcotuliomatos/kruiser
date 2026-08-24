from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from kruiser.domain import profile_has_id
from kruiser.providers.firefox import _read_profiles, _read_selectable_profiles


class FirefoxSelectableProfileIdentityTests(TestCase):
    def test_uses_path_id_and_accepts_previous_store_id(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            profile_root = Path(temporary_directory)
            profile_path = profile_root / "abc.default-release"
            profile_path.mkdir()
            groups_path = profile_root / "Profile Groups"
            groups_path.mkdir()
            database = groups_path / "store.sqlite"

            with closing(sqlite3.connect(database)) as connection:
                connection.execute(
                    "CREATE TABLE Profiles ("
                    "id INTEGER PRIMARY KEY, "
                    "path TEXT NOT NULL UNIQUE, "
                    "name TEXT NOT NULL, "
                    "avatar TEXT NOT NULL, "
                    "themeFg TEXT NOT NULL, "
                    "themeBg TEXT NOT NULL"
                    ")"
                )
                connection.execute(
                    "INSERT INTO Profiles "
                    "(id, path, name, avatar, themeFg, themeBg) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (17, "abc.default-release", "Personal", "", "", ""),
                )
                connection.commit()

            profiles = _read_selectable_profiles(
                profile_root, {"store": "abc.default-release"}
            )

        self.assertEqual(len(profiles), 1)
        profile = profiles[0]
        self.assertEqual(profile.id, "path:abc.default-release")
        self.assertTrue(profile_has_id(profile, "store:17"))
        self.assertTrue(profile.is_last_used)

    def test_legacy_install_default_is_not_claimed_as_last_used(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            profile_root = Path(temporary_directory)
            profile_path = profile_root / "abc.default-release"
            profile_path.mkdir()
            (profile_root / "profiles.ini").write_text(
                "[InstallABC]\n"
                "Default=abc.default-release\n"
                "Locked=1\n\n"
                "[Profile0]\n"
                "Name=Personal\n"
                "IsRelative=1\n"
                "Path=abc.default-release\n\n"
                "[General]\n"
                "StartWithLastProfile=1\n",
                encoding="utf-8",
            )

            profiles = _read_profiles(profile_root)

        self.assertEqual(len(profiles), 1)
        self.assertFalse(profiles[0].is_last_used)


if __name__ == "__main__":
    import unittest

    unittest.main()
