"""Entry point: single instance lock, logging, Kivy configuration."""

from __future__ import annotations

import logging
import os
import sys


def main() -> int:
    from .config import config_dir
    from .storage import load_settings

    cfg = config_dir()
    cfg.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(cfg / "child-time-keeper.log"),
        ],
    )

    from filelock import FileLock, Timeout

    from . import __version__

    logging.getLogger(__name__).info("Child Time Keeper %s starting", __version__)
    lock = FileLock(cfg / ".instance.lock")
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
    from kivy.config import Config

    Config.set("kivy", "exit_on_escape", "0")
    Config.set("kivy", "desktop", "1")
    Config.set("input", "mouse", "mouse,multitouch_on_demand")
    Config.set("graphics", "resizable", "1")

    from .app import TimeKeeperApp

    TimeKeeperApp(load_settings()).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
