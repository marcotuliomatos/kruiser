from __future__ import annotations

import unittest

from kruiser.domains import DomainResolver, build_domain_rule_scope
from kruiser.validation import validate_url


class DomainRuleScopeTests(unittest.TestCase):
    def test_resolver_uses_packaged_public_suffix_list(self) -> None:
        resolver = DomainResolver()

        scope = resolver.scope_for_url(
            validate_url("https://loja.empresa.com.br/produto")
        )

        self.assertIsNotNone(scope)
        self.assertEqual(scope.display_domain, "empresa.com.br")
        self.assertEqual(scope.pattern, "*.empresa.com.br/*")

    def test_uses_registrable_domain_for_deep_subdomain(self) -> None:
        scope = build_domain_rule_scope(
            validate_url("https://www.subdominio.aliexpress.com/item"),
            lambda _host: "aliexpress.com",
        )

        self.assertIsNotNone(scope)
        self.assertEqual(scope.display_domain, "aliexpress.com")
        self.assertEqual(scope.pattern, "*.aliexpress.com/*")

    def test_preserves_compound_public_suffix(self) -> None:
        scope = build_domain_rule_scope(
            validate_url("https://loja.empresa.com.br/produto"),
            lambda _host: "empresa.com.br",
        )

        self.assertIsNotNone(scope)
        self.assertEqual(scope.pattern, "*.empresa.com.br/*")

    def test_uses_exact_localhost_and_ip_patterns(self) -> None:
        for value, expected in (
            ("https://localhost:8080/path", "localhost/*"),
            ("https://192.0.2.1/path", "192.0.2.1/*"),
            ("https://[2001:db8::1]/path", "[2001:db8::1]/*"),
        ):
            with self.subTest(value=value):
                scope = build_domain_rule_scope(
                    validate_url(value),
                    lambda _host: None,
                )

                self.assertIsNotNone(scope)
                self.assertEqual(scope.pattern, expected)

    def test_generates_ace_pattern_for_international_domain(self) -> None:
        scope = build_domain_rule_scope(
            validate_url("https://www.xn--bcher-kva.de/path"),
            lambda _host: "xn--bcher-kva.de",
        )

        self.assertIsNotNone(scope)
        self.assertEqual(scope.display_domain, "bücher.de")
        self.assertEqual(scope.pattern, "*.xn--bcher-kva.de/*")


if __name__ == "__main__":
    unittest.main()
