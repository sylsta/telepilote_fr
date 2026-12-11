# Couches

La page **Couches** du panneau ajoute au projet, en un clic, les couches
utiles pour préparer un vol en France : réglementation, espaces protégés,
fonds, relief, obstacles, géodésie et RTK, cadastre.

!!! warning "Pour la géovigilance uniquement"
    Ces couches montrent des données ouvertes officielles telles qu'elles
    sont publiées, et ne donnent aucune autorisation. L'information
    aéronautique (AIP, suppléments AIP, NOTAM) et les arrêtés en vigueur
    font foi ; les vérifier reste de la responsabilité du télépilote.

## Ajouter des couches

1. Cochez les couches voulues (survolez une couche pour voir sa source, sa
   licence et l'échelle à partir de laquelle elle s'affiche). Les cases
   cochées sont mémorisées.
2. Cliquez sur **Ajouter au projet**.

Les couches vont dans le groupe **Télépilote FR** en haut de l'arbre des
couches, dans un sous-groupe par thème : *Réglementation*, *Espaces
protégés*, *Obstacles et bâtiments*, *Géodésie et RTK*, *Cadastre*, *Relief* et *Fonds de carte*,
de haut en bas, pour que la réglementation et les obstacles restent
visibles au-dessus des fonds. La page présente les thèmes dans le même
ordre. Un sous-groupe est créé avec sa première
couche ; vous pouvez le renommer ou le déplacer, il reste utilisé pour les
couches ajoutées ensuite.

Quand le projet est **vide**, il passe d'abord dans la projection française
RGF93 v1 / Lambert-93 (EPSG:2154) et la carte est cadrée sur la France
métropolitaine, puis seulement les couches sont ajoutées : les services
sont interrogés tout de suite pour la France, pas pour le monde entier. Un
projet qui contient déjà des couches garde sa projection et sa vue.

Les estompages, les ZICAD et les espaces protégés sont ajoutés **sans
légende** : leur service ne
publie qu'une image générique, que QGIS afficherait comme un cadre vide
« aucune légende disponible » dans l'arbre des couches. Les légendes des
autres couches images sont repliées : dépliez-les avec la flèche au
besoin. Une couche déjà présente dans le projet n'est pas ajoutée deux
fois (elle est reconnue même si vous l'avez renommée). Chaque couche garde
sa source, sa licence et sa description dans *Propriétés de la couche >
Métadonnées*.

Les trois icônes à gauche de **Ajouter au projet** ne changent que les
coches : toutes les couches (*Tout sélectionner*), aucune (*Tout
désélectionner*) ou de nouveau les couches par défaut (*Sélectionner les
couches par défaut*). Les couches par défaut, cochées la première fois,
sont l'ensemble habituel pour un vol : zones géographiques UAS,
restrictions drones (carte), ZICAD, parcs nationaux, réserves naturelles
nationales, Plan IGN, lignes électriques et constructions ponctuelles. Elles sont en tête de leur thème dans la page.

Les objets (WFS) ne sont demandés que pour l'emprise de la carte (sauf
les stations RGP et les repères du réseau de base, téléchargés en une
fois), et les
plus lourds ne s'affichent qu'à partir d'une certaine échelle (par exemple
les bâtiments à partir du 1:10 000) : zoomez si une couche reste vide.

## Le catalogue

### Réglementation

| Couche | Source | Remarques |
| --- | --- | --- |
| Zones géographiques UAS (SIA) | SIA (DGAC), fichier à importer, voir plus bas | zones officielles au format européen ED-269, avec restriction (interdite, autorisation requise, conditionnelle), motifs, message et limites verticales en mètres au-dessus du sol (AGL) ou de la mer (AMSL) ; un objet par volume |
| Restrictions drones (carte) | DGAC – IGN, Géoplateforme (WMTS) | la carte des restrictions pour la catégorie Ouverte et l'aéromodélisme affichée sur le Géoportail |
| Restrictions drones (objets) | DGAC – IGN, Géoplateforme (WFS) | les mêmes restrictions en objets : l'attribut `limite` donne la hauteur maximale en texte (« Vol interdit », « Hauteur maximale de vol de 30 m »…), `remarque` le contexte ; affichées à partir du 1:250 000 |
| Zones interdites à la captation aérienne de données (ZICAD) | SGDSN – IGN, Géoplateforme (WMTS) | zones où photos, vidéos ou autres données ne peuvent pas être captées depuis un aéronef sans dérogation, **même là où le vol est permis** ; affichées à partir du 1:5 000 000 |

