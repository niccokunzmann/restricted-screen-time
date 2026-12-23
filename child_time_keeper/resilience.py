"""The app keeps running when something fails: a save on a full disk, an
error in a button or timer. Without Kivy's window, so it can be tested."""

from __future__ import annotations

import contextlib
import logging
import time
from typing import TYPE_CHECKING

from kivy.base import ExceptionHandler, ExceptionManager

from . import storage
from .config import Settings, ValidationError
from .i18n import _

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)

# Shows a short message in the window; set by the app.
notify: Callable[[str], None] = lambda _text: None  # noqa: E731

# How often a notice about a failed save is shown at most (seconds).
NOTICE_EVERY = 60
# More errors than this within ERROR_WINDOW seconds: the app is stuck in a
# loop of errors, so it ends and the watcher starts it again.
ERROR_LIMIT = 50
ERROR_WINDOW = 10


def _notice(text: str) -> None:
    with contextlib.suppress(Exception):
        notify(text)


def save_settings(settings: Settings) -> bool:
    """Save, or log and tell when the disk is full; the app keeps running.

    Invalid settings still raise ValidationError for the form to show."""
    try:
        storage.save_settings(settings)
    except ValidationError:
        raise
    except Exception:
        log.exception("The settings could not be saved")
        _notice(_("The settings could not be saved. Is the disk full?"))
        return False
    return True


def save_state(state: dict) -> bool:
    """Save the countdown; it keeps running in memory when that fails."""
    try:
        storage.save_state(state)
    except Exception:
        log.exception("The state could not be saved")
        _notice(_("The settings could not be saved. Is the disk full?"))
        return False
    return True


class KeepRunning(ExceptionHandler):
    """An error in a button or timer is logged; the app keeps running."""

    def __init__(self, clock=time.monotonic):
        super().__init__()
        self.clock = clock
        self.recent: list[float] = []

    def handle_exception(self, inst):
        if isinstance(inst, (KeyboardInterrupt, SystemExit)):
            return ExceptionManager.RAISE
        now = self.clock()
        self.recent = [t for t in self.recent if now - t < ERROR_WINDOW]
        self.recent.append(now)
        if len(self.recent) > ERROR_LIMIT:
            return ExceptionManager.RAISE  # the watcher starts the app again
        with contextlib.suppress(Exception):
            log.error("Error, the app keeps running", exc_info=inst)
        _notice(_("Something went wrong. The app keeps running."))
        return ExceptionManager.PASS
