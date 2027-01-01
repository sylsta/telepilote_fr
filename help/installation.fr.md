# Installation

## Prérequis

| | |
| --- | --- |
| QGIS | 3.34 ou plus récent, QGIS 4 compris |
| FlyPath | facultatif : s'il est installé, le panneau s'ouvre à côté du sien |

## Depuis le gestionnaire d'extensions de QGIS

1. Ouvrez *Extensions > Installer/Gérer les extensions*.
2. Télépilote FR est pour l'instant une extension **expérimentale** : dans
   l'onglet *Paramètres*, cochez *Afficher les extensions expérimentales*.
3. Dans l'onglet *Toutes*, cherchez **Télépilote FR** et cliquez sur
   *Installer l'extension*.

## Depuis un fichier zip

Téléchargez `Telepilot_FR-X.Y.Z.zip` sur la
[page des versions](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/releases),
puis utilisez *Extensions > Installer/Gérer les extensions > Installer depuis
un ZIP*.

## Vérifier l'installation

- le menu *Extensions > Télépilote FR* et un bouton de barre d'outils (un
  drone blanc sur un carré bleu marine, avec une bande bleu, blanc, rouge)
  sont disponibles. Le bouton est dans la barre d'outils **Drones** ; sa
  flèche ouvre les missions ;
- le panneau **Télépilote FR** est affiché : à côté de celui de FlyPath si
  FlyPath est installé, à droite sinon.

## Premiers pas

La première fois que le panneau est affiché, si aucun drone ni télépilote
n'est enregistré, la fenêtre **Premiers pas** s'ouvre. Elle liste trois
points à régler une fois, chacun avec son bouton et un ✓ quand il est fait :

1. **Bibliothèque** : l'endroit où sont gardées les données. Si votre équipe
   partage déjà une bibliothèque synchronisée sur cet ordinateur par
   Nextcloud, son nom est donné : cliquez sur **Ajouter**, et les drones et
   télépilotes de l'équipe sont là sans rien saisir. Sinon, tout est gardé
   dans votre bibliothèque personnelle ; **Bibliothèque d'équipe…** ouvre les
   [réglages](settings.md) pour en créer ou en ajouter une partagée.
2. **Télépilote** : votre nom et vos [certificats](pilots.md), pour être
   prévenu avant leur expiration.
3. **Drone** : sa [fiche](drones.md), avec son modèle et sa classe : les
   règles à appliquer en dépendent.

**Plus tard** ferme la fenêtre ; elle ne s'ouvre plus d'elle-même. Pour la
rouvrir : **?** au bout de la barre d'onglets, puis *Premiers pas…*. Tant
qu'il manque un drone ou un télépilote, une ligne en haut de l'onglet
[Mission](mission.md) le dit, avec le bouton pour l'ajouter.

La fenêtre ne s'ouvre pas quand une bibliothèque de vos réglages ne peut pas
être lue (lecteur réseau débranché, fichiers de Nextcloud pas encore
téléchargés) : vos drones y sont peut-être, et la ligne de l'onglet Mission
dit de quelle bibliothèque il s'agit.

[![La fenêtre des Premiers pas](img/screenshots/fr/first-steps-window.png)](img/screenshots/fr/first-steps-window.png)

## Langue

L'interface suit la langue de QGIS : en français quand QGIS est en
français, en anglais sinon.

## Mise à jour et désinstallation

Les mises à jour sont proposées par le gestionnaire d'extensions.
Désinstaller l'extension laisse vos données en place.
