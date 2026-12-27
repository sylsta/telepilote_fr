# Profil de mission

La section **Profil** de l'onglet [Mission](mission.md) trace, le long du trajet
de la mission FlyPath, le sol, les bâtiments et les arbres, et le drone,
avec les obstacles rencontrés.

!!! warning "Une aide à la préparation, pas une garantie"
    Les chiffres viennent de données précises à quelques mètres : le sol
    du RGE ALTI, les modèles de surface du LiDAR HD (s'ils sont
    téléchargés), les obstacles de la BD TOPO (incomplets : une ligne
    récente ou une grue n'y est pas). Allez voir les lieux avant de voler,
    et gardez une marge de sécurité.

## L'obstacle le plus haut de la zone

En haut de la section, **Chercher l'obstacle le plus haut de la zone** n'a pas
besoin de trajet : le bouton regarde toute la zone de la mission (zone de vol,
rectangle, bande autour d'une ligne…), et 10 m autour, dans le **modèle de hauteur (MNH)** du
LiDAR HD, à télécharger d'abord dans [Données à garder](download.md). Il donne :

- la hauteur de l'objet le plus haut (arbre, bâtiment, pylône) au-dessus du sol
  **sous lui**, et « Le montrer sur la carte » ;
- la hauteur conseillée **avec suivi du terrain** : cet objet plus 10 m ;
- **sans suivi du terrain**, la hauteur à partir de chaque point de décollage
  de la zone de vol : le sommet le plus haut de la zone, au-dessus du sol du
  décollage, plus 10 m. En relief, elle peut être bien plus grande. Elle
  demande aussi le **modèle de surface (MNS)**.

Un avertissement, en rouge, signale une hauteur au-dessus de la limite (120 m,
zone de vol ou restriction drones), un aérodrome qui limite aussi l'altitude, ou
un modèle qui ne couvre qu'une partie de la zone. Sans suivi du terrain, il
signale aussi un drone trop haut au-dessus du **sol le plus bas** de la zone (une
vallée sous le décollage) ; il faut pour cela le modèle de terrain (MNT). Le
trajet entre le décollage et la zone n'est pas regardé. Le résultat figure dans la fiche PDF des vérifications. La zone doit
tenir dans un rectangle de 25 km².

!!! warning "Ce que le modèle ne voit pas"
    Des fils, des câbles ou des mâts fins peuvent manquer, comme tout ce qui a
    été construit ou a poussé depuis le relevé. Allez voir les lieux.

## Utilisation

1. Préparez la mission dans FlyPath : son trajet et ses points de passage
   sont sur la carte.
2. Dans la section Profil, choisissez le **vol** (une mission découpée en
   plusieurs vols, un par batterie, a une ligne par vol). Le bouton ⟳
   relit la mission de FlyPath après une modification.
3. Vérifiez la **hauteur** : la hauteur du drone au-dessus du point de
   décollage pour les points de passage dont FlyPath ne donne pas la
   hauteur (sans suivi du terrain, FlyPath n'écrit pas de hauteur sur ses
   points : tous volent à l'altitude réglée dans FlyPath, lue ici par
   défaut).
4. Cliquez sur **Calculer le profil**. Les requêtes partent en arrière-plan
   (la progression est dans la barre des tâches de QGIS).

[![La section Profil : le sol, le drone et la hauteur limite le long du trajet](img/screenshots/fr/mission-profile-panel.png)](img/screenshots/fr/mission-profile-panel.png)

## Ce qui est tracé

- **Sol** (brun) : l'altitude du sol tous les 10 m le long du trajet, par
  le service de calcul altimétrique de la Géoplateforme (RGE ALTI) ;
- **Bâtiments et arbres** (vert) : le modèle de surface (MNS) du LiDAR HD,
  quand un téléchargement de [données](download.md) couvre le
  trajet ; sinon c'est dit, et ils ne sont pas pris en compte ;
- **Drone** (bleu, points de passage en pastilles) : l'altitude du point
  de décollage (le sol au premier point de passage, d'où FlyPath mesure
  ses hauteurs) plus la hauteur du drone ;
- **Obstacles** (rouge) : les lignes électriques croisées (en tirets) et
  les constructions ponctuelles (pylônes, antennes, éoliennes…) à moins de
  50 m du trajet, en barre de leur hauteur quand la BD TOPO la donne ;
- **La hauteur maximale au-dessus du sol** (orange, en tirets), quand le
  drone s'en approche : la plus basse des 120 m de la catégorie Ouverte,
  de la hauteur maximale de la [zone de vol](zones.md) choisie comme zone
  de la mission, et de la plus basse des restrictions drones trouvées par
  les [vérifications](verification.md) de la zone. Près d'un aérodrome, la
  carte des restrictions compte sa hauteur depuis l'**altitude de
  référence de l'aérodrome** (écrite dans sa remarque), pas depuis le sol :
  le drone reste sous cette altitude, la ligne la suit et laisse moins de
  hauteur au-dessus d'un sol plus haut que l'aérodrome (par exemple 60 m
  au-dessus d'un aérodrome à 300 m laissent 25 m sur un sol à 335 m). Les
  hauteurs sans altitude de référence, comme les 50 m d'une zone de
  contrôle civile, se comptent depuis le sol.

Survolez le graphique pour lire les valeurs en un point du trajet.

## Résumé

Sous le graphique : la longueur du trajet et l'altitude du point de
décollage, les hauteurs du drone au-dessus du sol, la plus basse et la
plus haute, la plus petite marge au-dessus des bâtiments et des arbres, et
chaque obstacle avec sa distance au départ ; la hauteur maximale et sa
provenance, et près d'un aérodrome l'altitude à ne pas dépasser et la
hauteur qu'elle laisse le long du trajet. Un avertissement, en rouge,
signale où le drone dépasse la hauteur maximale (de quel point à quel
point du trajet, et jusqu'à quelle hauteur, ou de combien il dépasse
l'altitude de l'aérodrome), quand le sol ou la surface passe au-dessus de
lui (un trajet qui entre dans une pente : suivi du terrain désactivé), quand
il passe à moins de 10 m des bâtiments ou des arbres, et quand le modèle de
surface ne couvre qu'une partie du trajet ; une ligne dit ce qui n'a pas pu
être lu.

Si la mission est préparée de nouveau dans FlyPath, ou si la hauteur change, un
avertissement demande de recalculer le profil ; d'ici là, il n'est pas mis dans
la fiche PDF.

## Dans la zone de vol

Quand la zone de l'onglet Mission est une [zone de vol](zones.md), le
trajet est comparé à son contour :

- un avertissement, en rouge, pour chaque partie du trajet hors de la
  zone (de quel point à quel point, et jusqu'à quelle distance) ;
- sinon une ligne indique que le trajet reste dans la zone, et une autre
  quand il passe à moins de 10 m de son bord, pour garder une marge pour
  le positionnement et le vent.

## Dans la fiche PDF

Le profil calculé figure dans la **fiche PDF** des vérifications de
l'onglet Mission, après les vérifications : le graphique, les
avertissements et le résumé.

Rien n'est modifié dans FlyPath : la mission est seulement lue.
