import pytest

from child_time_keeper import totp
from child_time_keeper.config import (
    Session,
    Settings,
    UnlockMinutes,
    ValidationError,
    VoiceMessage,
    check,
)
from child_time_keeper.controller import (
    BLOCKING,
    PAUSED,
    SETUP,
    UNLOCKED,
    WRONG_CODE_DELAY,
    Controller,
)

# ------------------------------------------------------------------ TOTP


def test_verify_window_and_replay():
    s = totp.new_secret()
    now = 1_000_000.0
    code = totp.totp(s, now)
    step = totp.verify(s, code, now=now)
    assert step is not None
    assert totp.verify(s, code, now=now + 30) == step  # drift tolerated
    assert totp.verify(s, code, now=now, last_step=step) is None  # replay
    assert totp.verify(s, "12345", now=now) is None
    assert totp.verify(s, "abcdef", now=now) is None


def test_code_works_3_minutes_after_it_changed():
    s = totp.new_secret()
    shown = 1_000_020.0  # the code is on the phone from 1_000_020 to 1_000_050
    code = totp.totp(s, shown)
    changed = (shown // 30 + 1) * 30  # the phone shows the next code
    assert totp.verify(s, code, now=changed + 180 - 1) is not None
    assert totp.verify(s, code, now=changed + 180) is None  # too old
    assert totp.verify(s, code, now=shown - 30) is not None  # phone clock ahead
    assert totp.verify(s, code, now=shown - 60) is None


def test_used_code_and_older_codes_stop_working():
    s = totp.new_secret()
    now = 1_000_000.0
    newer = totp.verify(s, totp.totp(s, now), now=now + 60)
    assert newer is not None
    older = totp.totp(s, now - 30)
    assert totp.verify(s, older, now=now + 60, last_step=newer) is None


def test_provisioning_uri():
    uri = totp.provisioning_uri("ABCDEFGHIJKLMNOP", "Unlock: Homework (30 min)", "CTK")
    assert uri.startswith("otpauth://totp/CTK:Unlock%20Homework%20%2830%20min%29?")
    assert "secret=ABCDEFGHIJKLMNOP" in uri
    assert "issuer=CTK" in uri


# ------------------------------------------------------------------ validation


def make_session(name="Homework", minutes=30):
    return Session(name=name, minutes=minutes, unlock_secret=totp.new_secret())


def registered(**kw):
    return Settings(sessions=[make_session()], settings_secret=totp.new_secret(), **kw)


@pytest.mark.parametrize("value", ["", "0", "1441", "-1", "1.5", "abc", "9999999"])
def test_unlock_minutes_rejects(value):
    with pytest.raises(ValidationError):
        check(UnlockMinutes, value, "x")


def test_unlock_minutes_accepts_text():
    assert check(UnlockMinutes, "45", "x") == 45


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("laptop_name", "bad name!"),
        ("laptop_name", ""),
        ("grace_seconds", 5),
        ("grace_seconds", "abc"),
        ("block_action", "explode"),
        ("timer_seconds", 0),
        ("default_unlock_minutes", 2000),
    ],
)
def test_settings_rejects(field, bad):
    data = registered(laptop_name="kid@laptop").model_dump()
    data[field] = bad
    with pytest.raises(ValidationError):
        Settings.parse(data)


def test_settings_cross_checks():
    base = registered(laptop_name="kid@laptop").model_dump()
    with pytest.raises(ValidationError, match="Show timer"):
        Settings.parse({**base, "timer_seconds": 30, "grace_seconds": 20})
    with pytest.raises(ValidationError):
        Settings.parse({**base, "block_action": "none", "maximize_foreground": False})
    dup = make_session("homework").model_dump()
    with pytest.raises(ValidationError):
        Settings.parse({**base, "sessions": base["sessions"] + [dup]})
    # every code needs its own key
    same = {**base["sessions"][0], "name": "Other", "id": "x"}
    with pytest.raises(ValidationError, match="own key"):
        Settings.parse({**base, "sessions": base["sessions"] + [same]})
    with pytest.raises(ValidationError, match="own key"):
        Settings.parse(
            {**base, "settings_secret": base["sessions"][0]["unlock_secret"]}
        )
    with pytest.raises(ValidationError, match="settings code is missing"):
        Settings.parse({**base, "settings_secret": None})


