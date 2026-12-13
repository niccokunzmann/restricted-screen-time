---
title: How it works
weight: 1
---

## Setting up

1. Install and start the app. It registers itself to start at every login.
2. Register the first session: the app shows **two QR codes**. Scan both with
   the authenticator app. The entries are named after the session, its time
   and the laptop, for example `Unlock Homework (30 min) kid@laptop`.
3. Enter the current code of both entries to confirm. The settings open.

## When the time is up

The app goes fullscreen and stays on top. There is a grace period (default
60 seconds) to enter a new unlock code. A countdown appears only in the last
seconds (default 20). When the grace period runs out, the configured action
runs: **lock screen**, **standby** or **shut down**. After the computer is
unlocked or woken up, the cycle starts again.

A code works only once. After 5 wrong codes there is a 30 second pause.

## Settings

Open the settings by entering a **settings code** instead of an unlock code.

| Setting | Values |
| --- | --- |
| Laptop name | `user@laptop` |
| Default unlock time for new sessions | 1–1440 minutes |
| Maximize the app and keep it in the foreground | yes / no |
| Action after the grace period | lock screen, standby, shut down, nothing |
| Lock after (grace period) | 10–600 seconds |
| Show the countdown for the last | 1 second up to the grace period |
| Pause blocking | for 0–1440 minutes (0 = until switched off) |
| Sessions | register new ones (new QR codes), remove, unlock now |
| Voice messages | record; play X minutes before the lock or when it becomes active |

## Limitations

- The app runs as the logged-in user. A child who can use a terminal can
  stop it. A separate non-admin account for the child helps.
- On a pure Wayland session (without XWayland) apps can't force themselves
  fullscreen. Lock, standby and shutdown still work.
- The phone's clock and the computer's clock must be within about 30 seconds
  of each other.
