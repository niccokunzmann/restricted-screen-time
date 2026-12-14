"""Kivy user interface."""

from __future__ import annotations

import logging
import threading
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView

from . import audio, autostart, system_actions, totp
from .config import (
    APP_NAME,
    BLOCK_ACTION_LABELS,
    BLOCK_ACTIONS,
    LAPTOP_NAME_MAX,
    LIMITS,
    NAME_MAX,
    LaptopName,
    Name,
    PauseMinutes,
    Session,
    Settings,
    UnlockMinutes,
    ValidationError,
    VoiceMessage,
    VoiceMinutes,
    check,
)
from .controller import BLOCKING, PAUSED, SETUP, UNLOCKED, Controller
from .qr import qr_texture
from .storage import load_state, save_settings, save_state
from .widgets import (
    ACCENT,
    DANGER,
    MUTED,
    OK,
    Background,
    DigitInput,
    PatternInput,
    button,
    label,
    row,
    toggle,
)

log = logging.getLogger(__name__)

WINDOW_SIZE = (1000, 760)


def fmt_duration(seconds: float) -> str:
    seconds = int(max(0, seconds) + 0.999)
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def scrolling(content: GridLayout) -> ScrollView:
    content.size_hint_y = None
    content.bind(minimum_height=content.setter("height"))
    sv = ScrollView(do_scroll_x=False, bar_width=dp(8), scroll_type=["bars", "content"])
    sv.add_widget(content)
    return sv


def form_grid() -> GridLayout:
    return GridLayout(cols=1, spacing=dp(10), padding=(dp(32), dp(24)))


# ====================================================================== screens


