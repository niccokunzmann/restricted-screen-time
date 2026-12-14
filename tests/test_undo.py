from child_time_keeper import totp
from child_time_keeper.config import Session, Settings, VoiceMessage
from child_time_keeper.undo import LIMIT, UndoStack


def settings():
    return Settings(
        settings_secret=totp.new_secret(),
        sessions=[
            Session(name=n, minutes=30, unlock_secret=totp.new_secret())
            for n in ("Homework", "Gaming")
        ],
        voice_messages=[VoiceMessage(trigger="on_block", file="a.wav")],
    )


def test_empty():
    undo = UndoStack()
    s = settings()
    assert not undo
    assert undo.label is None
    assert undo.undo(s) is None


def test_undo_brings_a_removed_session_back():
    undo, s = UndoStack(), settings()
    before = s.model_dump()
    undo.push("removing the session 'Gaming'", s)
    s.sessions.pop()
    assert undo.label == "removing the session 'Gaming'"
    assert undo.undo(s) == "removing the session 'Gaming'"
    assert s.model_dump() == before
    assert not undo


def test_undo_is_in_place_and_in_order():
    undo, s = UndoStack(), settings()
    same = s
    undo.push("first", s)
    s.grace_seconds = 120
    undo.push("second", s)
    s.voice_messages.clear()
    assert undo.undo(s) == "second"
    assert s.voice_messages
    assert s.grace_seconds == 120
    assert undo.undo(s) == "first"
    assert s.grace_seconds == 60
    assert s is same


def test_undo_to_no_sessions():
    undo, s = UndoStack(), Settings()
    undo.push("the import of the settings", s)
    imported = settings()
    for field in Settings.model_fields:
        setattr(s, field, getattr(imported, field))
    assert s.registered
    undo.undo(s)
    assert not s.registered
    assert s.settings_secret is None


def test_used_codes_stay_used():
    undo, s = UndoStack(), settings()
    undo.push("removing the session 'Gaming'", s)
    s.sessions[0].last_unlock_step = 99
    s.last_settings_step = 77
    s.sessions.pop()
    undo.undo(s)
    assert s.sessions[0].last_unlock_step == 99
    assert s.sessions[1].last_unlock_step == -1
    assert s.last_settings_step == 77


def test_voice_files_needed_by_an_undo():
    undo, s = UndoStack(), settings()
    undo.push("removing the voice message", s)
    s.voice_messages.clear()
    assert undo.voice_files() == {"a.wav"}
    undo.clear()
    assert undo.voice_files() == set()


def test_limit_and_drop_last():
    undo, s = UndoStack(), settings()
    for i in range(LIMIT + 5):
        undo.push(str(i), s)
    undo.drop_last()
    labels = []
    while undo:
        labels.append(undo.undo(s))
    assert labels == [str(i) for i in range(LIMIT + 3, 4, -1)]
