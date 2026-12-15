"""Translations of the app's texts: English, German, French and Spanish.

Texts are written in English in the code and wrapped in ``_()``::

    from .i18n import _
    label(_("Time is up"))
    _("Wait {seconds} s").format(seconds=3)

``locales/<language>.json`` maps each English text to its translation; a text
without a translation stays English. ``tests/test_app_translations.py`` finds
every ``_("...")`` in the code and fails when a language lacks it.

The language is the "language" setting: "system" (the default) follows the
operating system, or one of the codes in ``LANGUAGES``.
"""

from __future__ import annotations

import json
import locale
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

# Code -> name of the language in that language (for the settings).
LANGUAGES = {"en": "English", "de": "Deutsch", "fr": "Français", "es": "Español"}
LOCALES = Path(__file__).with_name("locales")

current = "en"
_catalog: dict[str, str] = {}


def _(text: str) -> str:
    """The text in the current language."""
    return _catalog.get(text, text) if _catalog else text


def catalog(language: str) -> dict[str, str]:
    """English text -> translation, for one language ({} for English)."""
    if language == "en":
        return {}
    try:
        return json.loads((LOCALES / f"{language}.json").read_text("utf-8"))
    except (OSError, ValueError):
        log.exception("No translations for %s", language)
        return {}


def _code(name: str | None) -> str | None:
    """'de_DE.UTF-8', 'de-AT' or 'German_Germany' -> 'de', if supported."""
    if not name:
        return None
    name = name.strip().lower()
    for code, english in (("en", "english"), ("de", "german"),
                          ("fr", "french"), ("es", "spanish")):  # fmt: skip
        if name.startswith(english):
            return code
    code = name.replace("-", "_").split("_")[0].split(".")[0]
    return code if code in LANGUAGES else None


def _macos_languages() -> list[str]:
    try:
        out = subprocess.run(
            ["defaults", "read", "-g", "AppleLanguages"],  # noqa: S607
            capture_output=True, text=True, timeout=5, check=False,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return []
    return [part.strip(' "\n,') for part in out.strip("()\n").split(",")]


def _windows_language() -> str | None:
    try:
        import ctypes

        lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return None
    return locale.windows_locale.get(lcid)


def system_language() -> str:
    """The first supported language of the system's preferences, else 'en'."""
    candidates: list[str | None] = []
    # LANGUAGE is a list like "de:en"; the others hold one locale.
    candidates += os.environ.get("LANGUAGE", "").split(":")
    candidates += [os.environ.get(v) for v in ("LC_ALL", "LC_MESSAGES", "LANG")]
    if sys.platform == "win32":
        candidates.insert(0, _windows_language())
    elif sys.platform == "darwin":
        candidates = _macos_languages() + candidates
    for name in candidates:
        # "C" and "POSIX" mean: no preference.
        if name and name.split(".")[0] not in ("C", "POSIX"):
            code = _code(name)
            if code:
                return code
    return "en"


def use(setting: str) -> str:
    """Switch to the language of the setting; returns the language code."""
    global current, _catalog  # noqa: PLW0603
    current = setting if setting in LANGUAGES else system_language()
    _catalog = catalog(current)
    log.info("Language: %s (setting: %s)", current, setting)
    return current
