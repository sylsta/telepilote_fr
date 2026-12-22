# Mission

L'onglet **Mission** prépare un vol. On y choisit une fois, en haut, le lieu,
le jour, la catégorie, le drone et le télépilote ; ses quatre sections s'en
servent :

- **Vérifications** : [ce que disent les données](verification.md) sur le
  lieu, les démarches à prévoir et les contacts ;
- **Météo** : la [prévision](weather.md) heure par heure et les cartes ;
- **Profil** : [le sol, les bâtiments et les arbres, et le drone](profile.md)
  le long du trajet de la mission FlyPath (il lit la mission elle-même,
  pas le lieu choisi) ;
- **Terrain** : les [couches hors ligne](offline.md), pour travailler sans
  réseau, et les [données à garder](download.md) : modèles et nuages de
  points LiDAR HD, RGE ALTI, BD TOPO.

Changer un choix ne déclenche aucune requête : chaque section a son bouton,
car chacune interroge d'autres services.

## Choisir le lieu

- *Rectangle tracé* (par défaut : cliquez sur **Tracer** et tracez-le sur
  la carte autour de la zone de vol) ;
- *Vue de la carte* : toute la fenêtre de la carte, souvent bien plus
  grande que la zone de vol ;
- *Mission FlyPath* : la mission affichée par FlyPath dans le projet ;
- *Zone de vol* : une [zone de vol](zones.md) avec contour, choisie dans
  une seconde liste ;
- *Point* : un point de décollage (voir [plus bas](#un-point-de-decollage)).

Chaque section prend du lieu ce qu'il lui faut :

| Lieu | Vérifications | Météo | Terrain |
| --- | --- | --- | --- |
| Rectangle, vue, mission FlyPath | le rectangle | son centre | le rectangle |
| Zone de vol | son polygone | son premier point de décollage, sinon le centre de son contour | son rectangle englobant |
| Point | le point | le point | un carré autour du point |

Quand le lieu est une zone de vol, ou un point de décollage d'une zone, les
vérifications gardent la zone : elle est écrite sur la fiche PDF, proposée
avec le vol noté, et leur résultat devient les dernières vérifications de la
zone.

Tant que l'onglet est affiché, le lieu est **entouré de pointillés bleus
sur la carte** (le polygone et le rectangle pour une zone de vol). Pour les
couches hors ligne, c'est une couche du projet, **Zone hors ligne (marge de
1 km)** : elle comprend la marge, se décoche comme les autres et disparaît
quand on quitte la page (elle n'est pas emportée hors ligne et ne demande
rien à la fermeture de QGIS).

### Un point de décollage

- **Centre de la carte** (par défaut, tant qu'aucun point n'est choisi) ;
- **Choisir sur la carte** : cliquez le point de décollage sur la carte ;
- **Mission FlyPath** : le centre de la mission affichée par FlyPath ;
- **Zone de vol** (à côté du point) : un point de décollage d'une
  [zone de vol](zones.md), choisi dans un menu (une entrée par zone, un
  sous-menu pour une zone à plusieurs points de décollage ; le centre de
  son contour pour une zone qui n'en a pas). Tout autre point quitte la
  zone.

Le point est marqué d'un cercle orange sur la carte. Dans la section
**Terrain**, **Autour du point** donne la distance prise de chaque côté
(500 m par défaut, de 50 m à 5 km).

## Le jour, la catégorie, le drone et le télépilote

| Champ | À quoi il sert |
| --- | --- |
| **Jour** | heures du soleil, cycle des zones UAS du SIA, certificats et documents valables ce jour-là, fiche PDF, vol noté |
| **Catégorie** | certificat demandé au télépilote, fiche PDF, vol noté |
| **Drone** | [démarches à prévoir](verification.md#demarches-a-prevoir) (sa classe, sa fiche), documents à jour, fiche PDF, vol noté |
| **Télépilote** | certificats, fiche PDF, vol noté |

- La **catégorie** suit la classe du drone, tant que vous ne la choisissez
  pas. *Non précisée* la laisse de nouveau suivre le drone.
- Une **zone de vol** choisie comme lieu donne sa catégorie prévue et le
  premier jour à venir de ses [vols prévus](zones.md#demarches-et-echeances) ;
  vous pouvez ensuite les changer.
- Changer le **jour** après une vérification refait aussitôt le soleil et
  les zones UAS (d'après le fichier importé), sans nouvelle requête. Les
  autres résultats restent ceux de l'heure indiquée en bas.
- Le **télépilote** se choisit parmi [ceux de l'équipe](pilots.md), ou se
  saisit.

En dessous, une ligne orange dit ce qui manque ce jour-là : certificat du
télépilote absent ou périmé pour la catégorie, assurance, enregistrement ou
entretien du drone dépassé. Rien ne s'affiche quand il n'y a rien à dire, ce
qui n'est pas une autorisation : seuls les documents saisis dans l'onglet
**Équipe** sont regardés.

Le drone, le télépilote et la catégorie choisie sont retenus d'une session à
l'autre. Le jour revient à aujourd'hui, et le lieu est à choisir.
