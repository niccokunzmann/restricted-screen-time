"""Small reusable Kivy widgets with built-in input validation."""

from __future__ import annotations

import re

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton

ACCENT = (0.20, 0.55, 0.95, 1)
DANGER = (0.85, 0.25, 0.25, 1)
OK = (0.25, 0.70, 0.40, 1)
MUTED = (0.70, 0.72, 0.78, 1)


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
        super().__init__(**kw)

    def insert_text(self, substring, from_undo=False):
        ok = "".join(ch for ch in substring if re.fullmatch(self.allowed, ch))
        room = int(self.max_len) - len(self.text) + len(self.selection_text)
        return super().insert_text(ok[: max(0, room)], from_undo=from_undo)


class Background(BoxLayout):
    def __init__(self, rgba=(0.10, 0.11, 0.14, 1), **kw):
        super().__init__(**kw)
        with self.canvas.before:
            self._color = Color(*rgba)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def set_color(self, rgba):
        self._color.rgba = rgba

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size


def label(
    text="", size=16, color=(1, 1, 1, 1), bold=False, halign="left", height=None, **kw
) -> Label:
    lbl = Label(
        text=text,
        font_size=sp(size),
        color=color,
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
        background_color=color,
        font_size=sp(16),
        size_hint_y=None,
        height=dp(height),
        **kw,
    )
    if width is not None:
        btn.size_hint_x, btn.width = None, dp(width)
    if on_press:
        btn.bind(on_release=lambda *_: on_press())
    return btn


def toggle(text, group, state="normal", **kw) -> ToggleButton:
    return ToggleButton(
        text=text,
        group=group,
        state=state,
        allow_no_selection=False,
        font_size=sp(15),
        size_hint_y=None,
        height=dp(42),
        **kw,
    )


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
