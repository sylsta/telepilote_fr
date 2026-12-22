# Zones de vol

L'onglet **Zones de vol** garde les sites où votre équipe vole : une
parcelle, un ouvrage inspecté, un terrain d'entraînement. Une zone a un
contour, des points de décollage, une hauteur maximale et la catégorie des
vols qui y sont prévus. Chaque zone est un petit fichier d'une
[bibliothèque](settings.md), comme une fiche drone : dans une bibliothèque
d'équipe, tout le monde travaille sur les mêmes sites.

!!! note "Prochaine étape"
    Une zone gardera les démarches qu'elle demande (demandées, obtenues)
    avec leurs échéances.

## Créer une zone

**Nouvelle zone** propose quatre façons :

- **Dessiner sur la carte** : cliquez les sommets du contour ; double-clic
  pour terminer (trois sommets au moins). Le clic droit (ou Retour arrière)
  retire le dernier sommet, Échap abandonne.
- **Depuis la mission FlyPath** : la zone de levé de la mission affichée
  dans FlyPath devient le contour, et chacune de ses zones de décollage un
  point de décollage (*Décollage 1*, *Décollage 2*…).
- **Depuis l'objet sélectionné** : le premier objet sélectionné dans la
  couche active : un polygone (une parcelle cadastrale, une forêt publique,
  un espace protégé…) devient le contour, un point devient un point de
  décollage.
- **Depuis une couche…** : choisissez une couche du projet (ses polygones
  ou ses points), le champ qui nomme ses objets (deviné : *nom*, *name*,
  *nom_site*…), puis l'objet, en tapant une partie de son nom. Son nom est
  proposé comme nom de la zone. Les objets sont listés par nom, 5 000 au
  plus : pour un autre, sélectionnez-le sur la carte et utilisez *Depuis
  l'objet sélectionné*.

Un formulaire demande alors son nom et sa bibliothèque :

| Champ | Remarques |
| --- | --- |
| Nom | le nom de la zone dans la liste (rendu unique dans sa bibliothèque) |
| Description | la parcelle, l'ouvrage, le but du site |
| Catégorie | la catégorie des vols prévus : A1, A2, A3, ou la catégorie spécifique |
| Hauteur maximale | au-dessus du sol ; 120 m par défaut (catégorie ouverte), moins près d'un aérodrome ou dans certaines zones UAS ; « aucune » la laisse vide |
| Notes | accès, stationnement, personnes à prévenir… |
| Bibliothèque | où la zone est enregistrée |

## La liste

Les zones de toutes les bibliothèques, par nom, sur deux lignes : le nom,
puis la surface, le nombre de points de décollage, la hauteur maximale, la
catégorie et la marque des dernières vérifications. *Point seul* signale
une zone sans contour ; les zones d'équipe portent un petit badge.
Filtrez-les par nom, description ou notes ; double-clic (ou
**Modifier…**) pour modifier le formulaire.

Sous la liste, la zone sélectionnée : sa description, sa surface (ha) et
la longueur de son contour, sa hauteur maximale, sa catégorie, ses
dernières vérifications, et ses vols et heures d'après le
[carnet de vol](flights.md).

## Contour et points de décollage

- **Modifier le contour** : le contour passe dans une couche temporaire,
  en édition, avec l'outil de sommets de QGIS : déplacer, ajouter ou
  supprimer des sommets, avec l'accrochage et l'annulation. **Terminer**
  enregistre le nouveau contour, **Annuler** laisse la zone telle qu'elle
  était.
- **Effacer** : la zone ne garde que ses points de décollage.
- **Ajouter…** un point de décollage : cliquez-le sur la carte, puis
  nommez-le.
- **Retirer** le point de décollage sélectionné.

## Sur la carte

Les contours et les points de décollage de toutes les zones sont affichés
dans le groupe **Zones de vol** du projet (couches *Contours* et *Points de
décollage*), étiquetés avec leur nom ; la zone sélectionnée a un contour
épais. Le groupe est créé une fois, puis mis à jour. **Zoomer** amène la
carte sur la zone.

## Utiliser une zone

**Utiliser** donne la zone sélectionnée à un autre onglet :

- **Comme point de décollage (onglet Point)** : son premier point de
  décollage (le centre de son contour s'il n'en a pas), pour les
  vérifications et le vent ;
- **Comme zone de mission (onglet Mission)** : son polygone, pour les
  vérifications, les zones hors ligne et les données (une zone avec
  contour).

D'autres extensions peuvent ajouter leurs propres entrées après ces deux
là : avec FlyPath Plus, **Comme zone de levé (FlyPath)** donne le contour
de la zone à FlyPath.

La zone peut aussi être choisie dans ces onglets (**Zone de vol**). Les
vérifications d'une zone sont gardées avec elle : leur résultat et leur
jour sont ses *dernières vérifications*, la zone est nommée sur la fiche
PDF, et **Noter ce vol…** la propose dans le [carnet de vol](flights.md),
son nom comme lieu.

## Autres actions

Dans le menu ⋯ :

- **Dupliquer…** : une copie, sans ses démarches ni ses vérifications, à
  adapter ;
- **Copier dans une autre bibliothèque…** : la même zone dans une autre
  bibliothèque (de votre bibliothèque personnelle vers celle de l'équipe,
  par exemple) ;
- **Supprimer…** : après confirmation ; dans une bibliothèque d'équipe, la
  zone est supprimée pour tout le monde.

Quand deux personnes modifient la même zone en même temps, la seconde doit
confirmer avant d'écraser les modifications de la première ; un conflit de
synchronisation (Nextcloud) montre les deux fichiers.
