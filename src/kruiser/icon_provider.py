from PySide6.QtCore import QSize, QUrl
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtQuick import QQuickImageProvider


class ThemedIconImageProvider(QQuickImageProvider):
    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(
        self, icon_name: str, size: QSize, requested_size: QSize
    ) -> QPixmap:
        target_size = requested_size if requested_size.isValid() else QSize(16, 16)
        icon = QIcon.fromTheme(icon_name)
        if icon.isNull():
            icon_url = QUrl(icon_name)
            icon = QIcon(icon_url.toLocalFile() or icon_name)
        pixmap = icon.pixmap(target_size)
        size.setWidth(pixmap.width())
        size.setHeight(pixmap.height())
        return pixmap
