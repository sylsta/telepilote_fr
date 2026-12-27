# Données de la zone

La page **Données à garder** de la section **Terrain** de l'onglet
[Mission](mission.md) récupère des données
sources de la zone à garder et à traiter pour votre propre travail, dans
votre bibliothèque personnelle. (Les zones géographiques UAS du SIA
s'importent dans l'onglet [Couches](layers.md#zones-geographiques-uas-du-sia).)
Elle complète la page **Couches hors ligne**, qui emporte des couches de cartes
sur le terrain.

[![La section Terrain, page Données à garder](img/screenshots/fr/mission-field-data-panel.png)](img/screenshots/fr/mission-field-data-panel.png)

## Modèles d'altitude : LiDAR HD et RGE ALTI

L'IGN publie les modèles du programme LiDAR HD au pas de 50 cm, en dalles
de 1 × 1 km en Lambert-93 : **terrain** (MNT, le sol seul), **surface**
(MNS, avec bâtiments et arbres) et **hauteur** (MNH, surface moins
terrain). Ils sont publiés progressivement : certaines zones n'ont pas
encore de dalles, et les zones interdites à la captation aérienne des
données (ZICAD) n'ont pas de valeurs. Le **RGE ALTI 1 m** est le modèle de
terrain de toute la France (plus mis à jour depuis 2024) : pour les zones
sans LiDAR HD, environ 4 Mo par km². Le **RGE ALTI 5 m** est le même
modèle rééchantillonné à 5 m par le service (proche du produit officiel
RGE ALTI 5 m, sans être lui), environ 0,16 Mo par km², pour les grandes
zones. Le **nuage de points** (points LiDAR HD classés, COPC LAZ) pèse de
500 Mo à 2 Go par km² : il compte 1 Go par dalle dans l'estimation, pour
les petites zones seulement. **BD TOPO** enregistre les couches BD TOPO
du catalogue pour la zone (bâtiments, lignes électriques, constructions
ponctuelles et linéaires, aérodromes et pistes, zones d'habitation et
d'activité) dans un seul GeoPackage, ajoutées au projet avec leurs styles
(comptées 2 Mo par km²).

1. Choisissez la **zone** en haut de l'onglet [Mission](mission.md) : un
   rectangle tracé sur la carte (**Tracer**), la vue de la carte, ou la
   mission FlyPath. Elle est entourée sur la carte, sans marge, tant que la
   section est affichée.
2. Donnez-lui un **nom** (rempli avec celui de la zone de vol ou de la mission
   FlyPath) et cochez les **modèles** voulus.
3. L'estimation donne le nombre de dalles de la grille et le volume au
   plus (16 Mo par dalle et par modèle LiDAR HD, 4 Mo pour le RGE ALTI).
   Elle est comparée aux limites des [réglages](settings.md) : au-delà de
   la première, la question vous est posée ; au-delà de la seconde, le
   téléchargement est refusé.
4. Cliquez sur **Télécharger**. Les dalles sont téléchargées en arrière-plan,
   une à la fois ; **Annuler le téléchargement** supprime ce qui était déjà
   téléchargé.

Les dalles de chaque modèle sont assemblées en un raster virtuel (`.vrt`),
une couche par modèle (les nuages de points : une couche par dalle). Si
*Ajouter au projet à la fin* est coché, elles vont dans le groupe *Modèles
téléchargés*, [en bas du projet](layers.md#ou-vont-les-couches-dans-le-projet),
**cochées** (elles recouvrent les fonds de carte : décochez-les pour les revoir),
et les couches de la BD TOPO avec les données de leur thème. Si la carte montre
un autre endroit, elle est recentrée sur les données. Les dalles pas
encore publiées sont signalées.

Les téléchargements sont listés sous le cadre, du plus récent au plus
ancien, et gardés dans votre bibliothèque personnelle (dossier
`downloads`) : **Ajouter au projet** (qui recoche aussi les couches déjà dans
le projet), **Ouvrir le dossier**, **Supprimer**.

Le tableau d'assemblage est la couche `IGNF_LIDAR-HD_METADONNEE:metadata`
de la Géoplateforme ; le RGE ALTI est demandé dalle par dalle à son WMS
raster (`ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES`, altitudes brutes). Les
données sont sous Licence Ouverte 2.0 (Etalab).

Les nuages de points sont écrits sur le disque au fil de la réception ;
ils sont téléchargés par le client HTTP de Python, qui utilise le proxy de
l'environnement et non celui des réglages de QGIS. Un fichier reçu en
partie seulement (connexion coupée) n'est pas gardé.

Le nombre de fichiers non reçus est annoncé à la fin, leurs raisons sont
dans le journal des messages : téléchargez de nouveau sous le même nom pour
les compléter.

## Compléter un téléchargement

Si le nom est celui d'un téléchargement déjà listé, et que les deux zones se
recoupent, ce téléchargement est **complété** au lieu d'être refait : seuls
les fichiers qui lui manquent sont demandés (un modèle coché en plus, les
dalles d'une zone agrandie, les dalles en échec ou publiées depuis).
L'estimation le dit et ne compte que ceux-là ; s'il ne manque rien, le bouton
**Télécharger** est grisé. Les couches du projet suivent les nouveaux
fichiers, et annuler laisse le téléchargement tel qu'il était.

La BD TOPO tient dans un seul fichier pour toute la zone : elle n'est
redemandée que si la zone dépasse celle qu'elle couvre (ou si une de ses
couches avait échoué). Le même nom pour un autre lieu, sans recoupement,
donne un téléchargement à part.
