from __future__ import annotations

import ipaddress
from collections.abc import Callable
from dataclasses import dataclass

from publicsuffixlist import PublicSuffixList
from PySide6.QtCore import QUrl


@dataclass(frozen=True, slots=True)
class DomainRuleScope:
    display_domain: str
    pattern: str


def build_domain_rule_scope(
    url: QUrl | None,
    registrable_domain_for_host: Callable[[str], str | None],
) -> DomainRuleScope | None:
    if url is None:
        return None

    display_host = url.host().rstrip(".").casefold()
    if not display_host:
        return None

    try:
        address = ipaddress.ip_address(display_host)
    except ValueError:
        address = None

    ace_host = (
        address.compressed.lower()
        if address is not None
        else QUrl.toAce(display_host).data().decode("ascii").lower()
    )

    registrable_domain = (
        registrable_domain_for_host(ace_host)
        if address is None else None
    )
    if registrable_domain is not None:
        registrable_domain = registrable_domain.lower()
        display_domain = QUrl.fromAce(registrable_domain.encode("ascii"))
        pattern_host = f"*.{registrable_domain}"
    else:
        display_domain = display_host
        pattern_host = (
            f"[{ace_host}]" if address is not None and address.version == 6
            else ace_host
        )

    return DomainRuleScope(
        display_domain=display_domain,
        pattern=f"{pattern_host}/*",
    )


class DomainResolver:
    def __init__(self, suffix_list: PublicSuffixList | None = None) -> None:
        self._suffix_list = (
            suffix_list if suffix_list is not None else PublicSuffixList()
        )

    def scope_for_url(self, url: QUrl | None) -> DomainRuleScope | None:
        return build_domain_rule_scope(
            url,
            self._suffix_list.privatesuffix,
        )
