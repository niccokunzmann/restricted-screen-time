import time

import pytest

from child_time_keeper import updates


class FakeSignal:
    def __init__(self, **info):
        sig = {int: "u", str: "s"}
        self.body = ({k: (sig[type(v)], v) for k, v in info.items()},)


class FakeConn:
    """Hands out queued Progress signals like jeepney's recv_until_filtered."""

    def __init__(self, *signals):
        self.signals = list(signals)

    def recv_until_filtered(self, _queue, timeout):
        if not self.signals:
            raise TimeoutError
        return self.signals.pop(0)


def wait(*signals):
    return updates._wait(FakeConn(*signals), None, time.monotonic() + 5)


def test_update_installed():
    result = wait(
        FakeSignal(status=0, n_ops=2, op=0, progress=10),
        FakeSignal(status=0, n_ops=2, op=1, progress=90),
        FakeSignal(status=2),
    )
    assert result.updated
    assert "installed" in result.message


def test_no_update():
    result = wait(FakeSignal(status=1))
    assert not result.updated
    assert "newest version" in result.message


def test_update_failed():
    result = wait(FakeSignal(status=3, error_message="needs new permissions"))
    assert not result.updated
    assert "needs new permissions" in result.message


def test_no_answer():
    with pytest.raises(TimeoutError):
        wait(FakeSignal(status=0))


def test_not_in_flatpak(monkeypatch):
    monkeypatch.setattr(updates, "available", lambda: False)
    result = updates.update()
    assert not result.updated
    assert "Flatpak" in result.message


def test_restart_keeps_app_settings(monkeypatch):
    monkeypatch.setenv("CTK_DRY_RUN", "1")
    monkeypatch.setenv("SDL_VIDEODRIVER", "offscreen")
    monkeypatch.setenv("SECRET_TOKEN", "x")
    env = updates._restart_env()
    assert env["CTK_DRY_RUN"] == "1"
    assert env["SDL_VIDEODRIVER"] == "offscreen"
    assert env[updates.RESTART_ENV] == "1"
    assert "SECRET_TOKEN" not in env


# ---------------------------------------------------------------- network


def test_failed_update_is_retried():
    result = wait(FakeSignal(status=updates.STATUS_FAILED, error_message="offline"))
    assert result.failed
    assert not wait(FakeSignal(status=updates.STATUS_EMPTY)).failed


@pytest.mark.parametrize(
    ("net", "reason"),
    [
        (updates.Network(True, False, 4), None),
        (updates.Network(), None),  # nothing known: try, and retry on failure
        (updates.Network(False, False, 1), "Waiting for an internet connection."),
        (updates.Network(True, False, 3), "Waiting for an internet connection."),
        (
            updates.Network(True, True, 4),
            "Waiting for a connection without mobile data.",
        ),
    ],
)
def test_wait_reason(net, reason):
    assert net.wait_reason() == reason


def portal(monkeypatch, answers):
    def query(_bus, _name, _path, interface, method, *_args):
        assert interface == updates.NETWORK_MONITOR
        if method not in answers:
            raise RuntimeError("No such method")
        return (answers[method],)

    monkeypatch.setattr("child_time_keeper.system_actions.dbus_query", query)


def test_network_from_get_status(monkeypatch):
    portal(
        monkeypatch,
        {
            "GetStatus": {
                "available": ("b", True),
                "metered": ("b", True),
                "connectivity": ("u", 4),
            }
        },
    )
    assert updates.network() == updates.Network(True, True, 4)


def test_network_from_older_portal(monkeypatch):
    portal(monkeypatch, {"GetAvailable": False, "GetMetered": False})
    assert updates.network() == updates.Network(False, False, None)


def test_network_without_portal(monkeypatch):
    portal(monkeypatch, {})
    assert updates.network() == updates.Network()
