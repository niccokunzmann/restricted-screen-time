---
title: Dépannage
weight: 3
---

## Quand vous ne pouvez pas déverrouiller l'ordinateur {#when-you-cant-unlock-the-computer}

Si le téléphone avec l'application d'authentification est perdu, ou si les
codes ne fonctionnent pas, vous pouvez quand même revenir au bureau. Commencez
par l'étape la plus douce qui suffit.

Si vous avez encore le **code des réglages**, utilisez-le : saisissez-le sur
l'écran de blocage, puis mettez le blocage en pause ou choisissez
**Quitter l'app (jusqu'à la prochaine connexion)** dans les réglages.

## Linux {#linux}

L'app tourne sous l'utilisateur connecté : vous pouvez donc l'arrêter depuis
une console texte du même utilisateur.

Installée pour la première fois avant la version 0.1.38 ? L'app s'appelle toujours `io.github.childtimekeeper.ChildTimeKeeper` : utilisez
ce nom dans les commandes ci-dessous. `flatpak list --app` indique laquelle vous avez.

1. Appuyez sur **Ctrl + Alt + F2**. Un écran noir avec une connexion en mode
   texte apparaît. Sinon, essayez **F3** à **F6**.
2. Connectez-vous avec le nom d'utilisateur et le mot de passe du compte que
   l'app bloque.
3. Arrêtez l'app pour le moment. Elle redémarre à la prochaine connexion :

   ```
   flatpak kill io.github.niccokunzmann.ChildTimeKeeper
   ```

   Ou supprimez complètement l'app :

   ```
   flatpak uninstall --user io.github.niccokunzmann.ChildTimeKeeper
   rm ~/.config/autostart/io.github.niccokunzmann.ChildTimeKeeper.desktop
   ```

   La désinstallation conserve les réglages : si vous réinstallez l'app, vous
   les retrouvez. Pour repartir de zéro, [réinitialisez l'app](#reset-the-app).
4. Tapez `exit`, puis revenez au bureau avec **Ctrl + Alt + F1**. Sur certains
   ordinateurs, c'est **F7** ou **F2** : essayez-les l'une après l'autre.

Si l'app a été installée sans `--user` (pour tous les utilisateurs), omettez
`--user` et lancez `sudo flatpak uninstall io.github.niccokunzmann.ChildTimeKeeper`.

## Windows {#windows}

1. Appuyez sur **Ctrl + Alt + Del** et ouvrez le **Gestionnaire des tâches**.
2. Cherchez **ChildTimeKeeper** sous *Processus*, sélectionnez-le et choisissez
   **Fin de tâche**. L'app redémarre à la prochaine connexion.
3. Pour l'empêcher de démarrer : dans le Gestionnaire des tâches, ouvrez
   **Applications de démarrage**, sélectionnez **Child Time Keeper** et
   choisissez **Désactiver**. Pour supprimer l'app, supprimez le dossier
   `%LOCALAPPDATA%\Programs\ChildTimeKeeper`.

## Réinitialiser l'app {#reset-the-app}

La réinitialisation supprime tous les réglages de l'app sur cet ordinateur :
les sessions, le code des réglages, les messages vocaux et le temps restant.
Les entrées de l'application d'authentification sur le téléphone cessent de
fonctionner ; supprimez-les là aussi. Au démarrage suivant, l'app demande à
nouveau comment la configurer.

Désinstaller puis réinstaller l'app ne la réinitialise **pas** : les réglages
sont conservés jusqu'à ce que vous les supprimiez.

Avec le code des réglages : ouvrez les réglages, choisissez
**Réinitialiser l'app...** en bas et confirmez avec
**Réinitialiser maintenant**. Sans lui, supprimez les réglages comme suit.

### Linux {#linux-1}

Dans un terminal, ou sur la console texte (voir [Linux](#linux) plus haut) :

```
flatpak kill io.github.niccokunzmann.ChildTimeKeeper
flatpak run io.github.niccokunzmann.ChildTimeKeeper --reset
```

Elle vous demande de taper `reset` avant de supprimer quoi que ce soit.
Ensuite, relancez l'app depuis le menu des applications, ou reconnectez-vous.

La même chose à la main : `rm -r ~/.var/app/io.github.niccokunzmann.ChildTimeKeeper`
supprime le dossier des réglages. Pour désinstaller l'app et supprimer ses
réglages en une seule étape :

```
flatpak uninstall --user --delete-data io.github.niccokunzmann.ChildTimeKeeper
```

Installée sans Flatpak (`make install`) ? Lancez `child-time-keeper --reset`.
Les réglages se trouvent dans `~/.config/child-time-keeper`.

### Windows {#windows-1}

1. Arrêtez l'app dans le Gestionnaire des tâches (voir [Windows](#windows)
   plus haut).
2. Appuyez sur **Windows + R**, saisissez `%LOCALAPPDATA%` et supprimez le
   dossier **child-time-keeper**.
3. Relancez l'app.

## Ensuite {#afterwards}

Configurez à nouveau l'app avec un nouveau téléphone : ouvrez les réglages
avec le code des réglages et choisissez **Configurer l'authentificateur** pour
chaque session et pour le code des réglages. Si aucun code ne fonctionne,
[réinitialisez l'app](#reset-the-app) et configurez-la à nouveau, ou importez
des réglages exportés auparavant depuis un autre ordinateur.

Toute personne qui connaît le mot de passe du compte peut faire de même.
Gardez-le hors de portée de l'enfant, ou utilisez un mot de passe que seuls
les parents connaissent.

## Signaler un problème {#report-a-problem}

1. Ouvrez les réglages et choisissez
   **Signaler un problème → Enregistrer le rapport de débogage**. Le rapport
   est enregistré dans votre dossier Téléchargements. Il contient le journal
   de l'app et ce que l'app sait de cet ordinateur, mais aucune clé
   d'authentification. Si l'app ne démarre pas, créez-le dans un terminal :
   ```
   flatpak run io.github.niccokunzmann.ChildTimeKeeper --debug-report > report.txt
   ```
2. Choisissez **Signaler un problème** dans les réglages, ou ouvrez un
   [nouveau ticket sur GitHub](https://github.com/niccokunzmann/restricted-screen-time/issues/new/choose),
   et joignez-y le rapport.
