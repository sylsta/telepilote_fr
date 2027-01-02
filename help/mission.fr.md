# Mission

L'onglet **Mission** prépare un vol. On y choisit une fois, en haut, le lieu,
le jour, la catégorie, le drone et le télépilote ; ses quatre sections s'en
servent :

- **Vérifications** : [ce que disent les données](verification.md) sur le
  lieu, les démarches à prévoir et les contacts ;
- **Terrain** : les [couches hors ligne](offline.md), pour travailler sans
  réseau, et les [données à garder](download.md) : modèles et nuages de
  points LiDAR HD, RGE ALTI, BD TOPO ;
- **Profil** : [le sol, les bâtiments et les arbres, et le drone](profile.md)
  le long du trajet de la mission FlyPath (il lit la mission elle-même,
  pas le lieu choisi) ;
- **Météo** : la [prévision](weather.md) heure par heure et les cartes.

Changer un choix ne déclenche aucune requête. **[Tout
vérifier](#tout-verifier)** interroge tout d'un seul clic ; chaque section garde
aussi son propre bouton.

Tant qu'aucun drone ou aucun télépilote n'est enregistré, une ligne en haut
de l'onglet le dit, avec le bouton pour l'ajouter ([Premiers
pas](installation.md#premiers-pas)).

Un vol préparé peut être [enregistré](#enregistrer-une-mission) comme une
**mission**, retrouvée plus tard et partagée avec l'équipe.

## Tout vérifier

Sous les choix, **Tout vérifier** demande d'un seul clic :

- les [vérifications](verification.md) du lieu ;
- la [prévision](weather.md), si le jour est à sa portée et si celle qui est
  affichée a plus d'une heure, ou vient d'un autre lieu ;
- le [profil](profile.md), si FlyPath affiche une mission ;
- [ce qui traverse l'exclusion des tiers](zones.md#exclusion-des-tiers) de la zone de
  vol, si ce n'est pas déjà fait ; le résultat est gardé avec la zone.

Les couches hors ligne et les données à garder n'en font pas partie : elles prennent
du temps et de la place, c'est à vous de les choisir.

En dessous, quelques mots disent où en est chaque élément. Un clic l'ouvre, et
l'infobulle donne le détail.

| Signe | Signification |
| --- | --- |
| – | à faire, à refaire (le lieu, le jour ou le trajet a changé), ou en attente |
| … | demande en cours |
| ✓ | fait, rien de particulier à signaler |
| ⚠ | à lire |

Pour les **vérifications**, le signe est celui du résultat le plus grave (⛔, ⚠, ?,
🛈 ou ○). Pour une mission rouverte, ce sont les dernières, avec leur date et « à
refaire ». La **météo** donne les heures favorables du jour. Les **démarches** et
l'**exclusion** n'apparaissent que pour une zone de vol.

!!! warning "Un état, pas une autorisation"
    Aucun de ces signes ne dit que le vol est autorisé : ils disent ce qui a été
    demandé, et ce qu'il reste à lire.

## Enregistrer une mission

En haut de l'onglet, la liste **Mission** contient :

- **Nouvelle mission** : rien n'est enregistré, l'onglet s'utilise tel quel ;
  son jour est celui d'aujourd'hui, les autres choix sont conservés ;
- les missions **à venir** et pas encore volées, la plus proche d'abord ;
- celles des 7 derniers jours sans vol dans le carnet, marquées
  **(à débriefer)** ;
- **Toutes les missions…** : une fenêtre avec aussi les missions passées ou
  volées, un filtre (dont *Passées, sans vol noté*), leur lieu, l'état des vérifications
  et le nombre de vols.

**Enregistrer** garde le lieu, le jour, la catégorie, le drone et le
télépilote. La fenêtre du nom les récapitule : vérifiez-y le lieu. Une ligne
sous la liste dit ensuite ce qui n'est pas enregistré. Une nouvelle mission
demande son nom (proposé d'après le jour, le lieu — zone de vol ou mission
FlyPath — et le drone, puis tenu à jour tant que vous ne le changez pas),
des notes et, s'il y en a plusieurs, sa [bibliothèque](settings.md#bibliotheques) :
dans une bibliothèque d'équipe, tout le monde voit la mission. Le bouton est
grisé quand il n'y a rien à enregistrer. Si la zone de vol ou le drone ne
sont pas dans cette bibliothèque d'équipe, Télépilote FR propose de les y
copier aussi, pour que vos collègues les retrouvent : l'onglet continue alors
avec les fiches de l'équipe, et votre zone est décochée sur la carte au profit
de sa copie. La fiche du télépilote n'est jamais copiée, seul son nom est gardé. Changer de mission avec des
changements non enregistrés propose de les garder.

Le menu **⋯** : **Nom et notes…**, **Dupliquer pour un autre jour** (mêmes
choix, et le même plan FlyPath s'il y en a un, dans une nouvelle mission ; tant
qu'elle n'est pas enregistrée, changer de mission le demande), **Copier vers une autre bibliothèque…**,
**Ouvrir la fiche PDF** (voir ci-dessous), **Supprimer…** (les vols restent
dans le carnet).

[![La fenêtre Toutes les missions, avec son filtre](img/screenshots/fr/missions-list-window.png)](img/screenshots/fr/missions-list-window.png)

### Plus de place pour les sections

La flèche à gauche de la liste replie les choix (lieu, jour, catégorie, drone,
télépilote) : une ligne les résume. **Tout vérifier** et l'état de chaque élément
restent visibles, et les vérifications, le profil ou la météo en dessous prennent la
hauteur du panneau. Cliquez sur la flèche ou sur cette ligne pour changer quelque
chose.

Ce qui demande votre attention reste visible, en orange : changements non
enregistrés, certificat ou document périmé, démarche en retard ou à demander
bientôt, ce qui traverse l'exclusion des tiers. Votre choix est gardé pour les
missions ouvertes ensuite ; une **nouvelle mission** montre toujours ses choix,
puisqu'ils sont à faire.

### Les fichiers gardés avec la mission

Quand vous enregistrez la [fiche PDF](verification.md#fiche-pdf) des
vérifications, où que ce soit, une copie est aussi rangée dans la bibliothèque,
à côté de la mission : vos collègues, et vos autres ordinateurs, l'ont aussi.
**Ouvrir la fiche PDF**, dans le menu **⋯**, l'ouvre, et une ligne sous la liste
dit de quel jour elle date. D'autres extensions peuvent garder là leurs propres
fichiers (FlyPath Plus : le KMZ DJI du trajet).

Ces fichiers suivent la mission : renommés avec elle (elle change de nom avec le
jour ou le drone), copiés dans une autre bibliothèque avec elle, supprimés avec
elle. **Dupliquer pour un autre jour** reprend ceux des extensions, pas la fiche.
La fiche est retirée quand le lieu de la mission change ; refaire les
vérifications sans enregistrer de nouvelle fiche garde l'ancienne. Une fiche
PDF peut porter des noms et des contacts : dans une bibliothèque d'équipe,
toute l'équipe la lit.

!!! note "Les vérifications sont à refaire"
    Une mission garde seulement le résultat le plus grave de ses dernières
    vérifications, leur date et leur fiche PDF, pas le reste du détail : les données
    changent. À l'ouverture, refaites **Vérifier** avant le vol. Changer le
    lieu d'une mission efface ce résultat.

- Une *vue de la carte* ou une *mission FlyPath* est gardée comme le
  rectangle du moment, avec son origine et, pour FlyPath, son nom (pas le
  trajet). À l'ouverture, *Mission FlyPath* est de nouveau choisi si FlyPath
  affiche la même ; sinon le rectangle est repris, avec son origine à côté.
- Si le lieu choisi ne donne plus rien (FlyPath n'affiche plus la mission),
  le lieu enregistré est conservé, jamais effacé.
- Une mission enregistrée sans lieu s'ouvre sans lieu.
- Changer de mission efface le [profil](profile.md) calculé.
- Une zone de vol ou un drone absents de vos bibliothèques (ceux de la
  bibliothèque personnelle d'un collègue) sont signalés : le lieu est alors
  celui gardé avec la mission.
- **RETEX 🙂** rattache le vol à la mission ouverte. Au retour, ouvrez la
  mission et cliquez dessus : le vol est rempli avec son jour, son lieu, son
  drone, son télépilote et le résultat gardé, sans refaire les vérifications.
  Une mission dont un vol est noté quitte la liste ; elle reste dans **Toutes
  les missions…**.

### Les démarches de la zone de vol

Les [démarches](zones.md#demarches-et-echeances) restent dans la zone de vol,
car une même autorisation couvre souvent plusieurs sorties. Quand le lieu est
une zone de vol, [l'état](#tout-verifier) dit combien ne sont pas terminées (toutes au
survol) ; un clic les ouvre dans l'onglet Zones de vol. Celle qui ne peut pas
attendre, en retard ou à demander bientôt, est aussi écrite sous les choix, avec sa
date limite comptée depuis le **jour** de l'onglet.

### Avec d'autres extensions

D'autres extensions peuvent ajouter un bouton sous les choix. Avec
FlyPath Plus, **Préparer dans FlyPath** donne à FlyPath le lieu (zone, ligne ou
point), le drone, le nom de la mission et le [modèle de terrain](download.md)
téléchargé ; sa flèche règle le point de décollage et garde le plan dans la
mission. Une nouvelle mission enregistrée ainsi se voit proposer le nom saisi
dans FlyPath. Sans extension de ce genre, rien ne s'affiche.

## Choisir le lieu

- *Rectangle tracé* (par défaut : cliquez sur **Tracer** et tracez-le sur
  la carte autour de la zone de vol) ;
- *Vue de la carte* : toute la fenêtre de la carte, souvent bien plus
  grande que la zone de vol ;
- *Mission FlyPath* : la mission affichée par FlyPath dans le projet ; son nom
  (*Mission Name*, dans le panneau de FlyPath) est écrit à côté ;
- *Zone de vol* : une [zone de vol](zones.md) avec contour, choisie dans
  une seconde liste ;
- *Ligne* : une route, un cours d'eau, une haie… (voir
  [plus bas](#une-ligne)) ;
- *Point* : un point de décollage (voir [plus bas](#un-point-de-decollage)).

Chaque section prend du lieu ce qu'il lui faut :

| Lieu | Vérifications | Terrain | Météo |
| --- | --- | --- | --- |
| Rectangle, vue, mission FlyPath | le rectangle | le rectangle | son centre |
| Zone de vol | son polygone | son rectangle englobant | son premier point de décollage, sinon le centre de son contour |
| Ligne | la bande autour de la ligne | son rectangle englobant | le centre de son rectangle englobant |
| Point | le point | un carré autour du point | le point |

Quand le lieu est une zone de vol, ou un point de décollage d'une zone, les
vérifications gardent la zone : elle est écrite sur la fiche PDF, proposée
avec le vol noté, et leur résultat devient les dernières vérifications de la
zone.

Le nom de la zone de vol, ou de la mission FlyPath, remplit aussi le **Nom** des
[couches hors ligne](offline.md) et des [données à garder](download.md) ; un nom
que vous avez saisi est gardé.

Tant que l'onglet est affiché, le lieu est **entouré de pointillés bleus
sur la carte** (le polygone et le rectangle pour une zone de vol). Pour les
couches hors ligne, c'est une couche du projet, **Zone hors ligne (marge de
1 km)** : elle comprend la marge, se décoche comme les autres et disparaît
quand on quitte la page (elle n'est pas emportée hors ligne et ne demande
rien à la fermeture de QGIS).

### Une ligne

Pour un vol le long d'un ouvrage ou d'un cours d'eau (*corridor*) :

- **Tracer** : cliquez les sommets sur la carte, double-cliquez pour finir ;
- **Objets sélectionnés** : ceux que vous avez sélectionnés dans une couche de
  lignes, par exemple les tronçons d'une route de la BD TOPO. Ils sont mis bout
  à bout ; s'ils ne se suivent pas, l'extension le dit.

La **demi-largeur** (20 m par défaut) est la distance couverte de chaque côté :
les vérifications portent sur cette bande. La ligne et sa largeur sont gardées
avec la mission. Une version plus ancienne de Télépilote FR ouvre la mission
sans son lieu, et ne l'efface pas.

### Un point de décollage

- **Centre de la carte** (par défaut, tant qu'aucun point n'est choisi) ;
- **Choisir sur la carte** : cliquez le point de décollage sur la carte ;
- **Mission FlyPath** : le centre de la mission affichée par FlyPath ;
- **Adresse…** (à côté du point) : [une adresse, un nom de lieu ou des
  coordonnées](panel.md#aller-a-un-lieu) ;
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
- **<Nouveau Drone\>** et **<Nouveau télépilote\>**, à la fin des listes,
  ouvrent la fiche d'un nouveau [drone](drones.md) ou
  [télépilote](pilots.md). Une fois enregistré, il est choisi pour la
  mission ; si vous annulez, le choix précédent reste.

En dessous, une ligne orange dit ce qui manque ce jour-là : certificat du
télépilote absent ou périmé pour la catégorie, assurance, enregistrement ou
entretien du drone dépassé. Rien ne s'affiche quand il n'y a rien à dire, ce
qui n'est pas une autorisation : seuls les documents saisis dans l'onglet
**Équipe** sont regardés.

Le drone, le télépilote et la catégorie choisie sont retenus d'une session à
l'autre. Le jour revient à aujourd'hui, et le lieu est à choisir, ou à
retrouver en ouvrant une mission.
