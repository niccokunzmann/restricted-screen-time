# Child Time Keeper

**Website and downloads: <https://child-time-keeper.quelltext.eu/>**

[![Download on sloppack](https://sloppack.github.io/badge.svg)](https://sloppack.github.io/apps/niccokunzmann/restricted-screen-time/)

A screen-time keeper for Linux, Windows and macOS. It starts at login and
blocks the computer when the allowed time is used up. A parent unlocks it with
a 6-digit code from an authenticator app (Google Authenticator, Microsoft
Authenticator, Aegis, FreeOTP, 2FAS, ...). A second, different code opens the
settings.

The parent doesn't need to be there: the code can be said out loud, told over
the phone, sent by messenger, or passed on by another adult who is with the
child. Computers that share the same settings (see
[Several computers](#several-computers)) are all unlocked by the same code,
at the same time and for the same time span.

Written in Python with [Kivy](https://kivy.org), which can also target
Android and iOS later. Linux builds ship as a Flatpak, served from GitHub Pages.

## How it works

1. **First start:** register a session. The app shows two QR codes (plus the
   keys as text for manual entry):
   * **Unlock code**: unlocks the computer for the session's time. Every
     session has its own.
   * **Settings code**: opens the settings. There is one for the computer.

   The authenticator entry's name contains the session name, its time and the
   laptop name, for example `Unlock Homework (30 min) kid@laptop`. Enter the
   current code of both entries to confirm. The settings open afterwards.
   Sessions added later only get an unlock code.

   Already using the app on another computer? Import its settings instead (see
   [Several computers](#several-computers)).
2. **Blocked:** the app goes fullscreen and stays on top (configurable). There
   is a grace period (default 60 s) to enter a code. A countdown appears only
   in the last seconds (default 20 s). When the grace period runs out, the
   configured action runs: **lock screen**, **standby**, **log out**,
   **restart** or **shut down**, or nothing (overlay only, the default).
   Below the countdown the screen says what will happen ("10 seconds until
   shutdown"). The power button at the bottom left opens a menu to shut
   down, go to standby, restart, lock or log out right away. The cycle then
   repeats. If the action fails (for example because something keeps the
   computer awake for a moment), the block screen says so and the app tries
   again after 10 s.
3. **Unlocked:** the window minimizes and counts down the session's time. Voice
   messages play X minutes before the lock and when the lock becomes active.
   When the app starts with the lock (for example after a restart), the
   "lock becomes active" messages only play if the setting "Also play ... when
   the app starts" is on (off by default).

### Settings

| Setting | Range / options |
| --- | --- |
| Laptop name | `user@laptop` form, default `<user>@<hostname>` |
| Default unlock time for new sessions | 1–1440 min |
| Maximize app and keep it in the foreground | yes / no |
| Action after the grace period | lock screen, standby, log out, restart, shut down, nothing (overlay only, default) |
| Seconds until the action (grace period) | 10–600 s |
| Show timer for the last X seconds | 1 s up to the grace period |
| Pause blocking | on/off, for 0–1440 min (0 = until switched off) |
| Sessions | add (with a new QR code), remove, "unlock now", "configure authenticator" (show the QR code again, for example for a second phone) |
| Settings code | "configure authenticator" (show its QR code again) |
| Voice messages | record; play X min before the lock or when it becomes active |
| Other computers | export the settings to a file, import a file |

The settings stay open until they are closed: while they are open, the computer
is never locked.

Every step can be taken back. During the first start and when registering a
session, **Back** returns to the previous step and keeps what was entered (and
the QR codes already scanned stay valid). Removing a session or a voice message,
importing settings, registering a session and saving the options can be undone
with **Undo** at the top of the settings until they are closed. Undoing the
first registration or the first import returns to the welcome screen.

### Several computers

To use the same sessions and codes on several computers, export the settings
on one computer (**Settings → Other computers**). This writes
`child-time-keeper-settings-<date>.ctk` into the Downloads folder. Copy the
file into the Downloads folder of the other computer (for example with a USB
stick) and import it there, on the first start or later in the settings.

- The file holds the sessions with their authenticator keys, the settings code,
  the blocking options and the voice messages. The laptop name and the pause
  stay separate on each computer.
- The file is encrypted with a password (at least 8 characters): it contains
  the keys, and anyone who has them can create codes.
- An import is only accepted if the file exactly matches the expected format:
  every field present, no unknown fields, the right types and valid values.
- After changing the settings, export and import again: the computers don't
  sync by themselves.

Every input is validated: number fields accept digits only and are
range-checked, names accept only allowed characters, and cross-field rules are
enforced (for example, the timer can't be longer than the grace period). The
stored config is validated again on load.

Other protections: a code that was used once is rejected (replay
protection). A code works up to 3 minutes after the phone shows the next one.
After each wrong code, the next try has to wait half a second. The window can't be closed or
quit with Escape. Closing the window
in the settings closes them (unsaved changes are dropped) and minimizes the
window, or shows the block screen again if the time is up. Time spent in standby doesn't count. After a crash
or a quick reboot (within 10 min) the remaining time is restored. Otherwise the
app starts blocked.

### It keeps running

`child-time-keeper` is a small watcher process that starts the app and starts
it again within seconds when it stops for any reason other than a parent
quitting it: a crash, the system ending it when the memory is full, or a
window that no longer responds for 3 minutes (the app sends a heartbeat every
10 s). Quitting from the settings ends both. When the session ends, the
watcher ends the app and itself.

The app itself does not stop when something fails: an error in a button or
timer is logged and the app carries on, and when the disk is full the app
starts and works with the settings it has. A save that fails shows a notice
at the bottom of the window ("The settings could not be saved. Is the disk
full?"); the countdown goes on in memory.

## Install (Linux, Flatpak)

First, Flatpak must be installed: see the official
[Flatpak setup guide](https://flatpak.org/setup/) for your distribution.

Install page: <https://child-time-keeper.quelltext.eu/>

```sh
flatpak remote-add --user --if-not-exists child-time-keeper https://child-time-keeper.quelltext.eu/child-time-keeper.flatpakrepo
flatpak install --user child-time-keeper io.github.niccokunzmann.ChildTimeKeeper
```

Or in one command:

```sh
flatpak install --user https://child-time-keeper.quelltext.eu/io.github.niccokunzmann.ChildTimeKeeper.flatpakref
```

Installations from before 0.1.38 have the app ID `io.github.childtimekeeper.ChildTimeKeeper`. The repository still
publishes the app under that ID, so they keep updating and keep their
settings; use `io.github.childtimekeeper.ChildTimeKeeper` instead in the commands below. A new
installation of the new ID has its own settings (`~/.var/app/<id>`).

Start it once from the app menu. It then registers itself in
`~/.config/autostart` and starts at every login. A Flatpak can't run install
scripts, so this happens on first start.

### Signing key

The Flatpak repository is signed with this key, which is in this repository
as [`packaging/flatpak/child-time-keeper.gpg`](packaging/flatpak/child-time-keeper.gpg)
and on the website:

```
C04C B052 7231 E7EE 4A4B  B6C8 DBB1 4FB8 A158 FD2E
```

Flatpak takes the key from the `.flatpakrepo` and `.flatpakref` files; it never
asks a key server. The release build fails if the repository is signed with any
other key (`packaging/pages/prepare_site.py`). Show the fingerprint of a
downloaded key with `gpg --show-keys child-time-keeper.gpg`.

If `flatpak remote-add` reports "Can't check signature: public key not found",
an earlier remote named `child-time-keeper` without the key exists. Give it the
key:

```sh
curl -fsSL https://child-time-keeper.quelltext.eu/child-time-keeper.gpg -o /tmp/child-time-keeper.gpg
flatpak remote-modify --user --gpg-import=/tmp/child-time-keeper.gpg child-time-keeper
```

### Why Flatpak works for this

| Needs | Flatpak permission |
| --- | --- |
| Lock screen | `org.freedesktop.ScreenSaver` / `org.gnome.ScreenSaver` (session bus), logind `Session.Lock` |
| Standby / restart / shut down | `--system-talk-name=org.freedesktop.login1` (`Suspend` / `Reboot` / `PowerOff`; polkit allows the active local user) |
| Log out | `org.gnome.SessionManager`, `org.kde.Shutdown`, `org.kde.ksmserver`, `org.xfce.SessionManager` (session bus), logind `Session.Terminate` |
| Autostart | `--filesystem=xdg-config/autostart:create` |
| Fullscreen and always on top | `--socket=x11` (works on X11 and through XWayland) |
| Voice messages | `--socket=pulseaudio` |
| Export / import the settings | `--filesystem=xdg-download` |
| Standby / shut down / restart / log out when logind refuses the sandbox (for example Ubuntu's AppArmor) | the desktop's session manager (`org.gnome.SessionManager`, `org.kde.Shutdown`, `org.freedesktop.PowerManagement`, `org.xfce.SessionManager`), then `systemctl` / `loginctl` on the computer itself through `--talk-name=org.freedesktop.Flatpak` (`flatpak-spawn --host`). This lets the app run commands outside its sandbox. |
| Icon in the system tray | `--talk-name=org.kde.StatusNotifierWatcher` (StatusNotifierItem; Windows: pystray) |
| Updates only without mobile data | `--share=network`, only so the network monitor portal answers |

Each action has a list of ways to do it, tried in order until one works:
`LINUX`, `WINDOWS` and `MACOS` in
[child_time_keeper/system_actions.py](child_time_keeper/system_actions.py).
For another desktop or system, add a line there (and for a new D-Bus name the
permission in the Flatpak manifest; a test checks this). When every way fails,
the lock screen shows the reason below the countdown.

### Updates

The Flatpak updates itself: at every start it asks Flatpak to install a newer
version from the repository it was installed from, and then restarts into it
(not during the first setup, not while the settings or QR codes are shown:
the restart waits until they are closed). **Settings → Updates** shows the version
and can check now. Updates wait patiently for an internet connection that is
not mobile data (NetworkManager marks mobile data and phone hotspots as
metered) and look again every minute until there is one. A failed update is
tried again after 1, 2, 5, 10, 30 and then every 60 minutes, and the app
looks for a new version again every 6 hours. This uses the Flatpak portal
(`org.freedesktop.portal.Flatpak`), so it needs no extra permission. Flatpak
refuses such an update if the new version needs more permissions; then
`flatpak update` or the software center installs it. The single-file bundle
has no repository and gets no updates.

Windows and `make install` don't update themselves yet: install the new
version from the website.

## Native install (alternative to Flatpak)

```sh
sudo make install      # private Python + venv in /usr/local/share/child-time-keeper,
                       # autostart entry in /etc/xdg/autostart
sudo make uninstall
```

Needs [uv](https://docs.astral.sh/uv/). Recording voice messages needs PortAudio
(`apt install libportaudio2` / `dnf install portaudio`).

## Windows and macOS

CI builds `ChildTimeKeeper-windows.exe` with PyInstaller and attaches it to
each GitHub release.

macOS has two disk images, because an Apple silicon build doesn't start on an
Intel Mac: `ChildTimeKeeper-macos-apple-silicon.dmg` and
`ChildTimeKeeper-macos-intel.dmg`. They take long to build, so the `macos` job
starts only after the website is published and then adds them to the release.
To build one on a Mac: `packaging/macos/build.sh` (needs uv). The app is signed
ad hoc, not with an Apple Developer ID, so macOS asks once to allow it under
System Settings > Privacy & Security > Open Anyway.

Autostart uses the `HKCU\...\Run` registry key or a LaunchAgent. On macOS,
allow microphone access for voice messages, and Accessibility access for the
lock shortcut.

## Development

```sh
make dev        # uv sync + install the pre-commit hooks (once per clone)
make test       # unit tests
make lint       # all pre-commit hooks on all files
make run-dry    # throw-away config, actions are only logged (CTK_DRY_RUN=1)
make flatpak    # build and install the Flatpak locally (needs flatpak-builder)
```

Environment variables: `CTK_DRY_RUN=1` (don't really lock or shut down),
`CTK_NO_AUTOSTART=1`, `CTK_CONFIG_DIR=<dir>`, `CTK_NO_WATCHDOG=1` (run the
app without the watcher process).

### pre-commit

As in [icalendar](https://github.com/collective/icalendar), commits run
[pre-commit](https://pre-commit.com/) hooks:

- [ruff](https://docs.astral.sh/ruff/) checks and formats the code (rules in
  `pyproject.toml`; CI runs the same checks).
- `debug-statements` rejects leftover `breakpoint()` and `pdb` imports.
- [ai-prompt-auto-commit](https://github.com/pycalendar/ai-prompt-auto-commit)
  appends the prompts given to Claude Code or Codex (recorded in the ignored
  `.prompts/` folder) to the commit message under `AI Prompts:`.

When you update ruff, change the version in both `.pre-commit-config.yaml` and
`pyproject.toml`. To update the hooks:

```sh
uv run pre-commit autoupdate
git add .pre-commit-config.yaml
uv run pre-commit run --hook-stage manual prepare-ai-repository
```

After changing dependencies, run `make flatpak-deps`. It regenerates
`packaging/flatpak/python3-deps.json` (offline wheel sources with sha256)
from `uv.lock`, and CI checks that this file is up to date.

### Settings database and migrations

Settings, sessions, voice messages and the runtime state are stored in an SQLite
database (`settings.sqlite3` in the config folder, readable by the user only).
The schema is managed with migrations, as in Django. Numbered files in
`child_time_keeper/migrations/` are applied in order at start-up and recorded in
the database. Every migration has a `.rollback.sql`. To change the schema, never
edit a released migration. Add `0002_<name>.sql` and `0002_<name>.rollback.sql`,
with `-- depends: 0001_initial` at the top. The tables repeat pydantic's limits
as `CHECK` constraints, so the database itself rejects invalid values.

The very first version stored the settings in `config.json`. When the database
has no settings yet, they are taken over from that file (which is then renamed
to `config.json.imported`), so an update never starts with the welcome screen
when the computer is already set up.
If the database already has settings (the computer was set up again), the
settings screen offers to restore the earlier ones instead; that can be undone
too.

### Libraries used

| Job | Library |
| --- | --- |
| UI (desktop, later Android/iOS) | `kivy` |
| Authenticator codes (RFC 6238) and `otpauth://` URIs | `pyotp` |
| QR codes | `qrcode` |
| Settings model and validation | `pydantic` |
| Settings database | `sqlite3` (standard library) |
| Database migrations, Django style | `yoyo-migrations` |
| Config location per OS | `platformdirs` |
| Single instance | `filelock` |
| D-Bus (lock, suspend, shutdown on Linux) | `jeepney` |
| Voice recording and playback | `sounddevice` (PortAudio), in a background thread |
| Encrypted settings file (export / import) | `cryptography` (Fernet, scrypt) |

Autostart and the lock/standby/shutdown calls are small modules of our own.
The existing packages (`onboot`, `system-commander`) don't work inside Flatpak
or on Windows.

## Releasing

Tests run on every push. Everything else happens only for version tags:

1. Set the new version in `child_time_keeper/__init__.py` (`pyproject.toml`
   reads it from there) and add a `<release>` entry to
   `packaging/linux/io.github.niccokunzmann.ChildTimeKeeper.metainfo.xml`.
   CI checks that both match the tag.
2. `git tag v0.2.0 && git push origin v0.2.0`

The workflow `.github/workflows/build.yml` then:

* builds the Flatpak repository and bundle, and the Windows app,
* creates a GitHub release with `child-time-keeper.flatpak` and
  `ChildTimeKeeper-windows.exe` attached. Only the highest version is marked
  "Latest", so a release that finishes late doesn't take that over.
* builds the Hugo site in `website/` and deploys it to GitHub Pages. The site
  contains the Flatpak OSTree repository (`repo/`), the Hugo-generated
  `.flatpakref` / `.flatpakrepo` files and `version.txt`. Its download links
  point to `releases/latest/download/<file>`, so they always serve the newest
  release. Before deploying, the job reads the live `version.txt` and skips
  the deployment if the website already has a newer version, so an older
  release never replaces the site or takes the Flatpak repository back.

Recommended: sign the Flatpak repository. Run `make gpg-key` and store the
private key as the repository secret `FLATPAK_GPG_PRIVATE_KEY`. Without it the
repository is unsigned and users add it with `--no-gpg-verify`.

### Website

The site is a Hugo project in `website/`. Pages are Markdown in
`website/content/`, and the templates are in `website/layouts/`.
`packaging/pages/prepare_site.py` puts the Flatpak repository and the release
data into `website/generated/` (git-ignored), which Hugo mounts into the site.
Preview it locally with `make site-serve` (needs a built `./repo`, from `make flatpak`).

The **Install** page (`content/install.md`) has two parts: the child app
(`layouts/_partials/install-child.html`) and the parent's authenticator app
(`layouts/_partials/install-parent.html`, apps and links in
`data/authenticators.yaml`). Both have a tab per system; `assets/site.js`
selects the visitor's system and adds a copy button to every code block. The
tabs also work without JavaScript.

The **Gallery** page shows the app in its stages (first start, setup, block
screen, settings, ...). `make gallery` runs the app offscreen with demo
settings (fixed demo codes, the laptop name `kid-laptop`, no personal paths),
clicks through it and writes the screenshots to `website/static/gallery/` and
their captions to `website/data/gallery.json`; commit both. Run it after
changing the user interface.

The Gallery page shows the newest version; each earlier version gets its own
page (`/gallery/v0.1.15/`, made by `website/content/gallery/_content.gotmpl`),
so its images load only when someone opens it. Every step can be linked, for
example `/gallery/#time-is-up`.

## Translations

The website is in English, German, French and Spanish (`/`, `/de/`, `/fr/`,
`/es/`). A globe menu at the top switches the language; on the first visit the
site follows the browser's language. Every change to a text needs all four:

* pages: `website/content/page.md` and `page.de.md`, `page.fr.md`, `page.es.md`
  (headings keep the English anchor, for example `{#reset-the-app}`);
* template texts: `website/i18n/en.yaml` and `de.yaml`, `fr.yaml`, `es.yaml`;
* texts from data files (authenticator apps, gallery captions):
  `website/data/translations/<language>.yaml`, keyed by the English text.

`tests/test_translations.py` fails when a translation is missing.

The app is in the same four languages. It follows the system's language; the
settings have a **Language** choice. Texts are written in English in the code
inside `_()` (from `child_time_keeper/i18n.py`), and
`child_time_keeper/locales/de.json`, `fr.json`, `es.json` map each English text
to its translation. `tests/test_app_translations.py` fails when a text has no
translation or a translation loses a `{placeholder}`.

## Rescue

Locked out (phone lost, codes don't work)? The website's
[rescue page](https://child-time-keeper.quelltext.eu/rescue/)
explains it step by step. On Linux: Ctrl + Alt + F2, log in as the blocked
user, then `flatpak kill io.github.niccokunzmann.ChildTimeKeeper` (until the
next login) or `flatpak uninstall --user io.github.niccokunzmann.ChildTimeKeeper`.


**Reset:** Settings → **Reset app...** → **Reset now** deletes all settings,
voice messages and the remaining time and starts the first setup again. In
a terminal, with the app stopped:

```sh
flatpak kill io.github.niccokunzmann.ChildTimeKeeper
flatpak run io.github.niccokunzmann.ChildTimeKeeper --reset   # asks first; --yes doesn't
```

Uninstalling does not reset the app: Flatpak keeps the settings in
`~/.var/app/io.github.niccokunzmann.ChildTimeKeeper` unless you uninstall
with `--delete-data` (see the rescue page).

## Limitations

* **A determined child with technical skills can get around it.** The app
  runs as the logged-in user, so that user can kill the watcher and the app
  (the app alone is started again) or read the
  stored secrets (`~/.var/app/<id>/config/.../settings.sqlite3`). For a hard guarantee, give the
  child a separate standard (non-admin) account and combine this app with
  OS-level parental controls.
* **On a pure Wayland session** (no XWayland) apps can't force themselves
  fullscreen or on top. The lock, standby and shutdown actions still work.
* The phone's clock must not be more than about 30 s ahead of the laptop's
  (codes are accepted for 3 minutes after they changed, 30 s before).

## Report a problem

In the settings, **Report a problem → Save debug report** saves a text file in
Downloads with the app's log and what the app knows about this computer (no
authenticator keys). Without the app window:
`flatpak run io.github.niccokunzmann.ChildTimeKeeper --debug-report`.
Attach it to a [new issue](https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose).

When a standby, shutdown or restart is refused, the log names the reason and
the programs that block it. The app also notices when the computer really was
in standby: if an accepted standby does not happen within 20 seconds, it tries
again.

## Change log

[CHANGES.md](CHANGES.md) lists the changes of every version; the website shows
it on the [Changes](https://child-time-keeper.quelltext.eu/changelog/)
page. It is made with [towncrier](https://towncrier.readthedocs.io/), like in
icalendar: do not edit it, add a file to [news/](news/) for each change
instead. The name is the GitHub issue number or `+` and a short name, then the
type, for example `news/12.bugfix` or `news/+power-menu.feature`. Types:
`breaking`, `removal`, `feature`, `bugfix`, `documentation`, `deps`,
`internal`, `chore`, `security`.

Before a release, after changing the version in
`child_time_keeper/__init__.py`:

```sh
uv run towncrier build --version X.Y.Z --yes
```

## License

Child Time Keeper is free software under the
[GNU Affero General Public License v3.0 or later](LICENSE) (`AGPL-3.0-or-later`).
