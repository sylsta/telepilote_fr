# Télépilote FR

**Télépilote FR** est une extension QGIS 3 / QGIS 4 pour préparer des vols
de drone en France : les données du site, ce qu'elles disent, les
démarches à prévoir, la météo, le terrain sans réseau, les drones et les
vols de l'équipe.

Elle ajoute à QGIS un **panneau Télépilote FR**. Quand le planificateur de
missions [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) est installé,
le panneau s'ouvre en onglet à côté de celui de FlyPath et lit sa mission
(point de décollage, zone, points de passage) ; Télépilote FR fonctionne
aussi sans FlyPath.

!!! warning "Outil non officiel"
    Télépilote FR affiche des données ouvertes officielles mais ne donne
    aucune autorisation. « Rien trouvé » ne veut jamais dire qu'un vol est
    permis : vérifier la réglementation en vigueur, y compris les zones
    géographiques UAS, et décider de voler restent de la responsabilité du
    télépilote.

## Le panneau, onglet par onglet

**Couches** : les [couches](layers.md) utiles pour préparer un vol,
ajoutées au projet en un clic : zones géographiques UAS du SIA (importées
depuis leur fichier officiel), restrictions drones, zones interdites à la
captation aérienne (ZICAD), espaces protégés, zones d'habitation et zones
d'activité, obstacles de la BD TOPO, bases RTK Centipède et leur portée,
géodésie, cadastre, forêts publiques et limites administratives, relief
et fonds de carte ; chaque couche renvoie à la page de sa source.

**Zones de vol** : les [sites où l'équipe vole](zones.md), rangés dans les
bibliothèques : dessinés sur la carte, repris de la mission FlyPath ou d'un
objet sélectionné (une parcelle, une forêt…), avec leur contour, leurs
points de décollage, leur hauteur maximale et leur catégorie prévue,
affichés sur la carte ; le contour se modifie avec l'outil de sommets de
QGIS. Une zone sert ensuite aux onglets Point et Mission (son point de
décollage, son polygone), ses vérifications sont gardées avec elle avec
les démarches trouvées, la date limite de chacune découle des jours prévus
pour ses vols, le périmètre sans personnes non impliquées autour d'elle est
dessiné pour une catégorie, un drone et une hauteur (avec les routes et
bâtiments qui le traversent), et les vols notés y renvoient.

**Point** : le [point de décollage](point.md), choisi une fois (centre de
la carte, point cliqué, mission FlyPath ou zone de vol), pour deux sections :

- **Vérifications** : [ce que disent les données](verification.md) en ce
  point pour un jour donné (zones UAS, restrictions, ZICAD, espaces
  protégés, forêts publiques, distances aux zones d'habitation, sites et
  obstacles, base Centipède la plus proche, heures du soleil), les
  **démarches à prévoir** avec leurs liens officiels, les **contacts** de
  la mairie, de la gendarmerie et de la police, une **fiche PDF**, et le
  vol noté dans le carnet ;
- **Météo** : la [prévision](weather.md) heure par heure (vent à 10, 80 et
  120 m, température, pluie), des **flèches du vent** autour du point et, avec
  une clé de Météo-France, les **cartes AROME**.

**Mission** : la [zone de la mission](mission.md), choisie une fois (rectangle
tracé, vue de la carte, mission FlyPath ou polygone d'une zone de vol),
pour quatre sections :

- **Hors ligne** : ses couches téléchargées, et le projet basculé vers les
  copies locales, pour [travailler sur le terrain sans réseau](offline.md) ;
- **Données** : ses [données à garder et à traiter](download.md) : modèles
  et nuages de points LiDAR HD, RGE ALTI, BD TOPO ;
- **Vérifications** : les mêmes [vérifications](verification.md) sur
  toute la zone ;
- **Profil** : [le sol, les bâtiments et les arbres, et le
  drone](profile.md) le long du trajet de la mission FlyPath, avec les
  obstacles et la limite de 120 m.

**Drones** : trois sections, sous une ligne qui liste ce qui expire bientôt :

- **Inventaire** : l'[inventaire des drones](drones.md) de l'équipe :
  modèle, classe, masse, numéro de série, numéro d'exploitant,
  enregistrement AlphaTango et dispositif de signalement électronique,
  avec des rappels des règles françaises et les vols et heures de chaque
  drone ;
- **Carnet de vol** : les [vols](flights.md) de l'équipe, avec leur drone,
  leur télépilote, leur lieu, leur catégorie et le résultat des
  vérifications ; export CSV et carte ;
- **Télépilotes** : les [télépilotes](pilots.md) de l'équipe et leurs
  certificats (OPEN A1/A3, OPEN A2, CATS…) avec leurs dates de fin de
  validité, vérifiés quand un vol est noté, comme les documents des drones
  (assurance, enregistrement, entretien).

Les données de l'équipe (drones, vols, zones de vol, télépilotes) sont
rangées dans des **bibliothèques** : une bibliothèque personnelle dans
votre profil QGIS, et des bibliothèques d'équipe, dossiers partagés par
votre équipe (typiquement avec Nextcloud). Voir [Réglages et
bibliothèques](settings.md).

## Par où commencer

- [Installation](installation.md)
- [Le panneau](panel.md)
- [Couches](layers.md)
- [Zones de vol](zones.md)
- [Point de décollage](point.md) : [vérifications](verification.md),
  [météo](weather.md)
- [Zone de mission](mission.md) : [hors ligne](offline.md),
  [données](download.md), [profil](profile.md)
- [Inventaire des drones](drones.md), [carnet de vol](flights.md),
  [télépilotes](pilots.md)
- [Réglages et bibliothèques](settings.md)
- [En cas de problème](troubleshooting.md)
