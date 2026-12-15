---
title: Détails
weight: 20
nav: false
---

Tout sur Child Time Keeper, en détail. La version courte se trouve sur
[Comment ça marche](../how-it-works/).

## Configuration {#setting-up}

1. Installez et lancez l'app. Elle s'inscrit pour démarrer à chaque connexion.
2. Enregistrez la première session : l'app affiche **deux QR codes**, le code
   de déverrouillage de la session et le code des réglages de l'ordinateur.
   Scannez-les tous les deux avec l'application d'authentification. Les
   entrées portent le nom de la session, sa durée et le nom de l'ordinateur,
   par exemple `Unlock Homework (30 min) kid@laptop`.
3. Saisissez le code actuel des deux entrées pour confirmer. Les réglages
   s'ouvrent.

Les sessions ajoutées plus tard reçoivent seulement leur propre code de
déverrouillage : il y a un seul code des réglages pour toutes.

## Quand le temps est écoulé {#when-the-time-is-up}

L'app passe en plein écran et reste au premier plan. Un délai de grâce (par
défaut 60 secondes) permet de saisir un nouveau code de déverrouillage. Un
compte à rebours n'apparaît que pendant les dernières secondes (par défaut 20).
Quand le délai de grâce est écoulé, l'action configurée s'exécute :
**verrouiller l'écran**, **mettre en veille**, **se déconnecter**,
**redémarrer** ou **éteindre**, ou rien (par défaut : l'écran de blocage
reste affiché). Sous le compte à rebours, l'écran indique ce qui va se passer,
par exemple « Arrêt dans 10 secondes ». Une fois l'ordinateur déverrouillé ou
sorti de veille, le cycle recommence.

Le bouton d'alimentation en bas à gauche de l'écran de blocage ouvre un menu
pour éteindre, mettre en veille, redémarrer, verrouiller ou se déconnecter
tout de suite.

Un code ne fonctionne qu'une seule fois, et jusqu'à 3 minutes après que le téléphone a affiché le suivant : cela laisse le temps de le saisir. Après chaque code erroné, il faut attendre une demi-seconde avant l'essai suivant. Le nombre de codes erronés n'est pas limité.

## Réglages {#settings}

Ouvrez les réglages en saisissant un **code des réglages** à la place d'un
code de déverrouillage.

| Réglage | Valeurs |
| --- | --- |
| Nom de l'ordinateur | `user@laptop` |
| Durée de déverrouillage par défaut des nouvelles sessions | 1–1440 minutes |
| Agrandir l'app et la garder au premier plan | oui / non |
| Action après le délai de grâce | verrouiller l'écran, mettre en veille, se déconnecter, redémarrer, éteindre, rien (superposition seulement, par défaut) |
| Secondes avant l'action (délai de grâce) | 10–600 secondes |
| Afficher le compte à rebours pendant les dernières | 1 seconde jusqu'au délai de grâce |
| Mettre le blocage en pause | pendant 0–1440 minutes (0 = jusqu'à désactivation) |
| Sessions | en enregistrer de nouvelles (nouveau QR code), supprimer, déverrouiller maintenant, configurer l'authentificateur (afficher à nouveau le QR code) |
| Code des réglages | configurer l'authentificateur (afficher à nouveau le QR code) |
| Messages vocaux | enregistrer ; jouer X minutes avant le verrouillage ou au moment où il s'active |
| Autres ordinateurs | exporter les réglages dans un fichier, importer un fichier |

Tant que les réglages sont ouverts, l'ordinateur n'est jamais verrouillé.

Les erreurs peuvent être annulées : **Retour** revient à l'étape précédente
pendant la configuration, et **Annuler** en haut des réglages annule la
suppression d'une session ou d'un message vocal, une importation, une nouvelle
session et les options enregistrées, jusqu'à la fermeture des réglages. Les
mises à jour conservent tous les réglages.

## Mises à jour {#updates}

La version Linux (Flatpak) installe les mises à jour d'elle-même au démarrage,
puis redémarre dans la nouvelle version. Elle attend pour redémarrer tant que
l'app est en cours de configuration ou que les réglages sont ouverts, afin que
rien de ce qui y a été saisi ne soit perdu. Dans les réglages, **Mises à jour**
affiche la version et permet de rechercher des mises à jour. Sous Windows,
installez la nouvelle version depuis ce site.

## Plusieurs ordinateurs {#several-computers}

Les mêmes sessions et les mêmes codes peuvent servir sur plusieurs
ordinateurs. Exportez les réglages sur un ordinateur : cela enregistre un
fichier chiffré (avec un mot de passe de votre choix) dans le dossier
Téléchargements. Copiez-le dans le dossier Téléchargements de l'autre
ordinateur et importez-le là-bas, au premier démarrage ou dans les réglages.
Le nom de l'ordinateur et la pause restent propres à chaque ordinateur. Après
avoir modifié les réglages, exportez et importez à nouveau.

## Limites {#limitations}

- L'app tourne sous l'utilisateur connecté. Un enfant qui sait utiliser un
  terminal peut l'arrêter. Un compte séparé, sans droits d'administrateur,
  pour l'enfant est utile.
- Dans une session Wayland pure (sans XWayland), les applications ne peuvent
  pas se forcer en plein écran. Le verrouillage, la mise en veille et l'arrêt
  fonctionnent quand même.
- L'horloge du téléphone ne doit pas avancer de plus d'environ 30 secondes sur
  celle de l'ordinateur.
