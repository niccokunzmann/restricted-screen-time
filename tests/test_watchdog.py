"""The watcher starts the app again unless it was quit."""

import sys
import threading
import time

import pytest

from child_time_keeper import watchdog
from child_time_keeper.watchdog import Watcher


def py(code: str) -> list[str]:
    return [sys.executable, "-c", code]


class Clock:
    """A clock that sleeping moves forward, so restart delays take no time."""

    def __init__(self):
        self.now = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now + time.monotonic()

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def watcher(command, clock=None, **kw) -> tuple[Watcher, list[str]]:
    notes: list[str] = []
    clock = clock or Clock()
    sleep = getattr(clock, "sleep", time.sleep)
    w = Watcher(command, note=notes.append, sleep=sleep, clock=clock, **kw)
    return w, notes


def test_quitting_ends_the_watcher():
    w, notes = watcher(py("raise SystemExit(0)"))
    assert w.run() == 0
    assert notes == ["The app quit"]


def test_a_crash_starts_the_app_again(tmp_path):
    # Crashes twice (exit code 1, then killed by a signal), then quits.
    count = tmp_path / "count"
    code = f"""
import os, pathlib, signal
p = pathlib.Path({str(count)!r})
n = int(p.read_text()) if p.exists() else 0
p.write_text(str(n + 1))
if n == 0:
    raise SystemExit(1)
if n == 1:
    os.kill(os.getpid(), signal.SIGKILL)
"""
    if sys.platform == "win32":
        code = code.replace("os.kill(os.getpid(), signal.SIGKILL)", "os._exit(3)")
    clock = Clock()
    w, notes = watcher(py(code), clock)
    assert w.run() == 0
    assert count.read_text() == "3"
    assert notes[-1] == "The app quit"
    assert len([n for n in notes if "starting it again" in n]) == 2
    assert sum(clock.slept) == pytest.approx(1 + 2, abs=0.1)  # DELAYS


def test_the_delay_grows_and_resets_after_a_long_run():
    w, _notes = watcher(py("raise SystemExit(1)"))
    delays = []
    codes = iter([1, 1, 1, 1, 1, 1, 1])

    def run_once():
        code = next(codes, 0)
        if len(delays) == 5:  # this run lasts long: the count starts again
            w.clock.now += watchdog.STABLE_SECONDS + 1
        return code

    w.run_once = run_once
    w._sleep = delays.append
    assert w.run() == 0
    assert delays == [1, 2, 5, 10, 30, 1, 2]


def test_a_missing_program_does_not_end_the_watcher():
    w, notes = watcher(["/no/such/program"])
    calls = []
    original = w.run_once

    def run_once():
        calls.append(1)
        if len(calls) == 3:
            w.stop("test")
        return original()

    w.run_once = run_once
    assert w.run() == 0
    assert any("could not be started" in n for n in notes)


def test_stop_ends_the_app_and_does_not_start_it_again():
    w, notes = watcher(py("import time; time.sleep(60)"))
    threading.Timer(0.5, w.stop, args=("test",)).start()
    started = time.monotonic()
    assert w.run() == 0
    assert time.monotonic() - started < 20
    assert w.child.poll() is not None
    assert not any("starting it again" in n for n in notes)


def test_a_frozen_app_is_ended_and_started_again():
    # Sends one heartbeat, then hangs.
    code = "import os, time; os.write(1, b'.'); time.sleep(60)"
    w, notes = watcher(py(code), clock=time.monotonic, hang_seconds=1)
    w.sleep = lambda _s: w.stop("test")  # end after the first restart
    started = time.monotonic()
    w.run()
    assert time.monotonic() - started < 20
    assert any("did not respond" in n for n in notes)


def test_an_app_without_heartbeat_is_not_seen_as_frozen():
    w, notes = watcher(py("import time; time.sleep(2.5)"), hang_seconds=0.5)
    w.sleep = lambda _s: w.stop("test")
    w.run()
    assert not any("did not respond" in n for n in notes)


def test_heartbeat_only_when_watched(monkeypatch, capfd):
    monkeypatch.delenv(watchdog.WATCHED_ENV, raising=False)
    watchdog.heartbeat()
    assert capfd.readouterr().out == ""
    monkeypatch.setenv(watchdog.WATCHED_ENV, "1")
    watchdog.heartbeat()
    assert capfd.readouterr().out == "."


def test_notes_never_fail(tmp_path):
    note = watchdog.note_to(tmp_path / "missing" / "dir" / "log.txt")
    note("still fine")  # the folder does not exist: no error
    log = tmp_path / "log.txt"
    watchdog.note_to(log)("hello")
    assert "WATCHER hello" in log.read_text()


def test_the_restart_after_an_update_is_watched_again(monkeypatch):
    from child_time_keeper import updates

    monkeypatch.setenv(watchdog.WATCHED_ENV, "1")
    monkeypatch.setenv("CTK_OTHER", "x")
    env = updates._restart_env()
    assert watchdog.WATCHED_ENV not in env
    assert env["CTK_OTHER"] == "x"
