"""Settings model (pydantic), validation and persistence.

All limits live in the pydantic models, so neither the UI nor the stored
file can contain out-of-range values.
"""

from __future__ import annotations

import getpass
import os
import socket
import time
import uuid
from pathlib import Path
from typing import Annotated, Literal

import platformdirs
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)
from pydantic import ValidationError as PydanticValidationError

from .i18n import _

# The official app ID. Flatpak installations from before 0.1.38 run under
# LEGACY_APP_ID, which the repository still publishes, so they keep updating.
APP_ID = "io.github.niccokunzmann.ChildTimeKeeper"
LEGACY_APP_ID = "io.github.childtimekeeper.ChildTimeKeeper"
APP_IDS = (APP_ID, LEGACY_APP_ID)


def app_id() -> str:
    """The ID this app runs under: an old Flatpak installation keeps its ID for
    its updates, restarts, icon and start at login."""
    running = os.environ.get("FLATPAK_ID", "")
    return running if running in APP_IDS else APP_ID


APP_NAME = "Child Time Keeper"
WEBSITE = "https://child-time-keeper.quelltext.eu/"
ISSUES = "https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose"

BlockAction = Literal["lock", "suspend", "logout", "restart", "shutdown", "none"]
Appearance = Literal["system", "light", "dark"]
Language = Literal["system", "en", "de", "fr", "es"]
BLOCK_ACTIONS: tuple[str, ...] = (
    "lock",
    "suspend",
    "logout",
    "restart",
    "shutdown",
    "none",
)
BLOCK_ACTION_LABELS = {
    "lock": "Lock screen",
    "suspend": "Standby (suspend)",
    "logout": "Log out",
    "restart": "Restart",
    "shutdown": "Shut down",
    "none": "Nothing (overlay only)",
}
# English names; shown through block_action_label() / block_action_noun().
# Under the countdown: "10 / seconds until shutdown".
BLOCK_ACTION_NOUNS = {
    "lock": "lock",
    "suspend": "standby",
    "logout": "log out",
    "restart": "restart",
    "shutdown": "shutdown",
}

# (min, max) inclusive; shown as hints in the UI.
LIMITS = {
    "unlock_minutes": (1, 1440),
    "grace_seconds": (10, 600),
    "timer_seconds": (1, 600),
    "pause_minutes": (0, 1440),
    "voice_minutes_before": (1, 1440),
    "voice_record_seconds": (1, 120),
}
NAME_MAX = 30


def block_action_label(action: str) -> str:
    """The name of a block action in the current language."""
    return {
        "lock": _("Lock screen"),
        "suspend": _("Standby (suspend)"),
        "logout": _("Log out"),
        "restart": _("Restart"),
        "shutdown": _("Shut down"),
        "none": _("Nothing (overlay only)"),
    }[action]


def block_action_noun(action: str) -> str:
    """Under the countdown: "10 / seconds until shutdown"."""
    return {
        "lock": _("lock"),
        "suspend": _("standby"),
        "logout": _("log out"),
        "restart": _("restart"),
        "shutdown": _("shutdown"),
    }.get(action, action)


def field_title(title: str) -> str:
    """The title of a settings field (``Field(title=...)``), translated."""
    return {
        "Unlock time (minutes)": _("Unlock time (minutes)"),
        "Lock after (seconds)": _("Lock after (seconds)"),
        "Show timer for (seconds)": _("Show timer for (seconds)"),
        "Pause (minutes)": _("Pause (minutes)"),
        "Minutes before lock": _("Minutes before lock"),
        "Session name": _("Session name"),
        "Laptop name": _("Laptop name"),
        "Default unlock time (minutes)": _("Default unlock time (minutes)"),
    }.get(title, title)


def _pydantic_message(err: dict) -> str:
    """Pydantic's English message for the errors the UI can cause, translated."""
    ctx = err.get("ctx") or {}
    kind = err["type"]
    if kind == "greater_than_equal":
        return _("Input should be greater than or equal to {ge}").format(**ctx)
    if kind == "less_than_equal":
        return _("Input should be less than or equal to {le}").format(**ctx)
    if kind == "int_parsing":
        return _(
            "Input should be a valid integer, unable to parse string as an integer"
        )
    if kind == "int_from_float":
        return _("Input should be a valid integer, got a number with a fractional part")
    if kind == "int_type":
        return _("Input should be a valid integer")
    if kind == "string_too_short":
        if ctx.get("min_length") == 1:
            return _("String should have at least 1 character")
        return _("String should have at least {min_length} characters").format(**ctx)
    if kind == "string_too_long":
        if ctx.get("max_length") == 1:
            return _("String should have at most 1 character")
        return _("String should have at most {max_length} characters").format(**ctx)
    return err["msg"].removeprefix("Value error, ")


LAPTOP_NAME_MAX = 40


def _int(key: str, title: str):
    lo, hi = LIMITS[key]
    return Annotated[int, Field(ge=lo, le=hi, title=title, strict=False)]


UnlockMinutes = _int("unlock_minutes", "Unlock time (minutes)")
GraceSeconds = _int("grace_seconds", "Lock after (seconds)")
TimerSeconds = _int("timer_seconds", "Show timer for (seconds)")
PauseMinutes = _int("pause_minutes", "Pause (minutes)")
VoiceMinutes = _int("voice_minutes_before", "Minutes before lock")
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=NAME_MAX,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]*$",
    ),
    Field(title="Session name"),
]
LaptopName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=LAPTOP_NAME_MAX,
        pattern=r"^[A-Za-z0-9._-]+(@[A-Za-z0-9._-]+)?$",
    ),
    Field(title="Laptop name"),
]
Secret = Annotated[str, StringConstraints(pattern=r"^[A-Z2-7]{16,64}$")]
# Only plain file names, so a value can never point outside the voice folder.
VoiceFile = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]+\.wav$")]


