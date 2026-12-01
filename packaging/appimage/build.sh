#!/usr/bin/env bash
# Build on x86_64 Arch Linux with its matching Python, Qt and KDE packages.
set -euo pipefail
wheel=$(realpath "${1:?usage: build.sh WHEEL OUTPUT.AppImage}")
output=$(realpath -m "${2:?missing AppImage output path}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=$work/AppDir
usr=$root/usr
stdlib=$(/usr/bin/python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')
site=$stdlib/site-packages
dest=$root$site
app_id=io.github.marcotuliomatos.kruiser
mkdir -p "$usr"/{bin,lib,share} "$dest"
cp packaging/appimage/AppRun "$root/"
cp -L /usr/bin/python3 /lib64/ld-linux-x86-64.so.2 "$usr/bin/"
rsync -a --exclude=site-packages --exclude=__pycache__ --exclude=/test/ "$stdlib/" "$root$stdlib/"
mkdir "$dest/PySide6"
cp "$site"/PySide6/{__init__.py,QtCore.*.so,QtGui.*.so,QtQml.*.so,QtQuick.*.so,QtNetwork.*.so,QtOpenGL.*.so,QtWidgets.*.so} "$dest/PySide6/"
cp -r "$site"/{shiboken6,gi,KGuiAddons*.so} "$dest/"
python -m pip install --no-compile --target "$dest" "$wheel"
mv "$dest/share/"* "$usr/share/"

# Copy Qt's import trees and plugins from the same packages as the Python bindings.
packages=(qt6-base qt6-declarative qt6-wayland qt6-svg kirigami kirigami-addons
    qqc2-desktop-style kconfig kcoreaddons kguiaddons ki18n kiconthemes kitemmodels sonnet)
pacman -Qlq "${packages[@]}" | grep -E '^/usr/lib/qt6/(qml|plugins)/.+[^/]$' |
    grep -vE '/plugins/(sqldrivers|designer|qmllint|qmlls|qmltooling|kf6/sonnet)/|/platformthemes/libqgtk3\.so$' > "$work/qt-files"
rsync -aL --files-from="$work/qt-files" / "$root/"
cat > "$usr/bin/qt.conf" <<'CONF'
[Paths]
Prefix=..
Plugins=lib/qt6/plugins
QmlImports=lib/qt6/qml
CONF
mkdir -p "$usr/lib/girepository-1.0"
cp /usr/lib/girepository-1.0/{GLib,GLibUnix,GObject,GModule,Gio,GioUnix}-2.0.typelib "$usr/lib/girepository-1.0/"
cp /usr/lib/girepository-1.0/GIRepository-3.0.typelib "$usr/lib/girepository-1.0/"
# ldd lists the transitive dependencies, including libraries needed only by QML plugins.
find "$root" -type f \( -name '*.so' -o -name 'python3' \) -print0 |
    xargs -0 ldd > "$work/libs"
if grep -F '=> not found' "$work/libs"; then exit 1; fi
awk '$2 == "=>" && $3 ~ /^\// {print $3}' "$work/libs" | sort -u > "$work/paths"
while read -r lib; do cp -L "$lib" "$usr/lib/"; done < "$work/paths"
# GIO and ctypes also load libraries by soname at runtime.
cp -L /usr/lib/{libgio-2.0.so.0,libwayland-client.so.0} "$usr/lib/"
mkdir -p "$usr/share/icons"
cp -a /usr/share/icons/{breeze,breeze-dark} "$usr/share/icons/"
cp -L /usr/share/icons/breeze/apps/48/internet-web-browser.svg "$root/internet-web-browser.svg"
ln -s internet-web-browser.svg "$root/.DirIcon"
sed 's|@KRUISER_EXECUTABLE@|AppRun|g' "$app_id.desktop.in" > "$root/$app_id.desktop"
desktop-file-validate "$root/$app_id.desktop"
mkdir -p "$usr/share/licenses"
{
    printf '%s\n' "${packages[@]}" glibc python python-gobject pyside6 shiboken6 breeze-icons
    xargs pacman -Qoq < "$work/paths"
} | sort -u > "$work/packages"
while read -r package; do
    if [[ -d /usr/share/licenses/$package ]]; then
        cp -r "/usr/share/licenses/$package" "$usr/share/licenses/"
    fi
done < "$work/packages"
cp -r /usr/share/licenses/spdx "$usr/share/licenses/"
xargs pacman -Q < "$work/packages" > "$usr/share/build-packages.txt"

# Fetch the immutable asset ID and verify it before assembling the type-2 image.
curl --fail --location --retry 3 -H 'Accept: application/octet-stream' \
    https://api.github.com/repos/AppImage/type2-runtime/releases/assets/326011592 -o "$work/runtime"
echo "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  $work/runtime" | sha256sum -c -
mkdir -p "$(dirname "$output")"
mksquashfs "$root" "$work/image" -noappend -all-root -comp zstd -no-progress
cat "$work/runtime" "$work/image" > "$output"
chmod +x "$output"
