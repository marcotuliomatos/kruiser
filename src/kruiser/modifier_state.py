from __future__ import annotations

import ctypes

from PySide6.QtCore import Qt


def _synchronize_wayland_modifier_state(application: object) -> bool:
    try:
        if application.platformName() != "wayland":
            return True

        application.sync()
        display = application.nativeInterface().display()
        if not display:
            return False

        wayland_client = ctypes.CDLL("libwayland-client.so.0")
        roundtrip = wayland_client.wl_display_roundtrip
        roundtrip.argtypes = [ctypes.c_void_p]
        roundtrip.restype = ctypes.c_int
        return roundtrip(display) >= 0
    except (AttributeError, OSError, RuntimeError, TypeError):
        return False


def read_startup_override(
    application: object,
    modifier_info: object,
) -> bool:
    """Return whether AltGr is physically held at startup."""
    if not _synchronize_wayland_modifier_state(application):
        return False

    try:
        return bool(modifier_info.isKeyPressed(Qt.Key.Key_AltGr))
    except (AttributeError, RuntimeError, TypeError):
        return False
