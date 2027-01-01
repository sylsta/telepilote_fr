# Couches

La page **Couches** du panneau ajoute au projet, en un clic, les couches
utiles pour préparer un vol en France : réglementation, espaces protégés,
fonds, relief, obstacles, RTK et géodésie, cadastre.

!!! warning "Pour la géovigilance uniquement"
    Ces couches montrent des données ouvertes officielles telles qu'elles
    sont publiées, et ne donnent aucune autorisation. L'information
    aéronautique (AIP, suppléments AIP, NOTAM) et les arrêtés en vigueur
    font foi ; les vérifier reste de la responsabilité du télépilote.

[![L'onglet Couches, avec les thèmes Réglementation et Espaces protégés dépliés](img/screenshots/fr/layers-panel.png)](img/screenshots/fr/layers-panel.png)

## Ajouter des couches

1. Cochez les couches voulues (survolez une couche pour voir sa source, sa
   licence et l'échelle à partir de laquelle elle s'affiche). Les cases
   cochées sont mémorisées.
2. Cliquez sur **Ajouter au projet**.

L'icône d'information à droite d'une couche ouvre la page de sa source (la
page du jeu de données chez son producteur) dans votre navigateur. Une fois
ajoutée, chaque couche a aussi cette icône à droite de son nom dans l'arbre
des couches de QGIS, et la page est dans ses propriétés (*Métadonnées*,
*Liens*). La fenêtre *À propos* (**?**) liste toutes les sources. L'estompage et les
courbes de niveau n'en ont pas : leur producteur n'a pas de page dédiée.

La page présente les thèmes **repliés** : la flèche déplie un thème, et le
nombre à côté de son nom, « (2/6) », dit combien de ses couches sont cochées.

**Filtrer…**, au-dessus de la liste, trouve une couche : tapez un ou plusieurs
mots de son nom, de son thème ou de sa description, dans n'importe quel ordre,
avec ou sans accents. Les thèmes se déplient alors. Une couche hors de vue garde
sa case : **Tout sélectionner** et **Tout désélectionner** n'agissent que sur les
couches affichées.

### Où vont les couches dans le projet

Dans l'arbre des couches de QGIS, ce qui est en haut cache ce qui est en
dessous. La place d'une couche dépend donc de ce qu'elle est, pas du moment
où vous l'ajoutez :

```text
FlyPath                        FlyPath le remet lui-même en haut
Télépilote FR – Vol            ce que vous préparez
    Zones de vol
    Zone hors ligne, Carnet de vol
    Météo                        flèches du vent, puis cartes AROME
Télépilote FR – Données        ce que vous consultez, par thème
    Réglementation, Espaces protégés, Obstacles et bâtiments…
… vos propres couches …
Télépilote FR – Fonds          ce qui recouvre toute la carte
    Modèles téléchargés
    Relief
    Fonds de carte
```

- **Un seul fond de carte est affiché à la fois**, le dernier demandé, et une
  seule carte AROME : superposés, ils se cachent. Pour en voir plusieurs :
  clic droit sur le groupe, *Groupe mutuellement exclusif*.
- Les thèmes de *Données* arrivent repliés ; les modèles téléchargés
  arrivent cochés.
- Si le bas de votre projet contient déjà des fonds de carte en ligne, le
  groupe *Fonds* se place juste au-dessus d'eux.
- Un groupe est créé avec sa première couche. Vous pouvez le renommer ou le
  déplacer, même dans un autre groupe : il reste utilisé pour les couches
  ajoutées ensuite.

**Ranger**, à droite de *Ajouter au projet*, remet les couches de Télépilote
FR dans cet ordre : utile pour un projet fait avec une version antérieure, ou
après des déplacements. Vos propres couches ne bougent pas, et les noms, les
styles et les coches sont gardés. Rien n'est rangé tant que vous ne le
demandez pas.

Quand le projet est **vide**, il passe d'abord dans la projection française
RGF93 v1 / Lambert-93 (EPSG:2154) et la carte est cadrée sur la France
métropolitaine, puis seulement les couches sont ajoutées : les services
sont interrogés tout de suite pour la France, pas pour le monde entier. Un
projet qui contient déjà des couches garde sa projection et sa vue.

Les estompages sont ajoutés **sans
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
sont l'ensemble habituel pour un vol : zones géographiques UAS, ZICAD,
restrictions drones (objets), parcs nationaux, réserves naturelles
nationales, zones Natura 2000 oiseaux, lignes électriques, constructions
ponctuelles, bases RTK Centipède (avec leur portée) et leur contrôle de
position, données géodésiques publiques (carte), parcelles cadastrales
(objets), estompage et OpenStreetMap. Elles sont en tête de leur thème dans
la page, sauf dans *RTK et géodésie*, où les stations RGP viennent juste
après les deux couches Centipède.

Les objets (WFS) ne sont demandés que pour l'emprise de la carte (sauf
les stations RGP et les repères du réseau de base, téléchargés en une
fois), et les
plus lourds ne s'affichent qu'à partir d'une certaine échelle (par exemple
les bâtiments à partir du 1:10 000) : zoomez si une couche reste vide.

