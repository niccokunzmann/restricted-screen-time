---
title: Details
weight: 20
nav: false
---

Everything about Child Time Keeper in detail. The short version is on
[How it works](../how-it-works/).

## Setting up

1. Install and start the app. It registers itself to start at every login.
2. Register the first session: the app shows **two QR codes**, the session's
   unlock code and the settings code of the computer. Scan both with the
   authenticator app. The entries are named after the session, its time and
   the laptop, for example `Unlock Homework (30 min) kid@laptop`.
3. Enter the current code of both entries to confirm. The settings open.

Sessions added later only get their own unlock code: there is one settings
code for all of them.

## When the time is up

The app goes fullscreen and stays on top. There is a grace period (default
60 seconds) to enter a new unlock code. A countdown appears only in the last
seconds (default 20). When the grace period runs out, the configured action
runs: **lock screen**, **standby**, **log out**, **restart** or **shut down**,
or nothing (the default: the block screen stays). Below the countdown the
screen says what will happen, for example "10 seconds until shutdown". After
the computer is unlocked or woken up, the cycle starts again.

The power button at the bottom left of the block screen opens a menu to shut
down, go to standby, restart, lock or log out right away.

A code works only once, and up to 3 minutes after the phone shows the next one, so there is time to type it in. After each wrong code, the next try has to wait half a second. There is no limit on wrong codes.

## Settings

Open the settings by entering a **settings code** instead of an unlock code.

| Setting | Values |
| --- | --- |
| Laptop name | `user@laptop` |
| Default unlock time for new sessions | 1–1440 minutes |
| Maximize the app and keep it in the foreground | yes / no |
| Action after the grace period | lock screen, standby, log out, restart, shut down, nothing (overlay only, default) |
| Seconds until the action (grace period) | 10–600 seconds |
| Show the countdown for the last | 1 second up to the grace period |
| Pause blocking | for 0–1440 minutes (0 = until switched off) |
| Sessions | register new ones (new QR code), remove, unlock now, configure authenticator (show the QR code again) |
| Settings code | configure authenticator (show the QR code again) |
| Voice messages | record; play X minutes before the lock or when it becomes active |
| Other computers | export the settings to a file, import a file |

While the settings are open, the computer is never locked.

Mistakes can be taken back: **Back** returns to the previous step while setting
up, and **Undo** at the top of the settings takes back removing a session or a
voice message, an import, a new session and saved options, until the settings
are closed. Updates keep all settings.

## Updates

The Linux (Flatpak) version installs updates by itself when it starts and then
restarts into the new version. It waits with the restart while the app is being
set up or the settings are open, so nothing entered there is lost. In the settings, **Updates** shows the version
and can check for updates. On Windows, install the new version from
this website.

## Several computers

The same sessions and codes can be used on several computers. Export the
settings on one computer: this saves an encrypted file (with a password you
choose) in the Downloads folder. Copy it to the Downloads folder of the other
computer and import it there, on the first start or in the settings. The laptop
name and the pause stay separate on each computer. After changing the settings,
export and import again.

## Limitations

- The app runs as the logged-in user. A child who can use a terminal can
  stop it. A separate non-admin account for the child helps.
- On a pure Wayland session (without XWayland) apps can't force themselves
  fullscreen. Lock, standby and shutdown still work.
- The phone's clock must not be more than about 30 seconds ahead of the
  computer's clock.