class ValidationError(ValueError):
    """A user-facing validation message."""


def friendly(exc: PydanticValidationError, model: type[BaseModel] | None = None) -> str:
    """Turn the first pydantic error into a short sentence for the UI."""
    err = exc.errors()[0]
    loc = err.get("loc") or ()
    title = None
    if model is not None and loc and loc[0] in model.model_fields:
        title = model.model_fields[loc[0]].title
    msg = _pydantic_message(err)
    if err["type"] == "string_pattern_mismatch":
        msg = _("contains characters that are not allowed")
    if title:
        return _("{title}: {message}.").format(title=field_title(title), message=msg)
    return _("{message}.").format(message=msg)


def check(type_, value, title: str):
    """Validate a single value with one of the Annotated types above."""
    try:
        return TypeAdapter(type_).validate_python(value)
    except PydanticValidationError as exc:
        raise ValidationError(
            _("{title}: {message}").format(title=title, message=friendly(exc))
        ) from None


# ---------------------------------------------------------------- paths


def config_dir() -> Path:
    override = os.environ.get("CTK_CONFIG_DIR")
    if override:
        return Path(override)
    # Respects XDG_CONFIG_HOME (Flatpak: ~/.var/app/<id>/config), %APPDATA%, ~/Library
    return Path(platformdirs.user_config_dir("child-time-keeper", appauthor=False))


def voice_dir() -> Path:
    return config_dir() / "voice"


def default_laptop_name() -> str:
    try:
        name = f"{getpass.getuser()}@{socket.gethostname().split('.')[0]}"
        return TypeAdapter(LaptopName).validate_python(name)
    except Exception:  # noqa: BLE001
        return "user@laptop"


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


# ---------------------------------------------------------------- models


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Session(_Model):
    """An unlock code in the authenticator app, granting ``minutes``."""

    name: Name
    minutes: UnlockMinutes
    unlock_secret: Secret
    id: str = Field(default_factory=_new_id)
    last_unlock_step: int = -1


class VoiceMessage(_Model):
    trigger: Literal["before", "on_block"]
    file: VoiceFile
    minutes_before: VoiceMinutes = 5
    id: str = Field(default_factory=_new_id)

    @property
    def path(self) -> Path:
        return voice_dir() / self.file

    def describe(self, translate: bool = True) -> str:
        """For the UI; ``translate=False`` gives English (debug report)."""
        if self.trigger == "on_block":
            if not translate:
                return "When the lock becomes active"
            return _("When the lock becomes active")
        if not translate:
            return f"{self.minutes_before} min before the lock"
        return _("{minutes} min before the lock").format(minutes=self.minutes_before)


class Settings(_Model):
    laptop_name: LaptopName = Field(default_factory=default_laptop_name)
    default_unlock_minutes: Annotated[
        UnlockMinutes, Field(title="Default unlock time (minutes)")
    ] = 60
    maximize_foreground: bool = True
    block_action: BlockAction = "none"  # overlay only
    grace_seconds: GraceSeconds = 60  # "lock screen after X seconds"
    timer_seconds: TimerSeconds = 20  # "show timer for the last X seconds"
    appearance: Appearance = "system"  # light or dark colours
    language: Language = "system"  # "system" follows the operating system
    auto_update: bool = True  # install new versions by itself (Flatpak)
    # Also play the "when the lock becomes active" messages when the app
    # starts with the lock, for example after a reboot.
    voice_on_start: bool = False
    paused: bool = False
    pause_until: float = 0.0  # 0 = paused until switched off
    # One settings code for the computer; created with the first session.
    settings_secret: Secret | None = None
    last_settings_step: int = -1
    sessions: list[Session] = Field(default_factory=list)
    voice_messages: list[VoiceMessage] = Field(default_factory=list)

    @model_validator(mode="after")
    def _cross_checks(self):
        if self.timer_seconds > self.grace_seconds:
            raise ValueError(_("'Show timer for' must not be longer than 'Lock after'"))
        if self.block_action == "none" and not self.maximize_foreground:
            raise ValueError(
                _(
                    "choose at least one blocking measure: maximize the app "
                    "or lock / standby / log out / restart / shut down"
                )
            )
        names = [s.name.lower() for s in self.sessions]
        if len(names) != len(set(names)):
            raise ValueError(_("session names must be unique"))
        secrets = [s.unlock_secret for s in self.sessions]
        if self.settings_secret is not None:
            secrets.append(self.settings_secret)
        if len(secrets) != len(set(secrets)):
            raise ValueError(_("every authenticator code needs its own key"))
        if self.sessions and self.settings_secret is None:
            raise ValueError(_("the settings code is missing"))
        return self

    @classmethod
    def parse(cls, data: dict) -> Settings:
        """Validate, raising a user-facing ValidationError."""
        try:
            return cls.model_validate(data)
        except PydanticValidationError as exc:
            raise ValidationError(friendly(exc, cls)) from None

    def validate_all(self) -> None:
        Settings.parse(self.model_dump())

    @property
    def registered(self) -> bool:
        return bool(self.sessions)

    def is_paused(self, now: float | None = None) -> bool:
        if not self.paused:
            return False
        if self.pause_until <= 0:
            return True
        return (time.time() if now is None else now) < self.pause_until
