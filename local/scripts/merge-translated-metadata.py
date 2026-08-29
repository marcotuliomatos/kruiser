"""Inject the local fallback translations into Desktop and AppStream metadata."""

import argparse
import ast
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

FIELD = re.compile(r"^(msgid|msgstr)\s+(.*)$")
LOCALIZED_DESKTOP_KEY = re.compile(r"^(Name|GenericName|Comment)\[[^]]+\]$")
XML_LANGUAGE = "{http://www.w3.org/XML/1998/namespace}lang"


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--desktop-template", type=Path, required=True)
    parser.add_argument("--desktop-output", type=Path, required=True)
    parser.add_argument("--metainfo-template", type=Path, required=True)
    parser.add_argument("--metainfo-output", type=Path, required=True)
    parser.add_argument("--pyproject", type=Path)
    parser.add_argument("catalogs", nargs="*", type=Path)
    return parser.parse_args()


def po_string(value, path, line_number):
    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError) as error:
        raise ValueError(f"{path}:{line_number}: invalid PO string") from error


def translations(path):
    result = {}
    entry = {}
    current = None
    fuzzy = False

    def finish():
        source = entry.get("msgid", "")
        translated = entry.get("msgstr", "")
        if source and translated and not fuzzy:
            result[source] = translated

    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        line = raw_line.strip()
        if not line:
            finish()
            entry = {}
            current = None
            fuzzy = False
            continue
        if line.startswith("#,") and "fuzzy" in {
            flag.strip() for flag in line[2:].split(",")
        }:
            fuzzy = True
            continue
        match = FIELD.match(line)
        if match:
            current, value = match.groups()
            entry[current] = po_string(value, path, line_number)
        elif line.startswith('"') and current is not None:
            entry[current] += po_string(line, path, line_number)
    finish()
    return result


def locale_for_xml(locale):
    return locale.replace("@", "-").replace("_", "-")


def merge_desktop(template, output, catalogs):
    catalog_translations = [
        (catalog.parent.name, translations(catalog)) for catalog in catalogs
    ]
    merged = []
    for line in template.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith(("#", "[")):
            key, source = line.split("=", 1)
            if LOCALIZED_DESKTOP_KEY.fullmatch(key):
                continue
            if key in {"Name", "GenericName", "Comment"}:
                merged.append(line)
                for locale, messages in catalog_translations:
                    translated = messages.get(source)
                    if translated:
                        merged.append(f"{key}[{locale}]={translated}")
                continue
        merged.append(line)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(merged) + "\n", encoding="utf-8")


def normalized_text(element):
    return " ".join("".join(element.itertext()).split())


def add_xml_translations(parent, source_element, catalogs):
    source = normalized_text(source_element)
    position = list(parent).index(source_element) + 1
    for catalog in catalogs:
        translated = translations(catalog).get(source)
        if not translated:
            continue
        localized = ET.Element(
            source_element.tag,
            {XML_LANGUAGE: locale_for_xml(catalog.parent.name)},
        )
        localized.text = translated
        parent.insert(position, localized)
        position += 1


def merge_metainfo(template, output, pyproject, catalogs):
    tree = ET.parse(template)
    component = tree.getroot()

    for parent in component.iter():
        for child in list(parent):
            if XML_LANGUAGE in child.attrib:
                parent.remove(child)

    name = component.find("name")
    summary = component.find("summary")
    description = component.find("description")
    release = component.find("./releases/release")
    if name is None or summary is None or description is None or release is None:
        raise ValueError(f"{template}: expected AppStream translation elements are missing")
    release_description = release.find("description")
    if release_description is None:
        raise ValueError(f"{template}: expected AppStream translation elements are missing")
    description_paragraph = description.find("p")
    release_paragraph = release_description.find("p")
    if description_paragraph is None or release_paragraph is None:
        raise ValueError(f"{template}: expected AppStream description paragraphs are missing")

    if pyproject is not None:
        with pyproject.open("rb") as project_file:
            version = tomllib.load(project_file)["project"]["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:\.[0-9]+)?", version):
            raise ValueError(f"{pyproject}: invalid project version {version!r}")
        release.set("version", version)

    add_xml_translations(component, name, catalogs)
    add_xml_translations(component, summary, catalogs)
    add_xml_translations(description, description_paragraph, catalogs)
    add_xml_translations(release_description, release_paragraph, catalogs)

    ET.indent(tree, space="  ")
    output.parent.mkdir(parents=True, exist_ok=True)
    xml = ET.tostring(component, encoding="unicode")
    output.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n' + xml + "\n",
        encoding="utf-8",
    )


def main():
    options = arguments()
    catalogs = sorted(options.catalogs, key=lambda path: path.parent.name)
    merge_desktop(options.desktop_template, options.desktop_output, catalogs)
    merge_metainfo(
        options.metainfo_template,
        options.metainfo_output,
        options.pyproject,
        catalogs,
    )


if __name__ == "__main__":
    main()
