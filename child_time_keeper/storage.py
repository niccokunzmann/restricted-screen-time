"""SQLite storage for settings, sessions, voice messages and runtime state.

The schema is managed with migrations, the way Django does it: numbered files
in child_time_keeper/migrations/ are applied in order at start-up and
recorded in the database (yoyo-migrations), each with a rollback.

pydantic (config.py) validates everything before it is written; the CHECK
constraints in the migrations repeat the limits so the database itself never
holds an invalid value either.
"""

from __future__ import annotations

import sqlite3
import urllib.parse
from contextlib import closing, contextmanager
from pathlib import Path

from yoyo import get_backend, read_migrations

from .config import Settings, config_dir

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
)
SESSION_COLUMNS = (
    "id",
    "name",
    "minutes",
    "unlock_secret",
    "settings_secret",
    "last_unlock_step",
    "last_settings_step",
)
VOICE_COLUMNS = ("id", "trigger", "file", "minutes_before")
STATE_COLUMNS = ("state", "remaining", "session", "saved_at")


def db_path() -> Path:
    return config_dir() / "settings.sqlite3"


def yoyo_uri(path: Path) -> str:
    # yoyo hands the path to SQLite as a file: URI; SQLite decodes %XX, so
    # spaces, '%' or '#' in a user's folder name and Windows drives work.
    return "sqlite:///" + urllib.parse.quote(path.as_posix(), safe="/:")


def migrate(path: Path | None = None) -> list[str]:
    """Apply all pending migrations; returns the ids that were applied."""
    path = (path or db_path()).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    backend = get_backend(yoyo_uri(path))
    try:
        with backend.lock():
            pending = backend.to_apply(read_migrations(str(MIGRATIONS_DIR)))
            backend.apply_migrations(pending)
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
    marks = ", ".join("?" for _ in cols)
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
        if row is None:
            return Settings()
        data = {c: row[c] for c in SETTINGS_COLUMNS}
        data["maximize_foreground"] = bool(data["maximize_foreground"])
        data["paused"] = bool(data["paused"])
        data["sessions"] = _select_ordered(conn, "sessions", SESSION_COLUMNS)
        data["voice_messages"] = _select_ordered(conn, "voice_messages", VOICE_COLUMNS)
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
