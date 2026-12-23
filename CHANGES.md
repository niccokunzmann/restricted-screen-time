# Change log

<!--
Do *NOT* add new change log entries to this file.
Instead, create a file in the news/ directory, see the README.
-->

<!-- towncrier release notes start -->

## [0.1.39](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.39) (2026-12-23)

### New features

- The app's official Flatpak ID is now io.github.niccokunzmann.ChildTimeKeeper (where the repository lives). The repository still publishes the old ID io.github.childtimekeeper.ChildTimeKeeper, so existing installations keep updating with their settings; each installation updates, restarts and starts at login under its own ID. New installations and the website use the new ID; the old .flatpakref keeps working.


## [0.1.38](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.38) (2026-12-23)

### Bug fixes

- 0.1.36 and 0.1.37 were not published: their new tests failed on the build machines (Kivy's window without a display; Kivy's folder created by parallel test workers at the same time). This release has all of their changes.


## [0.1.37](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.37) (2026-12-23)

- Not published (see 0.1.38).


## [0.1.36](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.36) (2026-12-23)

### New features

- A small watcher process keeps the app running: it starts the app again within seconds after a crash, when the system ended it because the memory was full, or when its window stopped responding. Quitting from the settings still ends it. An error in a button or timer is logged and the app carries on.

### Bug fixes

- The Flatpak includes libmtdev: Kivy no longer logs "cannot load libmtdev.so.1" at start, and multitouch screens work through mtdev.
- With a full disk the app crashed at start (the database migration lock could not be written). It now starts and runs with the settings it has; a save that fails shows a notice and the countdown goes on. A migration lock left by an app ended while migrating no longer blocks the start.


## [0.1.35](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.35) (2026-12-21)

### New features

- Each release also carries the app for FlatPark (flatpark.org): child-time-keeper-<version>-flatpark-x86_64.tar.xz, the same Flatpak build installed under /app/extra/child-time-keeper.

### Dependency changes

- The Flatpak runs on org.freedesktop.Platform 26.08 (Python 3.14) with Kivy 2.3.2.


## [0.1.34](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.34) (2026-12-19)

### Documentation

- The download page links to the app on sloppack with the "Download on sloppack" badge.


## [0.1.33](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.33) (2026-12-19)

### New features

- Software catalogues can now show screenshots, descriptions and release notes in English, German, Spanish and French, with developer details and a link to the help page.


## [0.1.32](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.32) (2026-12-15)

### Bug fixes

- The website builds again: the language menu uses Hugo's current way of listing languages.


## [0.1.31](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.31) (2026-12-15)

### New features

- Gallery: every step has its own link, and earlier versions have their own pages, so their pictures load only when someone opens them.
- The app is in English, German, French and Spanish. It follows the system's language; Settings → Language chooses another one. Buttons grow when a translation is longer.
- The website is in English, German, French and Spanish. It follows the browser's language on the first visit; a globe menu switches the language.
- macOS downloads: disk images for Apple silicon and Intel Macs. They are built after the website is published and added to the release about half an hour later.

### Bug fixes

- The first start and updates of the settings no longer wait for a network name lookup, which took about 30 seconds per step on computers without a working network.


## [0.1.30](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.30) (2026-12-15)

### Documentation

- Features: the code can be passed on by voice, over the phone, by messenger or by another adult who is there; with shared settings, one code unlocks several computers at the same time for the same time span.


## [0.1.29](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.29) (2026-12-15)

### Documentation

- How it works: the code field shows a blinking text cursor that moves with each typed digit; the laptop is black; the timer ring on the phone is gone.


## [0.1.28](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.28) (2026-12-15)

### Documentation

- New title on the home page: "Screen time, unlocked by a parent's 6-digit code".


## [0.1.27](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.27) (2026-12-15)

### New features

- The website moved to **https://child-time-keeper.quelltext.eu/**. The old address redirects there, so installed apps keep receiving updates.


## [0.1.26](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.26) (2026-12-15)

### New features

