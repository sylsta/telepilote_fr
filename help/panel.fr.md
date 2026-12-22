# Le panneau

Le panneau **Télépilote FR** regroupe les fonctions de l'extension, un
onglet par fonction. Affichez-le ou masquez-le avec le bouton de la barre
d'outils, *Extensions > Télépilote FR > Télépilote FR*, ou *Vue > Panneaux*.
Les réglages se trouvent dans les options de QGIS : voir
[Réglages et bibliothèques](settings.md).

## Emplacement

- **Avec FlyPath** : la première fois, le panneau se place en onglet à côté
  de celui de FlyPath, l'onglet de FlyPath restant au premier plan. Cliquez
  sur l'onglet *Télépilote FR*, en bas de la zone des panneaux, pour passer
  de l'un à l'autre.
- **Sans FlyPath** : le panneau se place à droite de la fenêtre de QGIS.

Vous pouvez ensuite le déplacer, le détacher ou l'empiler avec d'autres
panneaux : QGIS mémorise la disposition de ses panneaux, et Télépilote FR ne
replace plus jamais son panneau automatiquement.

## Onglets

| Onglet | Contenu |
| --- | --- |
| Couches | les [couches](layers.md) utiles pour préparer un vol, ajoutées au projet en un clic, et l'import des zones géographiques UAS du SIA |
| Zones de vol | les [zones de vol](zones.md) de l'équipe : sites utilisés régulièrement, avec leur contour, leurs points de décollage et leur hauteur maximale, affichés sur la carte ; leurs démarches avec leurs échéances, et le périmètre sans personnes non impliquées autour d'elles |
| Point | le [point de décollage](point.md), choisi une fois, avec deux sections : Vérifications ([ce que disent les données](verification.md) en ce point : zones UAS, restrictions, ZICAD, espaces protégés, distances, base Centipède, soleil) et Météo ([prévision](weather.md) heure par heure : vent à 10, 80 et 120 m, température, pluie ; flèches du vent et cartes AROME autour du point) |
| Mission | la [zone de la mission](mission.md), choisie une fois, avec quatre sections : Hors ligne ([zones hors ligne](offline.md) : les couches de la zone téléchargées pour le terrain, le projet basculé vers elles et inversement) et Données ([données à garder et à traiter](download.md) : modèles et nuages de points LiDAR HD, RGE ALTI, BD TOPO) et Vérifications (les mêmes [vérifications](verification.md) sur la zone), et Profil (le [profil](profile.md) de la mission FlyPath : sol, bâtiments et arbres, drone, obstacles) |
| Drones | trois sections : Inventaire (l'[inventaire des drones](drones.md) de l'équipe), Carnet de vol (les [vols](flights.md) de l'équipe, avec leurs totaux par drone) et Télépilotes (les [télépilotes](pilots.md) et leurs certificats) ; au-dessus, ce qui expire bientôt |

Au bout de la barre d'onglets, deux petits boutons : **?** (cette
documentation, et *À propos de Télépilote FR* : objet de l'extension, ses
limites, sources des données, liens vers le code source) et l'engrenage
(les réglages). Les deux sont aussi dans *Extensions > Télépilote FR*.
