"""A small process that keeps the app running.

``child-time-keeper`` starts this watcher; it starts the app itself as a child
process and starts it again when it stops for any reason other than a parent
quitting it: a crash, an error the app could not handle, the system ending it
when the memory is full, or the window freezing. Quitting from the settings
(or closing the window before the setup) ends the app with exit code 0, and
then the watcher ends too. When the session ends (SIGTERM, SIGHUP), the
watcher ends the app and itself.

The watcher only uses the standard library and almost no memory, so it keeps
working when the app cannot.

The app proves that it still responds by writing a heartbeat to its standard
output (see ``heartbeat``). Once a heartbeat has arrived, a child that is
silent for ``HANG_SECONDS`` is ended and started again. Without any heartbeat
(a platform where the output does not arrive), the watcher only waits for the
child to end.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

# Set for the app started by the watcher.
WATCHED_ENV = "CTK_WATCHED"
# Set to run the app without a watcher (development, tests).
NO_WATCHDOG_ENV = "CTK_NO_WATCHDOG"

# Seconds to wait before starting the app again after the 1st, 2nd, ... stop in
# a row; a run longer than STABLE_SECONDS starts the count again.
DELAYS = (1, 2, 5, 10, 30)
STABLE_SECONDS = 300
HANG_SECONDS = 180
HEARTBEAT = b"."
HEARTBEAT_SECONDS = 10

# The app ended by a signal that ends the session as well: give the watcher's
# own signal time to arrive before starting the app again.
_SESSION_SIGNALS = {
    -getattr(signal, n) for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)
}


def child_command(argv: list[str]) -> list[str]:
    """The command that starts this same program as the watched app."""
    if getattr(sys, "frozen", False):  # PyInstaller: the program itself
        return [sys.executable, *argv]
    return [sys.executable, "-m", "child_time_keeper", *argv]


def note_to(log_file: Path | None) -> Callable[[str], None]:
    """A logger that cannot fail: one line to stderr and to the log file,
    opened only for that line (the app rotates the file)."""

    def note(message: str) -> None:
        line = time.strftime("%Y-%m-%d %H:%M:%S") + " WATCHER " + message + "\n"
        with contextlib.suppress(Exception):
            sys.stderr.write(line)
            sys.stderr.flush()
        if log_file is not None:
            with (
                contextlib.suppress(Exception),
                Path(log_file).open("a", encoding="utf-8") as fh,
            ):
                fh.write(line)

    return note


class Watcher:
    def __init__(
        self,
        command: list[str],
        env: dict[str, str] | None = None,
        note: Callable[[str], None] = print,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        hang_seconds: float = HANG_SECONDS,
    ):
        self.command = command
        self.env = env
        self.note = note
        self.sleep = sleep
        self.clock = clock
        self.hang_seconds = hang_seconds
        self.stopping = False
        self.child: subprocess.Popen | None = None
        self.last_heartbeat: float | None = None

    # ---- signals -------------------------------------------------------
    def install_signal_handlers(self) -> None:
        for name in ("SIGTERM", "SIGHUP", "SIGINT"):
            if hasattr(signal, name):
                with contextlib.suppress(ValueError, OSError):  # not main thread
                    signal.signal(getattr(signal, name), self._on_signal)

    def _on_signal(self, signum, _frame) -> None:
        self.stop(f"signal {signum}")

    def stop(self, why: str = "") -> None:
        """End the app and do not start it again."""
        self.stopping = True
        self.note(f"Stopping ({why})")
        self.end_child()

    def end_child(self) -> None:
        child = self.child
        if child is None or child.poll() is not None:
            return
        with contextlib.suppress(Exception):
            child.terminate()
        try:
            child.wait(timeout=10)
        except Exception:  # noqa: BLE001 - the watcher must not end
            with contextlib.suppress(Exception):
                child.kill()

    # ---- running the app ----------------------------------------------
    def _read_heartbeats(self, child: subprocess.Popen) -> None:
        stream = child.stdout
        if stream is None:
            return
        with contextlib.suppress(Exception):
            while True:
                data = (
                    stream.read1(1024) if hasattr(stream, "read1") else stream.read(1)
                )
                if not data:
                    return  # the app ended
                self.last_heartbeat = self.clock()

    def run_once(self) -> int | None:
        """Start the app and wait until it ends; its exit code, or None when it
        could not be started or froze."""
        self.last_heartbeat = None
        try:
            child = subprocess.Popen(  # noqa: S603 (our own program)
                self.command,
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
            )
        except Exception as error:  # noqa: BLE001 - out of memory, missing program, ...
            self.note(f"The app could not be started: {error!r}")
            return None
        self.child = child
        reader = threading.Thread(
            target=self._read_heartbeats, args=(child,), daemon=True
        )
        with contextlib.suppress(Exception):
            reader.start()
        while True:
            try:
                return child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            except Exception as error:  # noqa: BLE001 - the watcher must not end
                self.note(f"Waiting for the app failed: {error!r}")
            beat = self.last_heartbeat
            if (
                beat is not None
                and self.clock() - beat > self.hang_seconds
                and not self.stopping
            ):
                self.note(
                    f"The app did not respond for {self.hang_seconds:.0f} s: ending it"
                )
                self.end_child()
                return None

    def run(self) -> int:
        """Keep the app running until it quits by itself or the session ends."""
        failures = 0
        while not self.stopping:
            started = self.clock()
            code = self.run_once()
            if self.stopping:
                break
            if code == 0:
                self.note("The app quit")
                return 0
            if self.clock() - started > STABLE_SECONDS:
                failures = 0
            delay = DELAYS[min(failures, len(DELAYS) - 1)]
            failures += 1
            if code in _SESSION_SIGNALS:
                delay = max(delay, 3)
            self.note(
                f"The app stopped (exit code {code}); starting it again in {delay} s"
            )
            self._sleep(delay)
        return 0

    def _sleep(self, seconds: float) -> None:
        end = self.clock() + seconds
        while not self.stopping and self.clock() < end:
            with contextlib.suppress(Exception):
                self.sleep(min(0.5, max(0.0, end - self.clock())))


def watch(argv: list[str], log_file: Path | None) -> int:
    """Run the app under a watcher; returns when the app was quit."""
    env = dict(os.environ)
    env[WATCHED_ENV] = "1"
    watcher = Watcher(child_command(argv), env=env, note=note_to(log_file))
    watcher.install_signal_handlers()
    watcher.note(f"Watching {' '.join(watcher.command)}")
    try:
        return watcher.run()
    except BaseException as error:  # noqa: BLE001 - never leave the app without a watcher silently
        watcher.note(f"The watcher ends: {error!r}")
        watcher.end_child()
        return 0


def heartbeat() -> None:
    """Called by the watched app every HEARTBEAT_SECONDS from its main loop."""
    if not os.environ.get(WATCHED_ENV):
        return
    with contextlib.suppress(Exception):
        os.write(1, HEARTBEAT)
