"""Taking the keyboard focus: the X11 request must be exactly what EWMH asks for."""

import ctypes

from child_time_keeper import focus


def test_xevent_has_xlib_size():
    # XEvent is 24 longs; a wrong size would make XSendEvent read garbage.
    assert ctypes.sizeof(focus.XEvent) == 24 * ctypes.sizeof(ctypes.c_long)


def test_activate_message_is_a_pager_request():
    msg = focus.activate_message(1234, 0x4200007, 321).xclient
    assert msg.type == focus.CLIENT_MESSAGE
    assert msg.window == 0x4200007
    assert msg.message_type == 321
    assert msg.format == 32
    assert list(msg.data) == [focus.SOURCE_PAGER, focus.CURRENT_TIME, 0, 0, 0]


class FakeWindow:
    def __init__(self, info):
        self.info = info

    def get_window_info(self):
        return self.info


def test_no_x11_window_does_nothing():
    assert focus.x11_ids(FakeWindow(None)) is None
    assert not focus.take_keyboard_focus(FakeWindow(None))

    class Broken:
        def get_window_info(self):
            raise RuntimeError

    assert not focus.take_keyboard_focus(Broken())


def test_x11_ids():
    class WindowInfoX11:
        display = 99
        window = 7

    assert focus.x11_ids(FakeWindow(WindowInfoX11())) == (99, 7)