class RegisterScreen(Screen):
    """Create a session: name + minutes, show two QR codes, verify both codes."""

    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="register", **kw)
        self.app = app
        self.first_time = True
        self.draft: Session | None = None
        root = Background()
        self.grid = form_grid()
        root.add_widget(scrolling(self.grid))
        self.add_widget(root)

    def open(self, first_time: bool) -> None:
        self.first_time = first_time
        self.draft = None
        self._build_form()

    # ---- step 1: name & minutes -----------------------------------------
    def _build_form(self) -> None:
        g = self.grid
        g.clear_widgets()
        s = self.app.settings
        if self.first_time:
            g.add_widget(label(f"Welcome to {APP_NAME}", 28, bold=True))
            g.add_widget(
                label(
                    "This computer will be blocked when the allowed time is over. "
                    "A parent unlocks it with a 6-digit code from an authenticator "
                    "app (Google Authenticator, Microsoft Authenticator, Aegis, "
                    "FreeOTP, 2FAS, ...).",
                    15,
                    MUTED,
                )
            )
            g.add_widget(label("Name of this laptop", 15))
            self.laptop_in = PatternInput(
                text=s.laptop_name, allowed=r"[A-Za-z0-9._@-]", max_len=LAPTOP_NAME_MAX
            )
            g.add_widget(self.laptop_in)
        else:
            g.add_widget(label("Register a new session", 28, bold=True))
            g.add_widget(
                label(
                    "Each session gets its own pair of codes in the authenticator "
                    "app: one to unlock for the session's time, one to open the "
                    "settings.",
                    15,
                    MUTED,
                )
            )
            self.laptop_in = None
        g.add_widget(label("Session name (e.g. Homework, Gaming)", 15))
        default_name = "Default" if self.first_time else ""
        self.name_in = PatternInput(text=default_name, max_len=NAME_MAX)
        g.add_widget(self.name_in)
        lo, hi = LIMITS["unlock_minutes"]
        g.add_widget(label(f"Unlock time in minutes ({lo}-{hi})", 15))
        self.minutes_in = DigitInput(text=str(s.default_unlock_minutes), max_len=4)
        g.add_widget(self.minutes_in)
        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        buttons = [button("Create authenticator codes", self._create)]
        if not self.first_time:
            buttons.insert(0, button("Cancel", self.app.show_settings, color=MUTED))
        g.add_widget(row(*buttons, height=48))

    def _create(self) -> None:
        try:
            if self.laptop_in is not None:
                self.app.settings.laptop_name = check(
                    LaptopName, self.laptop_in.text, "Laptop name"
                )
            name = self._new_session_name(self.name_in.text)
            minutes = check(UnlockMinutes, self.minutes_in.text, "Unlock time")
        except ValidationError as exc:
            self.error.text = str(exc)
            return
        self.draft = Session(
            name=name,
            minutes=minutes,
            unlock_secret=totp.new_secret(),
            settings_secret=totp.new_secret(),
        )
        self._build_codes()

    def _new_session_name(self, text: str) -> str:
        name = check(Name, text, "Session name")
        if any(x.name.lower() == name.lower() for x in self.app.settings.sessions):
            raise ValidationError(f"Session name '{name}' already exists.")
        return name

    # ---- step 2: QR codes + verification --------------------------------
    def _qr_panel(self, title: str, secret: str, account: str) -> BoxLayout:
        uri = totp.provisioning_uri(secret, account, APP_NAME)
        panel = BoxLayout(
            orientation="vertical", spacing=dp(6), size_hint_y=None, height=dp(430)
        )
        panel.add_widget(label(title, 18, bold=True, halign="center"))
        panel.add_widget(
            Image(
                texture=qr_texture(uri),
                size_hint_y=None,
                height=dp(260),
                fit_mode="contain",
            )
        )
        panel.add_widget(
            label(
                f"[b]Account:[/b] {totp.clean_label(account)}",
                13,
                MUTED,
                halign="center",
            )
        )
        panel.add_widget(
            label(
                f"[b]Key (manual entry):[/b]\n{totp.format_secret(secret)}",
                13,
                MUTED,
                halign="center",
            )
        )
        return panel

    def _build_codes(self) -> None:
        d = self.draft
        laptop = self.app.settings.laptop_name
        g = self.grid
        g.clear_widgets()
        g.add_widget(label(f"Session '{d.name}' - {d.minutes} min", 26, bold=True))
        g.add_widget(
            label(
                "Scan BOTH QR codes with the parent's authenticator app (or type "
                "the keys). Then enter the current code of each entry to confirm.",
                15,
                MUTED,
            )
        )
        panels = BoxLayout(
            orientation="horizontal", spacing=dp(24), size_hint_y=None, height=dp(430)
        )
        panels.add_widget(
            self._qr_panel(
                "1. Unlock code",
                d.unlock_secret,
                f"Unlock {d.name} ({d.minutes} min) {laptop}",
            )
        )
        panels.add_widget(
            self._qr_panel(
                "2. Settings code", d.settings_secret, f"Settings {d.name} {laptop}"
            )
        )
        g.add_widget(panels)
        self.unlock_in = DigitInput(hint_text="Unlock code (6 digits)")
        self.settings_in = DigitInput(hint_text="Settings code (6 digits)")
        g.add_widget(row(self.unlock_in, self.settings_in, height=46, spacing=24))
        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        g.add_widget(
            row(
                button("Back", self._build_form, color=MUTED),
                button("Confirm", self._confirm, color=OK),
                height=48,
            )
        )

    def _confirm(self) -> None:
        d = self.draft
        unlock_step = totp.verify(d.unlock_secret, self.unlock_in.text)
        settings_step = totp.verify(d.settings_secret, self.settings_in.text)
        if unlock_step is None and settings_step is None:
            self.error.text = (
                "Both codes are wrong. Check that the phone's time is "
                "correct and that you used the right entries."
            )
            return
        if unlock_step is None:
            self.error.text = "The unlock code is wrong."
            return
        if settings_step is None:
            self.error.text = "The settings code is wrong."
            return
        d.last_unlock_step, d.last_settings_step = unlock_step, settings_step
        self.app.settings.sessions.append(d)
        try:
            save_settings(self.app.settings)
        except ValidationError as exc:
            self.app.settings.sessions.remove(d)
            self.error.text = str(exc)
            return
        self.draft = None
        if self.first_time:
            self.app.ctrl.complete_registration()
        self.app.show_settings()


