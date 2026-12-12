# Vent

L'onglet **Vent** donne, heure par heure pour les deux jours à venir, la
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

1. Choisissez le point : **Centre de la carte** (par défaut), **Choisir sur
   la carte** (cliquez le point de décollage), ou **Mission FlyPath** (le
   centre de la mission affichée par FlyPath). Le point est marqué en
   orange sur la carte tant que l'onglet est affiché.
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

## Sans réseau

La dernière prévision reçue est conservée (bibliothèque personnelle,
dossier `wind`) et réaffichée avec son âge : les heures passées sont
écartées, et une prévision de plus de 3 heures est signalée « Prévision
ancienne : actualisez-la avant de voler ». Elle n'est jamais présentée
comme récente.

## Données et licence

Prévisions : modèles de Météo-France, diffusés par Open-Meteo.com sous la
licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ;
l'onglet les crédite. L'onglet peut être désactivé dans les réglages : il
n'envoie alors plus aucune requête.
