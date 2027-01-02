# Météo

La section **Météo** de l'onglet [Mission](mission.md) est un tableau, heure par
heure, et des cartes autour du point. Il y a **une seule heure pour tout** : celle
qui est sélectionnée dans le tableau est celle des cartes.

| | Source | Ce qu'il donne |
| --- | --- | --- |
| **Le tableau** | Open-Meteo (sans clé) | au point de décollage : vent à 10, 80 et 120 m, rafales, direction, température, pluie |
| **Les cartes** | Open-Meteo (sans clé) | flèches du vent autour du point |
| | Météo-France, modèle AROME (clé gratuite) | vent, température, précipitations, visibilité |

La météo est celle d'un point, écrit en haut de la section : le point choisi
comme lieu, le premier point de décollage de la zone de vol, ou le centre de
la zone.

Toutes les couches météo sont rangées dans un groupe **Météo** de l'arbre des
couches, sous les zones de vol : un clic les masque toutes. Vous pouvez le déplacer ou
le renommer, les couches suivantes y vont quand même. Les couches d'un projet
enregistré avant ce groupe restent où elles sont.

## Le tableau (Open-Meteo)

!!! warning "Service gratuit d'Open-Meteo : usage non commercial uniquement"
    Les prévisions viennent des modèles de Météo-France (AROME, ARPEGE
    au-delà de deux jours) via [Open-Meteo](https://open-meteo.com). Son
    service gratuit ne demande pas de clé, mais il est réservé à un **usage
    non commercial**, avec des limites d'usage raisonnable (voir ses
    [conditions](https://open-meteo.com/en/terms)). Pour un usage
    professionnel (missions rémunérées, entreprise), prenez un abonnement
    Open-Meteo et saisissez sa clé d'API dans les
    [réglages](settings.md#meteo) : l'onglet utilise alors le
    serveur des abonnements, et l'avertissement disparaît.

!!! note "Une prévision, pas une mesure"
    Les valeurs sont celles d'une maille de modèle de 1,5 à 2,5 km (environ
    10 km au-delà de deux jours), à une heure donnée. Le vent sur place, sous une crête, près d'une haie ou
    entre des bâtiments, peut être bien différent : **l'anémomètre sur
    place fait foi**, et la limite est celle du manuel du drone.

### Demander la prévision

1. Choisissez le [lieu](mission.md#choisir-le-lieu) en haut de l'onglet.
2. Cliquez sur **Actualiser**. Une requête est envoyée à Open-Meteo :
   jamais d'elle-même, ni quand la carte bouge.

Le tableau donne quatre jours, aujourd'hui compris, à partir de l'heure en cours,
à l'heure locale du point ; les heures de nuit sont grisées. Il s'ouvre sur le
**jour de la mission**, et une ligne au-dessus donne les heures que la prévision
favorise ce jour-là :

- de jour, du lever au coucher du soleil ;
- sans pluie ni neige ;
- avec le vent à 10, 80 et 120 m et les rafales sous la limite indicative.

Cette ligne lit la prévision, elle ne dit pas qu'un vol est possible : les
[vérifications](verification.md), le manuel du drone et l'anémomètre sur place
font foi. Au-delà de deux jours, la prévision vient d'un modèle plus grossier
(ARPEGE, mailles d'environ 10 km) : actualisez-la la veille, puis le matin même. Un
jour à plus de quatre jours n'a pas encore de prévision : la ligne dit à partir de
quel jour revenir.

| Colonne | Signification |
| --- | --- |
| Heure | jour du mois et heure |
| 10 m, 80 m, 120 m | vent moyen à cette hauteur au-dessus du sol, en km/h (120 m : la hauteur maximale habituelle d'un vol de drone) |
| Raf. | rafales à 10 m, en km/h |
| Dir. | d'où vient le vent à 10 m (SO : du sud-ouest) ; la flèche montre où il va ; survolez pour la direction à 120 m |
| °C | température à 2 m |
| Pluie | pluie et neige tombées dans l'heure écoulée, en mm |

Les vents au-delà de la limite indicative (36 km/h, soit 10 m/s, par
défaut, réglable dans les [réglages](settings.md#meteo)) sont en
gras sur fond orange. Sous le tableau : l'heure de réception de la
prévision et l'altitude de la maille du modèle, avec un avertissement quand
la prévision est celle d'un autre lieu (à plus de 10 km).

[![La section Météo : le tableau heure par heure](img/screenshots/fr/mission-weather-panel.png)](img/screenshots/fr/mission-weather-panel.png)

## Les cartes

Sous le tableau, une seule ligne : **Carte**, la hauteur pour le vent, et
**Afficher**.

1. Sélectionnez une **heure** dans le tableau.
2. Choisissez la **Carte** : *Vent – Open-Meteo*, ou l'une de celles d'AROME.
3. Cliquez sur **Afficher**. Si le tableau est vide, ou montre la prévision d'un
   autre lieu, il est d'abord rempli : la carte a besoin de ses heures.

Sélectionnez ensuite une autre heure, ou une autre hauteur : la carte suit. Le choix
de la carte est gardé pour la fois suivante.

### Vent d'Open-Meteo

Une seule requête demande la prévision d'une grille de 5 × 5 points espacés de 1 km
autour du point (plus espacés, jusqu'à 5 km, pour couvrir une grande mission FlyPath
autour de lui), à 10, 80 ou 120 m (120 m par défaut).

Les flèches sont placées dans une couche du groupe **Météo**, *Vent – jour heure –
hauteur*, en mémoire : elle disparaît à la fermeture du projet. Chaque
flèche indique où va le vent, s'allonge quand il forcit, et prend la
couleur de la limite indicative des réglages : verte jusqu'à 75 % de
celle-ci, orange jusqu'à elle, rouge au-delà (à 10 m, les rafales
comptent). Son étiquette donne la vitesse en km/h, et les rafales à 10 m.

Sélectionner une autre heure ou une autre hauteur met la couche à jour
aussitôt, sans nouvelle requête ; **Afficher** redemande la grille
(pour un nouveau point, ou une prévision plus fraîche).

!!! note "Mailles du modèle"
    Chaque flèche est la prévision de la maille du modèle (1,5 à 2,5 km)
    qui contient son point : des flèches voisines peuvent être la même
    maille, et les effets du relief ou des obstacles plus fins qu'une
    maille n'y sont pas. La carte montre l'écoulement général autour du
    site, pas le vent en lisière d'un bois ou derrière un bâtiment.

[![Les flèches du vent sur la carte, colorées selon la limite des réglages](img/screenshots/fr/mission-weather.png)](img/screenshots/fr/mission-weather.png)

## AROME par Météo-France

Les cartes dont le nom finit par *AROME* montrent le modèle AROME lui-même, demandé à
Météo-France. Il leur faut une clé gratuite ; sans clé, la ligne propose
**Ajouter une clé…**, qui ouvre les réglages. La carte demandée remplace à l'écran la
carte colorée affichée avant elle, qui reste dans le projet, décochée.

Pour le vent :

* une flèche par maille du modèle (0,01°, environ 1 km), sur 4 km autour
  du point, ou plus pour couvrir une grande mission FlyPath autour de lui
  (au-delà de 200 flèches, une maille sur deux ou plus est dessinée) ;
* les hauteurs du modèle, **10, 20, 50 ou 100 m** (100 m par défaut) ;
* la couche des flèches est la même que celle d'Open-Meteo : elle montre
  les dernières demandées, et son nom finit par *AROME*.

Les cartes affichées **suivent le lieu et le jour de la mission** : choisissez un
autre point (sur la carte, par une [adresse](panel.md#aller-a-un-lieu)…) ou une autre
zone de vol, et elles sont redemandées là-bas. Ce n'est pas le cas quand le lieu est
la *Vue de la carte* : cliquez alors sur **Afficher**. *Centrer la carte* déplace la carte, pas le
lieu de la mission : la ligne d'état prévient quand la carte demandée est hors de
la vue.

Chaque heure et chaque hauteur est demandée quand vous la choisissez, pour les
couches affichées (2 requêtes pour le vent, 3 à 10 m avec les
rafales ; celles déjà reçues sont gardées). La ligne d'état donne le passage
du modèle (un nouveau toutes les 3 heures, disponible quelques heures après,
jusqu'à 51 heures : les derniers jours du tableau n'ont pas de carte AROME).

Les données sont sous
[Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/),
libres et gratuites pour tout usage, professionnel compris.

Pour obtenir une clé :

1. créez un compte sur
   [portail-api.meteofrance.fr](https://portail-api.meteofrance.fr) ;
2. abonnez-vous à l'API **Modèle AROME** (gratuite) ;
3. générez une clé de type *API Key* et collez-la dans les réglages
   (groupe **Météo**, *Cartes AROME*, **Clé d'API**). Une clé a une fin de
   validité : générez-en une autre quand elle est refusée.

Le modèle couvre la France métropolitaine et ses voisins : outre-mer, **Afficher**
est grisé pour ces cartes, et le vent d'Open-Meteo reste disponible.

## Température, précipitations et visibilité

Ces trois cartes sont des grilles colorées du modèle AROME (mailles
d'environ 1 km), ajoutées au projet sur **30 km de côté** autour du point
(plus pour une grande mission FlyPath), sous les flèches du vent.

| Carte | Ce qu'elle montre | Couleurs |
| --- | --- | --- |
| Température | à 2 m, à l'heure sélectionnée | du bleu au rouge, entre le minimum et le maximum de la carte |
| Précipitations | cumul de l'heure qui finit à l'heure sélectionnée (pluie et neige, en mm) | vert très pâle jusqu'à 0,1 mm, puis du bleu clair au rouge, jusqu'au maximum de la carte |
| Visibilité | la plus faible de cette même heure | rouge jusqu'à 1 km, orange, jaune, gris jusqu'à 10 km, vert très pâle au-delà |

La légende de la température et des précipitations est **recalculée sur chaque
carte**, entre ses valeurs réelles : une même couleur ne veut pas dire la même
valeur d'une carte ou d'une heure à l'autre, lisez la légende. Celle de la
visibilité est fixe.

Une couche de précipitations ou de visibilité **toute en vert pâle est
donc un bon signe**. La ligne d'état donne les chiffres : la valeur au point et les
extrêmes sur la carte (le modèle plafonne la visibilité vers 20 km).
L'opacité de la couche (60 %) se règle dans ses propriétés, et vos réglages
d'opacité sont conservés.

La carte **affichée** suit l'heure du tableau, avec les flèches du vent ; celles qui
sont décochées gardent l'heure écrite dans leur nom jusqu'à ce que vous les
choisissiez de nouveau. Chaque carte est une requête par heure (celles déjà reçues
sont gardées).

Les grilles sont des fichiers GeoTIFF du dossier `weather` de la
bibliothèque personnelle : un projet enregistré les retrouve. Ils sont
supprimés au bout de 30 jours, une prévision de cet âge n'ayant plus
d'usage.

!!! note "Une prévision par maille"
    La pluie et le brouillard sont souvent très locaux : une maille sèche
    ou dégagée n'est pas une garantie. Regardez le ciel, et le radar des
    pluies le jour du vol.

## Sans réseau

La dernière prévision reçue est conservée (bibliothèque personnelle,
dossier `wind`) et réaffichée avec son âge : les heures passées sont
écartées, et une prévision de plus de 3 heures est signalée « Prévision
ancienne : actualisez-la avant de voler ». Elle n'est jamais présentée
comme récente.

## Données et licence

Prévisions : modèles de Météo-France, diffusés par Open-Meteo.com sous la
licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ; les
cartes AROME avec une clé : Météo-France, Licence Ouverte 2.0. Les sources
sont citées sous les cartes. La section peut être désactivée dans les réglages : elle
n'envoie alors plus aucune requête.
