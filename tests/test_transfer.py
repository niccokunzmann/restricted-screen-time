import base64
import json

import pytest

from child_time_keeper import audio, totp, transfer
from child_time_keeper.config import (
    Session,
    Settings,
    ValidationError,
    VoiceMessage,
    voice_dir,
)

PASSWORD = "correct horse"


@pytest.fixture(autouse=True)
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("CTK_CONFIG_DIR", str(tmp_path / "config"))
    voice_dir().mkdir(parents=True)


def wav(content=b"data"):
    return b"RIFF\0\0\0\0WAVE" + content


def computer_a():
    s = Settings(
        laptop_name="kid@laptop",
        grace_seconds=90,
        timer_seconds=30,
        block_action="suspend",
        settings_secret=totp.new_secret(),
        last_settings_step=12,
        sessions=[
            Session(name="Homework", minutes=30, unlock_secret=totp.new_secret()),
            Session(name="Gaming", minutes=60, unlock_secret=totp.new_secret()),
        ],
        voice_messages=[VoiceMessage(trigger="on_block", file="hello.wav")],
    )
    s.sessions[0].last_unlock_step = 99
    (voice_dir() / "hello.wav").write_bytes(wav(b"hello"))
    return s


def computer_b():
    s = Settings(
        laptop_name="kid@desktop",
        paused=True,
        settings_secret=totp.new_secret(),
        sessions=[Session(name="Old", minutes=5, unlock_secret=totp.new_secret())],
        voice_messages=[VoiceMessage(trigger="on_block", file="old.wav")],
    )
    (voice_dir() / "old.wav").write_bytes(wav(b"old"))
    return s


def test_export_and_import(tmp_path):
    a = computer_a()
    path = transfer.export_settings(a, PASSWORD, tmp_path)
    assert transfer.find_exports(tmp_path) == [path]
    (voice_dir() / "hello.wav").unlink()  # "other computer"

    b = computer_b()
    transfer.apply_import(b, transfer.read_export(path, PASSWORD))

    # shared
    assert b.settings_secret == a.settings_secret
    assert [(s.name, s.minutes, s.unlock_secret) for s in b.sessions] == [
        (s.name, s.minutes, s.unlock_secret) for s in a.sessions
    ]
    assert (b.grace_seconds, b.timer_seconds, b.block_action) == (90, 30, "suspend")
    assert [m.file for m in b.voice_messages] == ["hello.wav"]
    assert (voice_dir() / "hello.wav").read_bytes() == wav(b"hello")
    assert (voice_dir() / "old.wav").exists()  # kept for an undo
    audio.delete_unused({m.file for m in b.voice_messages})
    assert not (voice_dir() / "old.wav").exists()
    assert (voice_dir() / "hello.wav").exists()
    # local
    assert b.laptop_name == "kid@desktop"
    assert b.paused
    # codes used on computer A may still be used once on computer B
    assert b.last_settings_step == -1
    assert [s.last_unlock_step for s in b.sessions] == [-1, -1]
    b.validate_all()


def test_reimport_keeps_used_codes(tmp_path):
    a = computer_a()
    path = transfer.export_settings(a, PASSWORD, tmp_path)
    transfer.apply_import(a, transfer.read_export(path, PASSWORD))
    assert a.last_settings_step == 12
    assert a.sessions[0].last_unlock_step == 99


def test_file_is_encrypted(tmp_path):
    a = computer_a()
    text = transfer.export_settings(a, PASSWORD, tmp_path).read_text()
    for secret in [a.settings_secret, *(s.unlock_secret for s in a.sessions)]:
        assert secret not in text
    assert "Homework" not in text


def test_wrong_password(tmp_path):
    path = transfer.export_settings(computer_a(), PASSWORD, tmp_path)
    with pytest.raises(ValidationError, match="Wrong password"):
        transfer.read_export(path, "wrong password")


