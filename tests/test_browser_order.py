from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from PySide6.QtCore import QItemSelectionModel

from kruiser.browsers import reconcile_browser_order
from kruiser.controller import Controller
from kruiser.domain import Browser, Profile
from kruiser.models import BrowserListModel, ProfileListModel
from kruiser.preferences import Preferences
from kruiser.validation import validate_url


def _browser(browser_id: str, name: str) -> Browser:
    return Browser(
        id=browser_id,
        display_name=name,
        icon_name="browser",
        provider_type="generic",
        command_prefix=(browser_id,),
        profiles=(Profile(id="default", display_name="Default"),),
    )


class BrowserOrderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.browsers = (
            _browser("alpha.desktop", "Alpha"),
            _browser("beta.desktop", "Beta"),
            _browser("gamma.desktop", "Gamma"),
        )

    def test_known_order_is_kept_and_new_browsers_are_appended(self) -> None:
        ordered = reconcile_browser_order(
            self.browsers,
            ("beta.desktop",),
        )

        self.assertEqual(
            tuple(browser.id for browser in ordered),
            ("beta.desktop", "alpha.desktop", "gamma.desktop"),
        )

    def test_removed_ids_are_pruned(self) -> None:
        ordered = reconcile_browser_order(
            self.browsers,
            ("missing.desktop", "gamma.desktop", "alpha.desktop"),
        )

        self.assertEqual(
            tuple(browser.id for browser in ordered),
            ("gamma.desktop", "alpha.desktop", "beta.desktop"),
        )

    def test_new_browsers_use_name_then_id_for_alphabetical_order(self) -> None:
        browsers = (
            _browser("z.desktop", "Same"),
            _browser("a.desktop", "same"),
            _browser("accent.desktop", "Álpha"),
        )

        ordered = reconcile_browser_order(browsers, ())

        self.assertEqual(
            tuple(browser.id for browser in ordered),
            ("a.desktop", "z.desktop", "accent.desktop"),
        )

    def test_preferences_round_trip_browser_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kruiserrc"
            preferences = Preferences(path)

            self.assertIsNone(
                preferences.save_browser_order(
                    ("gamma.desktop", "alpha.desktop")
                )
            )

            self.assertEqual(
                Preferences(path).browser_order(),
                ("gamma.desktop", "alpha.desktop"),
            )

    def test_move_preserves_the_selected_browser_identity(self) -> None:
        model = BrowserListModel(self.browsers)
        selection = QItemSelectionModel(model)
        selection.setCurrentIndex(
            model.index(0),
            QItemSelectionModel.SelectionFlag.ClearAndSelect,
        )

        self.assertTrue(model.move_browser(0, 2))

        self.assertEqual(selection.currentIndex().row(), 2)
        self.assertEqual(
            model.browser_at(selection.currentIndex().row()).id,
            "alpha.desktop",
        )

    def test_controller_saves_before_moving(self) -> None:
        preferences = Mock()
        preferences.save_browser_order.return_value = None
        controller, model, _profile_model = self._controller(preferences)

        self.assertTrue(controller.moveBrowser(0, 2))

        preferences.save_browser_order.assert_called_once_with(
            ("beta.desktop", "gamma.desktop", "alpha.desktop")
        )
        self.assertEqual(model.browser_at(2).id, "alpha.desktop")

    def test_save_failure_does_not_move_the_browser(self) -> None:
        preferences = Mock()
        preferences.save_browser_order.return_value = "save failed"
        controller, model, _profile_model = self._controller(preferences)

        self.assertFalse(controller.moveBrowser(0, 2))

        self.assertEqual(model.browser_at(0).id, "alpha.desktop")
        self.assertEqual(controller.errorMessage, "save failed")

    def test_profile_selection_uses_browser_identity_after_move(self) -> None:
        preferences = Mock()
        preferences.save_browser_order.return_value = None
        controller, _model, profile_model = self._controller(preferences)

        self.assertTrue(controller.moveBrowser(0, 2))
        self.assertFalse(controller.chooseBrowser(0))

        self.assertEqual(profile_model.current_browser_id, "beta.desktop")

    def _controller(
        self, preferences: Mock
    ) -> tuple[Controller, BrowserListModel, ProfileListModel]:
        browser_model = BrowserListModel(self.browsers)
        profile_model = ProfileListModel(self.browsers)
        return (
            Controller(
                validate_url("https://example.com"),
                "https://example.com",
                browser_model,
                profile_model,
                QItemSelectionModel(browser_model),
                QItemSelectionModel(profile_model),
                Mock(),
                preferences,
            ),
            browser_model,
            profile_model,
        )


if __name__ == "__main__":
    unittest.main()
