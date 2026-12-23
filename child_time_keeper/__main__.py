"""Entry point: single instance lock, logging, Kivy configuration."""

from __future__ import annotations

import argparse
import contextlib
import logging
import os
import signal
import sys
from pathlib import Path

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


def _keep_running_when_writing_fails() -> None:
    """A write that fails must never end the app (full disk, file size limit)."""
    logging.raiseExceptions = False  # a log line that cannot be written is dropped
    if hasattr(signal, "SIGXFSZ"):  # over the file size limit: an error, not the end
        with contextlib.suppress(OSError, ValueError):
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)


def _preload_mtdev() -> None:
    """Load the bundled libmtdev, which Kivy opens as plain libmtdev.so.1.

    In the FlatPark package the library is in <prefix>/lib under /app/extra,
    which the loader does not search; once loaded, Kivy's dlopen finds it.
    """
    if not sys.platform.startswith("linux"):
        return
    import ctypes

    prefix = Path(__file__).resolve().parents[3]
    for lib in (Path("/app/lib"), prefix / "lib"):
        cand = lib / "libmtdev.so.1"
        if cand.exists():
            with contextlib.suppress(OSError):
                ctypes.CDLL(str(cand), mode=ctypes.RTLD_GLOBAL)
                return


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
    log_file = cfg / LOG_FILE
    # A full disk: the app still runs, without a log file.
    with contextlib.suppress(OSError):
        cfg.mkdir(parents=True, exist_ok=True)
    _keep_running_when_writing_fails()
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    try:
        # At most 4 x 1 MB: the debug report shows the end of it.
        handlers.append(
            RotatingFileHandler(
                log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
            )
        )
    except OSError:
        log_file = None
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )

    from filelock import FileLock, Timeout

    from . import __version__, watchdog

    log = logging.getLogger(__name__)
    watched = os.environ.get(watchdog.WATCHED_ENV)
    log.info(
        "Child Time Keeper %s starting%s", __version__, " (watched)" if watched else ""
    )
    lock = FileLock(cfg / ".instance.lock")
    if args.reset:
        return _reset(lock, args.yes)
    # The watcher holds the instance lock for the app it starts.
    if not watched:
        # After an update, the new version is started before the old one has quit.
        restarted = os.environ.pop("CTK_RESTARTED", None)
        try:
            lock.acquire(timeout=30 if restarted else 0)
        except Timeout:
            log.warning("Child Time Keeper is already running.")
            return 0
        except OSError:
            log.exception("No instance lock (full disk?): starting anyway")
        if not os.environ.get(watchdog.NO_WATCHDOG_ENV):
            return watchdog.watch(sys.argv[1:] if argv is None else argv, log_file)

    # Kivy must be configured before the window is created.
    os.environ.setdefault("KIVY_NO_ARGS", "1")
    os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
    # Kivy's own log and config files: a write to them on a full disk ends the
    # app. The app logs to its own file and sets Kivy's configuration below.
    os.environ.setdefault("KIVY_NO_FILELOG", "1")
    os.environ.setdefault("KIVY_NO_CONFIG", "1")
    os.environ.setdefault("KIVY_HOME", str(cfg / "kivy"))
    # SDL would turn SIGTERM into a window-close request, which the app refuses,
    # so logout/shutdown would wait until the app is force-killed. Let SIGTERM
    # end the process normally; closing the window is still refused.
    os.environ.setdefault("SDL_NO_SIGNAL_HANDLERS", "1")
    # Windows: let SDL take the keyboard focus from the program used before
    # (on Linux, focus.take_keyboard_focus does this).
    os.environ.setdefault("SDL_HINT_FORCE_RAISEWINDOW", "1")
    _preload_mtdev()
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
