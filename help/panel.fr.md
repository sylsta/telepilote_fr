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
| Mission | un [vol à préparer](mission.md) : lieu (zone ou point de décollage), jour, catégorie, drone et télépilote, choisis une fois et enregistrés comme mission si besoin, pour quatre sections : Vérifications ([ce que disent les données](verification.md) sur le lieu), Terrain ([couches hors ligne](offline.md), [données à garder](download.md)), Profil (le [profil](profile.md) de la mission FlyPath) et Météo ([prévision](weather.md) heure par heure, flèches du vent, cartes AROME) |
| Équipe | trois sections : Télépilotes (les [télépilotes](pilots.md) et leurs certificats), Drones (l'[inventaire des drones](drones.md) de l'équipe) et Carnet de vol (les [vols](flights.md) de l'équipe, avec leurs totaux par drone) ; au-dessus, ce qui expire bientôt |

**Zones de vol**, **Mission**, **Équipe** et chacune de leurs sections
commencent par un court texte qui dit à quoi elles servent. Une fois que vous les
connaissez, vous pouvez masquer ces textes dans les [réglages](settings.md#panneau).

Les onglets **Mission**, **Télépilotes** et **Drones** sont au singulier ou au
pluriel selon ce que contiennent vos bibliothèques : un au plus, ou plusieurs.

Quand le panneau est trop étroit pour les quatre onglets, deux flèches au bout
de la barre les font défiler. Élargissez-le pour les voir tous, ou réduisez ce
qu'ils montrent dans les [réglages](settings.md#panneau) : les noms seuls, ou les
icônes.

Au bout de la barre d'onglets, trois petits boutons : la liste
[À faire](#a-faire), avec le nombre de points urgents, **?** (cette
documentation, les [Premiers pas](installation.md#premiers-pas), et *À propos de Télépilote FR* : objet de l'extension, ses
limites, sources des données, liens vers le code source) et l'engrenage
(les réglages). Ils sont aussi dans *Extensions > Télépilote FR*.

[![La fenêtre À propos de Télépilote FR et ses sources de données](img/screenshots/fr/about-window.png)](img/screenshots/fr/about-window.png)

## Menu et barre d'outils

*Extensions > Télépilote FR* contient aussi ce qui sert souvent, sans chercher
le bon onglet. Sauf *Couches*, chaque entrée affiche l'onglet concerné, puis
fait la même chose que son bouton :

| Entrée | Effet |
| --- | --- |
| Couches | les couches de Télépilote FR par thème : voir [Par le menu](layers.md#par-le-menu) |
| Nouvelle mission | quitte la mission ouverte (en proposant d'enregistrer ses modifications) pour en préparer une autre |
| Ouvrir une mission | les prochaines missions avec leur jour, celles à débriefer, puis *Toutes les missions…* |
| Nouvelle zone de vol | dessiner sur la carte, depuis une couche, depuis l'objet sélectionné ou depuis la mission FlyPath |
| Noter un vol… | un nouveau vol dans le [carnet de vol](flights.md) |
| À faire… | ce qui reste à faire pour vos vols : voir [plus bas](#a-faire) |
| Aller à un lieu… | une adresse, un nom de lieu ou des coordonnées : voir [plus bas](#aller-a-un-lieu) |

[![Le menu Télépilote FR, et les missions à ouvrir](img/screenshots/fr/menu-alone.png)](img/screenshots/fr/menu-alone.png)

Le bouton de Télépilote FR est dans la barre d'outils **Drones**, avec ceux de
FlyPath et de FlyPath Plus quand cette dernière est installée. Un clic affiche
le panneau au premier plan, même s'il était derrière celui de FlyPath, ou le
masque s'il y est déjà ; la **flèche** à côté ouvre les missions. Si la barre
est masquée : *Vue > Barres d'outils > Drones*.

[![La flèche du bouton : les missions à venir et à débriefer](img/screenshots/fr/menu-button-alone.png)](img/screenshots/fr/menu-button-alone.png)

Aucun raccourci clavier n'est défini. Pour en choisir un, ouvrez *Préférences >
Raccourcis clavier* et cherchez le nom de l'entrée. La recherche de QGIS
(**Ctrl+K**) trouve aussi ces entrées, et les missions par leur nom : tapez un
point et une espace, puis le début du nom (`. noter`, `. vignes`).

## À faire

La liste **À faire** réunit ce qui est réparti entre les onglets :

- les [démarches](zones.md#demarches-et-echeances) des zones de vol où un vol est
  prévu, par une mission ou par les jours écrits sur la zone ;
- les [missions](mission.md) à venir jamais vérifiées, et celles dont les
  vérifications ont vieilli : plus de 7 jours alors que le vol a lieu dans la
  semaine, ou plus d'un jour à la veille du vol ;
- les missions des 7 derniers jours sans vol noté, à débriefer ;
- les attestations des [télépilotes](pilots.md) et les documents des
  [drones](drones.md), périmés ou qui le seront dans les 60 jours ;
- les zones UAS du SIA, quand celles que vous avez importées ne sont plus en vigueur.

Les lignes sont rangées en **En retard**, **Cette semaine** et **Plus tard**. Un clic
ouvre ce dont il s'agit dans le panneau ; la fenêtre reste ouverte à côté, et se met à
jour quand c'est fait.

La pastille du bouton compte ce qui est en retard ou à faire cette semaine : rouge
s'il y a du retard, orange sinon. Rien ne s'ouvre tout seul.

!!! note "Un rappel, pas une autorisation"
    La liste ne connaît que ce que contiennent vos bibliothèques, et n'interroge aucun
    service. Une liste vide ne veut pas dire qu'un vol est autorisé.

## Aller à un lieu

*Extensions > Télépilote FR > Aller à un lieu…* trouve un lieu de vol sans le
chercher sur la carte. Tapez :

- **une adresse, un hameau, un sommet, une commune…**, puis cliquez sur
  **Chercher** (ou Entrée). Chaque résultat dit ce que c'est et sa commune, pour
  distinguer deux lieux du même nom. La recherche est faite par la Géoplateforme de
  l'IGN : rien n'est envoyé avant que vous ne la demandiez ;
- **des coordonnées**, lues aussitôt et sans réseau : degrés décimaux
  (`43.7804, 3.8131`), degrés minutes secondes (`43°46'49"N 3°48'47"E`) ou
  Lambert-93 (`765481 6298263`) ;
- **le lien d'une carte** reçu dans un message (OpenStreetMap, Google Maps,
  Géoportail). Un lien court ne contient pas de coordonnées : ouvrez-le dans un
  navigateur, puis copiez l'adresse de la page.

Choisissez ensuite quoi y faire : **Centrer la carte**, **Préparer une mission
ici** (le point devient le lieu de la mission) ou **Nouvelle zone ici…** (la carte
s'y place, et vous dessinez le contour). Si le projet est encore vide, la carte
s'ouvre sur le fond de carte par défaut : OpenStreetMap, ou le fond que vous avez
coché à sa place dans l'onglet [Couches](layers.md). Un projet qui contient déjà
une couche n'est pas modifié.

!!! warning "Une adresse n'est pas un point de décollage"
    Ce peut être le milieu d'une rue ou le centre d'une commune. Ajustez le point
    avec *Choisir sur la carte* avant de le vérifier.

La même fenêtre s'ouvre par le bouton **Adresse…** d'un
[point de décollage](mission.md#un-point-de-decollage), et par *Nouvelle zone > À une
adresse ou un lieu…* dans l'onglet [Zones de vol](zones.md).

## Clic droit

**Sur la carte**, le sous-menu *Télépilote FR* part du lieu cliqué :

| Entrée | Effet |
| --- | --- |
| Vérifier ce point | le point devient le lieu de la mission, et les [vérifications](verification.md) sont lancées |
| Prévision météo ici | le point devient le lieu de la mission, et sa [prévision](weather.md) est demandée |
| Préparer une mission sur « … » | proposé pour chaque [zone de vol](zones.md) sous le clic : elle devient le lieu de la mission |

[![Le menu du clic droit sur une zone de vol](img/screenshots/fr/menu-map-alone.png)](img/screenshots/fr/menu-map-alone.png)

Le jour, le drone et le télépilote déjà choisis sont conservés. Si une mission
enregistrée est ouverte, elle est d'abord quittée, en proposant d'enregistrer
ses modifications : regarder un point ne change jamais son lieu.

Ce menu est celui de QGIS : il s'ouvre avec ses outils de déplacement, de zoom
et de sélection. Avec *Identifier des entités*, la mesure ou un dessin, le clic
droit a un autre rôle : reprenez d'abord l'outil *Se déplacer dans la carte*.

**Sur une couche** de polygones ou de points, dans le panneau *Couches* de
QGIS : *Nouvelle zone de vol depuis cette couche…*.
