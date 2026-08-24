from __future__ import annotations

from PySide6.QtCore import QThread

from kruiser.browsers import discover_browsers
from kruiser.domain import Browser


class BrowserDiscoveryThread(QThread):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.result: tuple[tuple[Browser, ...], tuple[str, ...]] | None = None

    def run(self) -> None:
        self.result = discover_browsers()
