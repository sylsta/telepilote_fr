# Carnet de vol

La section **Carnet de vol** de l'onglet **Équipe** garde les vols de
l'équipe : quand, combien de temps, avec quel drone, par qui, où, dans
quelle catégorie, pour quoi, et ce que disaient les vérifications avant.
Chaque vol est un petit fichier d'une [bibliothèque](settings.md), comme
une fiche drone : dans une bibliothèque d'équipe, tout le monde voit le
même carnet.

!!! note "Un carnet pour l'équipe"
    Télépilote FR tient ce carnet pour suivre l'activité des drones et des
    télépilotes. Il ne le présente pas comme un registre réglementaire : ce
    qu'un exploitant doit conserver dépend de sa catégorie et de ses
    autorisations.

[![La section Carnet de vol de l'onglet Équipe](img/screenshots/fr/team-flights-panel.png)](img/screenshots/fr/team-flights-panel.png)

## Ajouter un vol

- **Nouveau vol…** : un formulaire vide, à l'heure actuelle, avec votre
  nom comme télépilote.
- **RETEX 🙂**, après les vérifications de l'onglet
  [Mission](mission.md) : le formulaire rempli à partir d'elles : le jour du
  vol, le point (ou la zone), la zone de vol vérifiée s'il y en a une,
  avec son nom comme lieu (sinon la première commune trouvée), le drone,
  le télépilote et la catégorie choisis, le résultat le plus grave des vérifications et la fiche PDF si
  vous l'avez enregistrée.
- **Dupliquer…** (menu ⋯) : même drone, même lieu, même télépilote, à
  partir de maintenant.

| Champ | Remarques |
| --- | --- |
| Début | jour et heure du décollage, à l'heure du lieu |
| Durée | en minutes ; « inconnue » la laisse vide |
| Drone | un drone de l'inventaire ; son nom est gardé avec le vol, même si sa fiche est supprimée ensuite |
| Télépilote | votre nom par défaut (réglages) |
| Zone de vol | une [zone de vol](zones.md) : choisie, elle donne son nom comme lieu, sa catégorie et son point de décollage s'ils ne sont pas renseignés ; son nom est gardé avec le vol, même si la zone est supprimée ensuite |
| Lieu | commune ou nom du site ; le point de décollage, quand le vol vient des vérifications, est affiché dessous |
| Catégorie | A1, A2, A3, ou la catégorie Spécifique (scénario standard, PDRA, autorisation) ; proposée d'après la classe du drone |
| Objet | loisir, prises de vue, inspection, cartographie, formation, autre |
| Batteries | nombre de batteries (ou de rotations) |
| Plan volé | seulement si une extension garde des plans dans la mission, comme FlyPath Plus : celui qui a été volé ; proposé quand il n'y en a qu'un |
| Vérifications | le résultat le plus grave des vérifications faites avant le vol, et leur date |
| Fiche PDF | la fiche des vérifications, si elle a été enregistrée |
| Remarques | remarques, incidents |
| Bibliothèque | où le vol est écrit : la bibliothèque de son drone par défaut |

Sous le formulaire, un avertissement en orange indique quand le
télépilote n'a aucun certificat valide pour la catégorie le jour du vol
(en STS, le CATS et la formation pratique du scénario du drone), n'est
pas dans la section [Télépilotes](pilots.md), ou quand un document du
drone est alors périmé. Il n'empêche jamais d'enregistrer le vol.

## Refaire un vol

**Refaire ce vol…** (menu ⋯) prépare le même vol pour un autre jour, dans
l'onglet [Mission](mission.md). C'est utile pour suivre un site dans le temps :

- le vol vient d'une mission : elle est reprise dans une nouvelle mission,
  avec son lieu, son drone, son télépilote et, avec FlyPath Plus, le **plan
  FlyPath** gardé ;
- sinon, le lieu, le drone, le télépilote et la catégorie du vol sont repris.

Le jour est aujourd'hui : changez-le, refaites **Vérifier**, puis
enregistrez. Ce qui n'est plus dans vos bibliothèques est signalé.

## La liste

Les vols de toutes les bibliothèques, du plus récent au plus ancien, sur
deux lignes : date et lieu, puis drone, télépilote, durée, catégorie et
la marque des vérifications. Filtrez-les par drone et par télépilote ; la
ligne du dessous donne le nombre de vols affichés et leurs heures. Double
clic (ou **Modifier…**) pour modifier un vol.

Dans la section **Drones**, chaque drone affiche son nombre de vols et
ses heures ; supprimer un drone qui a des vols prévient qu'ils gardent son
nom.

## Export et carte

Dans le menu ⋯ :

- **Exporter en CSV…** : les vols affichés, du plus récent au plus
  ancien, dans un fichier qu'un tableur ouvre (points-virgules, accents
  conservés) ;
- **Afficher les vols sur la carte** : leurs points de décollage dans une
  couche du projet, *Carnet de vol*, avec leur date en étiquette.

La couche *Carnet de vol* lit un fichier GeoPackage en lecture seule,
`telepilote_flight_log.gpkg`, rangé comme celui des
[zones de vol](zones.md#le-fichier-des-couches) (dossier de l'extension, ou
à côté du projet) : elle reste après la fermeture de QGIS. Elle suit ensuite
la liste, avec ses filtres : un vol ajouté ou modifié, y compris par un
collègue, y apparaît, et un projet ouvert montre les vols de la liste.
