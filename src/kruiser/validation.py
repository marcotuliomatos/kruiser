from __future__ import annotations

import urllib.parse

from PySide6.QtCore import QUrl

from kruiser.i18n import _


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
    if not candidate:
        raise UrlValidationError(_("Kruiser needs an HTTP or HTTPS link."))

    url = QUrl(candidate, QUrl.ParsingMode.StrictMode)
    if (
        not url.isValid()
        or url.scheme().lower() not in {"http", "https"}
        or not url.host()
    ):
        raise UrlValidationError(
            _("Invalid link. Kruiser accepts only HTTP and HTTPS links with a host.")
        )
    return url
