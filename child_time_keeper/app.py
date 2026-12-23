"""Kivy user interface."""

from __future__ import annotations

import contextlib
import logging
import threading
import time
import webbrowser

from kivy.app import App
from kivy.base import ExceptionHandler, ExceptionManager
from kivy.clock import Clock, mainthread
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView

from . import (
    __version__,
    audio,
    autostart,
    diagnostics,
    focus,
    i18n,
    storage,
    system_actions,
    theme,
    totp,
    transfer,
    tray,
    updates,
    watchdog,
)
from .config import (
    APP_NAME,
    BLOCK_ACTIONS,
    ISSUES,
    LAPTOP_NAME_MAX,
    LIMITS,
    NAME_MAX,
    WEBSITE,
    LaptopName,
    Name,
    PauseMinutes,
    Session,
    Settings,
    UnlockMinutes,
    ValidationError,
    VoiceMessage,
    VoiceMinutes,
    block_action_label,
    block_action_noun,
    check,
)
from .controller import BLOCKING, PAUSED, SETUP, UNLOCKED, Controller
from .i18n import _
from .icons import Icon
from .qr import qr_texture
from .sleepwatch import SleepWatch
from .storage import (
    legacy_done,
    legacy_file,
    load_state,
    read_legacy,
    reset_all,
)
from .undo import UndoStack
from .widgets import (
    ACCENT,
    DANGER,
    MUTED,
    OK,
    Background,
    DigitInput,
    PatternInput,
    button,
    checkbox,
    label,
    password_input,
    row,
    spinner,
    text_color,
    toggle,
)

log = logging.getLogger(__name__)


# ---- the app keeps running when something fails -------------------------
# How often a notice about a failed save is shown at most (seconds).
NOTICE_EVERY = 60
# More errors than this within ERROR_WINDOW seconds: the app is stuck in a
# loop of errors, so it ends and the watcher starts it again.
ERROR_LIMIT = 50
ERROR_WINDOW = 10


def _notice(text: str) -> None:
    app = App.get_running_app()
    if isinstance(app, TimeKeeperApp):
        with contextlib.suppress(Exception):
            app.notice(text)


def save_settings(settings: Settings) -> bool:
    """Save, or log and tell when the disk is full; the app keeps running.

    Invalid settings still raise ValidationError for the form to show."""
    try:
        storage.save_settings(settings)
    except ValidationError:
        raise
    except Exception:
        log.exception("The settings could not be saved")
        _notice(_("The settings could not be saved. Is the disk full?"))
        return False
    return True


def save_state(state: dict) -> bool:
    """Save the countdown; it keeps running in memory when that fails."""
    try:
        storage.save_state(state)
    except Exception:
        log.exception("The state could not be saved")
        _notice(_("The settings could not be saved. Is the disk full?"))
        return False
    return True


class KeepRunning(ExceptionHandler):
    """An error in a button or timer is logged; the app keeps running."""

    def __init__(self, clock=time.monotonic):
        super().__init__()
        self.clock = clock
        self.recent: list[float] = []

    def handle_exception(self, inst):
        if isinstance(inst, (KeyboardInterrupt, SystemExit)):
            return ExceptionManager.RAISE
        now = self.clock()
        self.recent = [t for t in self.recent if now - t < ERROR_WINDOW]
        self.recent.append(now)
        if len(self.recent) > ERROR_LIMIT:
            return ExceptionManager.RAISE  # the watcher starts the app again
        with contextlib.suppress(Exception):
            log.error("Error, the app keeps running", exc_info=inst)
        _notice(_("Something went wrong. The app keeps running."))
        return ExceptionManager.PASS


def open_url(url: str) -> None:
    """Open a web page in the browser without blocking the window."""
    log.info("Opening %s", url)
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()


WINDOW_SIZE = (1000, 760)
ACTION_RETRY_SECONDS = 10  # after a failed lock / standby / ...
# An accepted standby request that did not lead to standby within this time
# counts as failed (only where standby can be noticed, see sleepwatch.py).
# Updates: look for a connection without mobile data this often, retry a
# failed update after these waits, and look for a new version every hour.
UPDATE_NETWORK_POLL_SECONDS = 60
UPDATE_RETRY_SECONDS = (60, 120, 300, 600, 1800, 3600)
UPDATE_AGAIN_SECONDS = 3600
STANDBY_CHECK_SECONDS = 20
# While the lock screen lacks the keyboard, ask for it again this often.
FOCUS_RETRY_SECONDS = 1.0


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


class ImportForm:
    """Choose a settings file from the Downloads folder and decrypt it."""

    def __init__(self, on_import):
        self.on_import = on_import
        self.paths: dict[str, object] = {}

    def add_to(self, g: GridLayout) -> None:
        g.add_widget(
            label(
                _(
                    "Put the settings file into the Downloads folder of this "
                    "computer ({folder}), then choose it here."
                ).format(folder=transfer.downloads_dir()),
                14,
                MUTED,
            )
        )
        self.files = spinner(size_hint_y=None, height=dp(44))
        g.add_widget(
            row(
                self.files,
                button(_("Look again"), self.refresh, color=MUTED, width=150),
            )
        )
        self.password = password_input(_("Password of the settings file"))
        g.add_widget(self.password)
        g.add_widget(row(button(_("Import settings"), self._import, width=220)))
        self.status = label("", 15, DANGER)
        g.add_widget(self.status)
        self.refresh()

    def refresh(self) -> None:
        self.paths = {p.name: p for p in transfer.find_exports()}
        self.files.values = list(self.paths)
        self.files.text = next(iter(self.paths), _("No settings file in Downloads"))

    def _import(self) -> None:
        path = self.paths.get(self.files.text)
        if path is None:
            self.status.text = _("Choose a settings file first.")
            return
        try:
            imported = transfer.read_export(path, self.password.text)
        except ValidationError as exc:
            self.status.text = str(exc)
            return
        self.password.text = ""
        self.on_import(imported)


