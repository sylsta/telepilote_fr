# Vent

La section **Vent** de l'onglet [Point](point.md) donne, heure par heure pour les deux jours à venir, la
prévision du vent au point de décollage : sa vitesse à **10 m, 80 m et
120 m** au-dessus du sol (120 m : la hauteur maximale habituelle d'un vol de
drone), les **rafales** à 10 m et la **direction**.

!!! warning "Service gratuit d'Open-Meteo : usage non commercial uniquement"
    Les prévisions viennent des modèles de Météo-France (AROME, ARPEGE
    au-delà de deux jours) via [Open-Meteo](https://open-meteo.com). Son
    service gratuit ne demande pas de clé, mais il est réservé à un **usage
    non commercial**, avec des limites d'usage raisonnable (voir ses
    [conditions](https://open-meteo.com/en/terms)). Pour un usage
    professionnel (missions rémunérées, entreprise), prenez un abonnement
    Open-Meteo et saisissez sa clé d'API dans les
    [réglages](settings.md#vent-open-meteo) : l'onglet utilise alors le
    serveur des abonnements, et l'avertissement disparaît.

!!! note "Une prévision, pas une mesure"
    Les valeurs sont celles d'une maille de modèle de 1,5 à 2,5 km, à une
    heure donnée. Le vent sur place, sous une crête, près d'une haie ou
    entre des bâtiments, peut être bien différent : **l'anémomètre sur
    place fait foi**, et la limite est celle du manuel du drone.

## Utilisation

1. Choisissez le point en haut de l'onglet [Point](point.md) (centre de
   la carte par défaut, point choisi sur la carte, ou mission FlyPath).
2. Cliquez sur **Actualiser**. Une requête est envoyée à Open-Meteo :
   jamais d'elle-même, ni quand la carte bouge.

Le tableau donne, à partir de l'heure en cours, en km/h et à l'heure
locale du point :

| Colonne | Signification |
| --- | --- |
| Heure | jour du mois et heure |
| 10 m, 80 m, 120 m | vent moyen à cette hauteur au-dessus du sol |
| Rafales | rafales à 10 m |
| Direction | d'où vient le vent à 10 m (SO : du sud-ouest) ; la flèche montre où il va ; survolez pour la direction à 120 m |

Les valeurs au-delà de la limite indicative (36 km/h, soit 10 m/s, par
défaut, réglable dans les [réglages](settings.md#vent-open-meteo)) sont en
gras sur fond orange. Sous le tableau : l'heure de réception de la
prévision et l'altitude de la maille du modèle.

## Carte du vent

Sous le tableau, à côté de **Carte**, le bouton **Afficher** dessine le vent
autour du point en flèches sur la carte. Les flèches viennent d'Open-Meteo, ou directement de
Météo-France quand sa clé est dans les
[réglages](settings.md#vent-open-meteo) (voir
[AROME par Météo-France](#arome-par-meteo-france)). Avec Open-Meteo :

1. Sélectionnez une **heure** dans le tableau (l'heure en cours par
   défaut) et choisissez la **hauteur** à côté du bouton (10, 80 ou 120 m ;
   120 m par défaut).
2. Cliquez sur **Afficher**. Une seule requête demande la prévision
   d'une grille de 5 × 5 points espacés de 1 km autour du point (plus
   espacés, jusqu'à 5 km, pour couvrir une grande mission FlyPath autour
   de lui).

Les flèches sont placées dans une couche du projet, *Vent – jour heure –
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

## AROME par Météo-France

Avec une clé de Météo-France, la carte du vent montre le modèle AROME
lui-même :

* une flèche par maille du modèle (0,01°, environ 1 km), sur 4 km autour
  du point, ou plus pour couvrir une grande mission FlyPath autour de lui
  (au-delà de 200 flèches, une maille sur deux ou plus est dessinée) ;
* les hauteurs du modèle, **10, 20, 50 ou 100 m** (100 m par défaut), au
  lieu de 10, 80 ou 120 m ;
* des données sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/),
  libres et gratuites pour tout usage, professionnel compris.

Le tableau reste sur Open-Meteo, et la carte prend ses heures :
**Actualiser** d'abord, comme avant. Chaque heure et chaque hauteur est
demandée quand vous la choisissez, tant que la couche du vent est dans le
projet (2 requêtes, 3 à 10 m avec les rafales ; celles déjà reçues sont
gardées). La ligne d'état donne le passage du modèle (un nouveau toutes les
3 heures, disponible quelques heures après, jusqu'à 51 heures : les
dernières heures du tableau peuvent le dépasser).

Pour obtenir une clé :

1. créez un compte sur
   [portail-api.meteofrance.fr](https://portail-api.meteofrance.fr) ;
2. abonnez-vous à l'API **Modèle AROME** (gratuite) ;
3. générez une clé de type *API Key* et collez-la dans les réglages
   (**Clé Météo-France**). Une clé a une fin de validité : générez-en une
   autre quand elle est refusée.

Le modèle couvre la France métropolitaine et ses voisins : outre-mer, la
carte du vent vient d'Open-Meteo.

## Température, précipitations et visibilité

Avec la clé de Météo-France, une première liste apparaît à côté de
**Carte** : *Vent*, *Température*, *Précipitations* ou *Visibilité*.
Choisissez la carte et une heure dans le tableau, puis cliquez sur
**Afficher** : une grille colorée du modèle AROME (mailles d'environ 1 km)
est ajoutée au projet, sur **30 km de côté** autour du point (plus pour une
grande mission FlyPath), sous les flèches du vent.

| Carte | Ce qu'elle montre | Couleurs (échelle fixe) |
| --- | --- | --- |
| Température | à 2 m, à l'heure choisie | tous les 5 °C de -10 à 40 °C, du bleu (froid) au rouge |
| Précipitations | cumul de l'heure qui finit à l'heure choisie (pluie et neige, en mm) | transparent jusqu'à 0,1 mm, puis du bleu clair au rouge (plus de 10 mm) |
| Visibilité | la plus faible de cette même heure | rouge jusqu'à 1 km, orange, jaune, gris jusqu'à 10 km, transparent au-delà |

Une couche de précipitations ou de visibilité **vide est donc un bon
signe**. La ligne d'état donne les chiffres : la valeur au point et les
extrêmes sur la carte (le modèle plafonne la visibilité vers 20 km).
L'opacité de la couche (60 %) se règle dans ses propriétés, et vos réglages
d'opacité sont conservés.

La couche de la carte **choisie dans la liste** suit l'heure sélectionnée
dans le tableau ; les autres gardent l'heure écrite dans leur nom. Chaque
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
cartes AROME avec une clé : Météo-France, Licence Ouverte 2.0. L'onglet les
crédite. L'onglet peut être désactivé dans les réglages : il
n'envoie alors plus aucune requête.