### Par le menu

*Extensions > Télépilote FR > Couches* donne les mêmes couches, par thème,
sans ouvrir le panneau :

[![Le menu Couches, et les couches d'un thème](img/screenshots/fr/menu-layers-alone.png)](img/screenshots/fr/menu-layers-alone.png)

- Une case cochée veut dire que la couche **est dans le projet**. La cocher
  ajoute la couche tout de suite, à sa place ; la décocher la retire. Ces cases
  sont donc différentes de celles de l'onglet, qui préparent une sélection.
- Le menu reste ouvert pour en cocher plusieurs (sous macOS, celui de la barre
  de menus se ferme à chaque clic).
- Une couche retirée peut être remise **telle qu'elle était**, avec son style,
  par le bouton *La remettre* du message, pendant 15 secondes.
- Tant qu'aucun jeu du SIA n'est importé, cocher les zones géographiques UAS
  demande le fichier à importer.

En bas du menu : *Ajouter les couches par défaut*, *Importer les zones UAS du
SIA…* (à refaire à chaque cycle) et *Ranger les couches*.

## Le catalogue

### Réglementation

| Couche | Source | Remarques |
| --- | --- | --- |
| Zones géographiques UAS (SIA) | SIA (DGAC), fichier à importer, voir plus bas | zones officielles au format européen ED-269, avec restriction (interdite, autorisation requise, conditionnelle), motifs, message et limites verticales en mètres au-dessus du sol (AGL) ou de la mer (AMSL) ; un objet par volume |
| Restrictions drones (carte) | DGAC – IGN, Géoplateforme (WMTS) | la carte des restrictions pour la catégorie Ouverte et l'aéromodélisme affichée sur le Géoportail |
| Restrictions drones (objets) | DGAC – IGN, Géoplateforme (WFS) | les mêmes restrictions en objets : l'attribut `limite` donne la hauteur maximale en texte (« Vol interdit », « Hauteur maximale de vol de 30 m »…), `remarque` le contexte ; affichées à partir du 1:250 000 |
| Zones interdites à la captation aérienne des données (ZICAD) | SGDSN – IGN, Géoplateforme (WFS, objets demandés en Lambert-93) | zones où photos, vidéos ou autres données ne peuvent pas être captées depuis un aéronef sans dérogation, **même là où le vol est permis** ; en violet, avec l'arrêté de chaque zone dans les attributs ; affichées à partir du 1:5 000 000 |

### Espaces protégés (PatriNat, Géoplateforme, WFS)

Les espaces naturels protégés ont souvent leurs propres règles pour les
drones : vol interdit ou soumis à autorisation, interdiction de déranger
la faune, hauteur minimale. Ces couches montrent **où** de telles règles
peuvent s'appliquer ; les règles elles-mêmes sont dans le décret ou
l'arrêté de chaque espace (voir sa fiche sur l'INPN ou le site de son
gestionnaire). Ce sont des objets, une couleur par type, semi-transparents,
avec le nom de chaque site en étiquette : cliquez un site avec *Identifier
les entités* pour ses attributs, dont `url_fiche`, sa fiche sur l'INPN. Les
parcs nationaux montrent leur cœur (contour plein) et leur aire d'adhésion
(contour en tirets, où s'applique la charte du parc et non les règles du
cœur) ; leurs réserves intégrales ont leur propre couche. Les réserves
naturelles nationales, les zones Natura 2000 oiseaux, les réserves
naturelles régionales, les arrêtés de protection de biotope, les réserves
de chasse et de faune sauvage et les parcs naturels régionaux sont
affichés à partir du 1:1 000 000, pour ne pas télécharger toute la
France ; les autres espaces protégés à toutes les échelles.

| Couche | Pourquoi pour un télépilote |
| --- | --- |
| Parcs nationaux (cochée par défaut), cœur et aire d'adhésion | dans le cœur d'un parc, le vol est souvent interdit ou soumis à une autorisation du parc |
| Réserves naturelles nationales (cochée par défaut) | règles propres à chaque réserve, souvent restrictives (survol, dérangement) |
| Réserves intégrales de parcs nationaux | la protection la plus stricte, dans le cœur des parcs |
| Réserves naturelles régionales, réserves naturelles de Corse | règles propres à chaque réserve |
| Arrêtés de protection de biotope | arrêtés préfectoraux pouvant interdire le survol ou le dérangement |
| Réserves nationales de chasse et de faune sauvage | dérangement de la faune |
| Natura 2000 – zones de protection spéciale (oiseaux) (cochée par défaut) | dérangement des oiseaux ; une évaluation des incidences peut être demandée |
| Parcs naturels régionaux | pour information : la charte du parc peut fixer des règles locales |

Les données sont produites par PatriNat (OFB, MNHN) pour l'INPN, données
ouvertes dont la source doit être citée, et diffusées par le WFS de la
Géoplateforme de l'IGN (types d'objets `patrinat_pn2:pn`,
`patrinat_rnn:rnn`, `patrinat_zps:zps`, `patrinat_ripn:ripn`,
`patrinat_rnr:rnr`, `patrinat_rnc:pnm`, `patrinat_apb:apb`,
`patrinat_rncfs:rncfs`, `patrinat_pnr:pnr`). Le service cartographique propre de l'INPN n'est pas utilisé : il
était hors service en décembre 2026.