### Espaces protégés (PatriNat, Géoplateforme, WMTS)

Les espaces naturels protégés ont souvent leurs propres règles pour les
drones : vol interdit ou soumis à autorisation, interdiction de déranger
la faune, hauteur minimale. Ces couches montrent **où** de telles règles
peuvent s'appliquer ; les règles elles-mêmes sont dans le décret ou
l'arrêté de chaque espace (voir sa fiche sur l'INPN ou le site de son
gestionnaire). Elles sont affichées en partie transparentes, sans
légende ; survolez une couche dans la page pour sa description.

| Couche | Pourquoi pour un télépilote |
| --- | --- |
| Parcs nationaux (cochée par défaut) | dans le cœur d'un parc, le vol est souvent interdit ou soumis à une autorisation du parc |
| Réserves naturelles nationales (cochée par défaut) | règles propres à chaque réserve, souvent restrictives (survol, dérangement) |
| Réserves intégrales de parcs nationaux | la protection la plus stricte, dans le cœur des parcs |
| Réserves naturelles régionales, réserves naturelles de Corse | règles propres à chaque réserve |
| Arrêtés de protection de biotope | arrêtés préfectoraux pouvant interdire le survol ou le dérangement |
| Réserves nationales de chasse et de faune sauvage | dérangement de la faune |
| Natura 2000 – zones de protection spéciale (oiseaux) | dérangement des oiseaux ; une évaluation des incidences peut être demandée |
| Parcs naturels régionaux | pour information : la charte du parc peut fixer des règles locales |

Les données sont produites par PatriNat (OFB, MNHN) pour l'INPN, données
ouvertes dont la source doit être citée, et diffusées par la Géoplateforme
de l'IGN. Le service cartographique propre de l'INPN n'est pas utilisé : il
était hors service en décembre 2026.

### Obstacles et bâtiments (BD TOPO, Géoplateforme, WFS)

| Couche | Affichée à partir du |
| --- | --- |
| Lignes électriques | 1:50 000 |
| Constructions ponctuelles (antennes, pylônes, éoliennes…) | 1:25 000 |
| Constructions linéaires (murs, barrages, remontées mécaniques…) | 1:25 000 |
| Bâtiments, avec leur hauteur | 1:10 000 |
| Aérodromes | 1:1 000 000 |

### Géodésie et RTK

| Couche | Source | Remarques |
| --- | --- | --- |
| Repères géodésiques (réseau de détail, réseau de base) | IGN, Géoplateforme (WFS) | repères aux coordonnées connues ; réseau de détail affiché à partir du 1:100 000 ; le réseau de base (environ 3 000 repères) est téléchargé en une fois, comme les stations RGP |
| Repères de nivellement (NGF) | IGN, Géoplateforme (WFS) | repères à l'altitude connue précisément ; affichés à partir du 1:50 000 |
| Stations GNSS permanentes (RGP) | IGN, Géoplateforme (WFS) | les 512 stations (métropole et outre-mer) sont téléchargées en une fois, quelle que soit l'emprise de la carte : le service déclare leur géométrie comme générique, ce que le lecteur WFS de QGIS peut prendre pour une table sans géométrie |
| Bases RTK Centipède | Centipède RTK (WFS) | bases du réseau collaboratif Centipède, avec leur point de montage sur le caster `caster.centipede.fr:2101` ; licence ODbL |

Chaque type de point a son symbole : petits triangles bleus pour le réseau
de détail, triangles violets plus grands avec un point blanc pour le réseau
de base, losanges bruns pour les repères de nivellement, étoiles rouges
pour les stations RGP et hexagones verts avec un point blanc pour les bases
Centipède.

### Cadastre (Parcellaire Express, Géoplateforme)

| Couche | Remarques |
| --- | --- |
| Parcelles cadastrales (carte) | tuiles ; affichées à partir du 1:25 000 (illisibles en dessous) |
| Parcelles cadastrales (objets) | parcelles avec leur section et leur numéro ; affichées à partir du 1:5 000 |

### Relief et fonds de carte (IGN, Géoplateforme, WMTS)

| Couche | Affichée à partir du | Remarques |
| --- | --- | --- |
| Plan IGN | toutes échelles | fond de carte général |
| Photographies aériennes | toutes échelles | dernières orthophotos (BD ORTHO) |
| Estompage | 1:5 000 000 | calculé à partir du modèle de terrain de l'IGN (pas de tuiles au-delà) |
| Courbes de niveau | 1:100 000 | illisibles à plus petite échelle |
| Relief du terrain HD | 1:50 000 | estompage du modèle de terrain LiDAR HD, là où le LiDAR HD est disponible |
| Relief du sursol HD | 1:25 000 | estompage du modèle de surface LiDAR HD : bâtiments, haies et arbres près du point de décollage |

