from __future__ import annotations

import urllib.parse
from pathlib import Path

from PySide6.QtCore import QUrl

from kruiser.i18n import _


_HTML_EXTENSIONS = {".htm", ".html", ".xhtml"}


class UrlValidationError(ValueError):
    pass


def encoded_url(url: QUrl) -> str:
    return url.toString(QUrl.ComponentFormattingOption.FullyEncoded)


def normalize_url(value: str | None) -> str:
    candidate = "" if value is None else value.strip()
    if not candidate:
        return ""

    if candidate.startswith("//"):
        return "https:" + candidate

    if candidate.startswith("/") or candidate.startswith(("./", "../")):
        return encoded_url(QUrl.fromLocalFile(str(Path(candidate).absolute())))
    if ":" not in candidate and Path(candidate).suffix.lower() in _HTML_EXTENSIONS:
        path = Path(candidate)
        if path.is_file():
            return encoded_url(QUrl.fromLocalFile(str(path.absolute())))

    user_url = QUrl.fromUserInput(candidate)
    has_explicit_http_scheme = candidate.lower().startswith(
        ("http:", "https:")
    )
    if not has_explicit_http_scheme and user_url.scheme().lower() == "http":
        user_url.setScheme("https")
        return encoded_url(user_url)

    candidate = urllib.parse.quote(candidate, safe=":/?#[]@!$&'()*+,;=%")

    return candidate


def validate_url(value: str | None) -> QUrl:
    candidate = normalize_url(value)
    url = QUrl(candidate, QUrl.ParsingMode.StrictMode)
    if url.isValid():
        if url.scheme() in {"http", "https"} and url.host():
            return url
        if url.isLocalFile() and url.authority().lower() in {"", "localhost"}:
            url.setHost("")
            path = Path(url.toLocalFile())
            if path.is_absolute() and path.suffix.lower() in _HTML_EXTENSIONS and path.is_file():
                return url

    raise UrlValidationError(_("Enter a web address or a local HTML file."))
