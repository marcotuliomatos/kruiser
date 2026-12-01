from __future__ import annotations

import re


def wildcard_matches(pattern: str, value: str) -> bool:
    pattern_index = 0
    value_index = 0
    star_index = -1
    star_value_index = -1

    while value_index < len(value):
        if pattern_index < len(pattern) and pattern[pattern_index] == "*":
            star_index = pattern_index
            star_value_index = value_index
            pattern_index += 1
        elif (
            pattern_index < len(pattern)
            and pattern[pattern_index] == value[value_index]
        ):
            pattern_index += 1
            value_index += 1
        elif star_index >= 0:
            star_value_index += 1
            value_index = star_value_index
            pattern_index = star_index + 1
        else:
            return False

    while pattern_index < len(pattern) and pattern[pattern_index] == "*":
        pattern_index += 1
    return pattern_index == len(pattern)


def link_matches(pattern: str, url: str) -> bool:
    scheme_separator = pattern.find("://")
    scheme_is_explicit = scheme_separator > 0 and not any(
        separator in pattern[:scheme_separator] for separator in "/?#"
    )

    value = url
    if not scheme_is_explicit:
        _, separator, schemeless_url = url.partition("://")
        if separator:
            value = schemeless_url

    authority_start = scheme_separator + 3 if scheme_is_explicit else 0
    pattern_host_start, pattern_host_end = _host_span(pattern, authority_start)
    host_pattern = pattern[pattern_host_start:pattern_host_end]
    tokens = tuple(_DOMAIN_LEVEL.finditer(host_pattern))
    if not tokens:
        return any(
            wildcard_matches(pattern, variant) for variant in _root_path_variants(value)
        )

    if scheme_is_explicit and "://" not in value:
        return False
    value_start = value.index("://") + 3 if scheme_is_explicit else 0
    host_start, host_end = _host_span(value, value_start)
    boundaries = [host_start]
    boundaries.extend(i + 1 for i in range(host_start, host_end) if value[i] == ".")

    positions = {0}
    start = 0
    for token in tokens:
        # Ordinary globs still match the complete URL. Only the domain tokens
        # must start at a label boundary and consume complete host labels.
        glob = pattern[start : pattern_host_start + token.start()]
        starts = {
            end
            for end in boundaries
            if any(
                pos <= end and wildcard_matches(glob, value[pos:end])
                for pos in positions
            )
        }
        positions = set(starts) if token.group() == "*." else set()
        for pos in starts:
            while (dot := value.find(".", pos, host_end)) > pos:
                pos = dot + 1
                positions.add(pos)
        if not positions:
            return False
        start = pattern_host_start + token.end()

    return any(
        wildcard_matches(pattern[start:], variant[pos:])
        for variant in _root_path_variants(value)
        for pos in positions
    )


# Only a whole label at the start of the host or immediately after a dot
# introduces a domain-level wildcard. All other stars keep their glob meaning.
_DOMAIN_LEVEL = re.compile(r"(?<![^.])\*\.\.?")
_AUTHORITY_HOST = re.compile(r"(?:[^/?#]*@)?(\[[^/?#\]]*\]|[^:/?#]*)")


def _host_span(value: str, authority_start: int) -> tuple[int, int]:
    match = _AUTHORITY_HOST.match(value, authority_start)
    assert match is not None
    return match.span(1)


def _root_path_variants(value: str) -> tuple[str, ...]:
    scheme, separator, _ = value.partition("://")
    authority_start = (
        len(scheme) + len(separator)
        if separator and not any(mark in scheme for mark in "/?#")
        else 0
    )

    delimiters = tuple(
        position
        for mark in "/?#"
        if (position := value.find(mark, authority_start)) >= 0
    )
    authority_end = min(delimiters, default=len(value))

    if authority_end == len(value) or value[authority_end] in "?#":
        with_root_path = value[:authority_end] + "/" + value[authority_end:]
        return value, with_root_path

    path_end_candidates = tuple(
        position
        for mark in "?#"
        if (position := value.find(mark, authority_end + 1)) >= 0
    )
    path_end = min(path_end_candidates, default=len(value))
    if value[authority_end:path_end] != "/":
        return (value,)

    without_root_path = value[:authority_end] + value[authority_end + 1 :]
    return value, without_root_path
