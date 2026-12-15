import json
import sqlite3
import sys

import pytest
from yoyo import get_backend, read_migrations

from child_time_keeper import storage, totp
from child_time_keeper.config import Session, Settings, ValidationError, VoiceMessage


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
    assert storage.migrate(db) == [
        "0001_initial",
        "0002_single_settings_code",
        "0003_appearance",
        "0004_auto_update",
        "0005_voice_on_start",
        "0006_language",
    ]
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


def version_0_0_config(secrets):
    """config.json as the first published version wrote it."""
    return {
        "laptop_name": "kid@laptop",
        "default_unlock_minutes": 45,
        "maximize_foreground": True,
        "block_action": "suspend",
        "grace_seconds": 60,
        "timer_seconds": 20,
        "paused": False,
        "pause_until": 0.0,
        "sessions": [
            {
                "name": "Homework",
                "minutes": 30,
                "unlock_secret": secrets[0],
                "settings_secret": secrets[1],
                "id": "abc123",
                "last_unlock_step": 5,
                "last_settings_step": 9,
            },
            {
                "name": "Gaming",
                "minutes": 60,
                "unlock_secret": secrets[2],
                "settings_secret": secrets[3],
                "id": "def456",
                "last_unlock_step": -1,
                "last_settings_step": -1,
            },
        ],
        "voice_messages": [
            {"trigger": "before", "file": "a.wav", "minutes_before": 5, "id": "v1"}
        ],
    }


def test_settings_of_version_0_0_are_taken_over(db):
    secrets = [totp.new_secret() for _ in range(4)]
    legacy = db.parent / "config.json"
    legacy.write_text(json.dumps(version_0_0_config(secrets)), encoding="utf-8")

    s = storage.load_settings(db)

    assert s.registered
    assert s.laptop_name == "kid@laptop"
    assert s.block_action == "suspend"
    assert s.default_unlock_minutes == 45
    assert [x.name for x in s.sessions] == ["Homework", "Gaming"]
    assert [x.unlock_secret for x in s.sessions] == [secrets[0], secrets[2]]
    assert s.sessions[0].last_unlock_step == 5
    assert s.settings_secret == secrets[1]  # the first session's settings code
    assert s.last_settings_step == 9
    assert [v.file for v in s.voice_messages] == ["a.wav"]
    # Kept, but only taken over once: from now on the database holds them.
    assert not legacy.exists()
    assert (db.parent / "config.json.imported").exists()
    assert storage.load_settings(db) == s


def test_database_settings_win_over_config_json(db):
    s = sample_settings()
    storage.save_settings(s, db)
    secrets = [totp.new_secret() for _ in range(4)]
    legacy = db.parent / "config.json"
    legacy.write_text(json.dumps(version_0_0_config(secrets)), encoding="utf-8")
    assert storage.load_settings(db) == s
    assert legacy.exists()


@pytest.mark.parametrize("content", ["{not json", "[]", '{"grace_seconds": 1}'])
def test_unreadable_config_json_is_kept(db, content):
    legacy = db.parent / "config.json"
    legacy.write_text(content, encoding="utf-8")
    assert storage.load_settings(db) == Settings()
    assert legacy.read_text(encoding="utf-8") == content


def test_earlier_settings_can_be_restored_later(db):
    storage.save_settings(sample_settings(), db)
    secrets = [totp.new_secret() for _ in range(4)]
    (db.parent / "config.json").write_text(
        json.dumps(version_0_0_config(secrets)), encoding="utf-8"
    )
    legacy = storage.legacy_file(db)
    assert legacy is not None
    assert [s.name for s in storage.read_legacy(legacy).sessions] == [
        "Homework",
        "Gaming",
    ]
    storage.legacy_done(legacy)
    assert storage.legacy_file(db) is None
    assert (db.parent / "config.json.imported").exists()


def test_earlier_version_never_set_up(db):
    (db.parent / "config.json").write_text('{"grace_seconds": 90}', encoding="utf-8")
    with pytest.raises(ValidationError, match="never set up"):
        storage.read_legacy(storage.legacy_file(db))


def test_appearance_is_kept(db):
    settings = storage.load_settings(db)
    assert settings.appearance == "system"
    settings.appearance = "light"
    storage.save_settings(settings, db)
    assert storage.load_settings(db).appearance == "light"


def test_auto_update_is_on_and_kept(db):
    settings = storage.load_settings(db)
    assert settings.auto_update
    settings.auto_update = False
    storage.save_settings(settings, db)
    assert not storage.load_settings(db).auto_update


def test_voice_on_start_is_off_and_kept(db):
    settings = storage.load_settings(db)
    assert not settings.voice_on_start
    settings.voice_on_start = True
    storage.save_settings(settings, db)
    assert storage.load_settings(db).voice_on_start


def test_language_is_saved(tmp_path):
    db = tmp_path / "settings.sqlite3"
    storage.migrate(db)
    s = storage.load_settings(db)
    assert s.language == "system"
    s.language = "fr"
    storage.save_settings(s, db)
    assert storage.load_settings(db).language == "fr"


def test_migrations_do_not_look_up_the_network_name(tmp_path, monkeypatch):
    """socket.getfqdn() can wait 30 s for DNS without a network (macOS)."""

    def slow(*_args):
        raise AssertionError("getfqdn was called")

    monkeypatch.setattr("socket.getfqdn", slow)
    assert storage.migrate(tmp_path / "settings.sqlite3")
