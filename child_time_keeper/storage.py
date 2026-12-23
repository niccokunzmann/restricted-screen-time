"""SQLite storage for settings, sessions, voice messages and runtime state.

The schema is managed with migrations, the way Django does it: numbered files
in child_time_keeper/migrations/ are applied in order at start-up and
recorded in the database (yoyo-migrations), each with a rollback.

pydantic (config.py) validates everything before it is written; the CHECK
constraints in the migrations repeat the limits so the database itself never
holds an invalid value either.
"""

from __future__ import annotations

import json
import logging
import socket
import sqlite3
import urllib.parse
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

from yoyo import get_backend, read_migrations
from yoyo.exceptions import LockTimeout

from .config import Settings, ValidationError, config_dir, voice_dir
from .i18n import _

log = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).with_name("migrations")
_migrated: set[Path] = set()


SETTINGS_COLUMNS = (
    "laptop_name",
    "default_unlock_minutes",
    "maximize_foreground",
    "block_action",
    "grace_seconds",
    "timer_seconds",
    "paused",
    "pause_until",
    "settings_secret",
    "last_settings_step",
    "appearance",
    "auto_update",
    "voice_on_start",
    "language",
)
SESSION_COLUMNS = ("id", "name", "minutes", "unlock_secret", "last_unlock_step")
VOICE_COLUMNS = ("id", "trigger", "file", "minutes_before")
STATE_COLUMNS = ("state", "remaining", "session", "saved_at")


def db_path() -> Path:
    return config_dir() / "settings.sqlite3"


def yoyo_uri(path: Path) -> str:
    # yoyo hands the path to SQLite as a file: URI; SQLite decodes %XX, so
    # spaces, '%' or '#' in a user's folder name and Windows drives work.
    return "sqlite:///" + urllib.parse.quote(path.as_posix(), safe="/:")


def _quick_log_data(backend) -> None:
    """yoyo logs each migration with socket.getfqdn(), a DNS lookup that can
    take 30 s without a network (seen on macOS): use the plain host name."""
    get_log_data = backend.get_log_data

    def log_data(*args, **kwargs):
        with patch.object(socket, "getfqdn", socket.gethostname):
            return get_log_data(*args, **kwargs)

    backend.get_log_data = log_data


def migrate(path: Path | None = None) -> list[str]:
    """Apply all pending migrations; returns the ids that were applied."""
    path = (path or db_path()).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    backend = get_backend(yoyo_uri(path))
    _quick_log_data(backend)
    try:
        # Only lock (which writes a row) when there is something to apply: on a
        # full disk the app must still start with the database it has.
        migrations = read_migrations(str(MIGRATIONS_DIR))
        pending = backend.to_apply(migrations)
        for attempt in (1, 2):
            if not pending:
                break
            try:
                with backend.lock():
                    pending = backend.to_apply(migrations)
                    backend.apply_migrations(pending)
                break
            except LockTimeout:
                if attempt == 2:
                    raise
                # Left behind by an app that was ended while migrating. Only
                # one app runs at a time (the instance lock), so it is stale.
                log.warning("Breaking a stale migration lock")
                backend.break_lock()
    finally:
        backend.connection.close()
    if new:
        path.chmod(0o600)  # contains the authenticator secrets
    _migrated.add(path)
    return [m.id for m in pending]


