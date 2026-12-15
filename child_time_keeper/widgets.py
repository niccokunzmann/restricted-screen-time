"""Small reusable Kivy widgets with built-in input validation."""

from __future__ import annotations

import re

from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton

from . import theme
from .theme import ACCENT, DANGER, MUTED, OK

__all__ = ["ACCENT", "DANGER", "MUTED", "OK"]

# Placeholder text on the white input fields (contrast 7:1).
HINT = (0.33, 0.35, 0.40, 1)
# Text of a disabled button on the grey button colour (contrast 5:1).
DISABLED_TEXT = (0.80, 0.82, 0.86, 1)


def text_color(color=None) -> tuple:
    """A role (ACCENT, DANGER, ...) or None as a text colour; tuples stay."""
    return theme.text(color) if color is None or isinstance(color, str) else color


class DigitInput(TextInput):
    """Accepts only digits, at most ``max_len`` of them."""

    max_len = NumericProperty(6)

    def __init__(self, **kw):
        kw.setdefault("multiline", False)
        kw.setdefault("write_tab", False)
        kw.setdefault("input_type", "number")
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(42))
        kw.setdefault("font_size", sp(18))
        kw.setdefault("hint_text_color", HINT)
        super().__init__(**kw)

    def insert_text(self, substring, from_undo=False):
        digits = "".join(ch for ch in substring if ch.isdigit())
        room = int(self.max_len) - len(self.text) + len(self.selection_text)
        return super().insert_text(digits[: max(0, room)], from_undo=from_undo)


class PatternInput(TextInput):
    """Accept only characters matching ``allowed`` (a regex character class).

    At most ``max_len`` characters are kept.
    """

    allowed = StringProperty(r"[A-Za-z0-9 ._-]")
    max_len = NumericProperty(30)

    def __init__(self, **kw):
        kw.setdefault("multiline", False)
        kw.setdefault("write_tab", False)
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(42))
        kw.setdefault("font_size", sp(18))
        kw.setdefault("hint_text_color", HINT)
        super().__init__(**kw)

    def insert_text(self, substring, from_undo=False):
        ok = "".join(ch for ch in substring if re.fullmatch(self.allowed, ch))
        room = int(self.max_len) - len(self.text) + len(self.selection_text)
        return super().insert_text(ok[: max(0, room)], from_undo=from_undo)


class Background(BoxLayout):
    def __init__(self, rgba=None, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            self._color = Color(*(rgba or theme.current.background))
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def set_color(self, rgba):
        self._color.rgba = rgba

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size


def label(
    text="", size=16, color=None, bold=False, halign="left", height=None, **kw
) -> Label:
    lbl = Label(
        text=text,
        font_size=sp(size),
        color=text_color(color),
        bold=bold,
        halign=halign,
        valign="middle",
        markup=True,
        **kw,
    )
    lbl.bind(width=lambda w, _v: setattr(w, "text_size", (w.width, None)))
    if height is None:
        lbl.size_hint_y = None
        lbl.bind(texture_size=lambda w, ts: setattr(w, "height", max(ts[1], dp(24))))
    else:
        lbl.size_hint_y, lbl.height = None, dp(height)
    return lbl


def button(text, on_press=None, color=ACCENT, width=None, height=44, **kw) -> Button:
    btn = Button(
        text=text,
        background_normal="",
        background_color=theme.button_color(color),
        color=theme.current.button_text,
        font_size=sp(16),
        size_hint_y=None,
        height=dp(height),
        **kw,
    )
    # Disabled: grey with light text, still easy to read (Kivy would fade it).
    btn.background_disabled_normal = ""
    btn.disabled_color = DISABLED_TEXT

    def paint(b, disabled):
        b.background_color = theme.button_color(MUTED if disabled else color)

    btn.bind(disabled=paint)
    paint(btn, btn.disabled)
    if width is not None:
        # At least this wide, wider when a translation needs more room.
        btn.size_hint_x, btn.width = None, dp(width)
        btn.bind(
            texture_size=lambda b, ts: setattr(
                b, "width", max(dp(width), ts[0] + dp(24))
            )
        )
    if on_press:
        btn.bind(on_release=lambda *_: on_press())
    return btn


def toggle(text, group, state="normal", **kw) -> ToggleButton:
    """A choice of a group: the chosen one is blue, the others grey; both with
    white text of high contrast."""

    def paint(btn, value):
        btn.background_color = theme.button_color(ACCENT if value == "down" else MUTED)

    btn = ToggleButton(
        text=text,
        group=group,
        state=state,
        allow_no_selection=False,
        background_normal="",
        background_down="",
        color=theme.current.button_text,
        font_size=sp(15),
        size_hint_y=None,
        height=dp(42),
        **kw,
    )
    paint(btn, state)
    btn.bind(state=paint)
    return btn


class DrawnCheckBox(CheckBox):
    """A check box drawn in the theme colours. Kivy's own picture is a pale
    grey square that is hard to see on a light background: this one has an
    outline in the text colour, and when it is on, a blue box with a white
    tick."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.canvas.clear()  # drop Kivy's picture
        self.bind(pos=self._draw, size=self._draw, active=self._draw)
        self._draw()

    def _draw(self, *_args):
        side = dp(22)
        x = self.center_x - side / 2
        y = self.center_y - side / 2
        self.canvas.clear()
        with self.canvas:
            if self.active:
                Color(*theme.button_color(ACCENT))
                RoundedRectangle(pos=(x, y), size=(side, side), radius=[dp(4)])
                Color(1, 1, 1, 1)
                Line(
                    points=[
                        x + side * 0.22,
                        y + side * 0.52,
                        x + side * 0.42,
                        y + side * 0.30,
                        x + side * 0.78,
                        y + side * 0.72,
                    ],
                    width=dp(1.8),
                )
            else:
                Color(*theme.text())
                Line(
                    rounded_rectangle=(x, y, side, side, dp(4)),
                    width=dp(1.4),
                )


def checkbox(**kw) -> CheckBox:
    """A check box that is clearly visible in light and dark mode."""
    return DrawnCheckBox(**kw)


def spinner(**kw) -> Spinner:
    """A drop-down list in the colours of the buttons."""
    kw.setdefault("background_normal", "")
    kw.setdefault("background_color", theme.button_color(MUTED))
    kw.setdefault("color", theme.current.button_text)
    return Spinner(**kw)


def row(*widgets, height=46, spacing=10) -> BoxLayout:
    box = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(height),
        spacing=dp(spacing),
    )
    for w in widgets:
        box.add_widget(w)
    return box


def password_input(hint_text: str) -> PatternInput:
    """A hidden text field; any printable character is allowed."""
    return PatternInput(
        password=True, allowed=r"[^\x00-\x1f\x7f]", max_len=200, hint_text=hint_text
    )
