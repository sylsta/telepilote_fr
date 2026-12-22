# Zones de vol

L'onglet **Zones de vol** garde les sites où votre équipe vole : une
parcelle, un ouvrage inspecté, un terrain d'entraînement. Une zone a un
contour, des points de décollage, une hauteur maximale et la catégorie des
vols qui y sont prévus. Chaque zone est un petit fichier d'une
[bibliothèque](settings.md), comme une fiche drone : dans une bibliothèque
d'équipe, tout le monde travaille sur les mêmes sites.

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
dernières vérifications, ses vols et heures d'après le
[carnet de vol](flights.md), les jours prévus pour ses prochains vols et
ses démarches avec leurs échéances (voir
[plus bas](#demarches-et-echeances)). **Démarches…**, à côté de
**Modifier…**, les ouvre.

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

## Démarches et échéances

Les vérifications d'une zone (onglet Point ou Mission) lui ajoutent les
démarches trouvées qui sont une demande à quelqu'un : dérogation ZICAD,
autorisation dans le cœur d'un parc national, accord de l'ONF en forêt
publique, conditions d'une zone UAS, déclaration au préfet en
agglomération, notification au ministère des Armées dans une zone de vol à
basse hauteur militaire. Une démarche que la zone a déjà garde où elle en
est ; rien n'est retiré.

**Démarches…** ouvre les jours prévus pour les prochains vols (**Vols
prévus**, du premier au dernier jour) et les démarches de la zone : où
chacune en est (à faire, demandée, obtenue, inutile), les jours où elle a
été demandée et obtenue, la fin de validité, une référence et une note
(dates au format `AAAA-MM-JJ`). **Ajouter** propose les autres : dérogation
de nuit, ou une autre démarche saisie à la main. La colonne **Quand** dit
avant quand demander chaque démarche, comptée depuis le premier jour des
vols :

| Démarche | Quand |
| --- | --- |
| Dérogation ZICAD, autorisation du parc, accord de l'ONF | au plus tard 60 jours avant (deux mois) |
| Dérogation de nuit | au plus tard 30 jours avant |
| Déclaration au préfet (agglomération) | de 30 à 10 jours ouvrables avant : tous les jours sauf les dimanches et les jours fériés de métropole, sans compter le jour de la déclaration ni le premier jour des vols |
| Notification au ministère des Armées | pour chaque jour de vol, sur AlphaTango : de deux jours avant à 4 h au jour même à 4 h (heure de Paris) |
| Conditions d'une zone UAS, autre | pas de délai connu : voir avec l'autorité |

Une démarche est marquée ✕ quand elle est en retard (ou obtenue mais
valable seulement jusqu'à un jour avant le dernier jour des vols), ⚠
quand elle doit être demandée dans les 14 jours. La liste montre la marque
de la zone (*✕ démarche*, *⚠ démarche*), et le détail sous la liste les
jours prévus et chaque démarche avec son état. Plus de 7 jours prévus :
une déclaration au préfet demande des justificatifs (un contrat, l'accord
du propriétaire…).

!!! note "Indicatif"
    Ces échéances viennent des règles lues dans leurs sources (chaque
    démarche donne sa source dans les [vérifications](verification.md)) :
    les autorités peuvent répondre plus tard ou demander davantage, et un
    département peut avoir ses propres règles. Les jours fériés
    d'Alsace-Moselle et des départements d'outre-mer ne sont pas comptés.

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
