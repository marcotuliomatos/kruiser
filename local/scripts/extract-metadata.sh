#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
project_root=$(CDPATH= cd -- "$script_dir/../.." && pwd)
local_root=$(CDPATH= cd -- "$script_dir/.." && pwd)
catalog_dir=${podir:-"$local_root/po"}
temporary_dir=$(mktemp -d)
trap 'rm -rf "$temporary_dir"' EXIT HUP INT TERM

mkdir -p "$catalog_dir"
python "$script_dir/merge-translated-metadata.py" \
    --desktop-template \
        "$project_root/io.github.marcotuliomatos.kruiser.desktop.in" \
    --desktop-output \
        "$temporary_dir/io.github.marcotuliomatos.kruiser.desktop.in" \
    --metainfo-template \
        "$project_root/io.github.marcotuliomatos.kruiser.metainfo.xml.in" \
    --metainfo-output \
        "$temporary_dir/io.github.marcotuliomatos.kruiser.metainfo.xml.in"
cd "$temporary_dir"

xgettext \
    --from-code=UTF-8 \
    --language=Desktop \
    --package-name=Kruiser \
    --msgid-bugs-address=https://github.com/marcotuliomatos/kruiser/issues \
    --output="$temporary_dir/desktop.pot" \
    io.github.marcotuliomatos.kruiser.desktop.in

itstool \
    --its="$script_dir/metainfo.its" \
    --output="$temporary_dir/metainfo.pot" \
    io.github.marcotuliomatos.kruiser.metainfo.xml.in

msgcat \
    --use-first \
    --output-file="$catalog_dir/kruiser.pot" \
    "$temporary_dir/desktop.pot" \
    "$temporary_dir/metainfo.pot"