class BlockScreen(Screen):
    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="block", **kw)
        self.app = app
        self.bg = Background(rgba=(0.06, 0.07, 0.10, 1))
        anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        box = BoxLayout(
            orientation="vertical",
            spacing=dp(14),
            size_hint=(None, None),
            width=dp(560),
            height=dp(420),
        )
        self.title = label("Time is up", 40, bold=True, halign="center")
        self.subtitle = label("", 18, MUTED, halign="center")
        self.code_in = DigitInput(
            hint_text="Unlock code", font_size=dp(30), height=dp(64), halign="center"
        )
        self.code_in.bind(
            text=self._on_text, on_text_validate=lambda *_: self._submit()
        )
        self.message = label("", 16, DANGER, halign="center")
        self.timer = label("", 56, DANGER, bold=True, halign="center", height=80)
        for w in (self.title, self.subtitle, self.code_in, self.message, self.timer):
            box.add_widget(w)
        anchor.add_widget(box)
        self.bg.add_widget(anchor)
        self.add_widget(self.bg)

    def on_pre_enter(self, *_):
        s = self.app.settings
        self.subtitle.text = (
            f"{s.laptop_name}\nAsk a parent for the unlock code from "
            "the authenticator app."
        )
        self.code_in.text = ""
        self.message.text = ""

    def on_enter(self, *_):
        Clock.schedule_once(lambda _dt: setattr(self.code_in, "focus", True), 0.3)

    def _on_text(self, _w, text):
        if len(text) == 6:
            Clock.schedule_once(lambda _dt: self._submit(), 0)

    def _submit(self):
        code = self.code_in.text
        if not code:
            return
        self.code_in.text = ""
        res = self.app.ctrl.submit_code(code)
        self.message.text = {
            "format": "Please enter all 6 digits.",
            "invalid": "Wrong code.",
            "cooldown": f"Too many wrong codes. Wait {res.wait_seconds} s.",
        }.get(res.kind, "")
        self.app.after_code(res)
        self.code_in.focus = True

    def update(self):
        ctrl = self.app.ctrl
        if ctrl.timer_visible:
            self.timer.text = f"{int(ctrl.grace_left + 0.999)}"
            self.bg.set_color((0.20, 0.05, 0.07, 1))
        else:
            self.timer.text = ""
            self.bg.set_color((0.06, 0.07, 0.10, 1))


class StatusScreen(Screen):
    """Shown when the computer is unlocked or paused (window normally minimized)."""

    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="status", **kw)
        self.app = app
        root = Background()
        g = form_grid()
        self.title = label("", 26, bold=True)
        self.remaining = label("", 48, bold=True, height=70)
        self.info = label("", 15, MUTED)
        self.code_in = DigitInput(hint_text="Parent code (settings or more time)")
        self.code_in.bind(text=self._on_text)
        self.message = label("", 15, DANGER)
        g.add_widget(self.title)
        g.add_widget(self.remaining)
        g.add_widget(self.info)
        g.add_widget(self.code_in)
        g.add_widget(self.message)
        g.add_widget(row(button("Minimize", Window.minimize, color=MUTED, width=200)))
        root.add_widget(scrolling(g))
        self.add_widget(root)

    def on_pre_enter(self, *_):
        self.code_in.text = ""
        self.message.text = ""

    def _on_text(self, _w, text):
        if len(text) == 6:
            Clock.schedule_once(lambda _dt: self._submit(), 0)

    def _submit(self):
        res = self.app.ctrl.submit_code(self.code_in.text)
        self.code_in.text = ""
        self.message.text = {
            "invalid": "Wrong code.",
            "cooldown": f"Too many wrong codes. Wait {res.wait_seconds} s.",
            "unlock": "Time updated.",
        }.get(res.kind, "")
        self.app.after_code(res)

    def update(self):
        ctrl, s = self.app.ctrl, self.app.settings
        if ctrl.state == PAUSED:
            self.title.text = f"{s.laptop_name} - blocking is paused"
            if s.pause_until > 0:
                left = s.pause_until - time.time()
                self.remaining.text = f"Pause ends in {fmt_duration(left)}"
            else:
                self.remaining.text = "Paused"
        else:
            self.title.text = f"{s.laptop_name} - time left"
            self.remaining.text = fmt_duration(ctrl.remaining)
        sess = ctrl.active_session
        self.info.text = (
            (f"Session: {sess.name} ({sess.minutes} min)" if sess else "")
            + f"\nWhen the time is up: {BLOCK_ACTION_LABELS[s.block_action]} after "
            f"{s.grace_seconds} s."
        )


