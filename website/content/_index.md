---
title: Child Time Keeper
---

# Screen time, unlocked by a parent's 6-digit code

**Child Time Keeper** starts when the computer starts and blocks it when the
allowed time is used up. A parent unlocks it with a 6-digit code from an
authenticator app on their phone (Google Authenticator, Microsoft
Authenticator, Aegis, FreeOTP, 2FAS, ...). No account, no cloud, no internet
connection needed.

- **Sessions:** for example "Homework, 30 min" or "Gaming, 60 min". Each
  session has its own unlock code.
- **One separate settings code**, so the unlock codes can't be used to change
  the settings.
- **Several computers:** export the settings to an encrypted file and import it
  on another computer to use the same codes.
- **When the time is up:** fullscreen block screen, then lock, standby, log
  out, restart or shut down.
- **Voice reminders** recorded by a parent, played before the lock.

Runs on Linux and Windows (macOS is paused for now). [Install](install/) it, see [how it works](how-it-works/), or, if locked out, the [rescue](rescue/) page.