class RegisterScreen(Screen):
    """Create a session: name + minutes, show two QR codes, verify both codes."""

    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="register", **kw)
        self.app = app
        self.first_time = True
        self.draft: Session | None = None
        self.draft_settings_secret: str | None = None
        root = Background()
        self.grid = form_grid()
        root.add_widget(scrolling(self.grid))
        self.add_widget(root)

    def open(self, first_time: bool) -> None:
        self.first_time = first_time
        self.draft = self.draft_settings_secret = None
        if first_time:
            self._build_welcome()
        else:
            self._build_form()

    # ---- first start: set up or import? ----------------------------------
    def _build_welcome(self) -> None:
        g = self.grid
        g.clear_widgets()
        g.add_widget(label(_("Welcome to {app}").format(app=APP_NAME), 28, bold=True))
        g.add_widget(
            label(
                _(
                    "This computer will be blocked when the allowed time is over. "
                    "A parent unlocks it with a 6-digit code from an authenticator "
                    "app (Google Authenticator, Microsoft Authenticator, Aegis, "
                    "FreeOTP, 2FAS, ...)."
                ),
                15,
                MUTED,
            )
        )
        g.add_widget(
            label(
                _(
                    "Do you already use {app} on another computer and want to "
                    "import its settings here? Then this computer uses the same "
                    "authenticator codes."
                ).format(app=APP_NAME),
                18,
            )
        )
        g.add_widget(
            row(
                button(_("No, set up this computer"), self._build_form),
                button(_("Yes, import settings"), self._build_import, color=OK),
                height=56,
            )
        )

    def _laptop_field(self, g: GridLayout) -> None:
        g.add_widget(label(_("Name of this laptop"), 15))
        self.laptop_in = PatternInput(
            text=self.app.settings.laptop_name,
            allowed=r"[A-Za-z0-9._@-]",
            max_len=LAPTOP_NAME_MAX,
        )
        g.add_widget(self.laptop_in)

    def _build_import(self) -> None:
        g = self.grid
        g.clear_widgets()
        g.add_widget(label(_("Import settings"), 28, bold=True))
        g.add_widget(
            label(
                _(
                    "On the other computer, open the settings and choose "
                    "Other computers > Export. Copy the file to this computer."
                ),
                15,
                MUTED,
            )
        )
        self._laptop_field(g)
        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        self.import_form = ImportForm(self._imported)
        self.import_form.add_to(g)
        g.add_widget(
            row(button(_("Back"), self._build_welcome, color=MUTED), height=48)
        )

    # ---- step 1: name & minutes -----------------------------------------
    def _build_form(self) -> None:
        g = self.grid
        g.clear_widgets()
        s = self.app.settings
        if self.first_time:
            g.add_widget(label(_("Set up this computer"), 28, bold=True))
            self._laptop_field(g)
        else:
            g.add_widget(label(_("Register a new session"), 28, bold=True))
            g.add_widget(
                label(
                    _(
                        "The session gets its own unlock code in the authenticator "
                        "app. The settings code stays the same."
                    ),
                    15,
                    MUTED,
                )
            )
            self.laptop_in = None
        g.add_widget(label(_("Session name (e.g. Homework, Gaming)"), 15))
        # Back from the QR codes keeps what was entered.
        d = self.draft
        default_name = d.name if d else "Default" if self.first_time else ""
        self.name_in = PatternInput(text=default_name, max_len=NAME_MAX)
        g.add_widget(self.name_in)
        lo, hi = LIMITS["unlock_minutes"]
        g.add_widget(
            label(_("Unlock time in minutes ({min}-{max})").format(min=lo, max=hi), 15)
        )
        minutes = d.minutes if d else s.default_unlock_minutes
        self.minutes_in = DigitInput(text=str(minutes), max_len=4)
        g.add_widget(self.minutes_in)
        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        back = self._build_welcome if self.first_time else self.app.show_settings
        g.add_widget(
            row(
                button(
                    _("Back") if self.first_time else _("Cancel"), back, color=MUTED
                ),
                button(_("Create authenticator codes"), self._create),
                height=48,
            )
        )

    def _imported(self, imported: transfer.Imported) -> None:
        s = self.app.settings
        undo = self.app.undo
        undo.push(_("the import of the settings"), s)
        try:
            s.laptop_name = check(LaptopName, self.laptop_in.text, _("Laptop name"))
            transfer.apply_import(s, imported)
            save_settings(s)
        except ValidationError as exc:
            undo.undo(s)
            self.error.text = str(exc)
            return
        self.app.ctrl.complete_registration()
        self.app.show_settings()

    def _create(self) -> None:
        try:
            if self.laptop_in is not None:
                self.app.settings.laptop_name = check(
                    LaptopName, self.laptop_in.text, _("Laptop name")
                )
            name = self._new_session_name(self.name_in.text)
            minutes = check(UnlockMinutes, self.minutes_in.text, _("Unlock time"))
        except ValidationError as exc:
            self.error.text = str(exc)
            return
        # Back and Create again keep the keys: QR codes that were already
        # scanned stay valid.
        unlock_secret = self.draft.unlock_secret if self.draft else totp.new_secret()
        self.draft = Session(name=name, minutes=minutes, unlock_secret=unlock_secret)
        # The computer has one settings code, created with the first session.
        if self.app.settings.settings_secret is not None:
            self.draft_settings_secret = None
        elif self.draft_settings_secret is None:
            self.draft_settings_secret = totp.new_secret()
        self._build_codes()

    def _new_session_name(self, text: str) -> str:
        name = check(Name, text, _("Session name"))
        if any(x.name.lower() == name.lower() for x in self.app.settings.sessions):
            raise ValidationError(
                _("Session name '{name}' already exists.").format(name=name)
            )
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
                _("[b]Account:[/b] {account}").format(
                    account=totp.clean_label(account)
                ),
                13,
                MUTED,
                halign="center",
            )
        )
        panel.add_widget(
            label(
                _("[b]Key (manual entry):[/b]\n{key}").format(
                    key=totp.format_secret(secret)
                ),
                13,
                MUTED,
                halign="center",
            )
        )
        return panel

    def _show_codes(self, heading, text, entries, back, on_confirm) -> list:
        """Show QR codes with a code field each; ``entries`` holds
        ``(title, secret, account, hint)``. Returns the code fields."""
        g = self.grid
        g.clear_widgets()
        g.add_widget(label(heading, 26, bold=True))
        g.add_widget(label(text, 15, MUTED))
        panels = BoxLayout(
            orientation="horizontal", spacing=dp(24), size_hint_y=None, height=dp(430)
        )
        inputs = []
        for title, secret, account, hint in entries:
            panels.add_widget(self._qr_panel(title, secret, account))
            inputs.append(DigitInput(hint_text=hint))
        g.add_widget(panels)
        g.add_widget(row(*inputs, height=46, spacing=24))
        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        g.add_widget(
            row(
                button(_("Back"), back, color=MUTED),
                button(_("Confirm"), on_confirm, color=OK),
                height=48,
            )
        )
        return inputs

    def _unlock_entry(self, session: Session, title: str | None = None):
        laptop = self.app.settings.laptop_name
        # The account name in the authenticator app stays English: otpauth
        # labels allow only a few ASCII characters (totp.clean_label).
        account = f"Unlock {session.name} ({session.minutes} min) {laptop}"
        title = title or _("Unlock code")
        return (title, session.unlock_secret, account, _("Unlock code (6 digits)"))

    def _settings_entry(self, secret: str, title: str | None = None):
        account = f"Settings {self.app.settings.laptop_name}"
        title = title or _("Settings code")
        return (title, secret, account, _("Settings code (6 digits)"))

    def _build_codes(self) -> None:
        d, settings_secret = self.draft, self.draft_settings_secret
        heading = _("Session '{name}' - {minutes} min").format(
            name=d.name, minutes=d.minutes
        )
        if settings_secret:
            text = _(
                "Scan BOTH QR codes with the parent's authenticator app (or type "
                "the keys). Then enter the current code of each entry to confirm. "
                "The settings code is the same for all sessions."
            )
            entries = [
                self._unlock_entry(d, _("1. Unlock code")),
                self._settings_entry(
                    settings_secret, _("2. Settings code (all sessions)")
                ),
            ]
        else:
            text = _(
                "Scan the QR code with the parent's authenticator app (or type the "
                "key). Then enter the current code to confirm. The settings code "
                "stays the same."
            )
            entries = [self._unlock_entry(d)]
        inputs = self._show_codes(
            heading, text, entries, self._build_form, self._confirm
        )
        self.unlock_in = inputs[0]
        self.settings_in = inputs[1] if settings_secret else None

    # ---- configure an authenticator again (another or a new phone) -------
    @staticmethod
    def reconfigure_text() -> str:
        return _(
            "Scan the QR code with an authenticator app, for example on a second "
            "or a new phone (or type the key). The code stays the same: phones "
            "that already have it keep working. Enter the current code to check it."
        )

    def open_session_codes(self, session: Session) -> None:
        self.first_time = False
        (code_in,) = self._show_codes(
            _("Authenticator for '{name}' - {minutes} min").format(
                name=session.name, minutes=session.minutes
            ),
            self.reconfigure_text(),
            [self._unlock_entry(session)],
            self.app.show_settings,
            lambda: self._check_session_code(session, code_in),
        )

    def _check_session_code(self, session: Session, code_in) -> None:
        step = totp.verify(
            session.unlock_secret, code_in.text, last_step=session.last_unlock_step
        )
        if step is None:
            self.error.text = _("The unlock code is wrong.")
            return
        session.last_unlock_step = step  # this code can't unlock any more
        save_settings(self.app.settings)
        self.app.show_settings()

    def open_settings_code(self) -> None:
        self.first_time = False
        s = self.app.settings
        (code_in,) = self._show_codes(
            _("Authenticator for the settings code"),
            self.reconfigure_text(),
            [self._settings_entry(s.settings_secret)],
            self.app.show_settings,
            lambda: self._check_settings_code(code_in),
        )

    def _check_settings_code(self, code_in) -> None:
        s = self.app.settings
        step = totp.verify(
            s.settings_secret, code_in.text, last_step=s.last_settings_step
        )
        if step is None:
            self.error.text = _("The settings code is wrong.")
            return
        s.last_settings_step = step
        save_settings(s)
        self.app.show_settings()

    def _confirm(self) -> None:
        d, settings_secret = self.draft, self.draft_settings_secret
        unlock_step = totp.verify(d.unlock_secret, self.unlock_in.text)
        settings_step = None
        if settings_secret:
            settings_step = totp.verify(settings_secret, self.settings_in.text)
            if unlock_step is None and settings_step is None:
                self.error.text = _(
                    "Both codes are wrong. Check that the phone's time is "
                    "correct and that you used the right entries."
                )
                return
        if unlock_step is None:
            self.error.text = _("The unlock code is wrong.")
            return
        if settings_secret and settings_step is None:
            self.error.text = _("The settings code is wrong.")
            return
        s = self.app.settings
        self.app.undo.push(_("the new session '{name}'").format(name=d.name), s)
        d.last_unlock_step = unlock_step
        s.sessions.append(d)
        if settings_secret:
            s.settings_secret, s.last_settings_step = settings_secret, settings_step
        try:
            save_settings(s)
        except ValidationError as exc:
            s.sessions.remove(d)
            if settings_secret:
                s.settings_secret, s.last_settings_step = None, -1
            self.app.undo.drop_last()
            self.error.text = str(exc)
            return
        self.draft = self.draft_settings_secret = None
        if self.first_time:
            self.app.ctrl.complete_registration()
        self.app.show_settings()


