---
title: Notfallhilfe
weight: 3
---

## Wenn Sie den Computer nicht entsperren können {#when-you-cant-unlock-the-computer}

Wenn das Handy mit der Authenticator-App verloren ist oder die Codes nicht
funktionieren, kommen Sie trotzdem zurück zum Desktop. Beginnen Sie mit dem
sanftesten Schritt, der hilft.

Wenn Sie den **Einstellungscode** noch haben, verwenden Sie ihn: Geben Sie ihn
auf dem Sperrbildschirm ein, und pausieren Sie dann die Sperre oder wählen Sie
in den Einstellungen **App beenden (bis zur nächsten Anmeldung)**.

## Linux {#linux}

Die App läuft als der angemeldete Benutzer. Sie können sie daher von einer
Textkonsole desselben Benutzers aus beenden.

Zuerst vor Version 0.1.39 installiert? Dann heißt die App weiterhin `io.github.childtimekeeper.ChildTimeKeeper`: Verwenden Sie
diesen Namen in den Befehlen unten. `flatpak list --app` zeigt, welche Sie haben.

1. Drücken Sie **Ctrl + Alt + F2**. Ein schwarzer Bildschirm mit einer
   Text-Anmeldung erscheint. Wenn nicht, versuchen Sie **F3** bis **F6**.
2. Melden Sie sich mit dem Benutzernamen und Passwort des Kontos an, das die
   App sperrt.
3. Beenden Sie die App vorerst. Sie startet bei der nächsten Anmeldung wieder:

   ```
   flatpak kill io.github.niccokunzmann.ChildTimeKeeper
   ```

   Oder entfernen Sie die App vollständig:

   ```
   flatpak uninstall --user io.github.niccokunzmann.ChildTimeKeeper
   rm ~/.config/autostart/io.github.niccokunzmann.ChildTimeKeeper.desktop
   ```

   Beim Deinstallieren bleiben die Einstellungen erhalten. Wenn Sie die App
   erneut installieren, sind sie also wieder da. Um ganz von vorn zu beginnen,
   [setzen Sie die App zurück](#reset-the-app).
4. Geben Sie `exit` ein und kehren Sie mit **Ctrl + Alt + F1** zum Desktop
   zurück. Auf manchen Computern ist es **F7** oder **F2**: Probieren Sie sie
   nacheinander aus.

Wenn die App ohne `--user` (für alle Benutzer) installiert wurde, lassen Sie
`--user` weg und führen Sie
`sudo flatpak uninstall io.github.niccokunzmann.ChildTimeKeeper` aus.

## Windows {#windows}

1. Drücken Sie **Ctrl + Alt + Del** und öffnen Sie den **Task-Manager**.
2. Suchen Sie **ChildTimeKeeper** unter *Prozesse*, wählen Sie es aus und
   klicken Sie auf **Task beenden**. Die App startet bei der nächsten
   Anmeldung wieder.
3. Damit sie nicht mehr startet: Öffnen Sie im Task-Manager
   **Autostart-Apps**, wählen Sie **Child Time Keeper** aus und klicken Sie auf
   **Deaktivieren**. Um die App zu entfernen, löschen Sie den Ordner
   `%LOCALAPPDATA%\Programs\ChildTimeKeeper`.

## Die App zurücksetzen {#reset-the-app}

Das Zurücksetzen löscht alle Einstellungen der App auf diesem Computer: die
Sitzungen, den Einstellungscode, die Sprachnachrichten und die verbleibende
Zeit. Die Einträge in der Authenticator-App auf dem Handy funktionieren dann
nicht mehr; löschen Sie sie dort ebenfalls. Beim nächsten Start fragt die App
erneut, wie sie eingerichtet werden soll.

Deinstallieren und erneutes Installieren setzt die App **nicht** zurück: Die
Einstellungen bleiben erhalten, bis Sie sie löschen.

Mit dem Einstellungscode: Öffnen Sie die Einstellungen, wählen Sie ganz unten
**App zurücksetzen...** und bestätigen Sie mit **Jetzt zurücksetzen**. Ohne
ihn löschen Sie die Einstellungen wie folgt.

### Linux {#linux-1}

In einem Terminal oder auf der Textkonsole (siehe [Linux](#linux) oben):

```
flatpak kill io.github.niccokunzmann.ChildTimeKeeper
flatpak run io.github.niccokunzmann.ChildTimeKeeper --reset
```

Bevor etwas gelöscht wird, werden Sie gebeten, `reset` einzugeben. Starten Sie
die App danach wieder aus dem App-Menü, oder melden Sie sich neu an.

Dasselbe von Hand:
`rm -r ~/.var/app/io.github.niccokunzmann.ChildTimeKeeper` löscht den
Ordner mit den Einstellungen. Um stattdessen die App zu deinstallieren und ihre
Einstellungen in einem Schritt zu löschen:

```
flatpak uninstall --user --delete-data io.github.niccokunzmann.ChildTimeKeeper
```

Ohne Flatpak installiert (`make install`)? Führen Sie
`child-time-keeper --reset` aus. Die Einstellungen liegen in
`~/.config/child-time-keeper`.

### Windows {#windows-1}

1. Beenden Sie die App im Task-Manager (siehe [Windows](#windows) oben).
2. Drücken Sie **Windows + R**, geben Sie `%LOCALAPPDATA%` ein und löschen Sie
   den Ordner **child-time-keeper**.
3. Starten Sie die App erneut.

## Danach {#afterwards}

Richten Sie die App mit einem neuen Handy neu ein: Öffnen Sie die Einstellungen
mit dem Einstellungscode und wählen Sie **Authenticator einrichten** für jede
Sitzung und für den Einstellungscode. Wenn gar kein Code mehr funktioniert,
[setzen Sie die App zurück](#reset-the-app) und richten Sie sie neu ein, oder
importieren Sie Einstellungen, die Sie früher auf einem anderen Computer
exportiert haben.

Jeder, der das Passwort des Kontos kennt, kann dasselbe tun. Halten Sie es vom
Kind fern, oder verwenden Sie ein Passwort, das nur die Eltern kennen.

## Problem melden {#report-a-problem}

1. Öffnen Sie die Einstellungen und wählen Sie
   **Problem melden → Fehlerbericht speichern**. Der Bericht wird in Ihrem
   Download-Ordner gespeichert. Er enthält das Protokoll der App und das, was
   die App über diesen Computer weiß, aber keine Authenticator-Schlüssel.
   Wenn die App nicht startet, erstellen Sie ihn in einem Terminal:
   ```
   flatpak run io.github.niccokunzmann.ChildTimeKeeper --debug-report > report.txt
   ```
2. Wählen Sie in den Einstellungen **Problem melden**, oder eröffnen Sie ein
   [neues Issue auf GitHub](https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose),
   und hängen Sie den Bericht an.
