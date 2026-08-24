#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
project_root=$(CDPATH= cd -- "$script_dir/../.." && pwd)
local_root=$(CDPATH= cd -- "$script_dir/.." && pwd)
temporary_dir=$(mktemp -d)
trap 'rm -rf "$temporary_dir"' EXIT HUP INT TERM
cd "$project_root"

podir="$project_root/po" ./Messages.sh
podir="$local_root/po" "$script_dir/extract-metadata.sh"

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
    msgmerge --quiet --update --backup=none "$catalog" po/kruiser.pot
    language=$(basename "$(dirname "$catalog")")
    msgmerge --quiet --update --backup=none \
        "local/po/$language/kruiser.po" \
        local/po/kruiser.pot
done

metadata_catalogs=$(find local/po -mindepth 2 -maxdepth 2 \
    -name kruiser.po -print | sort)
python "$script_dir/merge-translated-metadata.py" \
    --desktop-template io.github.marcotuliomatos.kruiser.desktop.in \
    --desktop-output "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in" \
    --metainfo-template io.github.marcotuliomatos.kruiser.metainfo.xml.in \
    --metainfo-output "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml.in" \
    $metadata_catalogs

mv "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in" \
    io.github.marcotuliomatos.kruiser.desktop.in
mv "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml.in" \
    io.github.marcotuliomatos.kruiser.metainfo.xml.in

"$script_dir/check-translations.sh" "$@"
