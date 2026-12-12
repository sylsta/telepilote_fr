# Téléchargement

L'onglet **Téléchargement** récupère des données sources à garder et à
traiter pour votre propre travail, dans votre bibliothèque personnelle. Il
complète l'onglet **Hors ligne**, qui emporte des couches de cartes sur le
terrain.

## Zones géographiques UAS du SIA

Le SIA publie les zones géographiques UAS **gratuitement, tous les 28
jours** (cycle AIRAC), sous forme d'un fichier ZIP dans sa boutique :
*Produits numériques en libre disposition > Données zones géographiques
UAS*. Chaque fichier fait référence pendant 28 jours ; à l'approche d'un
changement de cycle, le cycle en cours et le suivant sont proposés. La
boutique ne se prête pas à un téléchargement automatique fiable : le
fichier se télécharge à la main.

1. Cliquez sur **Page de téléchargement du SIA**, choisissez le jeu en
   vigueur (ses dates sont indiquées) et téléchargez le fichier ZIP
   (gratuit ; la boutique peut demander de valider une commande à 0 €).
2. Cliquez sur **Importer le jeu du SIA…** et choisissez le fichier ZIP
   (ou le fichier JSON qu'il contient).

Télépilote FR convertit les zones (les cercles deviennent des polygones, un
objet par volume) dans votre bibliothèque personnelle (dossier `sia`). La
ligne en haut du cadre indique le cycle importé et jusqu'à quand il est
en vigueur ; elle devient un avertissement une fois le cycle terminé. Si le
projet affiche déjà les zones, la couche passe au nouveau cycle quand c'est
celui en vigueur.

Limites du jeu de données, selon le SIA : pas d'horaires d'activation
(seulement « permanente » oui ou non), ni NOTAM ni suppléments AIP ; les
zones publiées sans limites latérales sont figurées par des cercles. Il
sert uniquement à la géovigilance.

La même ligne, sous la liste des couches de l'onglet **Couches**, indique
le cycle en vigueur pendant que vous choisissez les couches.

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

1. Choisissez la **zone** : un rectangle tracé sur la carte (**Tracer**),
   la vue de la carte, ou la mission FlyPath. Elle est entourée sur la
   carte tant que l'onglet est affiché.
2. Donnez-lui un **nom** et cochez les **modèles** voulus.
3. L'estimation donne le nombre de dalles de la grille et le volume au
   plus (16 Mo par dalle et par modèle LiDAR HD, 4 Mo pour le RGE ALTI).
   Elle est comparée aux limites des [réglages](settings.md) : au-delà de
   la première, la question vous est posée ; au-delà de la seconde, le
   téléchargement est refusé.
4. Cliquez sur **Télécharger**. Les dalles sont téléchargées en arrière-plan,
   une à la fois ; **Annuler le téléchargement** supprime ce qui était déjà
   téléchargé.

Les dalles de chaque modèle sont assemblées en un raster virtuel (`.vrt`),
une couche par modèle (les nuages de points : une couche par dalle), ajoutée au projet dans un groupe *Télépilote FR –
modèles d'altitude* si *Ajouter au projet à la fin* est coché. Les dalles pas encore
publiées sont signalées.

Les téléchargements sont listés sous le cadre, du plus récent au plus
ancien, et gardés dans votre bibliothèque personnelle (dossier
`downloads`) : **Ajouter au projet**, **Ouvrir le dossier**, **Supprimer**.

Le tableau d'assemblage est la couche `IGNF_LIDAR-HD_METADONNEE:metadata`
de la Géoplateforme ; le RGE ALTI est demandé dalle par dalle à son WMS
raster (`ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES`, altitudes brutes). Les
données sont sous Licence Ouverte 2.0 (Etalab).

Les nuages de points sont écrits sur le disque au fil de la réception ;
ils sont téléchargés par le client HTTP de Python, qui utilise le proxy de
l'environnement et non celui des réglages de QGIS.
