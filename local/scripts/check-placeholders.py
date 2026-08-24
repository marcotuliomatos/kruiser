#!/usr/bin/env python3
"""Validate placeholders and message keys in gettext catalogs."""

import argparse
import ast
import re
import sys
from collections import Counter
from pathlib import Path

PLACEHOLDER = re.compile(r"%[0-9]+|\{[A-Za-z_][A-Za-z0-9_]*\}")
FIELD = re.compile(
    r"^(msgctxt|msgid|msgid_plural|msgstr(?:\[([0-9]+)\])?)\s+(.*)$"
)


def quoted(value, path, line_number):
    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError) as error:
        raise ValueError(f"{path}:{line_number}: invalid PO string") from error


def entries(path):
    entry = {}
    current = None
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            if entry:
                yield entry
                entry = {}
            current = None
            continue
        if line.startswith("#~"):
            current = None
            continue
        match = FIELD.match(line)
        if match:
            name, plural_index, value = match.groups()
            key = f"msgstr[{plural_index}]" if plural_index is not None else name
            entry[key] = quoted(value, path, line_number)
            current = key
        elif line.startswith('"') and current is not None:
            entry[current] += quoted(line, path, line_number)
    if entry:
        yield entry


def placeholders(value):
    return Counter(PLACEHOLDER.findall(value))


def check(path):
    failed = False
    for entry in entries(path):
        singular = entry.get("msgid", "")
        if not singular:
            continue
        plural = entry.get("msgid_plural", singular)
        translations = {
            key: value
            for key, value in entry.items()
            if key == "msgstr" or key.startswith("msgstr[")
        }
        for key, translation in translations.items():
            if not translation:
                continue
            source = singular if key in {"msgstr", "msgstr[0]"} else plural
            if placeholders(source) != placeholders(translation):
                print(
                    f"{path}: placeholders differ for {singular!r}: "
                    f"{dict(placeholders(source))} != {dict(placeholders(translation))}",
                    file=sys.stderr,
                )
                failed = True
    return failed


def message_keys(path):
    return {
        (
            entry.get("msgctxt", ""),
            entry.get("msgid", ""),
            entry.get("msgid_plural", ""),
        )
        for entry in entries(path)
        if entry.get("msgid", "")
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", type=Path)
    parser.add_argument("catalogs", nargs="+", type=Path)
    options = parser.parse_args()
    paths = options.catalogs
    if not paths:
        print("usage: check-placeholders.py PO...", file=sys.stderr)
        return 2

    failed = any(check(path) for path in paths)
    if options.template:
        expected = message_keys(options.template)
        for path in paths:
            actual = message_keys(path)
            missing = expected - actual
            extra = actual - expected
            if missing or extra:
                print(
                    f"{path}: catalog differs from {options.template}: "
                    f"{len(missing)} missing, {len(extra)} extra messages",
                    file=sys.stderr,
                )
                failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
