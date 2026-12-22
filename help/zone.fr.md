# Zone de mission

L'onglet **Mission** réunit ce qui concerne la zone de la mission. La zone se
choisit une fois, en haut de l'onglet, et sert à ses trois premières sections :

- **Hors ligne** : les couches visibles du projet pour la zone, pour
  [travailler sur le terrain sans réseau](offline.md) ;
- **Données** : les [données de la zone](download.md) à garder et à
  traiter : modèles et nuages de points LiDAR HD, RGE ALTI, BD TOPO ;
- **Vérifications** : [ce que disent les données](verification.md) sur la
  zone, et les démarches à prévoir, comme pour un point de décollage ;
- **Profil** : [le sol, les bâtiments et les arbres, et le drone](profile.md)
  le long du trajet de la mission FlyPath (il lit la mission elle-même,
  pas la zone).

## Choisir la zone

- *Rectangle tracé* (par défaut : cliquez sur **Tracer** et tracez-le sur
  la carte autour de la zone de vol) ;
- *Vue de la carte* : toute la fenêtre de la carte, souvent bien plus
  grande que la zone de vol ;
- *Mission FlyPath* : la mission affichée par FlyPath dans le projet ;
- *Zone de vol* : une [zone de vol](zones.md) avec contour, choisie dans
  une seconde liste. Les vérifications portent sur son **polygone** (les
  objets qui le touchent, les distances depuis son bord) et gardent la
  zone, comme pour un point de décollage d'une zone ; les sections Hors
  ligne et Données prennent son rectangle englobant. Les deux sont
  entourés : le polygone, et le rectangle.
![Tampon exact autour d'une zone de vol, comparé à des angles vifs](img/tampon_exclusion_tiers_fr.svg)
- 
Tant que l'onglet est affiché, la zone est **entourée de pointillés bleus
sur la carte**. Dans la section Hors ligne, c'est une couche du projet,
**Zone hors ligne (marge de 1 km)** : elle comprend la marge, se décoche
comme les autres et disparaît quand on quitte la section (elle n'est pas
emportée hors ligne et ne demande rien à la fermeture de QGIS). Dans les
sections Données et Vérifications, un simple tracé de la zone seule.

Chaque section garde son nom, son estimation, son bouton et sa liste :
l'une prépare des zones hors ligne, l'autre télécharge des données.
