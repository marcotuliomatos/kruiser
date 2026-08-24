from __future__ import annotations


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

    return any(
        wildcard_matches(pattern_variant, value_variant)
        for pattern_variant in _host_pattern_variants(
            pattern,
            scheme_separator + 3 if scheme_is_explicit else 0,
        )
        for value_variant in _root_path_variants(value)
    )


def _host_pattern_variants(
    pattern: str, authority_start: int
) -> tuple[str, ...]:
    delimiters = tuple(
        position
        for mark in "/?#"
        if (position := pattern.find(mark, authority_start)) >= 0
    )
    authority_end = min(delimiters, default=len(pattern))
    host_pattern = pattern[authority_start:authority_end]

    variants = [""]
    index = 0
    while index < len(host_pattern):
        at_label_start = index == 0 or host_pattern[index - 1] == "."
        if at_label_start and host_pattern.startswith("*..", index):
            variants = [variant + "*." for variant in variants]
            index += 3
            continue
        if at_label_start and host_pattern.startswith("*.", index):
            variants = [
                variant + replacement
                for variant in variants
                for replacement in ("", "*.")
            ]
            index += 2
            continue

        variants = [variant + host_pattern[index] for variant in variants]
        index += 1

    return tuple(
        dict.fromkeys(
            pattern[:authority_start] + variant + pattern[authority_end:]
            for variant in variants
        )
    )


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
