# Kruiser

Kruiser is a browser and profile chooser for Linux, designed for KDE Plasma.
It can be registered as the handler for HTTP and HTTPS links and routes each
link to the browser—and, when supported, the browser profile—you choose.

When Kruiser receives a link, it validates and normalizes the URL, applies the
first matching browser-selection rule, then considers saved defaults. If those
settings do not identify a complete destination, Kruiser shows its browser or
profile chooser. The incoming URL remains visible and editable in the window
header before it is opened.

Kruiser delegates installed-application discovery and generic launching to
GIO. Explicit profile launches use separate program and argument values; shell
evaluation is not used.

## Requirements

- Linux; KDE Plasma 6 is the primary desktop target
- Python 3.11 or newer
- PySide6 6.8 or newer and Qt 6.8 or newer
- PyGObject 3.46 or newer with GIO 2.0
- KDE Frameworks 6.24 or newer: Kirigami, Kirigami Addons, KConfig QML,
  KGuiAddons with Python bindings, and KI18n QML
- QQC2 Desktop Style (`org.kde.desktop`)
- GNU gettext for building and maintaining translations
- `publicsuffixlist` for resolving registrable domains without network access
- Python's `venv` module for development
- Hatchling 1.27 or newer, Python Build and Installer for producing and
  staging distribution packages
- Optional: Ruff for source linting
- `xdg-utils` only when registering Kruiser as the default handler
- Optional: libflatpak introspection data, used to locate packaged browser
  resources in non-default Flatpak installations

These components should normally come from the Linux distribution. On Arch
Linux, a suitable environment can be installed with:

```bash
sudo pacman -S python python-gobject pyside6 kirigami kirigami-addons \
  kconfig kguiaddons ki18n \
  qqc2-desktop-style appstream desktop-file-utils gettext itstool \
  python-build python-hatchling python-installer python-pip xdg-utils flatpak
```

Kruiser does not bundle KDE Frameworks, Qt Quick Controls styles or browser
runtimes.

## Development setup

Use a virtual environment that can access the distribution-provided Qt and KDE
modules:

```bash
python -m venv --system-site-packages .venv
.venv/bin/python -m pip install --editable .
```

An isolated environment without `--system-site-packages` will not normally see
the system Qt and KDE Python bindings. The editable installation installs
`publicsuffixlist` from the dependency declared in `pyproject.toml`; QML uses
the `KI18nContext` supplied directly by KDE Frameworks 6.24 or newer. In an
IDE, select `.venv/bin/python` as the interpreter.

## Running Kruiser

After the editable installation, run either the module or the generated console
script directly:

```bash
.venv/bin/python -m kruiser https://invent.kde.org/
```

An installed package provides the usual commands:

```bash
kruiser https://invent.kde.org/
kruiser invent.kde.org/
kruiser --choose https://invent.kde.org/
python -m kruiser --register
KRUISER_DEMO=1 kruiser
kruiser --version
```

When a link omits its scheme, Kruiser assumes HTTPS and displays the complete
normalized URL before opening it. An explicit HTTP or HTTPS scheme is
preserved.

`--choose` shows the browser chooser for that invocation without automatically
applying browser-selection rules or saved defaults. Setting
`KRUISER_DEMO=1` displays sample browsers and profiles with temporary
settings and never starts an external process. Any URL passed on the command
line in demo mode is ignored. Only the value `1`, with optional surrounding
whitespace, enables demo mode; every other value leaves it disabled.

Holding AltGr while Kruiser starts bypasses automatic routing and saved
defaults, showing the browser chooser. Use `--choose` when a deterministic
command-line override is needed. On Wayland, modifier detection requires
KWin's key-state protocol; the command-line override remains available on
other compositors.

If `QT_QUICK_CONTROLS_STYLE` is unset, Kruiser selects `org.kde.desktop`. An
existing user choice is preserved.

## Defaults and automatic browser selection

The chooser can remember a browser, a profile within that browser, or both.
Settings use Qt's native per-user configuration location, typically
`~/.config/marcotuliomatos/kruiser.conf`.

An unambiguous saved destination opens directly. Otherwise, Kruiser presents
only the remaining choice: for example, a saved browser with several active
profiles opens its profile page. A single available browser with one profile
can be opened without showing the window.

The browser cards can be reordered by dragging the handle to the left of each
browser icon. Kruiser preserves that order between runs. Newly discovered
browsers are appended after the known browsers in alphabetical order, while
uninstalled browsers are removed from the saved order.

The **Automatic Browser Selection** page stores ordered rules containing:

- a URL pattern;
- a required browser;
- a profile-selection policy or a specific profile; and
- an enabled state.

