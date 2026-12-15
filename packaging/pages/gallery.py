"""Screenshots of the app for the website's gallery (make gallery).

Runs the real app offscreen with demo settings (fixed codes, a demo laptop
name, no personal paths), clicks through its stages and writes

  website/static/gallery/<version>/<name>.png   one screenshot per stage
  website/data/gallery.json                     versions, newest first, with
                                                titles and captions in order

Not every release gets a gallery: run it when the app looks different, for
example after a big new feature. Earlier versions stay in the gallery; the
website shows the newest and links the earlier ones. A note says what is new:

  make gallery NOTE="Light and dark colours"

Run it with SDL_VIDEODRIVER=offscreen (the Makefile does this).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sys
import tempfile
import wave
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from child_time_keeper import __version__  # noqa: E402

GALLERY = ROOT / "website" / "static" / "gallery"
OUT = GALLERY / __version__
DATA = ROOT / "website" / "data" / "gallery.json"
WIDTH, HEIGHT = 1000, 760
DELAY = 0.6  # seconds for Kivy to lay out a screen before the screenshot

CONFIG = Path(tempfile.mkdtemp(prefix="ctk-gallery-"))
os.environ.update(
    CTK_CONFIG_DIR=str(CONFIG),
    CTK_DRY_RUN="1",
    CTK_NO_AUTOSTART="1",
    KIVY_NO_ARGS="1",
    KIVY_HOME=str(CONFIG / "kivy"),
    SDL_NO_SIGNAL_HANDLERS="1",
)

from kivy.config import Config  # noqa: E402

Config.set("graphics", "width", str(WIDTH))
Config.set("graphics", "height", str(HEIGHT))
Config.set("graphics", "resizable", "0")

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.metrics import dp  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402

from child_time_keeper import audio, totp, transfer  # noqa: E402
from child_time_keeper.app import TimeKeeperApp  # noqa: E402
from child_time_keeper.config import (  # noqa: E402
    Session,
    Settings,
    VoiceMessage,
    voice_dir,
)
from child_time_keeper.storage import save_settings  # noqa: E402

LAPTOP = "kid-laptop"


class Stage(NamedTuple):
    name: str  # file name without .png
    title: str
    caption: str


def demo_secret(n: int) -> str:
    """The same codes on every run, so the QR codes don't change."""
    digest = hashlib.sha256(f"child-time-keeper demo {n}".encode()).digest()
    return base64.b32encode(digest).decode()[:32]


_secrets = (demo_secret(n) for n in range(100))
totp.new_secret = lambda: next(_secrets)
transfer.downloads_dir = lambda: Path("/home/kid/Downloads")
audio.play = lambda _path: None
audio.recording_available = lambda: (True, "")


def press(screen, text: str) -> None:
    for w in screen.walk():
        if type(w).__name__ == "Button" and w.text == text:
            w.dispatch("on_release")
            return
    raise LookupError(f"no button {text!r}")


def scroll_to(screen, text: str) -> None:
    """Scroll the screen's list so that the heading ``text`` is at the top."""
    sv = next(w for w in screen.walk() if isinstance(w, ScrollView))
    target = next(w for w in screen.walk() if getattr(w, "text", None) == text)
    content = sv.children[0]
    top = content.height - (target.top - content.y)  # distance from the top
    room = content.height - sv.height
    sv.scroll_y = 1 - min(1, max(0, (top - dp(16)) / room)) if room > 0 else 1