def test_roundtrip():
    s = registered(voice_messages=[VoiceMessage(trigger="before", file="abc.wav")])
    assert Settings.parse(s.model_dump(mode="json")) == s


# ------------------------------------------------------------------ controller


class Rec:
    def __init__(self):
        self.states, self.actions, self.voices = [], [], []

    def on_state_changed(self, state):
        self.states.append(state)

    def on_block_action(self, action):
        self.actions.append(action)

    def on_play_voice(self, msg):
        self.voices.append(msg.id)

    def on_settings_changed(self):
        pass


class Clock:
    def __init__(self):
        self.t = 1_700_000_000.0

    def __call__(self):
        return self.t


def make_ctrl(**kw):
    session = make_session(minutes=10)
    settings = Settings(sessions=[session], settings_secret=totp.new_secret(), **kw)
    rec, clock = Rec(), Clock()
    ctrl = Controller(settings, rec, save=lambda _s: None, clock=clock)
    return ctrl, rec, clock, session


def run(ctrl, seconds, clock=None, step=1.0):
    for _ in range(int(seconds / step)):
        if clock:
            clock.t += step
        ctrl.tick(step)


def test_setup_when_unregistered():
    ctrl = Controller(Settings(), Rec(), save=lambda _s: None)
    ctrl.start()
    assert ctrl.state == SETUP


def test_block_grace_and_action_cycle():
    ctrl, rec, _clock, _ = make_ctrl(
        grace_seconds=60, timer_seconds=20, block_action="lock"
    )
    ctrl.start()
    assert ctrl.state == BLOCKING
    run(ctrl, 39)
    assert not ctrl.timer_visible
    run(ctrl, 2)
    assert ctrl.timer_visible
    run(ctrl, 19)
    assert rec.actions == ["lock"]
    run(ctrl, 60)
    assert rec.actions == ["lock", "lock"]


def test_suspend_gap_does_not_count():
    ctrl, rec, _, _ = make_ctrl(grace_seconds=60)
    ctrl.start()
    ctrl.tick(3600)  # machine was suspended for an hour
    assert rec.actions == []
    assert ctrl.grace_left > 55


def test_unlock_settings_codes_and_countdown():
    voice = VoiceMessage(trigger="before", file="a.wav", minutes_before=5)
    ctrl, rec, clock, session = make_ctrl()
    ctrl.settings.voice_messages.append(voice)
    ctrl.start()
    res = ctrl.submit_code(totp.totp(ctrl.settings.settings_secret, clock.t))
    assert res.kind == "settings"
    assert ctrl.settings_open
    assert ctrl.state == BLOCKING
    run(ctrl, 3 * 3600)
    assert rec.actions == []  # never locked while the settings are open
    assert ctrl.settings_open  # and they don't close by themselves
    ctrl.close_settings()
    clock.t += 31
    res = ctrl.submit_code(totp.totp(session.unlock_secret, clock.t))
    assert res.kind == "unlock"
    assert ctrl.state == UNLOCKED
    assert ctrl.remaining == 600
    # replay of the same code is rejected
    assert ctrl.submit_code(totp.totp(session.unlock_secret, clock.t)).kind == "invalid"
    run(ctrl, 300, clock)
    assert rec.voices == [voice.id]
    run(ctrl, 300, clock)
    assert ctrl.state == BLOCKING


def test_wrong_code_waits_half_a_second():
    ctrl, _, clock, session = make_ctrl()
    ctrl.start()
    good = totp.totp(session.unlock_secret, clock.t)
    assert ctrl.submit_code("000000").kind == "invalid"
    assert ctrl.submit_code(good).kind == "wait"
    run(ctrl, WRONG_CODE_DELAY, step=0.25)
    assert ctrl.submit_code(good).kind == "unlock"


def test_no_limit_on_wrong_codes():
    ctrl, _, clock, session = make_ctrl()
    ctrl.start()
    for _ in range(50):
        assert ctrl.submit_code("000000").kind == "invalid"
        run(ctrl, WRONG_CODE_DELAY, step=0.25)
    good = totp.totp(session.unlock_secret, clock.t)
    assert ctrl.submit_code(good).kind == "unlock"