Patterns are matched against the complete normalized URL. `*` matches any
sequence of characters, including an empty sequence. Within the host, `*.`
matches zero or more complete domain levels and `*..` matches one or more.
These tokens may appear at any domain-label position. Every other character is
literal, including `?`, `.`, `[` and `]`. For example:

```text
https://service.*.example.org/*
```

The first enabled rule whose browser and optional profile are available wins.
A rule can use the browser's saved default, always ask for a profile, or ask
only when fresh discovery finds more than one profile. The conditional option
opens the sole profile directly. Rules can be enabled, edited, removed and
reordered.

The fast-startup state contains only direct launch targets. Before using one,
Kruiser compares the SHA-256 checksum of the target's desktop entry and checks
that the profile directory still exists. Preference changes invalidate the
state directly; a failed check simply uses the normal discovery path.

## Building and installing

Kruiser is a PEP 517 package. `pyproject.toml` is the sole build entry point,
and Hatchling produces a platform-independent Python wheel. Its custom build
hook compiles the gettext catalogs, packages the KDE desktop template and
renders the AppStream metadata. To build both a source distribution and a
wheel:

```bash
.venv/bin/python -m build
```

To install the project and its Python dependency into the active development
environment, use `pip install .`; use `pip install --editable .` while changing
the source. The Qt, PySide, PyGObject and KDE bindings remain
distribution-provided system dependencies and are deliberately not fetched
from PyPI.

To install the per-user desktop entry and register Kruiser as the default web
browser and HTTP/HTTPS handler, run:

```bash
python -m kruiser --register
```

The generated desktop entry contains the absolute path of the launcher in the
environment where Kruiser is installed. It does not depend on the graphical
session's `PATH`. Running the command again safely updates that path.

To uninstall Kruiser, first choose another default browser if necessary, then
remove its per-user desktop integration and uninstall the Python package from
the environment where it was installed:

```bash
python -m kruiser --unregister
.venv/bin/python -m pip uninstall kruiser
```

For distribution packaging, build without isolation from the distribution's
declared build dependencies and install the wheel into its staging root:

```bash
python -m build --wheel --no-isolation
python -m installer --destdir="$pkgdir" dist/*.whl
```

The distribution package must declare `publicsuffixlist` as a runtime
dependency rather than vendor it. GNU `msgfmt` is a build dependency because
the wheel contains the compiled translation catalogs. The wheel deliberately
does not install an active desktop entry: every user who wants Kruiser as a
handler runs `python -m kruiser --register`, which creates one with the correct
launcher for that installation. Uninstalling does not pick a replacement
default browser.

The project version and all Python package metadata have a single source of
truth in `pyproject.toml`. The build hook uses that version for AppStream
metadata, and the running application reads it from the installed distribution
metadata.

## Browser support

Browser support has three distinct levels.

### 1. Specialized browser and profile support

The following installation forms are recognized explicitly. Native entries
refer to current stable package commands unless a channel is named. Flatpak and
Snap entries are exact package IDs; Kruiser does not infer packaged browsers
merely from profile directories.

| Browser | Native | Flatpak | Snap |
|---|---|---|---|
| Firefox / Firefox ESR | `firefox`, `firefox-esr` | `org.mozilla.firefox` | `firefox` |
| LibreWolf | `librewolf` | `io.gitlab.librewolf-community` | — |
| Floorp | `floorp` | `one.ablaze.floorp` | — |
| Zen Browser | `zen`, `zen-bin` | `app.zen_browser.zen` | — |
| Waterfox | `waterfox` | `net.waterfox.waterfox` | — |
| Chromium | `chromium`, `chromium-browser` | `org.chromium.Chromium` | `chromium` |
| Google Chrome stable | `google-chrome`, `google-chrome-stable` | `com.google.Chrome`¹ | — |
| Brave stable | `brave`, `brave-browser`, `brave-browser-stable` | `com.brave.Browser` | `brave` |
| Vivaldi stable | `vivaldi`, `vivaldi-stable` | `com.vivaldi.Vivaldi` | `vivaldi` |
| Microsoft Edge | `microsoft-edge`, `microsoft-edge-stable` | `com.microsoft.Edge` (Beta)¹ | — |
| Ungoogled Chromium | See note below² | `io.github.ungoogled_software.ungoogled_chromium` | — |
| Opera stable | `opera`, `opera-stable` | `com.opera.Opera` | `opera` |
| Opera GX | `opera-gx` | `com.opera.opera-gx` | `opera-gx` |
| Thorium | `thorium-browser`, `thorium` | — | — |
| Yandex Browser stable | `yandex-browser-stable` | `ru.yandex.Browser` | — |

¹ The Chrome and Edge Flatpaks are community packages rather than official
Linux distributions from Google or Microsoft. The current Edge Flatpak uses
the Beta channel even though the native entry above targets stable Edge.

