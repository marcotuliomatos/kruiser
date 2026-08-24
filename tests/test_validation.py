from __future__ import annotations

import unittest

from kruiser.validation import (
    UrlValidationError,
    encoded_url,
    normalize_url,
    validate_url,
)


class NormalizeUrlTests(unittest.TestCase):
    def test_infers_https_for_domain(self) -> None:
        self.assertEqual(normalize_url("example.com"), "https://example.com")

    def test_infers_https_and_preserves_url_components(self) -> None:
        value = "example.com:8443/path?q=value#result"

        self.assertEqual(normalize_url(value), "https://" + value)

    def test_infers_https_for_localhost_and_ipv6(self) -> None:
        self.assertEqual(
            normalize_url("localhost:8080/path"),
            "https://localhost:8080/path",
        )
        self.assertEqual(
            normalize_url("[::1]:8080/path"),
            "https://[::1]:8080/path",
        )

    def test_infers_https_for_scheme_relative_url(self) -> None:
        self.assertEqual(
            normalize_url("//example.com/path"),
            "https://example.com/path",
        )

    def test_preserves_explicit_http_and_https(self) -> None:
        self.assertEqual(
            normalize_url("http://example.com"), "http://example.com"
        )
        self.assertEqual(
            normalize_url("https://example.com"), "https://example.com"
        )


class ValidateUrlTests(unittest.TestCase):
    def test_accepts_schemeless_url_as_https(self) -> None:
        url = validate_url("example.com/path")

        self.assertEqual(url.scheme(), "https")
        self.assertEqual(url.host(), "example.com")
        self.assertEqual(encoded_url(url), "https://example.com/path")

    def test_rejects_unsupported_or_malformed_urls(self) -> None:
        invalid_values = (
            "ftp://example.com",
            "mailto:user@example.com",
            "http:/example.com",
            "/local/path",
            "",
        )

        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(UrlValidationError):
                validate_url(value)


if __name__ == "__main__":
    unittest.main()