def test_pause():
    ctrl, rec, clock, _ = make_ctrl()
    ctrl.start()
    ctrl.settings.paused, ctrl.settings.pause_until = True, clock.t + 120
    run(ctrl, 60, clock)
    assert ctrl.state == PAUSED
    assert rec.actions == []
    run(ctrl, 62, clock)
    assert ctrl.state == BLOCKING
    assert not ctrl.settings.paused


def test_resume_after_restart():
    ctrl, _, clock, session = make_ctrl()
    ctrl.start(
        {
            "state": UNLOCKED,
            "remaining": 200,
            "session": session.id,
            "saved_at": clock.t - 60,
        }
    )
    assert ctrl.state == UNLOCKED
    assert ctrl.remaining == 200
    ctrl2, _, clock2, _ = make_ctrl()
    ctrl2.start({"state": UNLOCKED, "remaining": 200, "saved_at": clock2.t - 7200})
    assert ctrl2.state == BLOCKING


def test_one_settings_code_for_all_sessions():
    ctrl, _, clock, _ = make_ctrl()
    ctrl.settings.sessions.append(make_session("Gaming", 60))
    ctrl.start()
    code = totp.totp(ctrl.settings.settings_secret, clock.t)
    assert ctrl.submit_code(code).kind == "settings"
    ctrl.close_settings()
    assert ctrl.submit_code(code).kind == "invalid"  # used once only
    run(ctrl, 30, clock)  # also passes the wait after the wrong code
    code = totp.totp(ctrl.settings.sessions[1].unlock_secret, clock.t)
    res = ctrl.submit_code(code)
    assert res.kind == "unlock"
    assert res.session.name == "Gaming"


def test_time_running_out_in_settings_does_not_lock():
    ctrl, rec, clock, session = make_ctrl(
        grace_seconds=10, timer_seconds=5, block_action="lock"
    )
    ctrl.start()
    ctrl.unlock(session)
    ctrl.open_settings()
    run(ctrl, session.minutes * 60 + 600, clock)
    assert ctrl.state == BLOCKING
    assert rec.actions == []
    assert not ctrl.timer_visible
    ctrl.close_settings()  # a fresh grace period starts now
    run(ctrl, 9, clock)
    assert rec.actions == []
    run(ctrl, 2, clock)
    assert rec.actions == ["lock"]


def test_default_is_overlay_only():
    assert Settings().block_action == "none"
    assert Settings().maximize_foreground  # the overlay needs it


def test_every_action_exists_on_every_platform():
    from child_time_keeper import system_actions
    from child_time_keeper.config import BLOCK_ACTION_NOUNS, BLOCK_ACTIONS

    real = set(BLOCK_ACTIONS) - {"none"}
    assert set(BLOCK_ACTION_NOUNS) == real
    for platform, table in system_actions.WAYS.items():
        assert set(table) == real, platform


@pytest.mark.parametrize("action", ["logout", "restart"])
def test_new_block_actions_are_settings(action):
    assert Settings(block_action=action).block_action == action


def test_dry_run_performs_nothing(monkeypatch):
    from child_time_keeper import system_actions

    monkeypatch.setenv("CTK_DRY_RUN", "1")
    called = []
    monkeypatch.setattr(system_actions, "_run", called.append)
    for action in ("lock", "suspend", "logout", "restart", "shutdown"):
        assert system_actions.perform(action)
    assert called == []


# ------------------------------------------------- voice messages at start


def test_lock_message_not_played_at_start_by_default():
    msg = VoiceMessage(trigger="on_block", file="a.wav")
    ctrl, rec, _clock, _s = make_ctrl(voice_messages=[msg])
    ctrl.start()
    assert ctrl.state == BLOCKING
    assert rec.voices == []
    ctrl._begin_block()  # the time is used up later on
    assert rec.voices == [msg.id]


def test_lock_message_played_at_start_when_chosen():
    msg = VoiceMessage(trigger="on_block", file="a.wav")
    ctrl, rec, _clock, _s = make_ctrl(voice_messages=[msg], voice_on_start=True)
    ctrl.start()
    assert rec.voices == [msg.id]