² A native Ungoogled Chromium package that exposes Chromium's standard command
and data layout is handled as Chromium. Other native package layouts use the
generic support described below.

Specialized support reads only the profile metadata required by the chooser.
Kruiser does not inspect history, cookies, passwords, bookmarks, sessions or
extensions. A locally stored profile photo is used when available. Built-in
browser avatars are extracted on a best-effort basis from Firefox-family
`omni.ja` archives and Chromium-family resource packs; those are internal
browser resources and may change between releases or downstream builds. When
an image cannot be resolved, Kruiser displays theme-aware initials.

Native Chromium-family discovery honors `CHROME_USER_DATA_DIR` and
`CHROME_CONFIG_HOME`.

Specialized support does not currently cover separate native Beta, Dev,
Nightly, Canary or Snapshot channels unless they appear explicitly in the
table.

### 2. Generic GIO support

Any application registered through GIO as an HTTP or HTTPS handler can be
selected and launched with a synthetic **Default** profile. This supports the
desktop application's own activation mechanism, including D-Bus activation,
but does not provide profile enumeration, profile avatars or browser-specific
launch arguments.

Tor Browser, Mullvad Browser and SeaMonkey intentionally use this level, as do
browsers such as Falkon, GNOME Web, qutebrowser and Pale Moon. Tor and Mullvad
use dedicated launchers and profile models, so Kruiser does not inject Firefox
profile arguments into them. AppImages with arbitrary executable names also
remain generic unless they expose one of the exact supported commands above.

### 3. No official Linux installation

Arc does not provide an official Linux release. Kruiser therefore has no
specialized Arc integration. A third-party wrapper can appear only through the
generic GIO level if it registers itself as a link handler.

## Translations

English is the source language. The repository includes runtime catalogs for
the 82 language teams listed by KDE. Python and QML use the `kruiser` gettext
domain; QML uses KI18n for integration with KDE Frameworks. The translated
Desktop and AppStream files are checked in, matching the state of a KDE
repository after a Scripty synchronization.

Install the project in editable mode before previewing a translation, then
select it through the normal process locale or the `LANGUAGE` environment
variable. For example:

```bash
LANG=pt_BR.UTF-8 LANGUAGE=pt_BR \
  XDG_DATA_DIRS="$PWD/.venv/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}" \
  KRUISER_DEMO=1 .venv/bin/python -m kruiser
```

`Messages.sh` is the Scripty-facing extractor and emits only the runtime
`kruiser.pot`. The Hatchling build hook consumes the synchronized runtime
catalogs and metadata directly and contains no translation-provider-specific
build path.

## Practical checks

The following commands cover syntax, translations, QML, desktop integration,
AppStream metadata and a safe interactive smoke run:

```bash
.venv/bin/python -m pip install --editable .
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m compileall -q src
.venv/bin/python -m build
ruff check src
sh -n Messages.sh
local/scripts/check-translations.sh
/usr/lib/qt6/bin/qmllint -I /usr/lib/qt6/qml -I src/kruiser/qml \
  src/kruiser/qml/Main.qml src/kruiser/qml/components/*.qml
appstreamcli validate --no-net \
  .venv/share/metainfo/io.github.marcotuliomatos.kruiser.metainfo.xml
KRUISER_DEMO=1 .venv/bin/python -m kruiser
```

The `qmllint` path shown is used by Arch Linux; adjust it for other
distributions.

## Primary references

- [KDE Python packaging guide](https://develop.kde.org/docs/getting-started/python/python-package/)
- [Hatch build configuration](https://hatch.pypa.io/latest/config/build/)
- [KI18n QML API](https://api.kde.org/frameworks/ki18n/html/classKI18nContext.html)
- [`publicsuffixlist` package](https://pypi.org/project/publicsuffixlist/)
- [GIO `AppInfo`](https://docs.gtk.org/gio/class.AppInfo.html)
- [Desktop Entry Specification](https://specifications.freedesktop.org/desktop-entry/latest-single/)
- [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir/latest/)
- [Flatpak filesystem conventions](https://docs.flatpak.org/en/latest/conventions.html#xdg-base-directories)
- [libflatpak API](https://docs.flatpak.org/en/latest/libflatpak-api-reference.html)
- [Firefox command-line parameters](https://firefox-source-docs.mozilla.org/browser/CommandLineParameters.html)
- [Chromium user-data directories](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/user_data_dir.md)
- [Chromium DataPack implementation](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ui/base/resource/data_pack.cc)
- [Opera GX for Linux announcement](https://blogs.opera.com/news/2026/03/opera-gx-lands-on-linux/)
- [Arc unsupported devices](https://resources.arc.net/hc/en-us/articles/19400148671383-Unsupported-Devices)

## License

Kruiser is licensed under the GNU General Public License, version 3 only.
See [LICENSE](LICENSE).
