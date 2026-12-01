# Kruiser

Kruiser is a browser and profile chooser for Linux, designed for KDE Plasma.
Use it as your default link handler to open work links in a work profile,
send particular sites to Firefox, or choose a browser each time. When a rule
or saved default resolves the destination, Kruiser opens the link without
showing a window.

## AppImage (x86_64)

Download the AppImage from [GitHub Releases](https://github.com/marcotuliomatos/kruiser/releases), keep it in a permanent location, and mark it executable. For example, after saving it as `~/Applications/Kruiser.AppImage`:

```sh
chmod +x ~/Applications/Kruiser.AppImage
~/Applications/Kruiser.AppImage --register
```

Registration makes Kruiser your default web browser. To try it first, run `KRUISER_DEMO=1 ~/Applications/Kruiser.AppImage`. The AppImage uses the host desktop and its `xdg-settings` and `update-desktop-database` tools for registration.

## Install from source

Kruiser requires Python 3.11+, Qt and PySide6 6.8+, PyGObject 3.46+ with GIO,
and KDE Frameworks 6.24+ with Kirigami, Kirigami Addons, KConfig,
KGuiAddons Python bindings, KI18n QML, and QQC2 Desktop Style. Install
these from your distribution. Building from source also requires GNU gettext.

On Arch Linux, install the dependencies for the app and its desktop integration:

```sh
sudo pacman -S --needed python python-pip python-gobject pyside6 kirigami \
  kirigami-addons kconfig kguiaddons ki18n qqc2-desktop-style gettext \
  desktop-file-utils xdg-utils
```

From the repository root:

```sh
python -m venv --system-site-packages .venv
. .venv/bin/activate
python -m pip install .
kruiser --version
```

The virtual environment needs access to the system Qt and KDE bindings.
To make Kruiser your default browser and HTTP/HTTPS handler, run
`kruiser --register` from that environment. The desktop entry stores the
launcher's absolute path, so keep the environment in place. Desktop links
will work after you close the terminal.

To uninstall, first select another default browser in your desktop settings.
Then run `.venv/bin/kruiser --unregister` and
`.venv/bin/python -m pip uninstall kruiser` from the repository root.

## Opening links

```sh
kruiser https://invent.kde.org/
kruiser --choose https://invent.kde.org/
kruiser ~/Downloads/report.html
```

Use `--choose` to show the chooser for one link. Holding **AltGr** as Kruiser
starts has the same effect on supported desktops. You can edit the URL in the
chooser before opening it. Addresses without a scheme use HTTPS.

In **Automatic Browser Selection**, put more specific rules first. Kruiser
uses the first enabled match with an available destination, then falls back
to saved defaults if no rule applies. A rule can select a particular profile,
use a default or last-used profile when available, or ask you to choose.

For example, `*.example.org/*` matches both `example.org` and
`docs.example.org`. Use `*..example.org/*` to match subdomains only.
Elsewhere in the URL, `*` matches any sequence of characters. You can also
save a browser and profile for the current domain directly from the chooser.

## Browser support

Kruiser discovers HTTP and HTTPS handlers through GIO. Other registered
browsers can open links with their own defaults. Kruiser looks for local profiles in the following recognized installations:

| Browser | Native | Flatpak | Snap |
| --- | --- | --- | --- |
| Firefox | Yes (including ESR) | Yes | Yes |
| LibreWolf, Floorp, Zen, Waterfox | Yes | Yes | — |
| Chromium, Brave, Vivaldi | Yes | Yes | Yes |
| Google Chrome, Microsoft Edge | Yes | Yes | — |
| Ungoogled Chromium | With Chromium's command and data layout | Yes | — |
| Opera, Opera GX | Yes | Yes | Yes |
| Thorium | Yes | — | — |
| Yandex Browser | Yes | Yes | — |

If the package uses an unfamiliar profile layout, only its default is available. Kruiser reads
local profile metadata and avatars. Browsing history, cookies, and passwords
are outside the scope of discovery.

## Development

With the virtual environment active, use an editable install to run your
checkout. Demo mode uses sample profiles and temporary settings.

```sh
python -m pip install --editable .
python -m unittest discover -s tests
KRUISER_DEMO=1 kruiser
```

To preview translations from the virtual environment, add its `share`
directory to `XDG_DATA_DIRS` for the run:

```sh
XDG_DATA_DIRS="$VIRTUAL_ENV/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}" \
  LANGUAGE=pt_BR KRUISER_DEMO=1 kruiser
```

With the Python `build` package installed, run `python -m build` to produce
a wheel and source archive in `dist/`. See the
[translation guide](local/README.md) for catalog updates and validation.

## License

[GNU General Public License, version 3 only](LICENSE).