### Population et sites sensibles (BD TOPO, Géoplateforme, WFS)

| Couche | Affichée à partir du | Remarques |
| --- | --- | --- |
| Zones d'habitation | 1:250 000 | villes, villages et hameaux en brun clair : la catégorie Ouverte garde ses distances avec elles (150 m en A3) |
| Zones d'activité ou d'intérêt | 1:100 000 | hôpitaux, prisons, sites militaires, établissements d'enseignement, sites industriels…, leur nature (`nature`) en étiquette ; une couleur par catégorie de la BD TOPO, chacune avec sa case dans la légende de la couche : administratif ou militaire, santé, science et enseignement, sport, culture et loisirs, industrie et commerce, religieux, gestion des eaux. Décochez les catégories inutiles pour vos vols (terrains de sport, ouvrages d'eau…) pour les masquer : les [vérifications](verification.md) les examinent toutes |

Aucune n'est cochée par défaut.

### Obstacles et bâtiments (BD TOPO, Géoplateforme, WFS)

| Couche | Affichée à partir du |
| --- | --- |
| Lignes électriques | 1:50 000 |
| Constructions ponctuelles (antennes, pylônes, éoliennes…) | 1:25 000 |
| Constructions linéaires (murs, barrages, remontées mécaniques…) | 1:25 000 |
| Bâtiments, avec leur hauteur | 1:10 000 |
| Aérodromes | 1:1 000 000 |
| Pistes d'aérodrome | 1:1 000 000 |

### RTK et géodésie

