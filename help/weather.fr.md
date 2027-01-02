# Météo

La section **Météo** de l'onglet [Mission](mission.md) a deux blocs, un par
source, indépendants l'un de l'autre :

| Bloc | Source | Ce qu'il donne |
| --- | --- | --- |
| **Prévision au point** | Open-Meteo (sans clé) | heure par heure au point de décollage : vent à 10, 80 et 120 m, rafales, direction, température, pluie ; flèches du vent sur la carte |
| **Cartes AROME** | Météo-France (clé gratuite) | cartes du modèle autour du point : vent, température, précipitations, visibilité |

La météo est celle d'un point, écrit en haut de la section : le point choisi
comme lieu, le premier point de décollage de la zone de vol, ou le centre de
la zone.

Toutes les couches météo sont rangées dans un groupe **Météo** de l'arbre des
couches, sous les zones de vol : un clic les masque toutes. Vous pouvez le déplacer ou
le renommer, les couches suivantes y vont quand même. Les couches d'un projet
enregistré avant ce groupe restent où elles sont.

## Prévision au point (Open-Meteo)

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

### Le tableau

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

### Flèches du vent

Sous le tableau, **Flèches du vent** dessine le vent autour du point sur la
carte :

1. Sélectionnez une **heure** dans le tableau et choisissez la **hauteur**
   (10, 80 ou 120 m ; 120 m par défaut).
2. Cliquez sur **Afficher**. Une seule requête demande la prévision
   d'une grille de 5 × 5 points espacés de 1 km autour du point (plus
   espacés, jusqu'à 5 km, pour couvrir une grande mission FlyPath autour
   de lui). Si le tableau est vide, ou montre la prévision d'un autre lieu, il
   est d'abord rempli : les flèches ont besoin de ses heures.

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

Le bloc **Cartes AROME** montre le modèle AROME lui-même, demandé à
Météo-France. Il lui faut une clé gratuite ; sans clé, le bloc propose
**Ajouter une clé…**, qui ouvre les réglages. Il ne dépend pas du tableau
d'Open-Meteo :

1. choisissez la **Carte** : *Vent*, *Température*, *Précipitations* ou
   *Visibilité* (et la hauteur, pour le vent) ;
2. choisissez l'**Heure**, parmi les 48 à venir (à l'heure de votre
   ordinateur) ;
3. cliquez sur **Afficher**. La carte demandée remplace à l'écran la carte
   colorée affichée avant elle, qui reste dans le projet, décochée.

Pour le vent :

* une flèche par maille du modèle (0,01°, environ 1 km), sur 4 km autour
  du point, ou plus pour couvrir une grande mission FlyPath autour de lui
  (au-delà de 200 flèches, une maille sur deux ou plus est dessinée) ;
* les hauteurs du modèle, **10, 20, 50 ou 100 m** (100 m par défaut) ;
* la couche des flèches est la même que celle du premier bloc : elle montre
  les dernières demandées, et son nom finit par *AROME*.

La carte affichée **suit le lieu de la mission** : choisissez un autre point (sur
la carte, par une [adresse](panel.md#aller-a-un-lieu)…) ou une autre zone de vol, et
elle est redemandée là-bas. Ce n'est pas le cas quand le lieu est la *Vue de la
carte* : cliquez alors sur **Afficher**. *Centrer la carte* déplace la carte, pas le
lieu de la mission : la ligne d'état prévient quand la carte demandée est hors de
la vue.

Chaque heure et chaque hauteur est demandée quand vous la choisissez, tant
que la couche est dans le projet (2 requêtes pour le vent, 3 à 10 m avec les
rafales ; celles déjà reçues sont gardées). La ligne d'état donne le passage
du modèle (un nouveau toutes les 3 heures, disponible quelques heures après,
jusqu'à 51 heures : les dernières heures de la liste peuvent manquer).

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

Le modèle couvre la France métropolitaine et ses voisins : outre-mer, le
bouton **Afficher** de ce bloc est grisé, et le premier bloc reste
disponible.

## Température, précipitations et visibilité

Ces trois cartes sont des grilles colorées du modèle AROME (mailles
d'environ 1 km), ajoutées au projet sur **30 km de côté** autour du point
(plus pour une grande mission FlyPath), sous les flèches du vent.

| Carte | Ce qu'elle montre | Couleurs |
| --- | --- | --- |
| Température | à 2 m, à l'heure choisie | du bleu au rouge, entre le minimum et le maximum de la carte |
| Précipitations | cumul de l'heure qui finit à l'heure choisie (pluie et neige, en mm) | vert très pâle jusqu'à 0,1 mm, puis du bleu clair au rouge, jusqu'au maximum de la carte |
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

La couche de la carte **choisie dans la liste** suit l'**Heure** du bloc ; les autres gardent l'heure écrite dans leur nom. Chaque
carte est une requête par heure (celles déjà reçues sont gardées).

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
cartes AROME avec une clé : Météo-France, Licence Ouverte 2.0. Chaque bloc
crédite sa source. La section peut être désactivée dans les réglages : elle
n'envoie alors plus aucune requête.