# The power menu on the "Time is up" screen, top to bottom.
POWER_MENU = ("shutdown", "suspend", "restart", "lock", "logout")


def power_menu_label(action: str) -> str:
    """The text of an entry of the power menu."""
    return {
        "shutdown": _("Shut down"),
        "suspend": _("Standby"),
        "restart": _("Restart"),
        "lock": _("Lock"),
        "logout": _("Log out"),
    }[action]


class PowerMenu(BoxLayout):
    """The list of power actions above the power button."""

    def __init__(self, on_choose, **kw):
        super().__init__(
            orientation="vertical",
            size_hint=(None, None),
            width=dp(220),
            height=dp(56 * len(POWER_MENU) + 12),
            padding=dp(6),
            spacing=dp(2),
            **kw,
        )
        with self.canvas.before:
            Color(*theme.current.surface)
            self._rect = RoundedRectangle(radius=[dp(10)])
        self.bind(pos=self._sync, size=self._sync)
        self.buttons = {}
        for action in POWER_MENU:
            btn = Button(
                background_normal="",
                background_color=(0, 0, 0, 0),
                size_hint_y=None,
                height=dp(56),
            )
            inner = BoxLayout(spacing=dp(14), padding=(dp(12), dp(10)))
            inner.add_widget(
                Icon(kind=action, color=theme.text(), size_hint_x=None, width=dp(30))
            )
            inner.add_widget(
                label(
                    power_menu_label(action), 18, height=36, pos_hint={"center_y": 0.5}
                )
            )
            btn.add_widget(inner)
            btn.bind(
                pos=lambda b, _v, i=inner: setattr(i, "pos", b.pos),
                size=lambda b, _v, i=inner: setattr(i, "size", b.size),
            )
            btn.bind(on_release=lambda _b, a=action: on_choose(a))
            self.buttons[action] = btn
            self.add_widget(btn)

    def _sync(self, *_args):
        self._rect.pos, self._rect.size = self.pos, self.size


class BlockScreen(Screen):
    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="block", **kw)
        self.app = app
        self.bg = Background(rgba=theme.current.block_background)
        self.layer = FloatLayout()
        anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        box = BoxLayout(
            orientation="vertical",
            spacing=dp(14),
            size_hint=(None, None),
            width=dp(560),
            height=dp(460),
        )
        self.title = label(_("Time is up"), 40, bold=True, halign="center")
        self.subtitle = label("", 18, MUTED, halign="center")
        self.code_in = DigitInput(
            hint_text=_("Unlock code"), font_size=dp(30), height=dp(64), halign="center"
        )
        self.code_in.bind(
            text=self._on_text, on_text_validate=lambda *_args: self._submit()
        )
        self.message = label("", 16, DANGER, halign="center")
        self.timer = label("", 56, DANGER, bold=True, halign="center", height=80)
        self.timer_action = label("", 20, DANGER, halign="center", height=30)
        # Why the standby, shutdown, ... did not work.
        self.action_error = label("", 15, DANGER, halign="center")
        for w in (
            self.title,
            self.subtitle,
            self.code_in,
            self.message,
            self.timer,
            self.timer_action,
            self.action_error,
        ):
            box.add_widget(w)
        anchor.add_widget(box)
        self.layer.add_widget(anchor)

        # Power button at the bottom left; it opens the power menu.
        self.power_btn = Button(
            background_normal="",
            background_color=theme.current.surface,
            size_hint=(None, None),
            size=(dp(56), dp(56)),
            pos_hint={"x": 0.02, "y": 0.03},
        )
        self.power_icon = Icon(kind="power", color=theme.text())
        self.power_btn.add_widget(self.power_icon)
        self.power_btn.bind(pos=self._place_power_icon, size=self._place_power_icon)
        self.power_btn.bind(on_release=lambda *_args: self.toggle_menu())
        self.layer.add_widget(self.power_btn)
        self.menu = PowerMenu(self._choose)
        self.menu.bind(size=self._place_menu)
        self.power_btn.bind(pos=self._place_menu)

        self.bg.add_widget(self.layer)
        self.add_widget(self.bg)

    def _place_power_icon(self, *_args):
        pad = dp(12)
        self.power_icon.pos = (self.power_btn.x + pad, self.power_btn.y + pad)
        self.power_icon.size = (
            self.power_btn.width - 2 * pad,
            self.power_btn.height - 2 * pad,
        )

    def _place_menu(self, *_args):
        self.menu.pos = (self.power_btn.x, self.power_btn.top + dp(8))

    @property
    def menu_open(self) -> bool:
        return self.menu.parent is not None

    def toggle_menu(self):
        if self.menu_open:
            self.close_menu()
        else:
            self.layer.add_widget(self.menu)
            self._place_menu()

    def close_menu(self):
        if self.menu_open:
            self.layer.remove_widget(self.menu)
            self.code_in.focus = True

    def on_touch_down(self, touch):
        # A click next to the open menu closes it.
        if (
            self.menu_open
            and not self.menu.collide_point(*touch.pos)
            and not self.power_btn.collide_point(*touch.pos)
        ):
            self.close_menu()
            return True
        return super().on_touch_down(touch)

    def _choose(self, action):
        self.close_menu()
        self.app.run_system_action(action)

    def on_pre_enter(self, *_args):
        s = self.app.settings
        self.subtitle.text = _(
            "{laptop}\nAsk a parent for the unlock code from the authenticator app."
        ).format(laptop=s.laptop_name)
        self.code_in.text = ""
        self.message.text = ""
        self.action_error.text = ""
        self.close_menu()

    def on_enter(self, *_args):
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
            "format": _("Please enter all 6 digits."),
            "invalid": _("Wrong code."),
            "wait": _("Wait a moment, then enter the code again."),
        }.get(res.kind, "")
        self.app.after_code(res)
        self.code_in.focus = True

    def focus_code(self):
        """Typing goes into the code field (unless the power menu is open)."""
        if not self.menu_open and not self.code_in.focus:
            self.code_in.focus = True

    def update(self):
        ctrl = self.app.ctrl
        action = self.app.settings.block_action
        if Window.focus:
            self.focus_code()
        if ctrl.timer_visible and action != "none":
            seconds = int(ctrl.grace_left + 0.999)
            self.timer.text = f"{seconds}"
            noun = block_action_noun(action)
            if seconds == 1:
                text = _("second until {action}").format(action=noun)
            else:
                text = _("seconds until {action}").format(action=noun)
            self.timer_action.text = text
            self.bg.set_color(theme.current.alarm_background)
        else:
            self.timer.text = ""
            self.timer_action.text = ""
            self.bg.set_color(theme.current.block_background)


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
        self.code_in = DigitInput(hint_text=_("Parent code (settings or more time)"))
        self.code_in.bind(text=self._on_text)
        self.message = label("", 15, DANGER)
        g.add_widget(self.title)
        g.add_widget(self.remaining)
        g.add_widget(self.info)
        g.add_widget(self.code_in)
        g.add_widget(self.message)
        g.add_widget(
            row(button(_("Minimize"), Window.minimize, color=MUTED, width=200))
        )
        root.add_widget(scrolling(g))
        self.add_widget(root)

    def on_pre_enter(self, *_args):
        self.code_in.text = ""
        self.message.text = ""

    def _on_text(self, _w, text):
        if len(text) == 6:
            Clock.schedule_once(lambda _dt: self._submit(), 0)

    def _submit(self):
        res = self.app.ctrl.submit_code(self.code_in.text)
        self.code_in.text = ""
        self.message.text = {
            "invalid": _("Wrong code."),
            "wait": _("Wait a moment, then enter the code again."),
            "unlock": _("Time updated."),
        }.get(res.kind, "")
        self.app.after_code(res)

    def update(self):
        ctrl, s = self.app.ctrl, self.app.settings
        if ctrl.state == PAUSED:
            self.title.text = _("{laptop} - blocking is paused").format(
                laptop=s.laptop_name
            )
            if s.pause_until > 0:
                left = s.pause_until - time.time()
                self.remaining.text = _("Pause ends in {duration}").format(
                    duration=fmt_duration(left)
                )
            else:
                self.remaining.text = _("Paused")
        else:
            self.title.text = _("{laptop} - time left").format(laptop=s.laptop_name)
            self.remaining.text = fmt_duration(ctrl.remaining)
        sess = ctrl.active_session
        session = ""
        if sess:
            session = _("Session: {name} ({minutes} min)").format(
                name=sess.name, minutes=sess.minutes
            )
        then = _("When the time is up: {action} after {seconds} s.").format(
            action=block_action_label(s.block_action), seconds=s.grace_seconds
        )
        self.info.text = f"{session}\n{then}"