- The **How it works** page is now short and starts with a small animated presentation: the parent reveals the code in the authenticator app, tells it to the child, the child types it in, the computer is unlocked for the session's time and then locks itself again. It has Back, Next and Pause, and stands still for people who prefer reduced motion. The full text moved to a new **Details** page.


## [0.1.25](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.25) (2026-12-15)

### New features

- New **Install** page on the website, in two parts: the child app for Linux, Windows, macOS, and notes for Android and iOS; and open source authenticator apps for the parent on Android (Google Play, F-Droid, Obtainium, Appteka), Android without Google, iOS, Windows, macOS, Linux and Linux phones.
- Settings → Voice messages: new check box "Also play the messages for 'When the lock becomes active' when the app starts". It is off by default, so a restart no longer plays these messages.
- The website works better on phones: the menu wraps, tabs and code blocks fit, long commands wrap, and links to an earlier gallery version open it.

### Bug fixes

- Check boxes are drawn in the theme colours and are clearly visible in light mode.


## [0.1.24](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.24) (2026-12-15)

### New features

- Settings → Updates: install new versions automatically, on by default. The app looks for a new version every hour while it runs and restarts into it when nobody is using the settings.

### Bug fixes

- Disabled buttons are grey with light text instead of faded, so they stay readable.
- While the time runs, the window stays minimized in the task bar instead of hiding in the tray, so the app can always be reached, also where no tray icon is shown. The tray icon opens it too.

### Documentation

- The gallery shows the newest look of the app; the looks of earlier versions can be opened below it. `make gallery NOTE="..."` adds a version.


## [0.1.23](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.23) (2026-12-15)

### New features

- Light and dark colours: Settings → General → Colours: like the system (the default), light or dark. The change shows at once.

### Bug fixes

- Higher contrast of all text and buttons: every colour pair reaches at least 4.5:1 (WCAG AA) in both colour themes, checked by a test. Chosen buttons are dark blue instead of light blue, and check boxes are clearly visible on the light background.


## [0.1.22](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.22) (2026-12-15)

### New features

- An icon in the system tray: while the time runs, the window goes into the tray instead of the task bar, and clicking the icon opens it. Closing or minimizing the window puts it back. On Ubuntu's GNOME the AppIndicator extension shows the icon; where there is no tray, the window minimizes as before.


## [0.1.21](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.21) (2026-12-15)

### Bug fixes

- The app starts at login only on an account where it is set up. Someone who opens it by accident can close the window, and it does not start again at the next login.
- Updates also work when the Flatpak is installed system-wide, or when the Flatpak portal refuses the update: then the app runs `flatpak update` on the computer itself.

### Internal changes

- The debug report shows the AppArmor profile the app runs under.


## [0.1.20](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.20) (2026-12-15)

### Documentation

- A change log for every version, in `CHANGES.md` and on the website's Changes page, made with towncrier. Each version links to its GitHub release.


## [0.1.19](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.19) (2026-12-15)

### New features

- Every action (lock, standby, log out, restart, shut down) has a list of ways that are tried in order: systemd-logind, the desktop's session or power manager (GNOME, KDE Plasma, Xfce), and then `systemctl` or `loginctl` on the computer itself. New ways for other systems are one line each.
- When an action fails, the lock screen shows why below the countdown, including the programs that block standby.
- Automatic updates wait for an internet connection that is not mobile data, try again after a failed update, and look for a new version every 6 hours.

### Bug fixes

- Standby on Ubuntu: when AppArmor refuses the standby request from the Flatpak sandbox ("Failed to query AppArmor policy"), the app uses `systemctl suspend` on the computer itself.

### Security fixes

- New Flatpak permissions: `org.freedesktop.Flatpak` (run `systemctl` and `loginctl` outside the sandbox), `org.freedesktop.PowerManagement` and `--share=network` (only for the network monitor). Run `flatpak update` once by hand: the app can't update itself to a version with more permissions.


## [0.1.18](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.18) (2026-12-15)

### Bug fixes

- The lock screen takes the keyboard focus, so a typed code no longer goes into the program used before. It asks the window manager on start, whenever the window changes, and every second while the lock screen lacks the keyboard.


## [0.1.17](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.17) (2026-12-15)

