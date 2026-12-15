---
title: Rescue
weight: 2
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

1. Press **Ctrl + Alt + F2**. A black screen with a text login appears. If it
   doesn't, try **F3** to **F6**.
2. Log in with the user name and password of the account that the app blocks.
3. Stop the app for now. It starts again at the next login:

   ```
   flatpak kill io.github.childtimekeeper.ChildTimeKeeper
   ```

   Or remove the app completely:

   ```
   flatpak uninstall --user io.github.childtimekeeper.ChildTimeKeeper
   rm ~/.config/autostart/io.github.childtimekeeper.ChildTimeKeeper.desktop
   ```

   The settings stay in
   `~/.var/app/io.github.childtimekeeper.ChildTimeKeeper`, so installing the
   app again brings them back. To delete them too, add `--delete-data` to the
   `flatpak uninstall` command.
4. Type `exit`, then go back to the desktop with **Ctrl + Alt + F1**. On some
   computers it is **F7** or **F2**: try them in turn.

If the app was installed without `--user` (for all users), leave out `--user`
and run `sudo flatpak uninstall io.github.childtimekeeper.ChildTimeKeeper`.

## Windows

1. Press **Ctrl + Alt + Del** and open the **Task Manager**.
2. Find **ChildTimeKeeper** under *Processes*, select it and choose
   **End task**. The app starts again at the next login.
3. To stop it from starting: in the Task Manager, open **Startup apps**,
   select **Child Time Keeper** and choose **Disable**. To remove the app,
   delete the folder `%LOCALAPPDATA%\Programs\ChildTimeKeeper`.

## Afterwards

Set the app up again with a new phone: open the settings with the settings
code and choose **Configure authenticator** for each session and for the
settings code. If no code works at all, start again from scratch: remove the
app together with its settings (on Linux with `--delete-data`, on Windows also
delete the folder `%LOCALAPPDATA%\child-time-keeper`), install it again and choose
**No, set up this computer**. Or import settings exported earlier from another
computer.

Anyone who knows the account's password can do the same. Keep it away from
the child, or use a password only the parents know.
