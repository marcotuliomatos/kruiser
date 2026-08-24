from __future__ import annotations

import base64

from PySide6.QtCore import QUrl

from kruiser.domain import Profile


def profile_image_source(profile: Profile) -> str:
    if profile.image_path is not None:
        return QUrl.fromLocalFile(str(profile.image_path)).toString(
            QUrl.ComponentFormattingOption.FullyEncoded
        )
    if profile.image_data is not None:
        encoded = base64.b64encode(profile.image_data).decode("ascii")
        mime_type = profile.image_mime_type or "image/png"
        return f"data:{mime_type};base64,{encoded}"
    return ""