### New features

- Settings → Report a problem: save a debug report to Downloads, open a new GitHub issue, or visit the website. The report contains the log and what the app knows about the computer, but no authenticator keys.
- `flatpak run io.github.childtimekeeper.ChildTimeKeeper --debug-report` prints the debug report.
- The app notices when the computer really was in standby. If an accepted standby does not happen within 20 seconds, it tries again. After waking up, the countdown starts again from the beginning.

### Documentation

- GitHub issue template that asks for the information needed to find a problem.

### Internal changes

- Every attempt of an action is logged with its exact error, and the programs that block it. The log is kept at most 4 × 1 MB.


## [0.1.16](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.16) (2026-12-15)

### Bug fixes

- A failed lock, standby, log out, restart or shutdown is tried again after 10 seconds instead of after the next countdown.


## [0.1.15](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.15) (2026-12-15)

### Documentation

- Website: a gallery of the app in its stages, made with `make gallery`.
- License: AGPL-3.0-or-later.


## [0.1.14](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.14) (2026-12-15)

### Bug fixes

- Voice messages: the minutes and the time of playing stay as set after a recording.


## [0.1.13](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.13) (2026-12-15)

### New features

- Reset the app from the command line: `flatpak run io.github.childtimekeeper.ChildTimeKeeper --reset`.


## [0.1.12](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.12) (2026-12-15)

### New features

- Settings → Reset: delete all settings and start again with the first setup.

### Documentation

- The rescue page explains how to reset the app. Uninstalling the Flatpak keeps the settings.


## [0.1.11](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.11) (2026-12-15)

### Documentation

- Website: an Install button that downloads the `.flatpakref` for the software center, like on Flathub.


## [0.1.10](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.10) (2026-12-15)

### Documentation

- Website: the Flatpak section starts with a link to the official Flatpak setup guide.


## [0.1.9](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.9) (2026-12-15)

### Documentation

- How to fix "public key not found" when an older remote without the key exists.

### Security fixes

- The signing key of the Flatpak repository is published with its fingerprint, on the website and in the README. The release fails if the repository is ever signed with another key.


## [0.1.8](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.8) (2026-12-15)

### New features

- Closing the window while the settings are open closes the settings and minimizes the window (or shows the lock screen if the time is up).


## [0.1.7](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.7) (2026-12-15)

### Documentation

- Website: the install commands with `flatpak remote-add` come first.

### Internal changes

- The website deploy waits until GitHub lists the upload.


## [0.1.6](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.6) (2026-12-15)

### Documentation

- Website: a rescue page for when the computer can't be unlocked.


## [0.1.5](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.5) (2026-12-15)

### Bug fixes

- An update never restarts the app during the first setup or while the settings are open.


## [0.1.4](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.4) (2026-12-15)

### New features

- Power menu at the bottom left of the lock screen: shut down, standby, restart, lock, log out.
- Below the countdown the lock screen says what happens, for example "seconds until standby".
- Log out and restart can be chosen as the action when the time is up.


## [0.1.3](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.3) (2026-12-15)

### New features

- Each wrong code makes the next try wait half a second. There is no counter and no limit of tries.


## [0.1.2](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.2) (2026-12-15)

### New features

- A code keeps working for 3 minutes after the phone shows the next one.

### Internal changes

- A late release never replaces a newer website.

### Security fixes

- Exporting the settings needs a password of at least 8 characters.


## [0.1.1](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.1) (2026-12-14)

### New features

- Back and Undo for every choice in the setup and the settings, until the settings are closed.

### Bug fixes

- An update keeps the settings: the settings of the first version are taken over, and a computer that was set up again offers to restore them.


## [0.1.0](https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v0.1.0) (2026-12-14)

### New features

- First release: the computer is blocked when the screen time is over, and a parent unlocks it with a code from an authenticator app.
- Sessions with their own minutes and codes, one settings code, voice messages, and lock, standby or shutdown when the time is up.
- The first start offers to import the settings from another computer; settings can be exported with a password.
- Flatpak for Linux from a signed repository on the website, which updates itself; a Windows program.