@pytest.mark.parametrize(
    ("password", "problem"),
    [
        ("", "Enter a password"),
        (" " * 8, "only spaces"),
        ("\t \t \t \t ", "only spaces"),
        ("short", "at least 8"),
        ("x" * 201, "longer than 200"),
    ],
)
def test_password_rules(tmp_path, password, problem):
    assert problem in transfer.password_problem(password)
    with pytest.raises(ValidationError, match=problem):
        transfer.export_settings(computer_a(), password, tmp_path)
    assert transfer.find_exports(tmp_path) == []


def test_repeated_password():
    assert transfer.password_problem(PASSWORD, PASSWORD) is None
    assert transfer.password_problem(PASSWORD, PASSWORD + "x") == (
        "The passwords are not the same."
    )
    assert transfer.password_problem(" spaces inside are fine ") is None


def test_damaged_file(tmp_path):
    path = transfer.export_settings(computer_a(), PASSWORD, tmp_path)
    envelope = json.loads(path.read_text())
    envelope["data"] = envelope["data"][:-10] + "AAAAAAAAAA"
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValidationError, match="damaged"):
        transfer.read_export(path, PASSWORD)


@pytest.mark.parametrize(
    "content", ["", "not json", "{}", '{"format": "other", "version": 1}']
)
def test_not_a_settings_file(tmp_path, content):
    path = tmp_path / "x.ctk"
    path.write_text(content)
    with pytest.raises(ValidationError, match="not a Child Time Keeper"):
        transfer.read_export(path, PASSWORD)


def test_newer_version(tmp_path):
    path = transfer.export_settings(computer_a(), PASSWORD, tmp_path)
    envelope = json.loads(path.read_text())
    envelope["version"] = transfer.VERSION + 1
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValidationError, match="newer version"):
        transfer.read_export(path, PASSWORD)


def test_expensive_kdf_is_refused(tmp_path):
    path = transfer.export_settings(computer_a(), PASSWORD, tmp_path)
    envelope = json.loads(path.read_text())
    envelope["kdf"]["n"] = 2**30
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValidationError, match="not a Child Time Keeper"):
        transfer.read_export(path, PASSWORD)


def test_missing_recording_is_left_out(tmp_path):
    a = computer_a()
    (voice_dir() / "hello.wav").unlink()
    path = transfer.export_settings(a, PASSWORD, tmp_path)
    assert transfer.read_export(path, PASSWORD).settings.voice_messages == []


def test_find_exports_without_folder(tmp_path):
    assert transfer.find_exports(tmp_path / "missing") == []


# ---------------------------------------------------------------- schema


def valid_payload():
    return {
        "settings": {
            "default_unlock_minutes": 60,
            "maximize_foreground": True,
            "block_action": "lock",
            "grace_seconds": 60,
            "timer_seconds": 20,
            "settings_secret": "A" * 32,
            "sessions": [
                {
                    "id": "s1",
                    "name": "Homework",
                    "minutes": 30,
                    "unlock_secret": "B" * 32,
                }
            ],
            "voice_messages": [
                {
                    "id": "v1",
                    "trigger": "on_block",
                    "file": "v1.wav",
                    "minutes_before": 5,
                }
            ],
        },
        "voice_files": {"v1.wav": base64.b64encode(wav()).decode()},
    }


def write_payload(tmp_path, payload):
    path = tmp_path / "crafted.ctk"
    envelope = transfer._seal(json.dumps(payload).encode(), PASSWORD)
    path.write_text(json.dumps(envelope))
    return path


def test_valid_crafted_payload_is_accepted(tmp_path):
    path = write_payload(tmp_path, valid_payload())
    imported = transfer.read_export(path, PASSWORD)
    assert imported.settings.sessions[0].name == "Homework"


def change(payload, where, value):
    """Set (or with value=DELETE remove) the field at the dotted path."""
    *parents, last = where.split(".")
    obj = payload
    for key in parents:
        obj = obj[int(key)] if isinstance(obj, list) else obj[key]
    if value is DELETE:
        del obj[last]
    else:
        obj[last] = value
    return payload