Il n'y a pas de limite en zoom avant : au-delà de son dernier niveau de
tuiles, QGIS agrandit le plus détaillé.

Les données de l'IGN sont sous Licence Ouverte 2.0 (Etalab) ; celles de
Centipède sous Open Database License. La Géoplateforme ne demande aucune
clé ; son service d'objets (WFS) accepte 30 requêtes par seconde par
adresse, d'où la limitation des objets à l'emprise de la carte.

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
ligne au-dessus des boutons indique le cycle importé et jusqu'à quand il est
en vigueur ; elle devient un avertissement une fois le cycle terminé. Si le
projet affiche déjà les zones, la couche passe au nouveau cycle quand c'est
celui en vigueur.

Limites du jeu de données, selon le SIA : pas d'horaires d'activation
(seulement « permanente » oui ou non), ni NOTAM ni suppléments AIP ; les
zones publiées sans limites latérales sont figurées par des cercles. Il
sert uniquement à la géovigilance.

## Travailler hors ligne

Sur le terrain, il n'y a souvent pas de réseau. Avant de partir, préparez
une **zone hors ligne** : les couches en ligne du projet sont téléchargées
pour elle, et le projet peut ensuite utiliser ces copies sans réseau.
Ajoutez d'abord au projet les couches utiles (les coches de la page ne
comptent pas), puis dépliez **Hors ligne** en bas de la page :

1. **Zone** : la *Vue de la carte* (ce que montre la carte), ou la
   *Mission FlyPath* affichée dans le projet. Une marge de 1 km est
   ajoutée autour.
2. **Nommez** la zone (par défaut *Zone* et la date).
3. Lisez l'estimation (taille de la zone, nombre de couches, tuiles,
   volume, durée) et cliquez sur **Préparer la zone**. Le téléchargement se
   fait en arrière-plan (avancement dans la barre des tâches de QGIS, où il
   peut être annulé) ; un message indique quand la zone est prête et
   quelles couches, le cas échéant, n'ont pas pu être téléchargées.
4. Sur le terrain, choisissez la zone sous **Préparées** et cliquez sur
   **Utiliser hors ligne** : les couches du projet lisent désormais les
   fichiers locaux. Enregistrez le projet : il se rouvre hors ligne.
   **Repasser en ligne** les fait pointer de nouveau vers leurs services.

Ce qui est téléchargé :

| Couches | Conservé pour l'usage hors ligne |
| --- | --- |
| Couches images (cartes, photographies, relief, réglementation, espaces protégés, plan cadastral) | leurs tuiles du zoom 8 (une région entière) au zoom 16, zoom 17 pour le Plan IGN et le plan cadastral ; photographies aériennes jusqu'au zoom 18 (environ 0,6 m par pixel) pour une zone de 10 km de côté au plus, zoom 17 au-delà sauf si *Photographies aériennes jusqu'au zoom 18* est coché ; seulement les niveaux de zoom auxquels la couche est affichée |
| Objets (WFS) | les objets de la zone |
| Zones UAS du SIA | déjà un fichier local : rien à télécharger |

Ordres de grandeur, surtout les photographies aériennes : environ 30 Mo
pour un carré de 3 km, 150 Mo pour un carré de 7 km, 700 Mo pour un carré
de 15 km au zoom 18. Au-delà de 250 Mo, une confirmation est demandée ;
au-delà de 1 Go, le téléchargement est refusé (limites des
[réglages](settings.md#zones-hors-ligne)).

Les zones sont conservées dans la bibliothèque personnelle, dossier
`offline`, un sous-dossier par zone (un fichier MBTiles par couche image,
un GeoPackage par couche d'objets, et `offline.json`). Une zone de plus de
28 jours (un cycle de l'information aéronautique) est signalée : **les
couches réglementaires ont pu changer depuis**, préparez-la de nouveau
avant un vol important. Les couches ajoutées au projet pendant qu'il est
hors ligne viennent de leurs services.

## Quand une couche ne peut pas être ajoutée

Le message donne la raison renvoyée par le service. Le plus souvent, le
service n'a pas répondu (pas de réseau, maintenance) : réessayez plus tard.
Si une couche échoue toujours alors que les autres fonctionnent, son service
l'a peut-être renommée : merci de le
[signaler](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/issues).