@contextmanager
def connect(path: Path | None = None):
    """Open the (migrated) database inside one transaction."""
    path = (path or db_path()).resolve()
    if path not in _migrated:
        migrate(path)
    with closing(sqlite3.connect(path, timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:  # commit on success, roll back on error
            yield conn


def _insert(conn, table: str, columns: tuple[str, ...], row: dict, **extra) -> None:
    cols = (*columns, *extra)
    marks = ", ".join("?" for _col in cols)
    # Table and column names are constants of this module; values are bound.
    conn.execute(
        f"INSERT OR REPLACE INTO {table} ({', '.join(cols)}) VALUES ({marks})",  # noqa: S608
        [row[c] for c in columns] + list(extra.values()),
    )


def _select_ordered(conn, table: str, columns: tuple[str, ...]) -> list[dict]:
    # Table and column names are constants of this module.
    query = f"SELECT {', '.join(columns)} FROM {table} ORDER BY position"  # noqa: S608
    return [dict(r) for r in conn.execute(query)]


# ---------------------------------------------------------------- settings


def load_settings(path: Path | None = None) -> Settings:
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        if row is not None:
            data = {c: row[c] for c in SETTINGS_COLUMNS}
            data["maximize_foreground"] = bool(data["maximize_foreground"])
            data["paused"] = bool(data["paused"])
            data["auto_update"] = bool(data["auto_update"])
            data["voice_on_start"] = bool(data["voice_on_start"])
            data["sessions"] = _select_ordered(conn, "sessions", SESSION_COLUMNS)
            data["voice_messages"] = _select_ordered(
                conn, "voice_messages", VOICE_COLUMNS
            )
    if row is None:
        # No settings yet: take over those of version 0.0 (config.json), if any.
        return _import_legacy_json(path) or Settings()
    return Settings.parse(data)


def save_settings(settings: Settings, path: Path | None = None) -> None:
    settings.validate_all()
    data = settings.model_dump()
    with connect(path) as conn:
        _insert(conn, "settings", SETTINGS_COLUMNS, data, id=1)
        conn.execute("DELETE FROM sessions")
        for pos, s in enumerate(data["sessions"]):
            _insert(conn, "sessions", SESSION_COLUMNS, s, position=pos)
        conn.execute("DELETE FROM voice_messages")
        for pos, v in enumerate(data["voice_messages"]):
            _insert(conn, "voice_messages", VOICE_COLUMNS, v, position=pos)


# ---------------------------------------------------------------- version 0.0 settings

LEGACY_JSON = "config.json"
LEGACY_IMPORTED = "config.json.imported"


def legacy_settings(data: dict) -> Settings:
    """Settings of the first published version (config.json).

    There, every session had its own settings code. Like migration 0002, the
    first session's settings code becomes the one settings code.
    """
    if not isinstance(data, dict):
        msg = _("The settings file does not contain settings.")
        raise ValidationError(msg)
    data = dict(data)
    sessions = [dict(s) for s in data.get("sessions") or [] if isinstance(s, dict)]
    if sessions:
        data.setdefault("settings_secret", sessions[0].get("settings_secret"))
        data.setdefault("last_settings_step", sessions[0].get("last_settings_step", -1))
    for session in sessions:
        session.pop("settings_secret", None)
        session.pop("last_settings_step", None)
    data["sessions"] = sessions
    return Settings.parse(data)


def legacy_file(path: Path | None = None) -> Path | None:
    """config.json of the first version, if it was never taken over."""
    legacy = (path or db_path()).resolve().parent / LEGACY_JSON
    return legacy if legacy.is_file() else None


def read_legacy(legacy: Path) -> Settings:
    """Raises ValidationError if the file cannot be used."""
    try:
        data = json.loads(legacy.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        msg = _("The settings of the earlier version cannot be read.")
        raise ValidationError(msg) from None
    settings = legacy_settings(data)
    if not settings.registered:
        msg = _("The earlier version was never set up.")
        raise ValidationError(msg)
    return settings


def legacy_done(legacy: Path) -> None:
    """Keep the file, renamed, so it is offered only once."""
    legacy.replace(legacy.with_name(LEGACY_IMPORTED))


def _import_legacy_json(path: Path | None) -> Settings | None:
    """Take over config.json once, when the database has no settings yet.

    If the database already has settings, the settings screen offers to
    restore the earlier ones instead.
    """
    legacy = legacy_file(path)
    if legacy is None:
        return None
    try:
        settings = read_legacy(legacy)
    except ValidationError:
        log.exception("Cannot take over the settings in %s; it is kept", legacy)
        return None
    save_settings(settings, path)
    legacy_done(legacy)
    log.info("Took over the settings from %s", legacy)
    return settings


# ---------------------------------------------------------------- runtime state


def load_state(path: Path | None = None) -> dict:
    try:
        with connect(path) as conn:
            row = conn.execute("SELECT * FROM state WHERE id = 1").fetchone()
    except sqlite3.Error:
        return {}
    return {c: row[c] for c in STATE_COLUMNS} if row else {}


def save_state(state: dict, path: Path | None = None) -> None:
    row = {c: state.get(c) for c in STATE_COLUMNS}
    row["remaining"] = row["remaining"] or 0
    row["saved_at"] = row["saved_at"] or 0
    with connect(path) as conn:
        _insert(conn, "state", STATE_COLUMNS, row, id=1)


# ---------------------------------------------------------------- reset


def reset_all(path: Path | None = None) -> Settings:
    """Delete everything the app keeps: settings, sessions, the settings code,
    voice recordings and the runtime state. The first version's config.json is
    marked as done, so it is not offered again. Returns the fresh settings."""
    fresh = Settings()
    save_settings(fresh, path)
    save_state({"state": "setup"}, path)
    legacy = legacy_file(path)
    if legacy is not None:
        legacy_done(legacy)
    folder = voice_dir() if path is None else path.resolve().parent / "voice"
    for wav in folder.glob("*.wav") if folder.is_dir() else ():
        wav.unlink(missing_ok=True)
    log.warning("The app was reset; all settings were deleted.")
    return fresh