DELETE = object()


@pytest.mark.parametrize(
    ("where", "value"),
    [
        # missing fields
        ("settings.grace_seconds", DELETE),
        ("settings.settings_secret", DELETE),
        ("settings.voice_messages", DELETE),
        ("settings.sessions.0.unlock_secret", DELETE),
        ("settings.voice_messages.0.trigger", DELETE),
        ("voice_files", DELETE),
        # unknown fields
        ("extra", 1),
        ("settings.laptop_name", "kid@laptop"),
        ("settings.paused", True),
        ("settings.sessions.0.last_unlock_step", 5),
        ("settings.voice_messages.0.volume", 10),
        # wrong types: nothing is converted
        ("settings.grace_seconds", "60"),
        ("settings.grace_seconds", 60.0),
        ("settings.maximize_foreground", 1),
        ("settings.maximize_foreground", "yes"),
        ("settings.sessions", {}),
        ("settings.sessions.0.minutes", "30"),
        ("settings.settings_secret", None),
        # values outside the limits
        ("settings.grace_seconds", 5),
        ("settings.timer_seconds", 0),
        ("settings.default_unlock_minutes", 1441),
        ("settings.block_action", "explode"),
        ("settings.settings_secret", "not a key"),
        ("settings.sessions", []),
        ("settings.sessions.0.name", ""),
        ("settings.sessions.0.name", "x" * 31),
        ("settings.sessions.0.id", "../x"),
        ("settings.voice_messages.0.file", "../../evil.wav"),
        ("settings.voice_messages.0.trigger", "later"),
        ("settings.voice_messages.0.minutes_before", 0),
    ],
)
def test_schema_violations_are_rejected(tmp_path, where, value):
    path = write_payload(tmp_path, change(valid_payload(), where, value))
    with pytest.raises(ValidationError, match="not valid"):
        transfer.read_export(path, PASSWORD)


@pytest.mark.parametrize(
    ("where", "value", "match"),
    [
        ("settings.timer_seconds", 90, "Show timer"),
        ("settings.block_action", "none", "blocking measure"),
        ("settings.settings_secret", "B" * 32, "own key"),
    ],
)
def test_rules_across_fields_are_checked(tmp_path, where, value, match):
    payload = change(valid_payload(), where, value)
    if where.endswith("block_action"):
        payload["settings"]["maximize_foreground"] = False
    with pytest.raises(ValidationError, match=match):
        transfer.read_export(write_payload(tmp_path, payload), PASSWORD)


def test_duplicate_session_names_are_rejected(tmp_path):
    payload = valid_payload()
    payload["settings"]["sessions"].append(
        {"id": "s2", "name": "HOMEWORK", "minutes": 5, "unlock_secret": "C" * 32}
    )
    with pytest.raises(ValidationError, match="unique"):
        transfer.read_export(write_payload(tmp_path, payload), PASSWORD)


@pytest.mark.parametrize(
    "voice_files",
    [
        {},  # recording missing
        {"v1.wav": "x", "v2.wav": "x"},  # recording without a message
        {"v1.wav": "not base64!"},
        {"v1.wav": base64.b64encode(b"MZ executable").decode()},  # not a WAV
    ],
)
def test_voice_files_must_match(tmp_path, voice_files):
    payload = valid_payload()
    payload["voice_files"] = voice_files
    with pytest.raises(ValidationError, match="voice"):
        transfer.read_export(write_payload(tmp_path, payload), PASSWORD)


def test_envelope_with_unknown_field_is_rejected(tmp_path):
    path = write_payload(tmp_path, valid_payload())
    envelope = json.loads(path.read_text())
    envelope["comment"] = "hi"
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValidationError, match="not a Child Time Keeper"):
        transfer.read_export(path, PASSWORD)


def test_export_matches_the_schema(tmp_path):
    """What export writes is exactly what import accepts."""
    path = transfer.export_settings(computer_a(), PASSWORD, tmp_path)
    transfer.read_export(path, PASSWORD)
