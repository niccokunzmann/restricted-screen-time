"""Light and dark colours, chosen for high contrast.

Widgets ask for a *role* (ACCENT, DANGER, OK, MUTED or None for normal text)
and get the colour of the current theme: one colour when the role is used for
text on the background, another when it is the colour of a button with white
text. tests/test_theme.py checks that every pair has a WCAG contrast of at
least 4.5:1.

The theme follows the system (light or dark) unless the settings choose one.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from dataclasses import dataclass, field

from .i18n import _

log = logging.getLogger(__name__)

# Roles, used by app.py instead of colours.
ACCENT = "accent"
DANGER = "danger"
OK = "ok"
MUTED = "muted"
NORMAL = "normal"
ROLES = (NORMAL, ACCENT, DANGER, OK, MUTED)

APPEARANCES = ("system", "light", "dark")
# English names; shown through appearance_label().
APPEARANCE_LABELS = {"system": "Like the system", "light": "Light", "dark": "Dark"}


def appearance_label(appearance: str) -> str:
    """The name of an appearance setting in the current language."""
    return {
        "system": _("Like the system"),
        "light": _("Light"),
        "dark": _("Dark"),
    }[appearance]


def rgb(hex_color: str) -> tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)) + (1.0,)


@dataclass(frozen=True)
class Palette:
    name: str
    background: tuple
    block_background: tuple  # the lock screen
    alarm_background: tuple  # the lock screen during the countdown
    surface: tuple  # power button and menu
    text: dict = field(default_factory=dict)  # role -> text colour on background
    button: dict = field(default_factory=dict)  # role -> button colour
    button_text: tuple = (1.0, 1.0, 1.0, 1.0)


# Buttons have white text in both themes, so they are the same.
BUTTONS = {
    NORMAL: rgb("#1F6FD1"),
    ACCENT: rgb("#1F6FD1"),
    DANGER: rgb("#C62828"),
    OK: rgb("#1E7D45"),
    MUTED: rgb("#4A5061"),
}

DARK = Palette(
    name="dark",
    background=rgb("#1A1C24"),
    block_background=rgb("#0F1219"),
    alarm_background=rgb("#33090F"),
    surface=rgb("#2A2E3B"),
    text={
        NORMAL: rgb("#FFFFFF"),
        ACCENT: rgb("#7DBBFF"),
        DANGER: rgb("#FF8A80"),
        OK: rgb("#6EE7A0"),
        MUTED: rgb("#C5C9D3"),
    },
    button=BUTTONS,
)

LIGHT = Palette(
    name="light",
    background=rgb("#F5F6F8"),
    block_background=rgb("#E9ECF2"),
    alarm_background=rgb("#FDE2E2"),
    surface=rgb("#D5DAE4"),
    text={
        NORMAL: rgb("#111318"),
        ACCENT: rgb("#0B57B0"),
        DANGER: rgb("#A3121A"),
        OK: rgb("#11663A"),
        MUTED: rgb("#41475A"),
    },
    button=BUTTONS,
)

PALETTES = {"dark": DARK, "light": LIGHT}
current: Palette = DARK


def text(role: str | None = None) -> tuple:
    """The colour of text with this role on the background."""
    return current.text[role or NORMAL]


def button_color(role: str | None = None) -> tuple:
    return current.button[role or NORMAL]


# ---------------------------------------------------------------- system


def _linux_prefers_dark() -> bool | None:
    """org.freedesktop.appearance color-scheme: 1 dark, 2 light, 0 none."""
    from .system_actions import dbus_query

    args = ("org.freedesktop.appearance", "color-scheme")
    where = (
        "SESSION",
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.Settings",
    )
    try:
        value = dbus_query(*where, "ReadOne", "ss", args)[0]
    except Exception:  # noqa: BLE001 - older portals only have Read
        try:
            value = dbus_query(*where, "Read", "ss", args)[0]
        except Exception as exc:  # noqa: BLE001
            log.info("The system's colour scheme is unknown: %s", exc)
            return None
    while isinstance(value, tuple) and len(value) == 2:  # variant (of a variant)
        value = value[1]
    return {1: True, 2: False}.get(value, False)


def _windows_prefers_dark() -> bool | None:
    try:
        import winreg  # type: ignore[import-not-found]

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        with key:
            light, _type = winreg.QueryValueEx(key, "AppsUseLightTheme")
    except OSError:
        return None
    return not light


def _macos_prefers_dark() -> bool | None:
    try:
        done = subprocess.run(
            ["defaults", "read", "-g", "AppleInterfaceStyle"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() == "Dark"


def system_prefers_dark() -> bool | None:
    if sys.platform.startswith("linux"):
        return _linux_prefers_dark()
    if sys.platform == "win32":
        return _windows_prefers_dark()
    if sys.platform == "darwin":
        return _macos_prefers_dark()
    return None


def choose(appearance: str, prefers_dark: bool | None) -> Palette:
    """The palette for the setting; "system" follows the system (dark if
    the system does not say)."""
    if appearance in PALETTES:
        return PALETTES[appearance]
    return LIGHT if prefers_dark is False else DARK


def use(appearance: str) -> Palette:
    global current  # noqa: PLW0603 - the one current theme of the app
    current = choose(
        appearance, system_prefers_dark() if appearance == "system" else None
    )
    log.info("Colours: %s (setting: %s)", current.name, appearance)
    return current


# ---------------------------------------------------------------- contrast


def luminance(color: tuple) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in color[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple, b: tuple) -> float:
    """WCAG contrast ratio of two colours (1 to 21)."""
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)
