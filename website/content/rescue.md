---
title: Rescue
weight: 3
---

## When you can't unlock the computer

If the phone with the authenticator app is lost, or the codes don't work, you
can still get back to the desktop. Start with the gentlest step that helps.

If you still have the **settings code**, use it: enter it on the block screen,
then pause the blocking or choose **Quit app (until next login)** in the
settings.

## Linux

The app runs as the logged-in user, so you can stop it from a text console of
the same user.

First installed before version 0.1.38? Then the app is still called `io.github.childtimekeeper.ChildTimeKeeper`: use that
name in the commands below. `flatpak list --app` shows which one you have.

1. Press **Ctrl + Alt + F2**. A black screen with a text login appears. If it
   doesn't, try **F3** to **F6**.
2. Log in with the user name and password of the account that the app blocks.
3. Stop the app for now. It starts again at the next login:

   ```
   flatpak kill io.github.niccokunzmann.ChildTimeKeeper
   ```

   Or remove the app completely:

   ```
   flatpak uninstall --user io.github.niccokunzmann.ChildTimeKeeper
   rm ~/.config/autostart/io.github.niccokunzmann.ChildTimeKeeper.desktop
   ```

   Uninstalling keeps the settings, so installing the app again brings them
   back. To start from scratch, [reset the app](#reset-the-app).
4. Type `exit`, then go back to the desktop with **Ctrl + Alt + F1**. On some
   computers it is **F7** or **F2**: try them in turn.

If the app was installed without `--user` (for all users), leave out `--user`
and run `sudo flatpak uninstall io.github.niccokunzmann.ChildTimeKeeper`.

## Windows

1. Press **Ctrl + Alt + Del** and open the **Task Manager**.
2. Find **ChildTimeKeeper** under *Processes*, select it and choose
   **End task**. The app starts again at the next login.
3. To stop it from starting: in the Task Manager, open **Startup apps**,
   select **Child Time Keeper** and choose **Disable**. To remove the app,
   delete the folder `%LOCALAPPDATA%\Programs\ChildTimeKeeper`.

## Reset the app

Resetting deletes all settings of the app on this computer: the sessions, the
settings code, the voice messages and the remaining time. The authenticator
entries on the phone stop working; delete them there too. At the next start
the app asks again how to set it up.

Uninstalling and installing the app again does **not** reset it: the settings
are kept until you delete them.

With the settings code: open the settings, choose **Reset app...** at the
bottom and confirm with **Reset now**. Without it, delete the settings as
follows.

### Linux

In a terminal, or on the text console (see [Linux](#linux) above):

```
flatpak kill io.github.niccokunzmann.ChildTimeKeeper
flatpak run io.github.niccokunzmann.ChildTimeKeeper --reset
```

It asks you to type `reset` before it deletes anything. Then start the app
again from the app menu, or log in again.

The same by hand: `rm -r ~/.var/app/io.github.niccokunzmann.ChildTimeKeeper`
deletes the settings folder. To uninstall the app and delete its settings in
one step instead:

```
flatpak uninstall --user --delete-data io.github.niccokunzmann.ChildTimeKeeper
```

Installed without Flatpak (`make install`)? Run `child-time-keeper --reset`.
The settings are in `~/.config/child-time-keeper`.

### Windows

1. End the app in the Task Manager (see [Windows](#windows) above).
2. Press **Windows + R**, enter `%LOCALAPPDATA%` and delete the folder
   **child-time-keeper**.
3. Start the app again.

## Afterwards

Set the app up again with a new phone: open the settings with the settings
code and choose **Configure authenticator** for each session and for the
settings code. If no code works at all, [reset the app](#reset-the-app) and
set it up again, or import settings exported earlier from another computer.

Anyone who knows the account's password can do the same. Keep it away from
the child, or use a password only the parents know.

## Report a problem

1. Open the settings and choose **Report a problem → Save debug report**.
   The report is saved in your Downloads folder. It contains the app's log
   and what the app knows about this computer, but no authenticator keys.
   If the app does not start, create it in a terminal:
   ```
   flatpak run io.github.niccokunzmann.ChildTimeKeeper --debug-report > report.txt
   ```
2. Choose **Report a problem** in the settings, or open a
   [new issue on GitHub](https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose),
   and attach the report.
