"""Use the same settings on several computers: export and import a settings file.

The file holds everything that should be the same on every computer: the
sessions with their authenticator keys, the settings code, the blocking options
and the voice messages. The laptop name, the pause and the runtime state stay
separate on each computer.

The authenticator keys must not leak (a child could add them to their own
authenticator app), so the file is encrypted with a password: Fernet
(AES-128-CBC + HMAC-SHA256) with a key derived from the password by scrypt.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import platformdirs
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    StringConstraints,
)
from pydantic import ValidationError as PydanticValidationError

from .config import (
    LIMITS,
    BlockAction,
    Name,
    Secret,
    Settings,
    ValidationError,
    VoiceFile,
    voice_dir,
)
from .i18n import _

FORMAT = "child-time-keeper-settings"
VERSION = 1
SUFFIX = ".ctk"
MAX_FILE_BYTES = 64 * 1024 * 1024
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1  # about 0.1 s and 32 MB
PASSWORD_MIN = 8
PASSWORD_MAX = 200


def password_problem(password: str, repeated: str | None = None) -> str | None:
    """Why ``password`` cannot protect an export, or None if it can."""
    if not password:
        return _("Enter a password.")
    if not password.strip():
        return _("The password must not be only spaces.")
    if len(password) < PASSWORD_MIN:
        return _("The password needs at least {count} characters.").format(
            count=PASSWORD_MIN
        )
    if len(password) > PASSWORD_MAX:
        return _("The password must not be longer than {count} characters.").format(
            count=PASSWORD_MAX
        )
    if repeated is not None and repeated != password:
        return _("The passwords are not the same.")
    return None


# ---------------------------------------------------------------- file schema
# Import accepts exactly this schema: every field is required, unknown fields
# and wrong types are rejected (no "60" for 60), and the values must pass the
# same limits as in the app. Export writes through the same models.


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def _limited(key: str):
    lo, hi = LIMITS[key]
    return Annotated[StrictInt, Field(ge=lo, le=hi)]


Id = Annotated[StrictStr, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class _Kdf(_Strict):
    name: Literal["scrypt"]
    salt: StrictStr
    # Limits keep a crafted file from making the computer derive for minutes.
    n: Annotated[StrictInt, Field(ge=2**14, le=2**20)]
    r: Annotated[StrictInt, Field(ge=1, le=16)]
    p: Annotated[StrictInt, Field(ge=1, le=4)]


class _Envelope(_Strict):
    format: Literal["child-time-keeper-settings"]
    version: Annotated[StrictInt, Field(ge=1)]
    kdf: _Kdf
    data: StrictStr


class _SessionV1(_Strict):
    id: Id
    name: Name
    minutes: _limited("unlock_minutes")
    unlock_secret: Secret


class _VoiceV1(_Strict):
    id: Id
    trigger: Literal["before", "on_block"]
    file: VoiceFile
    minutes_before: _limited("voice_minutes_before")


class _SettingsV1(_Strict):
    default_unlock_minutes: _limited("unlock_minutes")
    maximize_foreground: StrictBool
    block_action: BlockAction
    grace_seconds: _limited("grace_seconds")
    timer_seconds: _limited("timer_seconds")
    settings_secret: Secret
    sessions: Annotated[list[_SessionV1], Field(min_length=1)]
    voice_messages: list[_VoiceV1]


class _PayloadV1(_Strict):
    settings: _SettingsV1
    voice_files: dict[VoiceFile, StrictStr]


# The same on every computer. Everything else (laptop name, pause, used codes)
# stays local.
SHARED_FIELDS = tuple(
    f for f in _SettingsV1.model_fields if f not in ("sessions", "voice_messages")
)


@dataclass
class Imported:
    settings: Settings  # shared fields, sessions and voice messages
    voice_files: dict[str, bytes]


def downloads_dir() -> Path:
    return Path(platformdirs.user_downloads_dir())


def _fernet(password: str, salt: bytes, n: int, r: int, p: int) -> Fernet:
    key = Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(password.encode())
    return Fernet(base64.urlsafe_b64encode(key))


# ---------------------------------------------------------------- export


def _seal(payload: bytes, password: str) -> dict:
    """Encrypt ``payload`` into the file's JSON envelope."""
    salt = secrets.token_bytes(16)
    token = _fernet(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P).encrypt(payload)
    kdf = _Kdf(
        name="scrypt",
        salt=base64.b64encode(salt).decode(),
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
    )
    envelope = _Envelope(format=FORMAT, version=VERSION, kdf=kdf, data=token.decode())
    return envelope.model_dump()


