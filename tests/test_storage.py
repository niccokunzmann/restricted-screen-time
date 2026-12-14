import sqlite3
import sys

import pytest
from yoyo import get_backend, read_migrations

from child_time_keeper import storage, totp
from child_time_keeper.config import Session, Settings, VoiceMessage


@pytest.fixture
def db(tmp_path):
    return tmp_path / "settings.sqlite3"


def sample_settings():
    return Settings(
        laptop_name="kid@laptop",
        grace_seconds=90,
        timer_seconds=30,
        block_action="suspend",
        maximize_foreground=False,
        paused=True,
        pause_until=123.5,
        settings_secret=totp.new_secret(),
        last_settings_step=3,
        sessions=[
            Session(
                name=n,
                minutes=m,
                unlock_secret=totp.new_secret(),
                last_unlock_step=7,
            )
            for n, m in (("Homework", 30), ("Gaming", 60))
        ],
        voice_messages=[
            VoiceMessage(trigger="before", file="a.wav", minutes_before=5),
            VoiceMessage(trigger="on_block", file="b.wav"),
        ],
    )


def test_migrations_apply_once(db):
    assert storage.migrate(db) == ["0001_initial", "0002_single_settings_code"]
    assert storage.migrate(db) == []
    if sys.platform != "win32":
        assert oct(db.stat().st_mode & 0o777) == "0o600"


def test_path_with_special_characters(tmp_path):
    db = tmp_path / "John Doe #1 100%" / "settings.sqlite3"
    s = sample_settings()
    storage.save_settings(s, db)
    assert storage.load_settings(db) == s
    assert [p.name for p in db.parent.iterdir()] == [
        "settings.sqlite3"
    ]  # no stray files


def test_empty_database_gives_defaults(db):
    assert storage.load_settings(db) == Settings()
    assert storage.load_state(db) == {}


def test_settings_roundtrip_keeps_order(db):
    s = sample_settings()
    storage.save_settings(s, db)
    assert storage.load_settings(db) == s
    s.sessions.reverse()
    s.voice_messages.pop()
    storage.save_settings(s, db)
    assert storage.load_settings(db) == s


def test_state_roundtrip(db):
    state = {"state": "unlocked", "remaining": 12.5, "session": "abc", "saved_at": 99.0}
    storage.save_state(state, db)
    storage.save_state(state, db)
    assert storage.load_state(db) == state


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE settings SET grace_seconds = 5",
        "UPDATE settings SET timer_seconds = 600",  # longer than grace
        "UPDATE settings SET block_action = 'explode'",
        "UPDATE sessions SET minutes = 0",
        # names are unique, ignoring case
        "UPDATE sessions SET name = 'GAMING' WHERE name = 'Homework'",
        "UPDATE voice_messages SET trigger = 'later'",
    ],
)
def test_database_rejects_invalid_values(db, sql):
    storage.save_settings(sample_settings(), db)
    with sqlite3.connect(db) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql)


def test_rollback(db):
    storage.migrate(db)
    backend = get_backend(storage.yoyo_uri(db))
    migrations = read_migrations(str(storage.MIGRATIONS_DIR))
    with backend.lock():
        backend.rollback_migrations(backend.to_rollback(migrations))
    tables = {
        r[0]
        for r in backend.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    backend.connection.close()
    assert "settings" not in tables


def migrate_to(db, target):
    backend = get_backend(storage.yoyo_uri(db))
    migrations = read_migrations(str(storage.MIGRATIONS_DIR))
    with backend.lock():
        backend.apply_migrations(
            backend.to_apply(migrations.filter(lambda m: m.id <= target))
        )
    return backend


V1_SESSIONS = [
    # id, position, name, minutes, unlock, settings, last_unlock, last_settings
    ("s1", 0, "Homework", 30, "A" * 32, "B" * 32, 5, 6),
    ("s2", 1, "Gaming", 60, "C" * 32, "D" * 32, -1, -1),
]


def test_0002_keeps_the_first_settings_code(db):
    backend = migrate_to(db, "0001_initial")
    with backend.connection as conn:
        conn.execute(
            "INSERT INTO settings VALUES (1, 'kid@laptop', 60, 1, 'lock', 60, 20, 0, 0)"
        )
        conn.executemany(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?)", V1_SESSIONS
        )
    backend.connection.close()
    s = storage.load_settings(db)  # applies 0002
    assert s.settings_secret == "B" * 32
    assert s.last_settings_step == 6
    assert [(x.name, x.unlock_secret, x.last_unlock_step) for x in s.sessions] == [
        ("Homework", "A" * 32, 5),
        ("Gaming", "C" * 32, -1),
    ]


def test_0002_rollback(db):
    s = sample_settings()
    storage.save_settings(s, db)
    backend = get_backend(storage.yoyo_uri(db))
    migrations = read_migrations(str(storage.MIGRATIONS_DIR))
    with backend.lock():
        backend.rollback_migrations(
            backend.to_rollback(migrations.filter(lambda m: m.id >= "0002"))
        )
    rows = backend.connection.execute(
        "SELECT name, settings_secret, last_settings_step FROM sessions "
        "ORDER BY position"
    ).fetchall()
    backend.connection.close()
    assert rows == [(x.name, s.settings_secret, 3) for x in s.sessions]
