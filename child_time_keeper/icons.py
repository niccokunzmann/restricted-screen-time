"""Simple line icons, drawn with Kivy graphics so no image files are needed.

Each icon is a list of strokes in a 0..1 box (x to the right, y upwards).
"""

from __future__ import annotations

import math

from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivy.properties import ListProperty, StringProperty
from kivy.uix.widget import Widget


def _arc(cx, cy, r, start, end, steps=32) -> list[float]:
    """Points on a circle; angles in degrees, counter-clockwise from 3 o'clock."""
    points = []
    for i in range(steps + 1):
        a = math.radians(start + (end - start) * i / steps)
        points += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return points


def _power():
    return [
        (_arc(0.5, 0.45, 0.35, 120, 420), False),
        ([0.5, 0.5, 0.5, 0.92], False),
    ]


def _restart():
    # An almost closed circle with an arrow head at its end.
    start, end = 50, 340
    a = math.radians(end)
    tip = (0.5 + 0.35 * math.cos(a), 0.5 + 0.35 * math.sin(a))
    d = (-math.sin(a), math.cos(a))  # direction of the arrow
    n = (math.cos(a), math.sin(a))  # away from the centre
    back = (tip[0] - 0.16 * d[0], tip[1] - 0.16 * d[1])
    head = [
        back[0] + 0.12 * n[0],
        back[1] + 0.12 * n[1],
        tip[0],
        tip[1],
        back[0] - 0.12 * n[0],
        back[1] - 0.12 * n[1],
    ]
    return [(_arc(0.5, 0.5, 0.35, start, end), False), (head, False)]


def _standby():
    # A crescent moon: the outer arc and an inner arc that cuts it.
    outer = _arc(0.5, 0.5, 0.36, 60, 300)
    inner = _arc(0.75, 0.5, 0.32, 257.4, 102.6)
    return [(outer + inner, True)]


def _lock():
    body = [0.2, 0.12, 0.8, 0.12, 0.8, 0.55, 0.2, 0.55]
    shackle = [0.32, 0.55] + _arc(0.5, 0.7, 0.18, 180, 0) + [0.68, 0.55]
    keyhole = [0.5, 0.28, 0.5, 0.38]
    return [(body, True), (shackle, False), (keyhole, False)]


def _logout():
    door = [0.55, 0.3, 0.55, 0.12, 0.12, 0.12, 0.12, 0.88, 0.55, 0.88, 0.55, 0.7]
    arrow = [0.35, 0.5, 0.92, 0.5]
    head = [0.76, 0.64, 0.92, 0.5, 0.76, 0.36]
    return [(door, False), (arrow, False), (head, False)]


SHAPES = {
    "power": _power,
    "shutdown": _power,
    "restart": _restart,
    "suspend": _standby,
    "lock": _lock,
    "logout": _logout,
}


class Icon(Widget):
    """A line icon; ``kind`` is a key of SHAPES."""

    kind = StringProperty("power")
    color = ListProperty([1, 1, 1, 1])

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, color=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        side = min(self.width, self.height)
        x0 = self.x + (self.width - side) / 2
        y0 = self.y + (self.height - side) / 2
        with self.canvas:
            Color(*self.color)
            for points, close in SHAPES[self.kind]():
                scaled = [
                    (x0 if i % 2 == 0 else y0) + v * side for i, v in enumerate(points)
                ]
                Line(points=scaled, width=max(1.0, dp(1.6)), close=close, joint="round")