class SettingsScreen(Screen):
    def __init__(self, app: TimeKeeperApp, **kw):
        super().__init__(name="settings", **kw)
        self.app = app
        self.recorder = audio.Recorder()
        self._rec_event = None
        # "Add a message" choices; they stay when the screen is rebuilt, e.g.
        # after a recording, so several messages are easy to add.
        self.voice_trigger = "before"
        self.voice_minutes = "5"
        root = Background()
        self.grid = form_grid()
        self.scroll = scrolling(self.grid)
        root.add_widget(self.scroll)
        self.add_widget(root)

    def scroll_y(self) -> float:
        return self.scroll.scroll_y

    def set_scroll_y(self, value: float):
        # After the new layout is measured.
        Clock.schedule_once(lambda _dt: setattr(self.scroll, "scroll_y", value), 0.1)

    def on_pre_enter(self, *_args):
        self.build()

    def on_leave(self, *_args):
        if self.recorder.recording:
            self.recorder.stop()

    # ------------------------------------------------------------ layout
    def build(self):
        s = self.app.settings
        g = self.grid
        g.clear_widgets()
        g.add_widget(
            row(
                label(_("Settings"), 28, bold=True),
                button(_("Close settings"), self.close, color=MUTED, width=180),
                height=52,
            )
        )
        self.undo_status = label("", 15, OK)
        undo = self.app.undo
        if undo:
            g.add_widget(
                row(
                    label(_("Undo {change}?").format(change=undo.label), 15),
                    button(_("Undo"), self._undo, color=ACCENT, width=140),
                    height=44,
                )
            )
        g.add_widget(self.undo_status)
        if legacy_file():
            g.add_widget(
                label(
                    _(
                        "The settings of an earlier version of the app were found. "
                        "Restore them instead of the current ones?"
                    ),
                    15,
                    ACCENT,
                )
            )
            g.add_widget(
                row(
                    button(
                        _("Restore them"), self._restore_legacy, color=OK, width=200
                    ),
                    button(
                        _("Keep the current ones"),
                        self._keep_current,
                        color=MUTED,
                        width=260,
                    ),
                    height=44,
                )
            )

        # --- general
        g.add_widget(label(_("General"), 20, ACCENT, bold=True))
        g.add_widget(label(_("Laptop name (shown in the authenticator app)"), 15))
        self.laptop_in = PatternInput(
            text=s.laptop_name, allowed=r"[A-Za-z0-9._@-]", max_len=LAPTOP_NAME_MAX
        )
        g.add_widget(self.laptop_in)
        lo, hi = LIMITS["unlock_minutes"]
        g.add_widget(
            label(
                _("Default unlock time for new sessions, minutes ({min}-{max})").format(
                    min=lo, max=hi
                ),
                15,
            )
        )
        self.default_min_in = DigitInput(text=str(s.default_unlock_minutes), max_len=4)
        g.add_widget(self.default_min_in)

        g.add_widget(label(_("Colours"), 15))
        colours = GridLayout(cols=3, spacing=dp(6), size_hint_y=None, height=dp(42))
        for appearance in theme.APPEARANCES:
            tb = toggle(
                theme.appearance_label(appearance),
                "appearance",
                "down" if s.appearance == appearance else "normal",
            )
            tb.bind(on_release=lambda _b, a=appearance: self.app.set_appearance(a))
            colours.add_widget(tb)
        g.add_widget(colours)

        g.add_widget(label(_("Language"), 15))
        languages = GridLayout(cols=3, spacing=dp(6), size_hint_y=None, height=dp(90))
        # Language names stay in their own language, so anyone finds theirs.
        names = {"system": _("Like the system"), **i18n.LANGUAGES}
        for code, name in names.items():
            tb = toggle(name, "language", "down" if s.language == code else "normal")
            tb.bind(on_release=lambda _b, c=code: self.app.set_language(c))
            languages.add_widget(tb)
        g.add_widget(languages)

        # --- blocking
        g.add_widget(label(_("When the time is up"), 20, ACCENT, bold=True))
        self.maximize_cb = checkbox(
            active=s.maximize_foreground, size_hint_x=None, width=dp(40)
        )
        g.add_widget(
            row(
                self.maximize_cb,
                label(_("Maximize the app and keep it in the foreground"), 15),
            )
        )
        g.add_widget(label(_("Then, after the grace period:"), 15))
        self.action_buttons = {}
        action_row = GridLayout(
            cols=3, spacing=dp(6), size_hint_y=None, height=dp(42 * 2 + 6)
        )
        for action in BLOCK_ACTIONS:
            tb = toggle(
                block_action_label(action),
                "block_action",
                "down" if s.block_action == action else "normal",
            )
            self.action_buttons[action] = tb
            action_row.add_widget(tb)
        g.add_widget(action_row)
        lo, hi = LIMITS["grace_seconds"]
        g.add_widget(
            label(
                _("Seconds until then (time to enter a new code, {min}-{max})").format(
                    min=lo, max=hi
                ),
                15,
            )
        )
        self.grace_in = DigitInput(text=str(s.grace_seconds), max_len=3)
        g.add_widget(self.grace_in)
        g.add_widget(
            label(
                _(
                    "Show the countdown timer for the last X seconds "
                    "(at most the value above)"
                ),
                15,
            )
        )
        self.timer_in = DigitInput(text=str(s.timer_seconds), max_len=3)
        g.add_widget(self.timer_in)

        # --- pause
        g.add_widget(label(_("Pause"), 20, ACCENT, bold=True))
        self.pause_cb = checkbox(active=s.is_paused(), size_hint_x=None, width=dp(40))
        g.add_widget(
            row(
                self.pause_cb,
                label(
                    _("Pause blocking (the computer is never blocked while paused)"),
                    15,
                ),
            )
        )
        lo, hi = LIMITS["pause_minutes"]
        g.add_widget(
            label(
                _("Pause for X minutes (0 = until switched off, max {max})").format(
                    max=hi
                ),
                15,
            )
        )
        left = 0
        if s.is_paused() and s.pause_until > 0:
            left = max(1, int((s.pause_until - time.time()) / 60 + 0.5))
        self.pause_min_in = DigitInput(text=str(left), max_len=4)
        g.add_widget(self.pause_min_in)

        self.error = label("", 15, DANGER)
        g.add_widget(self.error)
        g.add_widget(row(button(_("Save settings"), self._save, color=OK), height=48))

        # --- sessions
        g.add_widget(label(_("Sessions (authenticator codes)"), 20, ACCENT, bold=True))
        g.add_widget(
            label(
                _(
                    "Every session has its own unlock code. One settings code opens "
                    "the settings for all sessions. Changes here are saved "
                    "immediately."
                ),
                14,
                MUTED,
            )
        )
        g.add_widget(
            row(
                label(_("Settings code (all sessions)"), 16),
                button(
                    _("Configure authenticator"),
                    self.app.show_settings_code,
                    color=MUTED,
                    width=230,
                ),
            )
        )
        for sess in s.sessions:
            g.add_widget(
                row(
                    label(
                        _("{name} - {minutes} min").format(
                            name=sess.name, minutes=sess.minutes
                        ),
                        16,
                    ),
                    button(
                        _("Configure authenticator"),
                        lambda x=sess: self.app.show_session_codes(x),
                        color=MUTED,
                        width=230,
                    ),
                    button(_("Unlock now"), lambda x=sess: self._start(x), width=130),
                    button(
                        _("Remove"),
                        lambda x=sess: self._remove_session(x),
                        color=DANGER,
                        width=110,
                    ),
                )
            )
        g.add_widget(
            row(
                button(
                    _("Register a new session"), self.app.show_register_add, width=280
                )
            )
        )

        # --- voice messages
        g.add_widget(label(_("Voice messages"), 20, ACCENT, bold=True))
        for msg in s.voice_messages:
            g.add_widget(
                row(
                    label(msg.describe(), 16),
                    button(_("Play"), lambda m=msg: audio.play(m.path), width=90),
                    button(
                        _("Remove"),
                        lambda m=msg: self._remove_voice(m),
                        color=DANGER,
                        width=110,
                    ),
                )
            )
        self.voice_on_start_cb = checkbox(
            active=s.voice_on_start, size_hint_x=None, width=dp(40)
        )
        self.voice_on_start_cb.bind(
            active=lambda _cb, on: self.app.set_voice_on_start(on)
        )
        g.add_widget(
            row(
                self.voice_on_start_cb,
                label(
                    _(
                        'Also play the messages for "When the lock becomes active" '
                        "when the app starts, for example after a restart"
                    ),
                    15,
                ),
            )
        )
        available, reason = audio.recording_available()
        g.add_widget(label(_("Add a message:"), 15))
        before = self.voice_trigger == "before"
        self.trig_before = toggle(
            _("X minutes before the lock"),
            "voice_trigger",
            "down" if before else "normal",
        )
        self.trig_block = toggle(
            _("When the lock becomes active"),
            "voice_trigger",
            "normal" if before else "down",
        )
        self.trig_before.bind(state=self._remember_voice_trigger)
        g.add_widget(row(self.trig_before, self.trig_block, height=44, spacing=6))
        lo, hi = LIMITS["voice_minutes_before"]
        self.voice_min_in = DigitInput(
            text=self.voice_minutes,
            max_len=4,
            hint_text=_("Minutes before ({min}-{max})").format(min=lo, max=hi),
        )
        self.voice_min_in.bind(
            text=lambda _w, text: setattr(self, "voice_minutes", text)
        )
        self.record_btn = button(
            _("Record"), self._toggle_record, color=DANGER, width=160
        )
        self.record_btn.disabled = not available
        g.add_widget(row(self.voice_min_in, self.record_btn))
        self.voice_status = label(
            "" if available else reason, 14, MUTED if available else DANGER
        )
        g.add_widget(self.voice_status)

        # --- other computers
        g.add_widget(label(_("Other computers"), 20, ACCENT, bold=True))
        g.add_widget(
            label(
                _(
                    "Use the same sessions, codes and options on another computer: "
                    "export the settings, copy the file to the other computer (for "
                    "example with a USB stick) and import it there. The file is "
                    "encrypted with a password. The laptop name and the pause stay "
                    "separate on each computer. Export again after changes."
                ),
                14,
                MUTED,
            )
        )
        self.export_pw = password_input(
            _("Password (at least {count} characters)").format(
                count=transfer.PASSWORD_MIN
            )
        )
        self.export_pw2 = password_input(_("Repeat the password"))
        g.add_widget(row(self.export_pw, self.export_pw2))
        self.export_btn = button(
            _("Export to the Downloads folder"), self._export, width=320
        )
        g.add_widget(row(self.export_btn))
        self.export_status = label("", 14, MUTED)
        g.add_widget(self.export_status)
        # Export only with a usable password, entered twice the same.
        self.export_pw.bind(text=self._check_export_password)
        self.export_pw2.bind(text=self._check_export_password)
        self._check_export_password()
        g.add_widget(label(_("Import settings from another computer:"), 15))
        self.import_form = ImportForm(self._imported)
        self.import_form.add_to(g)

        # --- updates
        g.add_widget(label(_("Updates"), 20, ACCENT, bold=True))
        g.add_widget(label(_("Version {version}").format(version=__version__), 15))
        if updates.available():
            g.add_widget(
                label(
                    _(
                        "The app installs updates when it starts. "
                        "You can also check now."
                    ),
                    14,
                    MUTED,
                )
            )
            self.update_btn = button(
                _("Check for updates"), self._check_updates, width=240
            )
            self.restart_btn = button(
                _("Restart with the new version"),
                self.app.restart,
                color=OK,
                width=300,
            )
            self.auto_update_cb = checkbox(
                active=s.auto_update, size_hint_x=None, width=dp(40)
            )
            self.auto_update_cb.bind(
                active=lambda _cb, on: self.app.set_auto_update(on)
            )
            g.add_widget(
                row(
                    self.auto_update_cb,
                    label(
                        _(
                            "Install new versions automatically (looks every "
                            "hour, not over mobile data)"
                        ),
                        15,
                    ),
                )
            )
            g.add_widget(row(self.update_btn, self.restart_btn))
            self.update_status = label("", 14, MUTED)
            g.add_widget(self.update_status)
            self.show_update_state()
        else:
            g.add_widget(
                label(
                    _("New versions are on the website: {url}").format(url=WEBSITE),
                    14,
                    MUTED,
                )
            )

        g.add_widget(label(_("Application"), 20, ACCENT, bold=True))
        g.add_widget(
            row(
                button(_("Block now"), self._block_now, color=DANGER, width=200),
                button(
                    _("Quit app (until next login)"),
                    self.app.stop,
                    color=MUTED,
                    width=300,
                ),
            )
        )

        g.add_widget(label(_("Report a problem"), 20, ACCENT, bold=True))
        g.add_widget(
            label(
                _(
                    "Save the debug report, then attach it to a new issue on GitHub. "
                    "It contains the log and what the app knows about this computer, "
                    "but no authenticator keys."
                ),
                14,
                MUTED,
            )
        )
        g.add_widget(
            row(
                button(_("Save debug report"), self._save_report, width=220),
                button(
                    _("Report a problem"),
                    lambda *_args: open_url(ISSUES),
                    color=MUTED,
                    width=200,
                ),
                button(
                    _("Visit website"),
                    lambda *_args: open_url(WEBSITE),
                    color=MUTED,
                    width=180,
                ),
            )
        )
        self.report_status = label("", 14, MUTED)
        g.add_widget(self.report_status)

        # Reset: a second click confirms.
        g.add_widget(label(_("Reset"), 20, ACCENT, bold=True))
        self.reset_box = BoxLayout(
            orientation="vertical", spacing=dp(8), size_hint_y=None
        )
        self.reset_box.bind(minimum_height=self.reset_box.setter("height"))
        g.add_widget(self.reset_box)
        self._show_reset_button()

    # ------------------------------------------------------------ report
    def _save_report(self, *_args):
        try:
            path = diagnostics.save_report(
                transfer.downloads_dir(), self.app.settings, load_state()
            )
        except OSError as exc:
            log.warning("Could not save the debug report: %s", exc)
            self.report_status.text = _("Could not save the report: {problem}").format(
                problem=exc
            )
            return
        log.info("Debug report saved: %s", path)
        self.report_status.text = _("Saved: {path}").format(path=path)

    # ------------------------------------------------------------ reset
    def _show_reset_button(self):
        box = self.reset_box
        box.clear_widgets()
        box.add_widget(
            label(
                _(
                    "Delete all settings of the app on this computer and start "
                    "again with the first setup."
                ),
                14,
                MUTED,
            )
        )
        box.add_widget(
            row(button(_("Reset app..."), self._ask_reset, color=DANGER, width=200))
        )

    def _ask_reset(self):
        box = self.reset_box
        box.clear_widgets()
        box.add_widget(
            label(
                _(
                    "Really reset? This deletes all sessions, the settings code, the "
                    "voice messages and the remaining time. The authenticator "
                    "entries on the phone stop working. This can't be undone."
                ),
                16,
                DANGER,
            )
        )
        box.add_widget(
            row(
                button(_("Cancel"), self._show_reset_button, color=MUTED, width=160),
                button(_("Reset now"), self.app.reset, color=DANGER, width=200),
            )
        )

    # ------------------------------------------------------------ actions
    def close(self):
        if self.recorder.recording:
            self._toggle_record()
        self._forget_undo()
        self.app.ctrl.close_settings()
        self.app.show_state()

    def _restore_legacy(self):
        legacy, s = legacy_file(), self.app.settings
        if legacy is None:
            return
        try:
            old = read_legacy(legacy)
        except ValidationError as exc:
            self.undo_status.color, self.undo_status.text = text_color(DANGER), str(exc)
            return
        self.app.undo.push(_("restoring the earlier settings"), s)
        for field in Settings.model_fields:
            setattr(s, field, getattr(old, field))
        save_settings(s)
        legacy_done(legacy)
        self.app.ctrl.settings_saved()
        self.build()
        self.undo_status.color, self.undo_status.text = (
            text_color(OK),
            _("Earlier settings restored."),
        )

    def _keep_current(self):
        legacy = legacy_file()
        if legacy is not None:
            legacy_done(legacy)  # the file stays, as config.json.imported
        self.build()

    def _forget_undo(self):
        """Undo is possible until the settings are closed."""
        undo = self.app.undo
        undo.clear()
        audio.delete_unused({m.file for m in self.app.settings.voice_messages})

    def _undo(self):
        app, s = self.app, self.app.settings
        what = app.undo.undo(s)
        if what is None:
            return
        save_settings(s)
        app.ctrl.settings_saved()
        if not s.registered:
            # Back to the very first start, as before the import / registration.
            self._forget_undo()
            app.ctrl.close_settings()
            app.show_state()
            return
        self.build()
        self.undo_status.text = _("Undone: {change}.").format(change=what)

    def _save(self):
        s = self.app.settings
        try:
            pause_min = check(PauseMinutes, self.pause_min_in.text, _("Pause minutes"))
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
            self.error.color = text_color(DANGER)
            self.error.text = str(exc)
            return
        if any(getattr(new, key) != getattr(s, key) for key in form):
            self.app.undo.push(_("the changed options"), s)
        # Copy the validated values into the live object (sessions stay shared).
        for key in form:
            setattr(s, key, getattr(new, key))
        save_settings(s)
        self.app.ctrl.settings_saved()
        self.build()
        self.error.color = text_color(OK)
        self.error.text = _("Saved.")

    def _check_updates(self):
        self.app.check_for_updates()
        self.show_update_state()

    def show_update_state(self):
        app = self.app
        if not hasattr(self, "update_status"):
            return
        self.update_btn.disabled = app.updating
        result = app.update_result
        self.restart_btn.disabled = not (result and result.updated)
        if app.updating:
            self.update_status.text = _("Checking for updates...")
        elif result:
            self.update_status.text = result.message

    def _check_export_password(self, *_args):
        problem = transfer.password_problem(self.export_pw.text, self.export_pw2.text)
        self.export_btn.disabled = problem is not None
        st = self.export_status
        if problem and not self.export_pw.text and not self.export_pw2.text:
            problem = _("Enter a password twice to export.")
        st.color, st.text = text_color(MUTED), problem or _("Ready to export.")
        return problem

    def _export(self):
        st = self.export_status
        problem = self._check_export_password()
        if problem:
            st.color, st.text = text_color(DANGER), problem
            return
        try:
            path = transfer.export_settings(self.app.settings, self.export_pw.text)
        except ValidationError as exc:
            st.color, st.text = text_color(DANGER), str(exc)
            return
        except OSError as exc:
            st.color, st.text = (
                text_color(DANGER),
                _("Cannot write the file: {problem}.").format(problem=exc.strerror),
            )
            return
        self.export_pw.text = self.export_pw2.text = ""  # updates the hint...
        saved = _("Saved: {path}").format(path=path)
        st.color, st.text = text_color(OK), saved  # ...so this comes after
        self.import_form.refresh()

    def _imported(self, imported: transfer.Imported):
        s = self.app.settings
        self.app.undo.push(_("the import of the settings"), s)
        try:
            transfer.apply_import(s, imported)
            save_settings(s)
        except ValidationError as exc:
            self.app.undo.undo(s)
            self.import_form.status.text = str(exc)
            return
        self.app.ctrl.settings_saved()
        self.build()
        n = len(s.sessions)
        self.import_form.status.color = text_color(OK)
        if n == 1:
            text = _(
                "Imported: {sessions} session, the settings code and "
                "{voices} voice message(s)."
            )
        else:
            text = _(
                "Imported: {sessions} sessions, the settings code and "
                "{voices} voice message(s)."
            )
        self.import_form.status.text = text.format(
            sessions=n, voices=len(s.voice_messages)
        )

    def _start(self, sess: Session):
        self.app.ctrl.unlock(sess)
        self.close()

    def _remove_session(self, sess: Session):
        s = self.app.settings
        if len(s.sessions) <= 1:
            self.error.color = text_color(DANGER)
            self.error.text = _("At least one session is required.")
            return
        self.app.undo.push(_("removing the session '{name}'").format(name=sess.name), s)
        s.sessions.remove(sess)
        save_settings(s)
        self.build()

    def _remove_voice(self, msg: VoiceMessage):
        s = self.app.settings
        self.app.undo.push(
            _("removing the voice message '{message}'").format(message=msg.describe()),
            s,
        )
        s.voice_messages.remove(msg)
        save_settings(s)  # the recording is deleted when the settings close
        self.build()

    def _block_now(self):
        self.app.ctrl.block_now()
        self.close()

    def _remember_voice_trigger(self, _w, state):
        self.voice_trigger = "before" if state == "down" else "on_block"

    def _toggle_record(self):
        if not self.recorder.recording:
            trigger = "before" if self.trig_before.state == "down" else "on_block"
            if trigger == "before":
                try:
                    check(VoiceMinutes, self.voice_min_in.text, _("Minutes before"))
                except ValidationError as exc:
                    self.voice_status.color, self.voice_status.text = (
                        text_color(DANGER),
                        str(exc),
                    )
                    return
            try:
                self.recorder.start()
            except Exception as exc:  # noqa: BLE001
                self.voice_status.color = text_color(DANGER)
                self.voice_status.text = _("Cannot record: {problem}").format(
                    problem=exc
                )
                return
            self.record_btn.text = _("Stop")
            self._rec_event = Clock.schedule_interval(self._rec_tick, 0.25)
            return
        self._rec_event and self._rec_event.cancel()
        name = self.recorder.stop()
        self.record_btn.text = _("Record")
        if not name:
            self.voice_status.color, self.voice_status.text = (
                DANGER,
                _("Recording too short."),
            )
            return
        trigger = "before" if self.trig_before.state == "down" else "on_block"
        try:
            minutes = check(
                VoiceMinutes, self.voice_min_in.text or "5", _("Minutes before")
            )
            msg = VoiceMessage(trigger=trigger, file=name, minutes_before=minutes)
        except ValueError as exc:  # also pydantic's ValidationError
            audio.delete(name)
            self.voice_status.color, self.voice_status.text = (
                text_color(DANGER),
                str(exc),
            )
            return
        self.app.undo.push(_("the new voice message"), self.app.settings)
        self.app.settings.voice_messages.append(msg)
        save_settings(self.app.settings)
        self.build()

    def _rec_tick(self, _dt):
        secs = self.recorder.seconds
        self.voice_status.color = text_color(DANGER)
        self.voice_status.text = _("Recording... {seconds} s (max {max} s)").format(
            seconds=f"{secs:.0f}", max=audio.MAX_SECONDS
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
        self.sleepwatch = SleepWatch()
        # monotonic time by which an accepted standby must have happened
        self._standby_due: float | None = None
        self._standby_retry = False
        self._focus_asked = 0.0
        self.tray = None
        self._shown = False
        self._autostart_configured: bool | None = None
        self.updating = False
        self.update_result: updates.Result | None = None
        self._update_failures = 0
        self.restart_pending = False
        self.undo = UndoStack()
        self._notice_label = None
        self._notice_bg_color = None
        self._notice_shown: dict[str, float] = {}
        ExceptionManager.add_handler(KeepRunning())

    # ---- kivy ----------------------------------------------------------
    def build(self):
        Window.size = WINDOW_SIZE
        i18n.use(self.settings.language)
        theme.use(self.settings.appearance)
        Window.clearcolor = theme.current.background
        Window.bind(on_request_close=self._on_request_close)
        Window.bind(focus=self._on_window_focus)
        Window.bind(on_minimize=self._on_minimize)
        self.sm = ScreenManager(transition=NoTransition())
        self._make_screens()
        return self.sm

    def _make_screens(self):
        self.register = RegisterScreen(self)
        self.block = BlockScreen(self)
        self.status = StatusScreen(self)
        self.settings_screen = SettingsScreen(self)
        for scr in (self.register, self.block, self.status, self.settings_screen):
            self.sm.add_widget(scr)

    def on_start(self):
        self._sync_autostart()
        self.ctrl.start(load_state())
        self._start_tray()
        self.show_state()
        Clock.schedule_interval(self._tick, 0.25)
        watchdog.heartbeat()
        Clock.schedule_interval(
            lambda _dt: watchdog.heartbeat(), watchdog.HEARTBEAT_SECONDS
        )
        if updates.available() and self.settings.auto_update:
            self.check_for_updates(automatic=True)

    # ---- updates (Flatpak) ----------------------------------------------
    def check_for_updates(self, automatic: bool = False):
        """Install an update. Automatic checks wait for an internet connection
        without mobile data, try again after a failure, and look again later."""
        if self.updating:
            return
        self.updating = True
        Clock.unschedule(self._automatic_update)
        self.settings_screen.show_update_state()

        def work():
            if automatic:
                reason = updates.network().wait_reason()
                if reason:
                    Clock.schedule_once(lambda _dt: self._update_waits(reason))
                    return
            result = updates.update()
            Clock.schedule_once(lambda _dt: self._update_done(result, automatic))

        threading.Thread(target=work, daemon=True).start()

    def _automatic_update(self, *_args):
        if self.settings.auto_update:
            self.check_for_updates(automatic=True)

    def set_voice_on_start(self, on: bool):
        """Saved at once."""
        if on == self.settings.voice_on_start:
            return
        self.settings.voice_on_start = on
        save_settings(self.settings)
        log.info("Voice messages at start: %s", "on" if on else "off")

    def set_auto_update(self, on: bool):
        """Saved at once; switching it on looks for an update right away."""
        if on == self.settings.auto_update:
            return
        self.settings.auto_update = on
        save_settings(self.settings)
        log.info("Automatic updates: %s", "on" if on else "off")
        Clock.unschedule(self._automatic_update)
        if on:
            Clock.schedule_once(self._automatic_update, 1)

    def _update_waits(self, reason: str):
        self.updating = False
        if self.update_result is None or self.update_result.message != reason:
            log.info("Update check: %s", reason)
        self.update_result = updates.Result(False, reason)
        Clock.schedule_once(self._automatic_update, UPDATE_NETWORK_POLL_SECONDS)
        self.settings_screen.show_update_state()

    def _update_done(self, result: updates.Result, automatic: bool):
        self.updating = False
        self.update_result = result
        log.info("Update check: %s", result.message)
        if result.updated:
            self._update_failures = 0
            if automatic:
                # Restart when nobody is setting up the app (see _tick).
                self.restart_pending = True
        elif result.failed:
            delay = UPDATE_RETRY_SECONDS[
                min(self._update_failures, len(UPDATE_RETRY_SECONDS) - 1)
            ]
            self._update_failures += 1
            log.info("Trying the update again in %s s", delay)
            Clock.schedule_once(self._automatic_update, delay)
        else:
            self._update_failures = 0
            Clock.schedule_once(self._automatic_update, UPDATE_AGAIN_SECONDS)
        self.settings_screen.show_update_state()

    # ---- colours ---------------------------------------------------------
    def set_appearance(self, appearance: str):
        """Light, dark or like the system: saved at once and shown at once."""
        if appearance == self.settings.appearance:
            return
        self.settings.appearance = appearance
        save_settings(self.settings)
        self.apply_theme()

    def set_language(self, language: str):
        """Saved at once; the screens are made again in the new language."""
        if language == self.settings.language:
            return
        self.settings.language = language
        save_settings(self.settings)
        i18n.use(language)
        self.apply_theme()

    def apply_theme(self):
        """Use the colours of the setting: the screens are made again."""
        theme.use(self.settings.appearance)
        Window.clearcolor = theme.current.background
        current = self.sm.current
        settings_scroll = self.settings_screen.scroll_y()
        self.sm.clear_widgets()
        self._make_screens()
        if self.ctrl.settings_open:
            self.settings_screen.build()
            self.sm.current = "settings"
            self.settings_screen.set_scroll_y(settings_scroll)
        else:
            self.sm.current = current
            self.show_state()

    def safe_to_restart(self) -> bool:
        """True unless a parent is setting up the app or using the settings:
        a restart would lose what they entered (e.g. QR codes already scanned)."""
        return (
            self.ctrl.state != SETUP
            and not self.ctrl.settings_open
            and self.sm.current in ("block", "status")
        )

    def reset(self):
        """Delete all settings and go back to the first setup (no restart)."""
        if self.settings_screen.recorder.recording:
            self.settings_screen.recorder.stop()
        fresh, s = reset_all(), self.settings
        for field in Settings.model_fields:
            setattr(s, field, getattr(fresh, field))
        self.undo.clear()
        ctrl = self.ctrl
        ctrl.remaining, ctrl.active_session, ctrl.wait_left = 0.0, None, 0.0
        ctrl.settings_saved()  # not registered any more: SETUP
        ctrl.close_settings()
        self.show_state()

    def restart(self):
        """Run the newest installed version instead of this one."""
        self.ctrl.persist_state()  # the new version continues the time
        if updates.restart_latest():
            self.stop()

    def open_settings(self, *_args):  # disable Kivy's F1 settings panel
        return False

    def _on_request_close(self, *_args, **_kw):
        # Not set up on this account (perhaps opened by accident): nothing to
        # protect, so closing the window quits (and it does not autostart).
        if self.ctrl.state == SETUP and not self.settings.registered:
            log.info("Closed before the setup: quitting")
            self.stop()
            return True
        # Otherwise the window cannot be closed; quitting is only possible from
        # the settings.
        if self.ctrl.settings_open:
            # Leave the settings like "Close settings" does (unsaved changes are
            # dropped), so a minimized window never hides open settings.
            self.settings_screen.close()
        if self.ctrl.state in (UNLOCKED, PAUSED):
            self._shown = False
            self._apply_window(force=True)
        return True

    # ---- tray -------------------------------------------------------------
    def _start_tray(self):
        def work():
            found = tray.start(self._open_from_tray)
            Clock.schedule_once(lambda _dt: self._tray_ready(found))

        threading.Thread(target=work, daemon=True, name="tray-start").start()

    def _tray_ready(self, found):
        self.tray = found

    @mainthread
    def _open_from_tray(self):
        log.info("Opened from the tray")
        self._shown = True
        if self.ctrl.state in (UNLOCKED, PAUSED) and not self.ctrl.settings_open:
            self.sm.current = "status"
        self._apply_window(force=True)

    def _on_minimize(self, *_args):
        # Minimizing the opened window puts it back into the tray.
        if self.tray is not None and self._mode() == "normal" and self._shown:
            self._shown = False
            Clock.schedule_once(lambda _dt: self._apply_window(force=True))

    # ---- controller listener --------------------------------------------
    def on_state_changed(self, state):
        self._shown = False
        if not self.ctrl.settings_open:
            self.show_state()

    def on_block_action(self, action):
        self.run_system_action(action, retry=True)

    def run_system_action(self, action, retry: bool = False):
        """Lock, standby, ... in the background, one at a time. With retry, a
        failed action is tried again soon instead of after the next countdown
        (something may hold the computer awake for a moment)."""
        if self._action_running:
            return

        def work():
            ok = False
            try:
                ok = system_actions.perform(action)
            finally:
                self._action_running = False
                if not ok:
                    self._action_failed(action, retry, system_actions.failure_reason())
                else:
                    self._action_done(action, retry)

        self._action_running = True
        threading.Thread(target=work, daemon=True).start()

    @mainthread
    def _action_failed(self, action, retry: bool, reason: str = ""):
        noun = block_action_noun(action)
        why = f"\n{reason}" if reason else ""
        if not retry or self.ctrl.state != BLOCKING:
            failed = _("The {action} did not work.").format(action=noun)
            self.block.action_error.text = f"{failed}{why}"
            return
        log.warning("%s failed; trying again in %s s", action, ACTION_RETRY_SECONDS)
        failed = _("The {action} did not work. Trying again in {seconds} s.").format(
            action=noun, seconds=ACTION_RETRY_SECONDS
        )
        self.block.action_error.text = f"{failed}{why}"
        Clock.schedule_once(
            lambda _dt: self._retry_action(action), ACTION_RETRY_SECONDS
        )

    @mainthread
    def _action_done(self, action, retry: bool):
        self.block.action_error.text = ""
        if action == "suspend":
            self._expect_standby(retry)

    def _expect_standby(self, retry: bool):
        if self.sleepwatch.supported and not system_actions.dry_run():
            self._standby_retry = retry
            self._standby_due = time.monotonic() + STANDBY_CHECK_SECONDS

    def _check_standby(self):
        """Called every tick: notice standby, and standby that did not come."""
        slept = self.sleepwatch.slept()
        if slept:
            log.info("The computer was in standby for %.0f s", slept)
            self._standby_due = None
            self.block.action_error.text = ""
            if self.ctrl.state == BLOCKING:
                # After waking up, the child has the whole grace period to get
                # a code: never straight back to standby.
                self.ctrl.grace_left = float(self.settings.grace_seconds)
        elif self._standby_due is not None and time.monotonic() > self._standby_due:
            self._standby_due = None
            log.warning(
                "Standby was accepted, but the computer did not go to standby "
                "within %s s",
                STANDBY_CHECK_SECONDS,
            )
            self._action_failed(
                "suspend",
                self._standby_retry,
                _("The system accepted the standby, but the computer stayed on."),
            )

    def _retry_action(self, action):
        ctrl = self.ctrl
        # Not when the parent unlocked or opened the settings meanwhile, and
        # not just before the countdown does it anyway.
        if ctrl.state != BLOCKING or ctrl.settings_open or ctrl.timer_visible:
            return
        if self.settings.block_action == action:
            self.block.action_error.text = ""
            # Like the countdown: after waking up, the child has the whole
            # grace period again.
            ctrl.grace_left = float(self.settings.grace_seconds)
            self.run_system_action(action, retry=True)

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

    def show_session_codes(self, session: Session):
        self.register.open_session_codes(session)
        self.sm.current = "register"

    def show_settings_code(self):
        self.register.open_settings_code()
        self.sm.current = "register"

    # ---- window handling ------------------------------------------------
    def _mode(self) -> str:
        if self.ctrl.settings_open or self.ctrl.state == SETUP:
            return "normal"
        if self.ctrl.state == BLOCKING:
            return "block_full" if self.settings.maximize_foreground else "block_window"
        # Unlocked: in the tray (or minimized), unless opened from the tray.
        return "normal" if self._shown else "hidden"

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
            self._grab_focus()
        else:
            Window.always_on_top = False
            Window.fullscreen = False
            Window.borderless = False
            Window.size = WINDOW_SIZE
            Window.restore()
            if mode == "hidden":
                # Minimized, not hidden: the app can always be reached from
                # its task bar entry, also where the tray icon is not shown.
                Window.minimize()
            else:
                Window.show()
                self._grab_focus()

    def _grab_focus(self):
        """Bring the window to the front and take the keyboard from other programs."""
        self._focus_asked = time.monotonic()
        Window.raise_window()
        focus.take_keyboard_focus(Window)
        if self.sm.current == "block":
            self.block.focus_code()

    def _on_window_focus(self, _window, focused):
        if focused and self.sm.current == "block":
            self.block.focus_code()

    def _sync_autostart(self):
        configured = self.settings.registered
        if configured != self._autostart_configured:
            self._autostart_configured = configured
            try:
                autostart.set_autostart(configured)
            except Exception:
                log.exception("Could not change the start at login")
                self._autostart_configured = None

    # ---- notices --------------------------------------------------------
    def notice(self, text: str, seconds: float = 10) -> None:
        """Show a short message at the bottom of the window, at most once per
        NOTICE_EVERY seconds for the same text."""
        now = time.monotonic()
        if now - self._notice_shown.get(text, -NOTICE_EVERY) < NOTICE_EVERY:
            return
        self._notice_shown[text] = now
        lbl = self._notice_label
        if lbl is None:
            lbl = label(text, 15, DANGER, halign="center")
            lbl.size_hint = (1, None)
            lbl.padding = (dp(12), dp(8))
            with lbl.canvas.before:
                self._notice_bg_color = Color(*theme.current.background)
                bg = Rectangle(pos=lbl.pos, size=lbl.size)
            lbl.bind(
                pos=lambda _w, v: setattr(bg, "pos", v),
                size=lambda _w, v: setattr(bg, "size", v),
            )
            self._notice_label = lbl
        lbl.text = text
        lbl.color = text_color(DANGER)
        self._notice_bg_color.rgba = theme.current.background
        if lbl.parent is None:
            Window.add_widget(lbl)
        Clock.unschedule(self._hide_notice)
        Clock.schedule_once(self._hide_notice, seconds)

    def _hide_notice(self, *_args) -> None:
        lbl = self._notice_label
        if lbl is not None and lbl.parent is not None:
            lbl.parent.remove_widget(lbl)

    @staticmethod
    def _safely(step, *args) -> None:
        """One step of the timer: when it fails, the next steps still run."""
        try:
            step(*args)
        except Exception:
            log.exception("Timer step %s failed", getattr(step, "__name__", step))

    def _tick(self, dt):
        self._safely(self._check_standby)
        self._safely(self._sync_autostart)
        self._safely(self.ctrl.tick, dt)
        if self.restart_pending and self.safe_to_restart():
            self.restart_pending = False
            self.restart()
        self._apply_window()
        if (
            self._last_mode in ("block_full", "block_window")
            and not Window.focus
            and time.monotonic() - self._focus_asked >= FOCUS_RETRY_SECONDS
        ):
            self._grab_focus()
        if self.sm.current == "block":
            self.block.update()
        elif self.sm.current == "status":
            self.status.update()
