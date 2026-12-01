import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QGuiApplication, QWindow

from kruiser import app


class WindowObserver(QObject):
    def __init__(self):
        super().__init__()
        self.shown = []

    def eventFilter(self, obj, event):
        if isinstance(obj, QWindow) and event.type() == QEvent.Type.Show:
            self.shown.append(obj.title())
        return False


class StartupWindowTests(unittest.TestCase):
    def test_discovered_automatic_route_never_shows_a_window(self):
        # Qt owns one application and event loop per process.
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(
                [sys.executable, __file__],
                env={
                    **os.environ,
                    "PYTHONPATH": str(Path(app.__file__).resolve().parents[1]),
                    "QT_QPA_PLATFORM": "offscreen",
                    "XDG_CONFIG_HOME": directory,
                    "XDG_CACHE_HOME": directory,
                    "KRUISER_DEMO": "",
                },
                timeout=15,
                check=True,
            )


if __name__ == "__main__":
    application = QGuiApplication(["kruiser"])
    observer = WindowObserver()
    application.installEventFilter(observer)
    with (
        patch("kruiser.discovery.discover_browsers", return_value=(app.demo_browsers()[:1], ())),
        patch.object(app.ProcessLauncher, "launch", return_value=None) as launch,
    ):
        result = app.run(["https://example.org"], application=application, startup_override=False)
    launch.assert_called_once()
    if result or observer.shown:
        raise AssertionError(f"Exit code {result}, windows shown {observer.shown}")
