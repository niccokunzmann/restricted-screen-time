"""The lock/unlock state machine. Pure Python, no UI code, fully unit tested.

The controller is driven by ``tick(dt)``. ``dt`` is capped so that time spent
in standby (or a frozen process) never counts: after resume the grace period
continues where it stopped instead of firing the block action immediately.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from . import totp

if TYPE_CHECKING:
    from collections.abc import Callable

    from .config import Session, Settings, VoiceMessage

SETUP = "setup"  # no authenticator registered yet
BLOCKING = "blocking"  # time is up; waiting for an unlock code
UNLOCKED = "unlocked"  # counting down the allowed time
PAUSED = "paused"  # parent paused the behaviour in the settings

MAX_TICK = 2.0  # seconds; larger gaps (suspend) are ignored
MAX_FAILURES = 5  # wrong codes in a row before a cool-down
COOLDOWN_SECONDS = 30
RESUME_WINDOW = 600  # restore an unlocked session after a restart within 10 min
SETTINGS_IDLE_TIMEOUT = 600


class Listener(Protocol):
    def on_state_changed(self, state: str) -> None: ...
    def on_block_action(self, action: str) -> None: ...
    def on_play_voice(self, message: VoiceMessage) -> None: ...
    def on_settings_changed(self) -> None: ...


@dataclass
class CodeResult:
    kind: str  # "unlock" | "settings" | "invalid" | "cooldown" | "format"
    session: Session | None = None
    wait_seconds: int = 0

    @property
    def ok(self) -> bool:
        return self.kind in ("unlock", "settings")


class Controller:
    def __init__(
        self,
        settings: Settings,
        listener: Listener,
        save: Callable[[Settings], None],
        save_state: Callable[[dict], None] = lambda _s: None,
        clock: Callable[[], float] = time.time,
    ):
        self.settings = settings
        self.listener = listener
        self._save = save
        self._save_state = save_state
        self.clock = clock
        self.state = SETUP
        self.remaining = 0.0  # unlocked seconds left
        self.grace_left = 0.0  # seconds until the block action fires
        self.active_session: Session | None = None
        self.failures = 0
        self.cooldown_left = 0.0
        self.settings_open = False
        self.settings_idle = 0.0
        self._state_save_timer = 0.0

    # ------------------------------------------------------------ startup
    def start(self, saved_state: dict | None = None) -> None:
        if not self.settings.registered:
            self._set_state(SETUP)
            return
        saved_state = saved_state or {}
        age = self.clock() - float(saved_state.get("saved_at", 0))
        remaining = float(saved_state.get("remaining", 0))
        if (
            saved_state.get("state") == UNLOCKED
            and 0 <= age <= RESUME_WINDOW
            and remaining > 0
        ):
            # Short restart (crash, quick reboot): keep the time that was left.
            self.remaining = remaining
            self.active_session = self._session_by_id(saved_state.get("session"))
            self._set_state(
                PAUSED if self.settings.is_paused(self.clock()) else UNLOCKED
            )
        elif self.settings.is_paused(self.clock()):
            self._set_state(PAUSED)
        else:
            self._begin_block()

    # ------------------------------------------------------------ helpers
    def _session_by_id(self, sid) -> Session | None:
        return next((s for s in self.settings.sessions if s.id == sid), None)

    def _set_state(self, state: str) -> None:
        changed = state != self.state
        self.state = state
        self._persist_state()
        if changed:
            self.listener.on_state_changed(state)

    def _persist_state(self) -> None:
        self._save_state(
            {
                "state": self.state,
                "remaining": round(self.remaining, 1),
                "session": self.active_session.id if self.active_session else None,
                "saved_at": self.clock(),
            }
        )

    def _begin_block(self) -> None:
        self.remaining = 0.0
        self.active_session = None
        self.grace_left = float(self.settings.grace_seconds)
        self._set_state(BLOCKING)
        for msg in self.settings.voice_messages:
            if msg.trigger == "on_block":
                self.listener.on_play_voice(msg)

    @property
    def timer_visible(self) -> bool:
        return (
            self.state == BLOCKING
            and not self.settings_open
            and self.grace_left <= self.settings.timer_seconds
        )

    # ------------------------------------------------------------ ticking
    def tick(self, dt: float) -> None:
        dt = max(0.0, min(dt, MAX_TICK))
        if self.cooldown_left > 0:
            self.cooldown_left = max(0.0, self.cooldown_left - dt)
            if self.cooldown_left == 0:
                self.failures = 0

        if self.settings_open:
            self.settings_idle += dt
            if self.settings_idle >= SETTINGS_IDLE_TIMEOUT:
                self.close_settings()

        if self.state == SETUP:
            return

        paused = self.settings.is_paused(self.clock())
        if self.settings.paused and not paused:
            # A timed pause just ran out.
            self.settings.paused = False
            self.settings.pause_until = 0.0
            self._save(self.settings)
            self.listener.on_settings_changed()

        if paused:
            if self.state != PAUSED:
                self._set_state(PAUSED)
            return
        if self.state == PAUSED:
            if self.remaining > 0:
                self._set_state(UNLOCKED)
            else:
                self._begin_block()
            return

        if self.state == UNLOCKED:
            before = self.remaining
            self.remaining = max(0.0, self.remaining - dt)
            for msg in self.settings.voice_messages:
                if msg.trigger == "before":
                    mark = msg.minutes_before * 60
                    if before > mark >= self.remaining:
                        self.listener.on_play_voice(msg)
            self._state_save_timer += dt
            if self._state_save_timer >= 15:
                self._state_save_timer = 0.0
                self._persist_state()
            if self.remaining <= 0:
                self._begin_block()
            return

        if self.state == BLOCKING and not self.settings_open:
            self.grace_left -= dt
            if self.grace_left <= 0:
                self.listener.on_block_action(self.settings.block_action)
                # Start the next round: after resume / unlock of the desktop the
                # child again has the grace period to get a code from a parent.
                self.grace_left = float(self.settings.grace_seconds)

    # ------------------------------------------------------------ codes
    def submit_code(self, code: str) -> CodeResult:
        code = (code or "").strip()
        if not totp.CODE_RE.match(code):
            return CodeResult("format")
        if self.cooldown_left > 0:
            return CodeResult("cooldown", wait_seconds=int(self.cooldown_left) + 1)
        now = self.clock()
        for session in self.settings.sessions:
            step = totp.verify(
                session.settings_secret,
                code,
                now=now,
                last_step=session.last_settings_step,
            )
            if step is not None:
                session.last_settings_step = step
                self._save(self.settings)
                self.failures = 0
                self.open_settings()
                return CodeResult("settings", session=session)
        for session in self.settings.sessions:
            step = totp.verify(
                session.unlock_secret, code, now=now, last_step=session.last_unlock_step
            )
            if step is not None:
                session.last_unlock_step = step
                self._save(self.settings)
                self.failures = 0
                self.unlock(session)
                return CodeResult("unlock", session=session)
        self.failures += 1
        if self.failures >= MAX_FAILURES:
            self.cooldown_left = float(COOLDOWN_SECONDS)
            return CodeResult("cooldown", wait_seconds=COOLDOWN_SECONDS)
        return CodeResult("invalid")

    def unlock(self, session: Session) -> None:
        """Grant the session's time. Entering a code while unlocked never
        shortens the remaining time."""
        seconds = float(session.minutes * 60)
        self.remaining = (
            max(self.remaining, seconds) if self.state == UNLOCKED else seconds
        )
        self.active_session = session
        self._state_save_timer = 0.0
        if self.settings.is_paused(self.clock()):
            self._set_state(PAUSED)
        else:
            self._set_state(UNLOCKED)
        self._persist_state()

    def block_now(self) -> None:
        if self.state in (UNLOCKED, PAUSED):
            self._begin_block()

    # ------------------------------------------------------------ settings
    def open_settings(self) -> None:
        self.settings_open = True
        self.settings_idle = 0.0

    def touch_settings(self) -> None:
        self.settings_idle = 0.0

    def close_settings(self) -> None:
        if not self.settings_open:
            return
        self.settings_open = False
        if self.state == BLOCKING:
            # Give a fresh grace period after the parent leaves the settings.
            self.grace_left = float(self.settings.grace_seconds)
        self.listener.on_settings_changed()

    def complete_registration(self) -> None:
        """Called after the first session was verified."""
        if self.state == SETUP and self.settings.registered:
            self.open_settings()
            self._begin_block()

    def settings_saved(self) -> None:
        """Re-evaluate after the parent changed settings."""
        if self.state == BLOCKING:
            self.grace_left = min(self.grace_left, float(self.settings.grace_seconds))
        if not self.settings.registered:
            self._set_state(SETUP)
