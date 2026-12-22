# Point de décollage

L'onglet **Point** réunit ce qui concerne le point de décollage. Le point
se choisit une fois, en haut de l'onglet, et sert à ses deux sections :

- **Vérifications** : [ce que disent les données au point](verification.md)
  pour un jour : zones UAS du SIA, restrictions drones, ZICAD, espaces
  protégés, distance aux zones d'habitation, sites et obstacles alentour,
  base Centipède la plus proche, heures du soleil ;
- **Météo** : la [prévision](weather.md) au point, heure par heure (vent à
  10, 80 et 120 m, température, pluie), et les cartes AROME de
  Météo-France.

## Choisir le point

- **Centre de la carte** (par défaut : pris quand une section est lancée
  avant qu'un point soit choisi) ;
- **Choisir sur la carte** : cliquez le point de décollage sur la carte ;
- **Mission FlyPath** : le centre de la mission affichée par FlyPath ;
- **Zone de vol** (à côté du point) : un point de décollage d'une
  [zone de vol](zones.md), choisi dans un menu (une entrée par zone, un
  sous-menu pour une zone à plusieurs points de décollage ; le centre de
  son contour pour une zone qui n'en a pas). La zone est nommée sous le
  point ; les vérifications la gardent alors : elle est écrite sur la fiche
  PDF, proposée avec le vol noté, et leur résultat devient les dernières
  vérifications de la zone. Tout autre point quitte la zone.

Le point est marqué d'un cercle orange sur la carte tant que l'onglet est
affiché. Le changer ne déclenche aucune requête : chaque section a son
bouton (**Vérifier**, **Actualiser**), car chacune interroge d'autres
services.
