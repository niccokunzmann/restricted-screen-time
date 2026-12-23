"""An icon in the system tray: clicking it opens the app.

Linux: a StatusNotifierItem on the session bus (KDE Plasma, Xfce, Cinnamon,
Ubuntu's GNOME with the AppIndicator extension). Flatpak permission:
``--talk-name=org.kde.StatusNotifierWatcher``. Windows: pystray.

The icon is drawn here from the same shapes as the app's SVG icon, so no image
library or icon file is needed.
"""

from __future__ import annotations

import logging
import math
import sys
import threading
from typing import TYPE_CHECKING

from .config import APP_NAME, app_id
from .i18n import _

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)

ICON_SIZES = (22, 32, 48, 64)

# ---------------------------------------------------------------- icon
# The shapes of packaging/linux/io.github.niccokunzmann.ChildTimeKeeper.svg
# in its 128 x 128 box.
DARK = (0x1B, 0x1D, 0x24)
BLUE = (0x33, 0x8C, 0xF2)
WHITE = (0xFF, 0xFF, 0xFF)
GREEN = (0x40, 0xB3, 0x66)


def _segment_distance(x, y, x1, y1, x2, y2) -> float:
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def _in_rounded_rect(x, y, x1, y1, x2, y2, r) -> bool:
    cx = min(max(x, x1 + r), x2 - r)
    cy = min(max(y, y1 + r), y2 - r)
    return x1 <= x <= x2 and y1 <= y <= y2 and math.hypot(x - cx, y - cy) <= r


def _color_at(x: float, y: float):
    """The colour of the icon at (x, y) in the 128 box, or None (transparent)."""
    color = None
    if _in_rounded_rect(x, y, 8, 8, 120, 120, 24):
        color = DARK
    if abs(math.hypot(x - 64, y - 60) - 34) <= 4:
        color = BLUE
    if (
        _segment_distance(x, y, 64, 38, 64, 62) <= 3.5
        or _segment_distance(x, y, 64, 62, 78, 72) <= 3.5
    ):
        color = WHITE
    shackle = (y <= 74 and abs(math.hypot(x - 93, y - 74) - 9) <= 2.5) or (
        74 <= y <= 80 and (abs(x - 84) <= 2.5 or abs(x - 102) <= 2.5)
    )
    if shackle or _in_rounded_rect(x, y, 78, 80, 108, 104, 4):
        color = GREEN
    return color


