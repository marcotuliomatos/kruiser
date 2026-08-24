from pathlib import Path

APP_ID = "io.github.marcotuliomatos.kruiser"
APP_ICON_NAME = "internet-web-browser"
APP_NAME = "Kruiser"
TRANSLATION_DOMAIN = "kruiser"
VERSION = Path(__file__).with_name("VERSION").read_text(encoding="utf-8").strip()
