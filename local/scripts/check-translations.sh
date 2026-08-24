#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
project_root=$(CDPATH= cd -- "$script_dir/../.." && pwd)
temporary_dir=$(mktemp -d)
trap 'rm -rf "$temporary_dir"' EXIT HUP INT TERM

cd "$project_root"
podir="$temporary_dir/runtime" ./Messages.sh
podir="$temporary_dir/metadata" "$script_dir/extract-metadata.sh"

python "$script_dir/check-placeholders.py" \
    --template po/kruiser.pot \
    "$temporary_dir/runtime/kruiser.pot"
python "$script_dir/check-placeholders.py" \
    --template local/po/kruiser.pot \
    "$temporary_dir/metadata/kruiser.pot"

if [ "$#" -gt 0 ]; then
    catalogs=""
    for language in "$@"; do
        catalog="po/$language/kruiser.po"
        metadata_catalog="local/po/$language/kruiser.po"
        if [ ! -f "$catalog" ] || [ ! -f "$metadata_catalog" ]; then
            echo "Unknown translation language: $language" >&2
            exit 1
        fi
        catalogs="$catalogs $catalog"
    done
else
    catalogs=$(find po -mindepth 2 -maxdepth 2 -name kruiser.po -print | sort)
fi

for catalog in $catalogs; do
    language=$(basename "$(dirname "$catalog")")
    header_language=$(sed -n 's/^"Language: \(.*\)\\n"$/\1/p' "$catalog")
    if [ "$header_language" != "$language" ]; then
        echo "$catalog: Language header is '$header_language', expected '$language'" >&2
        exit 1
    fi

    msgfmt --check --check-format --statistics \
        --output-file="$temporary_dir/$language.mo" \
        "$catalog"
    msgfmt --check --check-format \
        --output-file="$temporary_dir/$language-metadata.mo" \
        "local/po/$language/kruiser.po"
done

python "$script_dir/check-placeholders.py" \
    --template po/kruiser.pot \
    $catalogs

metadata_catalogs=$(find local/po -mindepth 2 -maxdepth 2 \
    -name kruiser.po -print | sort)
python "$script_dir/check-placeholders.py" \
    --template local/po/kruiser.pot \
    $metadata_catalogs

python "$script_dir/merge-translated-metadata.py" \
    --desktop-template io.github.marcotuliomatos.kruiser.desktop.in \
    --desktop-output "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in" \
    --metainfo-template io.github.marcotuliomatos.kruiser.metainfo.xml.in \
    --metainfo-output "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml.in" \
    $metadata_catalogs

cmp io.github.marcotuliomatos.kruiser.desktop.in \
    "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in"
cmp io.github.marcotuliomatos.kruiser.metainfo.xml.in \
    "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml.in"

sed 's|@KDE_INSTALL_FULL_BINDIR@|/usr/bin|g' \
    "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in" \
    > "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop"
python "$script_dir/merge-translated-metadata.py" \
    --desktop-template io.github.marcotuliomatos.kruiser.desktop.in \
    --desktop-output "$temporary_dir/validated.desktop.in" \
    --metainfo-template io.github.marcotuliomatos.kruiser.metainfo.xml.in \
    --metainfo-output "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml" \
    --version-file src/kruiser/VERSION \
    $metadata_catalogs

desktop-file-validate \
    "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop"
appstreamcli validate --no-net \
    "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml"
