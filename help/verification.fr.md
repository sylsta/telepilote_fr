# Vérification

La section **Vérifications** de l'onglet [Point](point.md) dit ce que disent les données en un point de
décollage, vérification par vérification : les zones géographiques UAS du
SIA, les restrictions drones de la catégorie Ouverte, les ZICAD, les
espaces protégés, la distance aux zones d'habitation, les zones d'activité
ou d'intérêt et les obstacles alentour, la base Centipède RTK la plus
proche, et les heures du soleil.

!!! warning "Rien trouvé n'est pas une autorisation"
    L'onglet ne rapporte que ce qu'il a trouvé dans chaque source, au
    moment où il l'a interrogée. « Rien trouvé » ne veut rien dire de
    plus : les données peuvent être incomplètes ou en retard, certaines
    règles ne sont dans aucune donnée (rassemblements de personnes, arrêté
    préfectoral, NOTAM, accord du propriétaire du terrain), et la
    réglementation en vigueur, la décision de voler et sa responsabilité
    restent au télépilote. Rien ici ne dit jamais qu'un vol est autorisé.

## Utilisation

1. Choisissez le point en haut de l'onglet [Point](point.md) (centre de
   la carte par défaut, point choisi sur la carte, ou mission FlyPath) : le
   [vent](wind.md) utilise le même.
2. Choisissez le **jour** du vol : il fixe les heures du soleil et le
   cycle des zones UAS du SIA utilisé.
3. Cliquez sur **Vérifier**. Une quinzaine de requêtes partent en
   arrière-plan (l'avancement est dans la barre des tâches de QGIS) ; le
   panneau reste utilisable.

Chaque vérification est une carte, marquée par son statut ; les cartes
sont empilées, les plus graves d'abord, le soleil en dernier, sous une
ligne qui compte chaque statut :

| Marque | Sens |
| --- | --- |
| ⛔ | les données l'interdisent au point (vol interdit, ZICAD) |
| ⚠ | une contrainte s'applique (hauteur limitée, conditions d'une zone, zone d'habitation à moins de 150 m) |
| ℹ | quelque chose à lire (espace protégé, site ou obstacle proche, base Centipède éloignée) |
| ○ | rien trouvé dans cette source |
| ? | la source n'a pas pu être lue (pas de réseau, service en panne, zones UAS non importées) : rien ne peut être dit |

Chaque carte donne ce qui a été trouvé, puis le détail (zones, sites,
distances). Survolez une carte pour la source où elle a été lue. Un
détail qui a une page (la fiche INPN d'un espace protégé, le site de
l'autorité d'une zone UAS) est un lien. Rien n'est conservé : relancez
les vérifications le jour du vol.

## Les vérifications

| Vérification | Source | Ce qui est cherché |
| --- | --- | --- |
| Zones UAS (SIA) | le jeu de données importé dans l'onglet [Couches](layers.md#zones-geographiques-uas-du-sia), cycle en vigueur le jour choisi | les zones dont le contour horizontal contient le point, avec leur restriction, leurs limites verticales et le site de leur autorité ; un cycle périmé est signalé |
| Restrictions drones | WFS de la Géoplateforme, `carte_restriction_drones_lf` (DGAC) | la restriction qui contient le point : vol interdit, ou la hauteur maximale lue dans son texte (`limite`), et sa remarque |
| ZICAD | WFS de la Géoplateforme (SGDSN) | une zone où la captation de données depuis un aéronef est interdite sans dérogation, même là où le vol est permis |
| Espaces protégés | WFS de la Géoplateforme, les neuf types d'objets PatriNat de l'onglet [Couches](layers.md#espaces-proteges-patrinat-geoplateforme-wfs) | les espaces protégés qui contiennent le point, avec leur fiche INPN, où sont leurs règles |
| Zones d'habitation | BD TOPO, `zone_d_habitation` | la zone d'habitation la plus proche à moins de 1 km ; à moins de 150 m, c'est signalé |
| Zones d'activité ou d'intérêt | BD TOPO, `zone_d_activite_ou_d_interet` | les zones à moins de 500 m (hôpitaux, écoles, prisons, sites industriels…), les plus proches d'abord |
| Obstacles | BD TOPO, `ligne_electrique` et `construction_ponctuelle` | les lignes électriques et constructions ponctuelles (antennes, pylônes, éoliennes…) à moins de 500 m, avec leur hauteur quand la BD TOPO la donne |
| Centipède RTK | carte Centipède (ODbL) | la base active la plus proche, son point de montage et sa distance, et le contrôle de sa position ; au-delà de 30 km c'est signalé, la précision RTK baissant avec la distance |
| Soleil | calculé (algorithme de la NOAA, à une minute près) | lever, coucher et crépuscule civil (soleil à 6° sous l'horizon) le jour choisi, à l'heure de l'ordinateur |

Les 150 m sont la distance horizontale que la sous-catégorie A3 de la
catégorie Ouverte garde avec les zones résidentielles, commerciales,
industrielles ou récréatives (règlement (UE) 2019/947, UAS.OPEN.040) ;
seules les zones d'habitation de la BD TOPO sont cherchées, les autres
types de zones sont à vérifier sur la carte. Les distances sont mesurées
du point au contour des objets.

Les vérifications demandent du réseau ; sur le terrain sans réseau, les
zones UAS et le soleil sont toujours donnés, les autres cartes sont
marquées ?.
