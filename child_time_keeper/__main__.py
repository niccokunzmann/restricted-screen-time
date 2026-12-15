"""Entry point: single instance lock, logging, Kivy configuration."""

from __future__ import annotations

import argparse
import logging
import os
import sys

APP_ID = "io.github.childtimekeeper.ChildTimeKeeper"


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    from . import __version__
    from .i18n import _

    ap = argparse.ArgumentParser(
        prog="child-time-keeper",
        description=_("Blocks the computer when the screen time is over."),
    )
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument(
        "--reset",
        action="store_true",
        help=_("delete all settings and start again with the first setup"),
    )
    ap.add_argument("--yes", action="store_true", help=_("--reset without asking"))
    ap.add_argument(
        "--debug-report",
        action="store_true",
        help=_("print a report for finding problems (no secrets) and quit"),
    )
    # Unknown options are ignored, as before there were any (some systems add
    # their own when they start a program).
    args, _unknown = ap.parse_known_args(argv)
    return args


def _reset(lock, yes: bool) -> int:
    from filelock import Timeout

    from .config import config_dir
    from .i18n import _
    from .storage import reset_all

    try:
        lock.acquire(timeout=0)
    except Timeout:
        print(
            _(
                "Child Time Keeper is running. Stop it first, then reset:\n"
                "  {command}\n"
                "(Without Flatpak, end the child-time-keeper process.)"
            ).format(command=f"flatpak kill {APP_ID}"),
            file=sys.stderr,
        )
        return 1
    try:
        if not yes:
            print(
                _(
                    "This deletes all settings of Child Time Keeper on this "
                    "computer: the sessions, the settings code, the voice "
                    "messages and the remaining time ({folder}). The "
                    "authenticator entries on the phone stop working."
                ).format(folder=config_dir())
            )
            try:
                answer = input(_("Type reset to continue: "))
            except EOFError:
                answer = ""
            if answer.strip().lower() != "reset":
                print(_("Nothing was changed."))
                return 1
        reset_all()
        print(_("Done. The app starts with the first setup next time."))
        return 0
    finally:
        lock.release()


def main(argv: list[str] | None = None) -> int:
    from . import i18n

    i18n.use("system")  # the command line follows the system's language
    args = _arguments(argv)
    from logging.handlers import RotatingFileHandler

    from .config import config_dir
    from .diagnostics import LOG_FILE
    from .storage import load_settings, load_state

    if args.debug_report:
        from .diagnostics import report

        print(report(load_settings(), load_state()))
        return 0

    cfg = config_dir()
    cfg.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            # At most 4 x 1 MB: the debug report shows the end of it.
            RotatingFileHandler(
                cfg / LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
            ),
        ],
    )

    from filelock import FileLock, Timeout

    from . import __version__

    logging.getLogger(__name__).info("Child Time Keeper %s starting", __version__)
    lock = FileLock(cfg / ".instance.lock")
    if args.reset:
        return _reset(lock, args.yes)
    # After an update, the new version is started before the old one has quit.
    restarted = os.environ.pop("CTK_RESTARTED", None)
    try:
        lock.acquire(timeout=30 if restarted else 0)
    except Timeout:
        logging.getLogger(__name__).warning("Child Time Keeper is already running.")
        return 0

    # Kivy must be configured before the window is created.
    os.environ.setdefault("KIVY_NO_ARGS", "1")
    os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
    os.environ.setdefault("KIVY_HOME", str(cfg / "kivy"))
    # SDL would turn SIGTERM into a window-close request, which the app refuses,
    # so logout/shutdown would wait until the app is force-killed. Let SIGTERM
    # end the process normally; closing the window is still refused.
    os.environ.setdefault("SDL_NO_SIGNAL_HANDLERS", "1")
    # Windows: let SDL take the keyboard focus from the program used before
    # (on Linux, focus.take_keyboard_focus does this).
    os.environ.setdefault("SDL_HINT_FORCE_RAISEWINDOW", "1")
    from kivy.config import Config

    Config.set("kivy", "exit_on_escape", "0")
    Config.set("kivy", "desktop", "1")
    Config.set("input", "mouse", "mouse,multitouch_on_demand")
    Config.set("graphics", "resizable", "1")

    from .app import TimeKeeperApp

    settings = load_settings()
    i18n.use(settings.language)
    TimeKeeperApp(settings).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