| Couche | Source | Remarques |
| --- | --- | --- |
| Bases RTK Centipède | Centipède RTK (WFS) | bases du réseau collaboratif Centipède, avec leur point de montage sur le caster `caster.centipede.fr:2101`, et un cercle autour de chaque base, de la portée choisie dans les [réglages](settings.md) (50 km par défaut, comme le « Buffer 50km » de la carte Centipède) ; les quelque 2 000 bases sont téléchargées en une fois (un GeoJSON d'environ 1 Mo) ; les cercles sont calculés par QGIS à l'affichage : une nouvelle portée est dessinée aussitôt ; ils sont affichés à partir du 1:3 000 000 par défaut (réglages), et leur entrée *Portée* dans la légende de la couche, dépliée à l'ajout de la couche, les masque ou les affiche ; hors ligne, les bases jusqu'à la portée autour de la zone sont gardées ; licence ODbL |
| Bases RTK Centipède : contrôle de position | Centipède RTK (WFS, « Antenna Position control ») | écart entre la position déclarée de chaque base et celle qu'elle diffuse : une base loin de sa position déclarée donne un fix RTK faux ; licence ODbL |
| Stations GNSS permanentes (RGP) | IGN, Géoplateforme (WFS) | les 512 stations (métropole et outre-mer) sont téléchargées en une fois, quelle que soit l'emprise de la carte : le service déclare leur géométrie comme générique, ce que le lecteur WFS de QGIS peut prendre pour une table sans géométrie |
| Données géodésiques publiques (carte) | IGN, Géoplateforme (WMS vecteur, couche `GEODESIE_DATA`) | les données géodésiques publiques dessinées en image par le service, à toutes les échelles ; pour cliquer sur un repère et lire ses attributs, utilisez les couches ci-dessous ; emportée hors ligne en tuiles, comme les autres couches images |
| Repères géodésiques (réseau de détail, réseau de base) | IGN, Géoplateforme (WFS) | repères aux coordonnées connues ; réseau de détail affiché à partir du 1:100 000 ; le réseau de base (environ 3 000 repères) est téléchargé en une fois, comme les stations RGP ; le réseau de détail est lu par le lecteur WFS de GDAL (le service déclare une géométrie générique, que le lecteur WFS de QGIS prenait parfois pour une table) |
| Repères de nivellement (NGF) | IGN, Géoplateforme (WFS) | repères à l'altitude connue précisément ; affichés à partir du 1:50 000 ; lus par le lecteur WFS de GDAL, comme le réseau de détail |

Chaque type de point a son symbole : petits triangles bleus pour le réseau
de détail, triangles violets plus grands avec un point blanc pour le réseau
de base, losanges bruns pour les repères de nivellement et étoiles
rouges pour les stations RGP. Les bases Centipède sont dessinées comme sur la carte
Centipède : un cercle coloré selon l'état de la base (vert : active, jaune :
en cours de vérification, rouge : éteinte, noir : panne signalée), avec son
point de montage en étiquette jusqu'au 1:5 000 000. Les cercles de portée
sont très légers, verts autour des bases actives, ocre au contour orange
autour des bases éteintes ; dans la légende, ils sont un petit cercle. Le
contrôle de position est dessiné comme sur la
carte de contrôle Centipède : un cercle coloré
selon l'écart horizontal (vert sous 1 cm, jaune jusqu'à 10 cm, orange
jusqu'à 1 m, rouge au-delà), avec le point de montage à droite (jusqu'au
1:2 500 000), l'écart horizontal en rouge au-dessus et l'écart en hauteur
en bleu en dessous (jusqu'au 1:6 000 000), en mètres.

### Cadastre et Limites administratives (Parcellaire Express, Admin Express, Géoplateforme)

| Couche | Remarques |
| --- | --- |
| Parcelles cadastrales (carte) | tuiles ; affichées à partir du 1:25 000 (illisibles en dessous) |
| Parcelles cadastrales (objets) | parcelles avec leur section et leur numéro ; affichées à partir du 1:5 000, avec leur numéro (champ `numero`) en étiquette |
| Forêts publiques | les forêts de l'État (domaniales, contour vert foncé plein) et les autres forêts publiques gérées par l'ONF (communales, départementales…, contour tireté), avec leur nom ; WFS de l'ONF sur la Géoplateforme, Licence Ouverte 2.0 ; affichées à partir du 1:250 000 : les prises de vue aériennes diffusées ou commerciales y demandent l'accord de l'ONF (voir les [vérifications](verification.md)) |
| Régions | Admin Express (WFS, Lambert-93), dernière édition ; limites en traits épais gris violet, nom à l'intérieur ; toutes échelles |
| Départements | de même, traits plus fins ; toutes échelles |
| Intercommunalités (EPCI) | de même, traits tiretés ; affichées à partir du 1:1 000 000 |
| Communes | de même, traits fins ; affichées à partir du 1:250 000 |
| Registre parcellaire graphique | les parcelles déclarées pour la PAC (RPG), dernière édition, en vert clair, avec leur culture dans les attributs : à qui demander avant de décoller d'un champ ; WFS, Lambert-93 ; affiché à partir du 1:25 000 |

Aucune limite administrative n'est cochée par défaut. Elles sont dessinées
sans remplissage, pour pouvoir être superposées à la carte ; cliquez sur
une limite pour lire ses codes (INSEE, SIREN) et, pour les communes, la
population.

### Relief et fonds de carte (IGN, Géoplateforme, WMTS ; OpenStreetMap)

| Couche | Affichée à partir du | Remarques |
| --- | --- | --- |
| OpenStreetMap | toutes échelles | le fond de carte par défaut (le seul coché par défaut : les fonds se masquent l'un l'autre) ; © les contributeurs d'OpenStreetMap, données sous ODbL ; jamais emporté hors ligne, ses [règles d'usage des tuiles](https://operations.osmfoundation.org/policies/tiles/) interdisant le téléchargement en masse |
| Plan IGN | toutes échelles | fond de carte général |
| Photographies aériennes | toutes échelles | dernières orthophotos (BD ORTHO) |
| CORINE Land Cover - 2018 | toutes échelles | occupation du sol en 2018 (territoires artificialisés, agricoles, forêts et milieux semi-naturels, zones humides, surfaces en eau) ; non cochée par défaut ; sa légende (les classes) est repliée, dépliez-la avec la flèche |
| Estompage | 1:5 000 000 | calculé à partir du modèle de terrain de l'IGN (pas de tuiles au-delà) |
| Courbes de niveau (carte) | 1:100 000 | illisibles à plus petite échelle |
| Courbes de niveau (objets) | 1:25 000 par défaut, réglable dans les [réglages](settings.md) | les mêmes courbes en objets (WFS, demandées en Lambert-93, pour l'emprise de la carte), en traits bruns fins avec leur altitude écrite le long ; pour lire l'altitude d'une courbe en cliquant dessus |
| Relief du terrain HD | 1:50 000 | estompage du modèle de terrain LiDAR HD, là où le LiDAR HD est disponible |
| Relief du sursol HD | 1:25 000 | estompage du modèle de surface LiDAR HD : bâtiments, haies et arbres près du point de décollage |
| MNH issu de LiDAR HD | 1:25 000 | estompage du modèle de hauteur LiDAR HD (surface moins terrain) : seulement ce qui dépasse du sol, bâtiments, haies et arbres, quelle que soit la pente ; WMS raster de la Géoplateforme, demandé en Lambert-93 ; emporté hors ligne en tuiles |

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
fichier se télécharge à la main, puis s'importe sous la liste des couches :

1. Cliquez sur le bouton globe à côté d'**Importer…** : la page de
   téléchargement du SIA s'ouvre. Choisissez le jeu en vigueur (ses dates
   sont indiquées) et téléchargez le fichier ZIP (gratuit ; la boutique
   peut demander de valider une commande à 0 €).
2. Cliquez sur **Importer…** et choisissez le fichier ZIP (ou le fichier
   JSON qu'il contient).

Télépilote FR convertit les zones (les cercles deviennent des polygones, un
objet par volume) dans votre bibliothèque personnelle (dossier `sia`). La
ligne sous la liste des couches indique le cycle importé et jusqu'à quand
il est en vigueur ; elle devient un avertissement une fois le cycle
terminé. Si le projet affiche déjà les zones, la couche passe au nouveau
cycle quand c'est celui en vigueur. Les
[vérifications](verification.md) de l'onglet Mission lisent le même fichier.

Limites du jeu de données, selon le SIA : pas d'horaires d'activation
(seulement « permanente » oui ou non), ni NOTAM ni suppléments AIP ; les
zones publiées sans limites latérales sont figurées par des cercles. Il
sert uniquement à la géovigilance.

## Travailler hors ligne

Pour utiliser les couches sur le terrain sans réseau, préparez une zone
dans la section **Terrain** de l'onglet Mission : voir [Travailler hors ligne](offline.md).

## Quand une couche ne peut pas être ajoutée

Le message donne la raison renvoyée par le service. Le plus souvent, le
service n'a pas répondu (pas de réseau, maintenance) : réessayez plus tard.
Si une couche échoue toujours alors que les autres fonctionnent, son service
l'a peut-être renommée : merci de le
[signaler](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/issues).