def icon_rgba(size: int) -> bytes:
    """The icon as RGBA bytes, row by row, smoothed with 4 x 4 samples."""
    out = bytearray()
    step = 128 / size
    samples = [(i + 0.5) / 4 for i in range(4)]
    for row in range(size):
        for col in range(size):
            r = g = b = hits = 0
            for sy in samples:
                for sx in samples:
                    c = _color_at((col + sx) * step, (row + sy) * step)
                    if c:
                        r, g, b, hits = r + c[0], g + c[1], b + c[2], hits + 1
            if hits:
                out += bytes((r // hits, g // hits, b // hits, hits * 255 // 16))
            else:
                out += b"\0\0\0\0"
    return bytes(out)


def icon_argb(size: int) -> bytes:
    """ARGB32 in network byte order, as StatusNotifierItem's IconPixmap wants."""
    rgba = icon_rgba(size)
    out = bytearray(len(rgba))
    out[0::4], out[1::4], out[2::4], out[3::4] = (
        rgba[3::4],
        rgba[0::4],
        rgba[1::4],
        rgba[2::4],
    )
    return bytes(out)


# ---------------------------------------------------------------- Linux

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
ITEM_PATH = "/StatusNotifierItem"
INTROSPECTION = f"""<node>
 <interface name="{ITEM}">
  <property name="Category" type="s" access="read"/>
  <property name="Id" type="s" access="read"/>
  <property name="Title" type="s" access="read"/>
  <property name="Status" type="s" access="read"/>
  <property name="IconName" type="s" access="read"/>
  <property name="IconPixmap" type="a(iiay)" access="read"/>
  <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
  <property name="ItemIsMenu" type="b" access="read"/>
  <method name="Activate"><arg name="x" type="i"/><arg name="y" type="i"/></method>
  <method name="SecondaryActivate">
   <arg name="x" type="i"/><arg name="y" type="i"/>
  </method>
  <method name="ContextMenu"><arg name="x" type="i"/><arg name="y" type="i"/></method>
  <method name="Scroll"><arg name="delta" type="i"/><arg name="dir" type="s"/></method>
 </interface>
 <interface name="org.freedesktop.DBus.Properties">
  <method name="Get">
   <arg type="s" direction="in"/><arg type="s" direction="in"/>
   <arg type="v" direction="out"/>
  </method>
  <method name="GetAll">
   <arg type="s" direction="in"/><arg type="a{{sv}}" direction="out"/>
  </method>
 </interface>
</node>
"""


def item_properties() -> dict[str, tuple[str, object]]:
    pixmaps = [(size, size, icon_argb(size)) for size in ICON_SIZES]
    return {
        "Category": ("s", "ApplicationStatus"),
        "Id": ("s", "child-time-keeper"),
        "Title": ("s", APP_NAME),
        "Status": ("s", "Active"),
        "IconName": ("s", app_id()),
        "IconPixmap": ("a(iiay)", pixmaps),
        "ToolTip": ("(sa(iiay)ss)", ("", [], APP_NAME, _("Click to open"))),
        "ItemIsMenu": ("b", False),
    }


class LinuxTray:
    def __init__(self, on_activate: Callable[[], None]):
        self.on_activate = on_activate
        self.properties = item_properties()
        self.conn = None

    def start(self) -> bool:
        """Show the icon. False if there is no tray (no watcher) here."""
        try:
            from jeepney import DBusAddress, new_method_call
            from jeepney.io.blocking import open_dbus_connection
            from jeepney.wrappers import unwrap_msg

            conn = open_dbus_connection(bus="SESSION")
            watcher = DBusAddress(
                "/StatusNotifierWatcher", bus_name=WATCHER, interface=WATCHER
            )
            unwrap_msg(
                conn.send_and_get_reply(
                    new_method_call(
                        watcher, "RegisterStatusNotifierItem", "s", (ITEM_PATH,)
                    ),
                    timeout=5,
                )
            )
        except Exception as exc:  # noqa: BLE001 - no tray: the window minimizes
            log.info("No system tray: %s", exc)
            return False
        self.conn = conn
        threading.Thread(target=self._serve, daemon=True, name="tray").start()
        log.info("Tray icon shown")
        return True

    def _serve(self):
        from jeepney import HeaderFields, MessageType

        while True:
            try:
                msg = self.conn.receive()
            except Exception as exc:  # noqa: BLE001
                log.warning("Tray icon stopped: %s", exc)
                return
            if msg.header.message_type != MessageType.method_call:
                continue
            fields = msg.header.fields
            try:
                self._answer(
                    msg,
                    fields.get(HeaderFields.interface),
                    fields.get(HeaderFields.member),
                )
            except Exception:
                log.exception("Tray call %s failed", fields.get(HeaderFields.member))

    def _answer(self, msg, interface, member):
        from jeepney import new_error, new_method_return

        if member in ("Activate", "SecondaryActivate", "ContextMenu"):
            self.conn.send(new_method_return(msg))
            self.on_activate()
        elif member == "Scroll":
            self.conn.send(new_method_return(msg))
        elif member == "Get" and msg.body[1] in self.properties:
            self.conn.send(new_method_return(msg, "v", (self.properties[msg.body[1]],)))
        elif member == "GetAll":
            props = self.properties if msg.body[0] == ITEM else {}
            self.conn.send(new_method_return(msg, "a{sv}", (props,)))
        elif member == "Introspect":
            self.conn.send(new_method_return(msg, "s", (INTROSPECTION,)))
        else:
            self.conn.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownMethod"))
            log.debug("Tray: unknown call %s.%s", interface, member)


# ---------------------------------------------------------------- Windows


class WindowsTray:
    def __init__(self, on_activate: Callable[[], None]):
        self.on_activate = on_activate

    def start(self) -> bool:
        try:
            import pystray
            from PIL import Image

            image = Image.frombytes("RGBA", (64, 64), icon_rgba(64))
            menu = pystray.Menu(
                pystray.MenuItem(
                    _("Open {app}").format(app=APP_NAME),
                    lambda *_args: self.on_activate(),
                    default=True,
                )
            )
            self.icon = pystray.Icon("child-time-keeper", image, APP_NAME, menu)
            self.icon.run_detached()
        except Exception as exc:  # noqa: BLE001
            log.info("No system tray: %s", exc)
            return False
        return True


def start(on_activate: Callable[[], None]):
    """Show the tray icon. Returns the tray, or None where there is none."""
    if sys.platform.startswith("linux"):
        tray = LinuxTray(on_activate)
    elif sys.platform == "win32":
        tray = WindowsTray(on_activate)
    else:
        return None
    return tray if tray.start() else None
