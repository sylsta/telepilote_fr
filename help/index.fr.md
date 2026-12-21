# Télépilote FR

**Télépilote FR** est une extension QGIS 3 / QGIS 4 pour préparer des vols
de drone en France.

Elle ajoute à QGIS un **panneau Télépilote FR**. Quand le planificateur de
missions [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) est installé,
le panneau s'ouvre en onglet à côté de celui de FlyPath ; Télépilote FR
fonctionne aussi sans FlyPath.

Sa page **Drones** contient l'[inventaire des drones](drones.md) de
l'équipe : modèle, classe, masse, numéro de série, numéro d'exploitant,
enregistrement AlphaTango et dispositif de signalement électronique, avec
des rappels des règles françaises.

Ses données sont rangées dans des **bibliothèques** : une bibliothèque
personnelle dans votre profil QGIS, et des bibliothèques d'équipe, dossiers
partagés par votre équipe (typiquement avec Nextcloud), que Télépilote FR
trouve dans vos dossiers Nextcloud. Voir
[Réglages et bibliothèques](settings.md).

Sa page **Couches** ajoute au projet, en un clic, les
[couches](layers.md) utiles pour préparer un vol : zones géographiques UAS
du SIA, restrictions drones, zones interdites à la captation aérienne
(ZICAD), espaces protégés, zones d'habitation et
sites sensibles, obstacles de la BD TOPO, bases RTK Centipède et leur
portée, géodésie, cadastre et limites administratives, relief et fonds de
carte ; chaque couche renvoie à la page de sa source.

Sa page **Téléchargement** récupère des
données d'une zone à garder et à traiter : modèles et nuages de points
LiDAR HD, RGE ALTI, BD TOPO ([téléchargement](download.md)).

Sa page **Point** porte sur le [point de décollage](point.md), choisi une
fois : ce que disent les données en ce point (zones UAS, restrictions
drones, ZICAD, espaces protégés, distance aux zones d'habitation, sites et
obstacles alentour, base Centipède la plus proche, heures du soleil :
[vérifications](verification.md)), et la prévision du vent, heure par
heure, à 10, 80 et 120 m au-dessus du sol ([vent](wind.md)).

Sa page **Hors ligne** télécharge les couches du projet pour une zone, et
fait basculer le projet vers les copies locales, pour
[travailler sur le terrain sans réseau](offline.md).

!!! warning "Outil non officiel"
    Télépilote FR affiche des données ouvertes officielles mais ne donne
    aucune autorisation. Vérifier la réglementation en vigueur, y compris
    les zones géographiques UAS, reste de la responsabilité du télépilote.

## Par où commencer

- [Installation](installation.md)
- [Le panneau](panel.md)
- [Inventaire des drones](drones.md)
- [Couches](layers.md)
- [Téléchargement](download.md)
- [Point de décollage](point.md) : [vérifications](verification.md), [vent](wind.md)
- [Travailler hors ligne](offline.md)
- [Réglages et bibliothèques](settings.md)
- [En cas de problème](troubleshooting.md)