class Gallery:
    def __init__(self, app: TimeKeeperApp):
        self.app = app
        self.items: list[dict] = []
        self.steps = [
            self.welcome,
            self.setup,
            self.codes,
            self.import_settings,
            self.status,
            self.block,
            self.power_menu,
            self.settings,
            self.settings_sessions,
            self.settings_other,
            self.light,
        ]

    def run(self, *_):
        if not self.steps:
            self.finish()
            return
        step = self.steps.pop(0)
        stage = step()
        Clock.schedule_once(lambda _dt: self.steady(), DELAY)
        Clock.schedule_once(lambda _dt: self.shot(*stage), DELAY + 0.3)

    @staticmethod
    def steady() -> None:
        """The same picture on every run: no fading scroll bar, no blinking
        text cursor."""
        for w in Window.children[0].walk():
            if isinstance(w, ScrollView):
                w.bar_color = w.bar_inactive_color
            elif isinstance(w, TextInput):
                w.focus = False

    def shot(self, name: str, title: str, caption: str) -> None:
        saved = Window.screenshot(name=str(CONFIG / "shot.png"))
        shutil.move(saved, OUT / f"{name}.png")
        self.items.append(
            {
                "file": f"gallery/{__version__}/{name}.png",
                "title": title,
                "caption": caption,
            }
        )
        print(f"  {name}.png  {title}")
        Clock.schedule_once(self.run, 0)

    def finish(self) -> None:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        versions = []
        if DATA.exists():
            versions = json.loads(DATA.read_text(encoding="utf-8"))["versions"]
        versions = [v for v in versions if v["version"] != __version__]
        versions.insert(
            0,
            {
                "version": __version__,
                "date": datetime.now().astimezone().date().isoformat(),
                "note": os.environ.get("NOTE", ""),
                "shots": self.items,
            },
        )
        DATA.write_text(
            json.dumps({"versions": versions}, indent=2) + "\n", encoding="utf-8"
        )
        self.app.ctrl.close_settings()
        self.app.stop()

    # ---- the stages, in the order of the gallery --------------------------
    def welcome(self):
        return Stage(
            "welcome",
            "First start",
            "The app asks whether to set up this computer or to import the "
            "settings of another computer.",
        )

    def setup(self):
        press(self.app.register, "No, set up this computer")
        self.app.register.name_in.text = "Homework"
        self.app.register.minutes_in.text = "30"
        return Stage(
            "setup",
            "Set up",
            "The name of the laptop and the first session with its time.",
        )

    def codes(self):
        press(self.app.register, "Create authenticator codes")
        return Stage(
            "codes",
            "Authenticator codes",
            "Scan the unlock code and the settings code with the authenticator "
            "app, then enter the current code of each to confirm.",
        )

    def import_settings(self):
        self.app.register.open(first_time=True)
        press(self.app.register, "Yes, import settings")
        return Stage(
            "import",
            "Import settings",
            "Use the same codes as on another computer: import its exported "
            "settings file.",
        )

    def status(self):
        app = self.app
        s = app.settings
        s.settings_secret = demo_secret(90)
        s.sessions = [
            Session(name="Homework", minutes=30, unlock_secret=demo_secret(91)),
            Session(name="Gaming", minutes=60, unlock_secret=demo_secret(92)),
        ]
        voice_dir().mkdir(parents=True, exist_ok=True)
        for name in ("reminder5", "timeisup"):
            with wave.open(str(voice_dir() / f"{name}.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(b"\0\0" * 1600)
        s.voice_messages = [
            VoiceMessage(trigger="before", file="reminder5.wav", minutes_before=5),
            VoiceMessage(trigger="on_block", file="timeisup.wav"),
        ]
        s.block_action = "suspend"
        s.grace_seconds, s.timer_seconds = 60, 20
        save_settings(s)
        app.ctrl.start()
        app.ctrl.unlock(s.sessions[1])
        app.ctrl.remaining = 23 * 60 + 12
        app.show_state()
        app.status.update()
        return Stage(
            "status",
            "Unlocked",
            "The time left of the session. The window stays minimized and opens "
            "from the task bar or the tray icon; a parent can enter a code here "
            "for more time or the settings.",
        )

    def block(self):
        app = self.app
        app.ctrl.remaining = 0
        app.ctrl.tick(0.25)  # the time is up
        app.ctrl.grace_left = 10.2
        app.show_state()
        app.block.update()
        return Stage(
            "block",
            "Time is up",
            "The block screen with the countdown and what happens when it ends.",
        )

    def power_menu(self):
        self.app.block.toggle_menu()
        self.app.ctrl.grace_left = 10.2
        self.app.block.update()
        return Stage(
            "power-menu",
            "Power menu",
            "Shut down, standby, restart, lock or log out right away.",
        )

    def settings(self):
        self.app.block.close_menu()
        self.app.show_settings()
        return Stage(
            "settings",
            "Settings",
            "Opened with the settings code: what happens when the time is up.",
        )

    def settings_sessions(self):
        scroll_to(self.app.settings_screen, "Sessions (authenticator codes)")
        return Stage(
            "settings-sessions",
            "Sessions and voice messages",
            "Each session has its own unlock code. Voice messages remind the "
            "child before the time is up.",
        )

    def settings_other(self):
        scroll_to(self.app.settings_screen, "Other computers")
        return Stage(
            "settings-other",
            "Other computers, updates and reset",
            "Export the settings for another computer, check for updates, or "
            "reset the app.",
        )

    def light(self):
        app = self.app
        app.set_appearance("light")
        app.settings_screen.set_scroll_y(1)
        return Stage(
            "settings-light",
            "Light colours",
            "The colours follow the system, or are chosen in the settings: "
            "light or dark.",
        )


def main() -> int:
    if os.environ.get("SDL_VIDEODRIVER") != "offscreen":
        print("Run with SDL_VIDEODRIVER=offscreen (make gallery).", file=sys.stderr)
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    # Dark colours first, whatever this computer uses (the last picture shows
    # the light ones).
    app = TimeKeeperApp(Settings(laptop_name=LAPTOP, appearance="dark"))
    app._apply_window = lambda *_a, **_kw: None  # keep the window size  # noqa: SLF001
    Window.minimize = lambda: None
    gallery = Gallery(app)
    Clock.schedule_once(gallery.run, 1.5)
    print(f"Screenshots in {OUT.relative_to(ROOT)}:")
    app.run()
    shutil.rmtree(CONFIG, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