class SettingsScreen(Screen):
    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="settings", **kw)
        self.app = app
        self.recorder = audio.Recorder()
        self._rec_event = None
        root = Background()
        self.grid = form_grid()
        root.add_widget(scrolling(self.grid))
        self.add_widget(root)

    def on_pre_enter(self, *_):
        self.build()

    def on_leave(self, *_):
        if self.recorder.recording:
            self.recorder.stop()

    # ------------------------------------------------------------ layout
    def build(self):
        s = self.app.settings
        g = self.grid
        g.clear_widgets()
        g.add_widget(
            row(
                label("Settings", 28, bold=True),
                button("Close settings", self._close, color=MUTED, width=180),
                height=52,
            )
        )

        # --- general
        g.add_widget(label("General", 20, ACCENT, bold=True))
        g.add_widget(label("Laptop name (shown in the authenticator app)", 15))
        self.laptop_in = PatternInput(
            text=s.laptop_name, allowed=r"[A-Za-z0-9._@-]", max_len=LAPTOP_NAME_MAX
        )
        g.add_widget(self.laptop_in)
        lo, hi = LIMITS["unlock_minutes"]
        g.add_widget(
            label(f"Default unlock time for new sessions, minutes ({lo}-{hi})", 15)
        )
        self.default_min_in = DigitInput(text=str(s.default_unlock_minutes), max_len=4)
        g.add_widget(self.default_min_in)

        # --- blocking
        g.add_widget(label("When the time is up", 20, ACCENT, bold=True))
        self.maximize_cb = CheckBox(
            active=s.maximize_foreground, size_hint_x=None, width=dp(40)
        )
        g.add_widget(
            row(
                self.maximize_cb,
                label("Maximize the app and keep it in the foreground", 15),
            )
        )
        g.add_widget(label("Then, after the grace period:", 15))
        self.action_buttons = {}
        action_row = row(height=44, spacing=6)
        for action in BLOCK_ACTIONS:
            tb = toggle(
                BLOCK_ACTION_LABELS[action],
                "block_action",
                "down" if s.block_action == action else "normal",
            )
            self.action_buttons[action] = tb
            action_row.add_widget(tb)
        g.add_widget(action_row)
        lo, hi = LIMITS["grace_seconds"]
        g.add_widget(
            label(f"Lock after X seconds (time to enter a new code, {lo}-{hi})", 15)
        )
        self.grace_in = DigitInput(text=str(s.grace_seconds), max_len=3)
        g.add_widget(self.grace_in)
        g.add_widget(
            label(
                "Show the countdown timer for the last X seconds "
                "(at most the value above)",
                15,
            )
        )
        self.timer_in = DigitInput(text=str(s.timer_seconds), max_len=3)
        g.add_widget(self.timer_in)

        # --- pause
        g.add_widget(label("Pause", 20, ACCENT, bold=True))
        self.pause_cb = CheckBox(active=s.is_paused(), size_hint_x=None, width=dp(40))
        g.add_widget(
            row(
                self.pause_cb,
                label(
                    "Pause blocking (the computer is never blocked while paused)", 15
                ),
            )
        )
        lo, hi = LIMITS["pause_minutes"]
        g.add_widget(
            label(f"Pause for X minutes (0 = until switched off, max {hi})", 15)
        )
        left = 0
        if s.is_paused() and s.pause_until > 0:
            left = max(1, int((s.pause_until - time.time()) / 60 + 0.5))
        self.pause_min_in = DigitInput(text=str(left), max_len=4)
        g.add_widget(self.pause_min_in)

        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        g.add_widget(row(button("Save settings", self._save, color=OK), height=48))

        # --- sessions
        g.add_widget(label("Sessions (authenticator codes)", 20, ACCENT, bold=True))
        g.add_widget(
            label(
                "Every session has its own unlock code and settings code. "
                "Changes here are saved immediately.",
                14,
                MUTED,
            )
        )
        for sess in s.sessions:
            g.add_widget(
                row(
                    label(f"{sess.name} - {sess.minutes} min", 16),
                    button("Unlock now", lambda x=sess: self._start(x), width=130),
                    button(
                        "Remove",
                        lambda x=sess: self._remove_session(x),
                        color=DANGER,
                        width=110,
                    ),
                )
            )
        g.add_widget(
            row(button("Register a new session", self.app.show_register_add, width=280))
        )

        # --- voice messages
        g.add_widget(label("Voice messages", 20, ACCENT, bold=True))
        for msg in s.voice_messages:
            g.add_widget(
                row(
                    label(msg.describe(), 16),
                    button("Play", lambda m=msg: audio.play(m.path), width=90),
                    button(
                        "Remove",
                        lambda m=msg: self._remove_voice(m),
                        color=DANGER,
                        width=110,
                    ),
                )
            )
        available, reason = audio.recording_available()
        g.add_widget(label("Add a message:", 15))
        self.trig_before = toggle("X minutes before the lock", "voice_trigger", "down")
        self.trig_block = toggle("When the lock becomes active", "voice_trigger")
        g.add_widget(row(self.trig_before, self.trig_block, height=44, spacing=6))
        lo, hi = LIMITS["voice_minutes_before"]
        self.voice_min_in = DigitInput(
            text="5", max_len=4, hint_text=f"Minutes before ({lo}-{hi})"
        )
        self.record_btn = button("Record", self._toggle_record, color=DANGER, width=160)
        self.record_btn.disabled = not available
        g.add_widget(row(self.voice_min_in, self.record_btn))
        self.voice_status = label(
            "" if available else reason, 14, MUTED if available else DANGER
        )
        g.add_widget(self.voice_status)

        g.add_widget(label("Application", 20, ACCENT, bold=True))
        g.add_widget(
            row(
                button("Block now", self._block_now, color=DANGER, width=200),
                button(
                    "Quit app (until next login)", self.app.stop, color=MUTED, width=300
                ),
            )
        )

    # ------------------------------------------------------------ actions
    def _close(self):
        if self.recorder.recording:
            self._toggle_record()
        self.app.ctrl.close_settings()
        self.app.show_state()

    def _save(self):
        s = self.app.settings
        try:
            pause_min = check(PauseMinutes, self.pause_min_in.text, "Pause minutes")
            paused = bool(self.pause_cb.active)
            form = {
                "laptop_name": self.laptop_in.text,
                "default_unlock_minutes": self.default_min_in.text,
                "maximize_foreground": bool(self.maximize_cb.active),
                "block_action": next(
                    (a for a, tb in self.action_buttons.items() if tb.state == "down"),
                    None,
                ),
                "grace_seconds": self.grace_in.text,
                "timer_seconds": self.timer_in.text,
                "paused": paused,
                "pause_until": time.time() + pause_min * 60
                if paused and pause_min
                else 0.0,
            }
            new = Settings.parse({**s.model_dump(), **form})
        except ValidationError as exc:
            self.error.color = DANGER
            self.error.text = str(exc)
            return
        # Copy the validated values into the live object (sessions stay shared).
        for key in form:
            setattr(s, key, getattr(new, key))
        save_settings(s)
        self.app.ctrl.settings_saved()
        self.error.color = OK
        self.error.text = "Saved."

    def _start(self, sess: Session):
        self.app.ctrl.unlock(sess)
        self._close()

    def _remove_session(self, sess: Session):
        s = self.app.settings
        if len(s.sessions) <= 1:
            self.error.color = DANGER
            self.error.text = "At least one session is required."
            return
        s.sessions.remove(sess)
        save_settings(s)
        self.build()

    def _remove_voice(self, msg: VoiceMessage):
        s = self.app.settings
        s.voice_messages.remove(msg)
        save_settings(s)
        audio.delete(msg.file)
        self.build()

    def _block_now(self):
        self.app.ctrl.block_now()
        self._close()

    def _toggle_record(self):
        if not self.recorder.recording:
            trigger = "before" if self.trig_before.state == "down" else "on_block"
            if trigger == "before":
                try:
                    check(VoiceMinutes, self.voice_min_in.text, "Minutes before")
                except ValidationError as exc:
                    self.voice_status.color, self.voice_status.text = DANGER, str(exc)
                    return
            try:
                self.recorder.start()
            except Exception as exc:  # noqa: BLE001
                self.voice_status.color = DANGER
                self.voice_status.text = f"Cannot record: {exc}"
                return
            self.record_btn.text = "Stop"
            self._rec_event = Clock.schedule_interval(self._rec_tick, 0.25)
            return
        self._rec_event and self._rec_event.cancel()
        name = self.recorder.stop()
        self.record_btn.text = "Record"
        if not name:
            self.voice_status.color, self.voice_status.text = (
                DANGER,
                "Recording too short.",
            )
            return
        trigger = "before" if self.trig_before.state == "down" else "on_block"
        try:
            minutes = check(
                VoiceMinutes, self.voice_min_in.text or "5", "Minutes before"
            )
            msg = VoiceMessage(trigger=trigger, file=name, minutes_before=minutes)
        except ValueError as exc:  # also pydantic's ValidationError
            audio.delete(name)
            self.voice_status.color, self.voice_status.text = DANGER, str(exc)
            return
        self.app.settings.voice_messages.append(msg)
        save_settings(self.app.settings)
        self.build()

    def _rec_tick(self, _dt):
        secs = self.recorder.seconds
        self.voice_status.color = DANGER
        self.voice_status.text = (
            f"Recording... {secs:.0f} s (max {audio.MAX_SECONDS} s)"
        )
        if secs >= audio.MAX_SECONDS:
            self._toggle_record()


