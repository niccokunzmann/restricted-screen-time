"""The tray icon: its picture, and the StatusNotifierItem on a private bus."""

import shutil
import subprocess
import sys
import threading

import pytest

from child_time_keeper import tray


def test_icon_has_the_app_colours():
    rgba = tray.icon_rgba(32)
    assert len(rgba) == 32 * 32 * 4
    pixels = {rgba[i : i + 3] for i in range(0, len(rgba), 4) if rgba[i + 3] == 255}
    assert bytes(tray.DARK) in pixels
    assert bytes(tray.BLUE) in pixels
    assert bytes(tray.GREEN) in pixels
    assert rgba[:4] == b"\0\0\0\0"  # the corner is transparent


def test_argb_is_rgba_reordered():
    rgba, argb = tray.icon_rgba(22), tray.icon_argb(22)
    assert argb[0::4] == rgba[3::4]
    assert argb[1::4] == rgba[0::4]


@pytest.fixture
def session_bus(monkeypatch):
    exe = shutil.which("dbus-daemon")
    if not sys.platform.startswith("linux") or not exe:
        pytest.skip("needs dbus-daemon")
    daemon = subprocess.Popen(  # noqa: S603
        [exe, "--session", "--nofork", "--print-address=1"],
        stdout=subprocess.PIPE,
        text=True,
    )
    address = daemon.stdout.readline().strip()
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", address)
    yield address
    daemon.terminate()
    daemon.wait(5)


def fake_watcher(registered: list, ready: threading.Event):
    """Owns the watcher name, accepts one item, then opens it like a click."""
    from jeepney import DBusAddress, HeaderFields, new_method_call, new_method_return
    from jeepney.bus_messages import message_bus
    from jeepney.io.blocking import open_dbus_connection

    conn = open_dbus_connection(bus="SESSION")
    conn.send_and_get_reply(message_bus.RequestName(tray.WATCHER))
    ready.set()
    msg = conn.receive()
    sender = msg.header.fields[HeaderFields.sender]
    registered.append(msg.body[0])
    conn.send(new_method_return(msg))
    item = DBusAddress(msg.body[0], bus_name=sender)
    props = conn.send_and_get_reply(
        new_method_call(
            item.with_interface("org.freedesktop.DBus.Properties"),
            "GetAll",
            "s",
            (tray.ITEM,),
        ),
        timeout=5,
    ).body[0]
    registered.append(props["Title"][1])
    registered.append(props["IconPixmap"][1][0][:2])
    conn.send_and_get_reply(
        new_method_call(item.with_interface(tray.ITEM), "Activate", "ii", (0, 0)),
        timeout=5,
    )
    conn.close()


def test_status_notifier_item(session_bus):
    registered, ready, clicked = [], threading.Event(), threading.Event()
    watcher = threading.Thread(target=fake_watcher, args=(registered, ready))
    watcher.start()
    ready.wait(5)
    assert tray.LinuxTray(clicked.set).start()
    assert clicked.wait(5)
    watcher.join(5)
    assert registered == [tray.ITEM_PATH, "Child Time Keeper", (22, 22)]


def test_no_watcher_no_tray(session_bus):
    assert not tray.LinuxTray(lambda: None).start()