def export_settings(
    settings: Settings, password: str, directory: Path | None = None
) -> Path:
    """Write an encrypted settings file; returns its path."""
    problem = password_problem(password)
    if problem:
        raise ValidationError(problem)
    voice_files = {}
    for msg in settings.voice_messages:
        with contextlib.suppress(OSError):  # a missing recording is left out
            voice_files[msg.file] = base64.b64encode(msg.path.read_bytes()).decode()
    data = settings.model_dump(include=set(SHARED_FIELDS))
    data["sessions"] = [
        s.model_dump(include=set(_SessionV1.model_fields)) for s in settings.sessions
    ]
    data["voice_messages"] = [
        m.model_dump(include=set(_VoiceV1.model_fields))
        for m in settings.voice_messages
        if m.file in voice_files
    ]
    payload = _PayloadV1(settings=data, voice_files=voice_files)
    envelope = _seal(payload.model_dump_json().encode(), password)

    directory = directory or downloads_dir()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d-%H%M%S")
    path = directory / f"child-time-keeper-settings-{stamp}{SUFFIX}"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(envelope, indent=1))
    with contextlib.suppress(OSError):
        tmp.chmod(0o600)
    tmp.replace(path)
    return path


def find_exports(directory: Path | None = None) -> list[Path]:
    """Settings files in the folder, newest first."""
    directory = directory or downloads_dir()
    try:
        files = [p for p in directory.iterdir() if p.suffix == SUFFIX and p.is_file()]
    except OSError:
        return []
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


# ---------------------------------------------------------------- import


def read_export(path: Path, password: str) -> Imported:
    """Decrypt and validate a settings file. Raises ValidationError."""
    not_ours = ValidationError(_("This is not a Child Time Keeper settings file."))
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise not_ours
        raw = path.read_bytes()
    except OSError as exc:
        raise ValidationError(
            _("Cannot read the file: {problem}.").format(problem=exc.strerror)
        ) from None
    try:
        envelope = _Envelope.model_validate_json(raw)
    except PydanticValidationError:
        raise not_ours from None
    if envelope.version > VERSION:
        raise ValidationError(
            _(
                "The file was made by a newer version of Child Time Keeper. "
                "Please update this computer first."
            )
        )
    kdf = envelope.kdf
    try:
        salt = base64.b64decode(kdf.salt, validate=True)
        fernet = _fernet(password, salt, kdf.n, kdf.r, kdf.p)
        plain = fernet.decrypt(envelope.data.encode())
    except (InvalidToken, binascii.Error, ValueError):
        raise ValidationError(_("Wrong password, or the file is damaged.")) from None
    try:
        payload = _PayloadV1.model_validate_json(plain)
    except PydanticValidationError as exc:
        err = exc.errors()[0]
        where = ".".join(str(x) for x in err["loc"])
        raise ValidationError(
            _("The settings in the file are not valid ({where}: {problem}).").format(
                where=where, problem=err["msg"]
            )
        ) from None
    wanted = {m.file for m in payload.settings.voice_messages}
    if payload.voice_files.keys() != wanted:
        raise ValidationError(
            _("The voice recordings in the file do not match its voice messages.")
        )
    try:
        voice_files = {
            name: base64.b64decode(data, validate=True)
            for name, data in payload.voice_files.items()
        }
    except binascii.Error:
        raise ValidationError(_("A voice message in the file is damaged.")) from None
    if any(v[:4] != b"RIFF" or v[8:12] != b"WAVE" for v in voice_files.values()):
        raise ValidationError(_("A voice message in the file is damaged."))
    # The rules that combine fields (timer <= grace, unique names and keys, ...).
    imported = Settings.parse(payload.settings.model_dump())
    return Imported(imported, voice_files)


def apply_import(settings: Settings, imported: Imported) -> None:
    """Replace the shared settings in place. The caller saves them.

    The laptop name and the pause stay. Codes that were already used on this
    computer stay used.
    """
    new = imported.settings
    used = {s.unlock_secret: s.last_unlock_step for s in settings.sessions}
    sessions = [
        s.model_copy(update={"last_unlock_step": used.get(s.unlock_secret, -1)})
        for s in new.sessions
    ]
    same_code = settings.settings_secret == new.settings_secret
    candidate = Settings.parse(
        {
            **settings.model_dump(),
            **new.model_dump(include=set(SHARED_FIELDS)),
            "last_settings_step": settings.last_settings_step if same_code else -1,
            "sessions": [s.model_dump() for s in sessions],
            "voice_messages": [m.model_dump() for m in new.voice_messages],
        }
    )
    folder = voice_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in imported.voice_files.items():
        (folder / name).write_bytes(data)
    # Recordings that are no longer used stay until the settings are closed,
    # so the import can be undone (audio.delete_unused).
    for field in (*SHARED_FIELDS, "last_settings_step", "sessions", "voice_messages"):
        setattr(settings, field, getattr(candidate, field))