# ====================================================================== app


class TimeKeeperApp(App):
    title = APP_NAME
    use_kivy_settings = False

    def __init__(self, settings: Settings, **kw):
        super().__init__(**kw)
        self.settings = settings
        self.ctrl = Controller(
            settings, self, save=save_settings, save_state=save_state
        )
        self._last_mode = None
        self._action_running = False

    # ---- kivy ----------------------------------------------------------
    def build(self):
        Window.size = WINDOW_SIZE
        Window.clearcolor = (0.10, 0.11, 0.14, 1)
        Window.bind(on_request_close=self._on_request_close)
        Window.bind(
            on_touch_down=lambda *_: self.ctrl.touch_settings(),
            on_key_down=lambda *_: self.ctrl.touch_settings(),
        )
        self.sm = ScreenManager(transition=NoTransition())
        self.register = RegisterScreen(self)
        self.block = BlockScreen(self)
        self.status = StatusScreen(self)
        self.settings_screen = SettingsScreen(self)
        for scr in (self.register, self.block, self.status, self.settings_screen):
            self.sm.add_widget(scr)
        return self.sm

    def on_start(self):
        autostart.ensure_autostart()
        self.ctrl.start(load_state())
        self.show_state()
        Clock.schedule_interval(self._tick, 0.25)

    def open_settings(self, *_):  # disable Kivy's F1 settings panel
        return False

    def _on_request_close(self, *_args, **_kw):
        # The window cannot be closed; quitting is only possible from the settings.
        if self.ctrl.state in (UNLOCKED, PAUSED) and not self.ctrl.settings_open:
            Window.minimize()
        return True

    # ---- controller listener --------------------------------------------
    def on_state_changed(self, state):
        if not self.ctrl.settings_open:
            self.show_state()

    def on_block_action(self, action):
        if self._action_running:
            return

        def work():
            try:
                system_actions.perform(action)
            finally:
                self._action_running = False

        self._action_running = True
        threading.Thread(target=work, daemon=True).start()

    def on_play_voice(self, message):
        audio.play(message.path)

    def on_settings_changed(self):
        if not self.ctrl.settings_open and self.sm.current == "settings":
            self.show_state()

    # ---- navigation -----------------------------------------------------
    def after_code(self, res):
        if res.kind == "settings":
            self.show_settings()
        elif res.kind == "unlock":
            self.show_state()

    def show_state(self):
        state = self.ctrl.state
        if state == SETUP:
            self.register.open(first_time=True)
            self.sm.current = "register"
        elif state == BLOCKING:
            self.sm.current = "block"
        else:
            self.sm.current = "status"
        self._apply_window()

    def show_settings(self):
        self.ctrl.open_settings()
        self.sm.current = "settings"
        self.settings_screen.build()
        self._apply_window()

    def show_register_add(self):
        self.register.open(first_time=False)
        self.sm.current = "register"

    # ---- window handling ------------------------------------------------
    def _mode(self) -> str:
        if self.ctrl.settings_open or self.ctrl.state == SETUP:
            return "normal"
        if self.ctrl.state == BLOCKING:
            return "block_full" if self.settings.maximize_foreground else "block_window"
        return "hidden"

    def _apply_window(self, force: bool = False):
        mode = self._mode()
        if mode == self._last_mode and not force:
            return
        self._last_mode = mode
        if mode == "block_full":
            Window.restore()
            Window.borderless = True
            Window.fullscreen = "auto"
            Window.always_on_top = True
            Window.show()
            Window.raise_window()
        else:
            Window.always_on_top = False
            Window.fullscreen = False
            Window.borderless = False
            Window.size = WINDOW_SIZE
            Window.restore()
            if mode == "hidden":
                Window.minimize()
            else:
                Window.show()
                Window.raise_window()

    def _tick(self, dt):
        self.ctrl.tick(dt)
        self._apply_window()
        if self._last_mode == "block_full" and not Window.focus:
            Window.raise_window()
        if self.sm.current == "block":
            self.block.update()
        elif self.sm.current == "status":
            self.status.update()
