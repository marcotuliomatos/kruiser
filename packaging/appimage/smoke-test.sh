#!/usr/bin/env bash
# Run under an X server, e.g. xvfb-run -a. All desktop registrations are temporary.
set -euo pipefail
image=$(realpath "${1:?expected an AppImage}")
version=${2:?expected the release version}
work=$(mktemp -d)
trap 'if [[ -n ${pid:-} ]]; then kill "$pid" 2>/dev/null || true; fi; rm -rf "$work"' EXIT
export HOME="$work/home" XDG_DATA_HOME="$work/data" XDG_CACHE_HOME="$work/cache"
export XDG_CONFIG_HOME="$work/config" XDG_DATA_DIRS="$work/system"
export QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software
mkdir -p "$HOME" "$XDG_DATA_HOME/applications" "$XDG_CONFIG_HOME/chromium/Default" \
    "$XDG_DATA_DIRS" "$work/bin"
export PATH="$work/bin:$PATH"
printf '#!/bin/sh\nexit 0\n' > "$work/bin/xdg-settings"
printf '#!/bin/sh\nprintf "%%s\\n" "$@" > "$HOME/received"\n' > "$work/bin/chromium"
chmod +x "$work/bin/"*
[[ $("$image" --version) == "kruiser $version" ]]
"$image" --register
entry="$XDG_DATA_HOME/applications/io.github.marcotuliomatos.kruiser.desktop"
desktop-file-validate "$entry"
grep -Fx "Exec=$image %u" "$entry"
cat > "$XDG_DATA_HOME/applications/test-browser.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Test browser
Exec=$work/bin/chromium %u
MimeType=x-scheme-handler/http;x-scheme-handler/https;
DESKTOP
update-desktop-database "$XDG_DATA_HOME/applications"
url=https://example.org/test
gio launch "$entry" "$url"
for ((i=0; i<600; i++)); do [[ -f "$HOME/received" ]] && break; sleep .05; done
grep -Fx -- '--profile-directory=Default' "$HOME/received"
grep -Fx "$url" "$HOME/received"

KRUISER_DEMO=1 "$image" &
pid=$!
timeout 30 xdotool search --sync --onlyvisible --name '^Kruiser$' >/dev/null
