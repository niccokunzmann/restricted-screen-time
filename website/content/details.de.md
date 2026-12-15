---
title: Details
weight: 20
nav: false
---

Alles über Child Time Keeper im Detail. Die Kurzfassung steht unter
[So funktioniert es](../how-it-works/).

## Einrichten {#setting-up}

1. Installieren und starten Sie die App. Sie trägt sich selbst so ein, dass
   sie bei jeder Anmeldung startet.
2. Legen Sie die erste Sitzung an: Die App zeigt **zwei QR-Codes**, den
   Entsperrcode der Sitzung und den Einstellungscode des Computers. Scannen Sie
   beide mit der Authenticator-App. Die Einträge sind nach der Sitzung, ihrer
   Zeit und dem Laptop benannt, zum Beispiel
   `Unlock Homework (30 min) kid@laptop`.
3. Geben Sie zur Bestätigung den aktuellen Code beider Einträge ein. Die
   Einstellungen öffnen sich.

Später hinzugefügte Sitzungen bekommen nur ihren eigenen Entsperrcode: Es gibt
einen einzigen Einstellungscode für alle.

## Wenn die Zeit um ist {#when-the-time-is-up}

Die App wechselt in den Vollbildmodus und bleibt im Vordergrund. Es gibt eine
Nachfrist (standardmäßig 60 Sekunden), um einen neuen Entsperrcode einzugeben.
Ein Countdown erscheint erst in den letzten Sekunden (standardmäßig 20). Wenn
die Nachfrist abläuft, wird die eingestellte Aktion ausgeführt:
**Bildschirm sperren**, **Standby**, **abmelden**, **neu starten** oder
**herunterfahren**, oder nichts (die Voreinstellung: Der Sperrbildschirm
bleibt). Unter dem Countdown steht, was passieren wird, zum Beispiel „Noch 10
Sekunden bis zum Herunterfahren“. Nachdem der Computer entsperrt oder aus dem
Standby geweckt wurde, beginnt der Ablauf von vorn.

Der Ein/Aus-Knopf unten links auf dem Sperrbildschirm öffnet ein Menü, um den
Computer sofort herunterzufahren, in den Standby zu versetzen, neu zu starten,
zu sperren oder sich abzumelden.

Ein Code funktioniert nur einmal, und noch bis zu 3 Minuten, nachdem das Handy den nächsten anzeigt, sodass Zeit zum Eintippen bleibt. Nach jedem falschen Code muss der nächste Versuch eine halbe Sekunde warten. Die Zahl der falschen Codes ist nicht begrenzt.

## Einstellungen {#settings}

Sie öffnen die Einstellungen, indem Sie statt eines Entsperrcodes einen
**Einstellungscode** eingeben.

| Einstellung | Werte |
| --- | --- |
| Name des Laptops | `user@laptop` |
| Standard-Entsperrzeit für neue Sitzungen | 1–1440 Minuten |
| App maximieren und im Vordergrund halten | ja / nein |
| Aktion nach der Nachfrist | Bildschirm sperren, Standby, abmelden, neu starten, herunterfahren, nichts (nur Überlagerung, Voreinstellung) |
| Sekunden bis zur Aktion (Nachfrist) | 10–600 Sekunden |
| Countdown anzeigen für die letzten | 1 Sekunde bis zur Länge der Nachfrist |
| Sperre pausieren | für 0–1440 Minuten (0 = bis zum Ausschalten) |
| Sitzungen | neue anlegen (neuer QR-Code), entfernen, jetzt entsperren, Authenticator einrichten (QR-Code erneut anzeigen) |
| Einstellungscode | Authenticator einrichten (QR-Code erneut anzeigen) |
| Sprachnachrichten | aufnehmen; X Minuten vor dem Sperren abspielen oder wenn die Sperre aktiv wird |
| Andere Computer | Einstellungen in eine Datei exportieren, eine Datei importieren |

Solange die Einstellungen geöffnet sind, wird der Computer nie gesperrt.

Fehler lassen sich rückgängig machen: **Zurück** führt beim Einrichten zum
vorherigen Schritt, und **Rückgängig** oben in den Einstellungen nimmt das
Entfernen einer Sitzung oder Sprachnachricht, einen Import, eine neue Sitzung
und gespeicherte Optionen zurück, bis die Einstellungen geschlossen werden.
Updates behalten alle Einstellungen.

## Updates {#updates}

Die Linux-Version (Flatpak) installiert Updates beim Start selbst und startet
dann mit der neuen Version neu. Mit dem Neustart wartet sie, solange die App
eingerichtet wird oder die Einstellungen geöffnet sind, damit dort nichts
Eingegebenes verloren geht. In den Einstellungen zeigt **Updates** die Version
an und kann nach Updates suchen. Unter Windows installieren Sie die neue
Version von dieser Website.

## Mehrere Computer {#several-computers}

Dieselben Sitzungen und Codes lassen sich auf mehreren Computern verwenden.
Exportieren Sie die Einstellungen auf einem Computer: Dabei wird eine
verschlüsselte Datei (mit einem Passwort Ihrer Wahl) im Download-Ordner
gespeichert. Kopieren Sie sie in den Download-Ordner des anderen Computers und
importieren Sie sie dort, beim ersten Start oder in den Einstellungen. Der Name
des Laptops und die Pause bleiben auf jedem Computer getrennt. Nachdem Sie die
Einstellungen geändert haben, exportieren und importieren Sie sie erneut.

## Grenzen {#limitations}

- Die App läuft als der angemeldete Benutzer. Ein Kind, das ein Terminal
  bedienen kann, kann sie beenden. Ein eigenes Konto ohne Administratorrechte
  für das Kind hilft.
- In einer reinen Wayland-Sitzung (ohne XWayland) können sich Apps nicht
  selbst in den Vollbildmodus zwingen. Sperren, Standby und Herunterfahren
  funktionieren trotzdem.
- Die Uhr des Handys darf nicht mehr als etwa 30 Sekunden vor der Uhr des
  Computers gehen.
