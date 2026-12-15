"""Ask the window manager for the keyboard focus.

Raising a window is not enough: many window managers (GNOME's Mutter, KDE's
KWin) protect against "focus stealing" and leave the keyboard with the program
used before, so a typed code would end up there. On X11 (also XWayland) the
app therefore sends ``_NET_ACTIVE_WINDOW`` with the source "pager", the request
a task bar sends when the user clicks a window: window managers follow it
without the focus-stealing check.

On Windows, SDL's own hint ``SDL_HINT_FORCE_RAISEWINDOW`` (set in __main__)
does the same.
"""

from __future__ import annotations

import ctypes
import logging
import sys

log = logging.getLogger(__name__)

CLIENT_MESSAGE = 33
# SubstructureNotifyMask | SubstructureRedirectMask: how EWMH requests go to
# the window manager.
SUBSTRUCTURE_MASKS = (1 << 19) | (1 << 20)
SOURCE_PAGER = 2
CURRENT_TIME = 0


class ClientMessage(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("message_type", ctypes.c_ulong),
        ("format", ctypes.c_int),
        ("data", ctypes.c_long * 5),
    ]


class XEvent(ctypes.Union):
    # Xlib's XEvent is a union padded to 24 longs.
    _fields_ = [("xclient", ClientMessage), ("pad", ctypes.c_long * 24)]


_xlib = None
_failed = False


def _load_xlib():
    global _xlib, _failed  # noqa: PLW0603 - loaded once
    if _xlib is None and not _failed:
        try:
            lib = ctypes.CDLL("libX11.so.6")
        except OSError as exc:
            log.info("No libX11, cannot ask for the keyboard focus: %s", exc)
            _failed = True
            return None
        lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        lib.XInternAtom.restype = ctypes.c_ulong
        lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        lib.XDefaultRootWindow.restype = ctypes.c_ulong
        lib.XSendEvent.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_long,
            ctypes.POINTER(XEvent),
        ]
        lib.XSendEvent.restype = ctypes.c_int
        lib.XFlush.argtypes = [ctypes.c_void_p]
        lib.XFlush.restype = ctypes.c_int
        _xlib = lib
    return _xlib


def activate_message(display: int, window: int, atom: int) -> XEvent:
    event = XEvent()
    msg = event.xclient
    msg.type = CLIENT_MESSAGE
    msg.send_event = 1
    msg.display = display
    msg.window = window
    msg.message_type = atom
    msg.format = 32
    msg.data[0] = SOURCE_PAGER
    msg.data[1] = CURRENT_TIME
    msg.data[2] = 0  # the window that had the focus: none we know of
    return event


def x11_ids(window) -> tuple[int, int] | None:
    """The X11 display pointer and window id of a Kivy window, if it is X11."""
    try:
        info = window.get_window_info()
    except Exception:  # noqa: BLE001 - not available with every window provider
        return None
    display = getattr(info, "display", None)
    xid = getattr(info, "window", None)
    if not display or not xid or type(info).__name__ != "WindowInfoX11":
        return None
    return int(display), int(xid)


def take_keyboard_focus(window) -> bool:
    """Ask the window manager to make ``window`` the active window (X11 only)."""
    if not sys.platform.startswith("linux"):
        return False
    ids = x11_ids(window)
    if ids is None:
        return False
    xlib = _load_xlib()
    if xlib is None:
        return False
    display, xid = ids
    try:
        atom = xlib.XInternAtom(display, b"_NET_ACTIVE_WINDOW", 0)
        root = xlib.XDefaultRootWindow(display)
        event = activate_message(display, xid, atom)
        ok = xlib.XSendEvent(display, root, 0, SUBSTRUCTURE_MASKS, ctypes.byref(event))
        xlib.XFlush(display)
    except Exception as exc:  # noqa: BLE001 - never crash the lock screen for this
        log.warning("Could not ask for the keyboard focus: %s", exc)
        return False
    return bool(ok)
