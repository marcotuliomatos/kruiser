from __future__ import annotations

import unittest

from kruiser.domain import Browser, Profile
from kruiser.models import BrowserListModel


def _browser(profile_count: int) -> Browser:
    return Browser(
        id="browser",
        display_name="Browser",
        icon_name="browser",
        provider_type="generic",
        command_prefix=("browser",),
        profiles=tuple(
            Profile(id=f"profile-{row}", display_name=f"Profile {row}")
            for row in range(profile_count)
        ),
    )


class BrowserProfileChoiceTests(unittest.TestCase):
    def test_saved_default_can_be_overridden_while_altgr_is_held(self) -> None:
        browser = _browser(2)
        model = BrowserListModel(
            (browser,), default_profile_ids={browser.id: "profile-0"}
        )

        self.assertFalse(model.opens_profile_page(0))

        model.set_force_profile_choice(True)
        self.assertTrue(model.opens_profile_page(0))

        model.set_force_profile_choice(False)
        self.assertFalse(model.opens_profile_page(0))

    def test_multiple_profiles_without_a_saved_default_always_open(self) -> None:
        model = BrowserListModel((_browser(2),))

        self.assertTrue(model.opens_profile_page(0))
        model.set_force_profile_choice(True)
        self.assertTrue(model.opens_profile_page(0))
        model.set_force_profile_choice(False)
        self.assertTrue(model.opens_profile_page(0))

    def test_single_profile_never_opens_even_when_forced(self) -> None:
        browser = _browser(1)
        model = BrowserListModel(
            (browser,), default_profile_ids={browser.id: "profile-0"}
        )

        model.set_force_profile_choice(True)

        self.assertFalse(model.opens_profile_page(0))


if __name__ == "__main__":
    unittest.main()
