"""Notice that the computer was in standby.

On Linux, CLOCK_BOOTTIME keeps counting during standby (suspend), but
CLOCK_MONOTONIC does not. When the distance between the two grows, the
computer was asleep for that long. Elsewhere this is not available
(``supported`` is False) and ``slept()`` always returns 0.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

MIN_SLEEP = 1.0  # seconds; smaller differences are clock noise


def _boottime() -> Callable[[], float] | None:
    clock = getattr(time, "CLOCK_BOOTTIME", None)
    if clock is None:
        return None
    try:
        time.clock_gettime(clock)
    except OSError:
        return None
    return lambda: time.clock_gettime(clock)


class SleepWatch:
    def __init__(
        self,
        boottime: Callable[[], float] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self._boottime = boottime if boottime is not None else _boottime()
        self._monotonic = monotonic
        self.supported = self._boottime is not None
        self._offset = self._read()

    def _read(self) -> float:
        if self._boottime is None:
            return 0.0
        return self._boottime() - self._monotonic()

    def slept(self) -> float:
        """Seconds in standby since the last call (0 if none)."""
        offset = self._read()
        asleep = offset - self._offset
        self._offset = offset
        return asleep if asleep >= MIN_SLEEP else 0.0
