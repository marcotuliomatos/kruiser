from __future__ import annotations

import ctypes
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt

from kruiser.modifier_state import (
    _synchronize_wayland_modifier_state,
    read_startup_override,
)


class ModifierStateTests(unittest.TestCase):
    def test_non_wayland_needs_no_roundtrip(self) -> None:
        application = Mock()
        application.platformName.return_value = "xcb"

        self.assertTrue(_synchronize_wayland_modifier_state(application))
        application.sync.assert_not_called()

    def test_wayland_state_is_synchronized(self) -> None:
        application = Mock()
        application.platformName.return_value = "wayland"
        application.nativeInterface.return_value.display.return_value = 123
        roundtrip = Mock(return_value=0)
        library = Mock(wl_display_roundtrip=roundtrip)

        with patch("kruiser.modifier_state.ctypes.CDLL", return_value=library):
            result = _synchronize_wayland_modifier_state(application)

        self.assertTrue(result)
        application.sync.assert_called_once_with()
        self.assertEqual(roundtrip.argtypes, [ctypes.c_void_p])
        self.assertIs(roundtrip.restype, ctypes.c_int)
        roundtrip.assert_called_once_with(123)

    def test_altgr_press_activates_override(self) -> None:
        application = Mock()
        modifier_info = Mock()
        modifier_info.isKeyPressed.return_value = True

        with patch(
            "kruiser.modifier_state._synchronize_wayland_modifier_state",
            return_value=True,
        ):
            result = read_startup_override(application, modifier_info)

        self.assertTrue(result)
        modifier_info.isKeyPressed.assert_called_once_with(
            Qt.Key.Key_AltGr
        )
        modifier_info.isKeyLocked.assert_not_called()

    def test_synchronization_failure_is_treated_as_unpressed(self) -> None:
        modifier_info = Mock()
        with patch(
            "kruiser.modifier_state._synchronize_wayland_modifier_state",
            return_value=False,
        ):
            result = read_startup_override(Mock(), modifier_info)

        self.assertFalse(result)
        modifier_info.isKeyPressed.assert_not_called()

    def test_read_failure_is_treated_as_unpressed(self) -> None:
        modifier_info = Mock()
        modifier_info.isKeyPressed.side_effect = RuntimeError

        with patch(
            "kruiser.modifier_state._synchronize_wayland_modifier_state",
            return_value=True,
        ):
            result = read_startup_override(Mock(), modifier_info)

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
