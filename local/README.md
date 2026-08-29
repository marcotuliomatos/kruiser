# Local translation fallback

This directory substitutes only the translation services that are unavailable
while Kruiser is maintained outside KDE infrastructure. It is not used by
the package build or by the installed application. Once Scripty manages
Kruiser, this entire directory can be deleted without changing any other
project file.

`po/` stores the temporary Desktop and AppStream catalogs. `scripts/` contains
the extraction, catalog maintenance, metadata injection and validation tools.
The canonical runtime catalogs remain in the project-level `po/` directory,
and the Scripty entry point remains the project-level `Messages.sh`.

Run the maintenance commands from the project root:

```bash
./local/scripts/update-translations.sh
./local/scripts/check-translations.sh
```

Both commands accept language codes to limit catalog processing:

```bash
./local/scripts/update-translations.sh de pt_BR
./local/scripts/check-translations.sh de pt_BR
```

To add a language, create both `po/LANGUAGE/kruiser.po` and
`local/po/LANGUAGE/kruiser.po` with `msginit`, translate them with Lokalize or
another PO editor and run the update command. Translators should update the
`Last-Translator` and `Language-Team` headers. Once a native review replaces an
automatic draft, remove its `X-Generator` header as well. Fuzzy and
untranslated messages are accepted while a translation is being reviewed.

The update command regenerates both POT files, merges the selected catalogs and
injects the available metadata translations into the checked-in Desktop and
AppStream files. The check command validates catalogs and placeholders,
recreates the translated metadata in a temporary directory, compares it with
the checked-in files and runs the Desktop and AppStream validators.

The local tools require GNU gettext, itstool, desktop-file-utils and AppStream.
They are intentionally not part of the build or installation dependency graph.
