from __future__ import annotations

from unittest import TestCase

from kruiser.domain import Profile, profile_has_id


class ProfileIdentityTests(TestCase):
    def test_matches_canonical_profile_id(self) -> None:
        profile = Profile(
            id="path:abc.default-release",
            display_name="Personal",
            alternate_ids=("store:17",),
        )

        self.assertTrue(profile_has_id(profile, "path:abc.default-release"))

    def test_matches_legacy_alternate_profile_id(self) -> None:
        profile = Profile(
            id="path:abc.default-release",
            display_name="Personal",
            alternate_ids=("store:17",),
        )

        self.assertTrue(profile_has_id(profile, "store:17"))

    def test_rejects_unrelated_profile_id(self) -> None:
        profile = Profile(
            id="path:abc.default-release",
            display_name="Personal",
            alternate_ids=("store:17",),
        )

        self.assertFalse(profile_has_id(profile, "store:18"))
        self.assertFalse(profile_has_id(profile, None))


if __name__ == "__main__":
    import unittest

    unittest.main()
