#!/bin/sh
set -eu

project_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
catalog_dir=${podir:-"$project_root/po"}
xgettext_command=${XGETTEXT:-xgettext}
catalog="$catalog_dir/kruiser.pot"

mkdir -p "$catalog_dir"
cd "$project_root"

python_files=$(find src/kruiser -type f -name '*.py' -print | sort)
qml_files=$(find src/kruiser/qml -type f -name '*.qml' -print | sort)

# Word splitting is intentional: xgettext receives each discovered source file.
# shellcheck disable=SC2086
$xgettext_command \
    --from-code=UTF-8 \
    --language=Python \
    --keyword=_ \
    --keyword=ngettext:1,2 \
    --package-name=Kruiser \
    --msgid-bugs-address=https://github.com/marcotuliomatos/kruiser/issues \
    --output="$catalog" \
    $python_files

# xgettext's C++ lexer understands the JavaScript-like translation calls in QML.
# shellcheck disable=SC2086
$xgettext_command \
    --join-existing \
    --from-code=UTF-8 \
    --language=C++ \
    --keyword=i18n:1 \
    --keyword=i18nc:1c,2 \
    --keyword=i18np:1,2 \
    --keyword=i18ncp:1c,2,3 \
    --package-name=Kruiser \
    --msgid-bugs-address=https://github.com/marcotuliomatos/kruiser/issues \
    --output="$catalog" \
    $qml_files
