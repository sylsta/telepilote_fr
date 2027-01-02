# Zones de vol

L'onglet **Zones de vol** garde les sites où votre équipe vole : une
parcelle, un ouvrage inspecté, un terrain d'entraînement. Une zone a un
contour, des points de décollage, une hauteur maximale et la catégorie des
vols qui y sont prévus. Chaque zone est un petit fichier d'une
[bibliothèque](settings.md), comme une fiche drone : dans une bibliothèque
d'équipe, tout le monde travaille sur les mêmes sites.

[![L'onglet Zones de vol : la liste des zones et le détail de la zone sélectionnée](img/screenshots/fr/zones-panel.png)](img/screenshots/fr/zones-panel.png)

## Créer une zone

**Nouvelle zone** propose cinq façons :

- **Dessiner sur la carte** : cliquez les sommets du contour ; double-clic
  pour terminer (trois sommets au moins). Le clic droit (ou Retour arrière)
  retire le dernier sommet, Échap abandonne.
- **À une adresse ou un lieu…** : [cherchez un lieu](panel.md#aller-a-un-lieu) :
  la carte s'y place, puis dessinez le contour comme ci-dessus. Le nom du lieu est
  proposé comme nom de la zone.
- **Depuis la mission FlyPath** : la zone à survoler de la mission affichée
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
| Catégorie | la catégorie des vols prévus : A1, A2, A3, ou la catégorie Spécifique |
| Hauteur maximale | au-dessus du sol ; 120 m par défaut (catégorie Ouverte), moins près d'un aérodrome ou dans certaines zones UAS ; « aucune » la laisse vide |
| Notes | accès, stationnement, personnes à prévenir… |
| Bibliothèque | où la zone est enregistrée |

## La liste

Les zones de toutes les bibliothèques, par nom, sur deux lignes : le nom,
puis la surface, le nombre de points de décollage, la hauteur maximale, la
catégorie et la marque des dernières vérifications. *Point seul* signale
une zone sans contour ; les zones d'équipe portent un petit badge.
Filtrez-les par nom, description ou notes ; double-clic (ou
**Modifier la fiche…**) pour modifier la fiche.

Sous la liste, la zone sélectionnée : sa description, puis ses
[démarches](#demarches-et-echeances) **en attente**, en orange quand elles ne peuvent
pas attendre, et son [exclusion des tiers](#exclusion-des-tiers) avec ce qui la
traverse. Viennent ensuite sa surface (ha), la longueur de son contour, sa hauteur
maximale et sa catégorie, les jours prévus pour ses prochains vols, ses dernières
vérifications, et ses vols et heures d'après le [carnet de vol](flights.md).
**Démarches…**, à côté de **Modifier la fiche…**, ouvre les démarches.

Plus bas, **Missions** liste celles préparées pour cette zone (ou un de ses
points de décollage) dans les bibliothèques, les prochaines d'abord ; un clic
sur un nom ouvre la mission dans l'onglet Mission. Les extensions qui gardent
quelque chose pour la zone l'affichent à la suite, comme les jeux de paramètres
de FlyPath Plus.

### Les zones affichées sur la carte

Chaque zone a une **case** : cochée, elle est affichée sur la carte (contour,
points de décollage, exclusion des tiers). À chaque coche ou décoche, la carte
cadre l'ensemble des zones cochées ; s'il n'en reste aucune, elle ne bouge
pas. **Tout afficher sur la carte** coche ou décoche les zones listées (celles
que le filtre laisse).

Le choix est le vôtre : il est mémorisé sur votre poste, sans rien changer
dans les bibliothèques. Une zone nouvelle est cochée, comme la zone choisie
pour la mission ou celle que vous demandez avec **Zoomer**.

### Une seule zone cochée : la mission la suit

Quand vous ne laissez **qu'une zone cochée**, elle devient le lieu de la
[mission](verification.md) en préparation (son polygone, ou son point de
décollage sans contour), sans changer d'onglet ; de même au lancement de QGIS si
une seule zone était restée cochée. La mission prend le drone et la
catégorie de son [exclusion des tiers](#exclusion-des-tiers) (sinon sa
catégorie envisagée, le drone ne changeant pas) et son prochain jour prévu. Ce
que vous modifiez ensuite est gardé tant que la zone de la mission reste la
même. Une mission enregistrée, ouverte, n'est pas modifiée : utilisez
**Utiliser** pour changer son lieu.

## Contour et points de décollage

- **Modifier le contour** : le contour passe dans une couche temporaire,
  en édition, avec l'outil de sommets de QGIS : déplacer, ajouter ou
  supprimer des sommets, avec l'accrochage et l'annulation. **Terminer**
  enregistre le nouveau contour, **Annuler** laisse la zone telle qu'elle
  était. Avec un nouveau contour, les dernières vérifications de la zone et ce
  qui traverse son exclusion des tiers sont à refaire.
- **Effacer** : la zone ne garde que ses points de décollage.
- **Ajouter…** un point de décollage : cliquez-le sur la carte, puis
  nommez-le.
- **Retirer** le point de décollage sélectionné.

## Sur la carte

La légende de l'*Exclusion des tiers* ne liste que les types d'anneaux
présents dans les zones affichées.

Un projet encore vide passe en Lambert-93 (UTM hors métropole) avant de
recevoir ces couches, ou celle du carnet de vol. Un projet qui a déjà des
couches garde son système de coordonnées : s'il est en degrés (EPSG:4326),
les distances y sont étirées d'est en ouest, et les arrondis de l'exclusion
des tiers ressemblent à des ellipses. Changez alors le SCR du projet (en bas
à droite de QGIS) pour Lambert-93 (EPSG:2154).

Les contours et les points de décollage des zones
[cochées](#les-zones-affichees-sur-la-carte) sont affichés
dans le groupe **Zones de vol** du projet (couches *Contours* et *Points de
décollage*), étiquetés avec leur nom ; la zone sélectionnée a un contour
épais. Quand une zone a un [périmètre](#exclusion-des-tiers), une
troisième couche, *Exclusion des tiers*, en dessine les anneaux, sous les
contours. Le groupe est créé quand vous
travaillez dans l'onglet (zone sélectionnée, créée ou modifiée), jamais au
démarrage de QGIS ni à la validation des réglages, puis mis à jour : le
style que vous donnez à ses couches est gardé. **Zoomer** amène la
carte sur la zone et remet le groupe s'il n'y est pas.

[![Une zone de vol sur la carte : contour, point de décollage et exclusion des tiers](img/screenshots/fr/zones.png)](img/screenshots/fr/zones.png)

### Le fichier des couches

Ces trois couches lisent un fichier GeoPackage,
`telepilote_flight_zones.gpkg`, écrit par l'extension à partir des
bibliothèques. Elles restent donc après la fermeture de QGIS, servent dans
les mises en page, et s'ouvrent sans l'extension (QField, un collègue sans
Télépilote FR). Elles sont **en lecture seule** : une zone se modifie dans
l'onglet, jamais dans la couche. Le fichier est réécrit quand une zone
change, à l'ouverture d'un projet qui a ces couches, et quand un collègue
modifie une zone d'une bibliothèque d'équipe.

Son emplacement se choisit dans les
[réglages](settings.md#couches-des-zones-et-du-carnet-de-vol) :

- **dans le dossier de l'extension** (par défaut), dans votre profil QGIS :
  rien à faire, mais le projet ne retrouve ses zones que sur votre poste ;
- **à côté du projet** : copiez le dossier du projet (envoi à un collègue,
  tablette de terrain) et les zones suivent. Tant que le projet n'est pas
  enregistré, le fichier reste dans le dossier de l'extension, ce que
  l'onglet signale avec un bouton **Enregistrer le projet…**.

Un projet partagé peut contenir les zones de bibliothèques que vous n'avez
pas (celle, personnelle, d'un collègue ; un dossier d'équipe débranché).
Son fichier est alors **laissé tel quel** et l'onglet le dit :
**Remplacer par les miens** le réécrit avec vos zones.

## Utiliser une zone

**Utiliser** donne la zone sélectionnée à l'onglet [Mission](mission.md),
comme lieu :

- **Point de décollage (onglet Mission)** : son premier point de décollage
  (le centre de son contour s'il n'en a pas) ;
- **Zone (onglet Mission)** : son polygone (une zone avec contour).

La catégorie prévue de la zone et son prochain jour de vol sont repris avec
elle.

D'autres extensions peuvent ajouter leurs propres entrées après ces deux
là : avec FlyPath Plus, **Comme zone à survoler (FlyPath)** donne le
contour de la zone à FlyPath.

La zone peut aussi être choisie dans cet onglet (**Zone de vol**). Les
vérifications d'une zone sont gardées avec elle : leur résultat et leur
jour sont ses *dernières vérifications*, la zone est nommée sur la fiche
PDF, et **RETEX 🙂** la propose dans le [carnet de vol](flights.md),
son nom comme lieu.

## Démarches et échéances

Les vérifications d'une zone (onglet Mission) lui ajoutent les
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
(dates à saisir, `JJ/MM/AAAA`, ou à choisir dans le calendrier). **Ajouter** propose les autres : dérogation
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

[![La fenêtre des démarches d'une zone de vol, avec leur état et leurs dates](img/screenshots/fr/zone-procedures-window.png)](img/screenshots/fr/zone-procedures-window.png)

## Exclusion des tiers

Sous la description de la zone, la ligne **Exclusion des tiers** dit si un
périmètre est défini et ce qui le traverse ; elle est signalée par ⚠ quand
quelque chose le traverse. Son bouton, **Exclusion…** (actif
pour une zone avec contour), garde dans
la zone le périmètre sans tiers autour d'elle, pour une catégorie de vols,
un drone de l'inventaire et une hauteur (la hauteur maximale de la zone
par défaut). Ses anneaux sont dessinés autour du contour dans la couche
**Exclusion des tiers** du groupe *Zones de vol*, et suivent le contour
quand il est modifié :

| Catégorie | Anneaux autour de la zone |
| --- | --- |
| A1 | aucun : pas de distance fixée ; jamais au-dessus de rassemblements de personnes |
| A2 | 30 m des personnes non impliquées, 5 m avec le mode basse vitesse activé ; avec la **règle 1:1**, au moins la hauteur (recommandation de l'AESA) |
| A3 | 150 m sans zone résidentielle, commerciale, industrielle ou de loisirs : une distance à garder, pas une zone à vider |
| STS (C5 : STS-01) | zone d'intervention de 10 m, puis la zone tampon du tableau A du guide de la DSAC, selon la hauteur (30, 60, 90 ou 120 m : la ligne égale ou au-dessus) et la masse : 10, 15, 20, 25 m jusqu'à 10 kg, 20, 30, 45, 60 m au-delà |
| STS (C6 : STS-02) | zone d'intervention de 10 m, puis la distance après arrêt du vol donnée par le fabricant, saisie dans la [fiche du drone](drones.md) |
| PDRA, autorisation | une zone tampon de risque au sol au moins égale à la hauteur (principe 1:1 de la SORA) : le volume de contingence et la zone tampon sont ceux de l'autorisation |

Une **marge supplémentaire** à vous est le dernier anneau : la zone doit
aussi couvrir une chute après une perte d'alimentation, le retour
automatique et le vent (guide de la DSAC sur la catégorie Spécifique,
§ 22.3). La fenêtre montre les anneaux avec leurs largeurs, ce qui est à
vérifier (une masse inconnue : la colonne au-delà de 10 kg est prise ; un
STS-02 sans la distance du fabricant…) et les sources. **Retirer** enlève
les anneaux. Le détail de la zone donne le scénario, la hauteur, le drone
et la distance du bord extérieur.

Un anneau réunit les points situés à la distance voulue du contour : il
n'en reprend pas exactement la forme, ses angles sont arrondis. Des angles
vifs iraient au-delà de la distance à chaque sommet.

![Tampon exact autour d'une zone de vol, comparé à des angles vifs](img/tampon_exclusion_tiers_fr.svg)

!!! note "Indicatif"
    Ce sont les minimums réglementaires, lus le 22 décembre 2026 dans le
    règlement (UE) 2019/947 (UAS.OPEN.030 et 040), le guide de la DSAC sur
    la catégorie Spécifique (annexe 5) et le guide SORA de la DSAC ; la
    méthode de votre manuel d'exploitation (MANEX) décide. La fenêtre cite
    les sources des anneaux et, dans tous les cas, le guide de la catégorie
    Spécifique.

[![La fenêtre de l'exclusion des tiers : catégorie, drone, hauteur et distance obtenue](img/screenshots/fr/zone-exclusion-window.png)](img/screenshots/fr/zone-exclusion-window.png)

### Ce qui la traverse

**Rechercher (BD TOPO)**, dans la fenêtre, demande à la Géoplateforme ce
qui touche le bord extérieur des anneaux : les **routes** (par nom ou
numéro, comme D17) et les **chemins**, les **voies ferrées**, et les
**bâtiments** (par usage principal, avec leurs logements), en service et
hors tunnel. Ce sont les endroits à baliser ou fermer (rubalise, cônes,
barrières, personnes) ; occuper l'espace public demande l'accord de la
commune. Le résultat est enregistré avec les anneaux, avec sa date, tant
qu'ils ne changent pas après la recherche (sinon la fenêtre demande de
rechercher à nouveau) ; le détail de la zone le résume. Un type d'objet
très présent (plus de 5 000 dans le rectangle) est signalé : certains peuvent
manquer.

Les anneaux et ce qui les traverse sont imprimés dans la **fiche PDF**
des vérifications de la zone (onglet Mission), et la couche est
dessinée sur son extrait de carte quand elle est affichée.

## Autres actions

Dans le menu ⋯ :

- **Exporter les zones…** : les zones de la liste (le filtre compte), avec
  leurs points de décollage et leur exclusion des tiers, dans un fichier
  GeoPackage (trois couches), GeoJSON ou KML (Google Earth, applications de
  vol), pour quelqu'un qui n'a pas l'extension. Les notes et les démarches
  ne sont pas exportées ;
- **Dupliquer…** : une copie, sans ses démarches, ses jours prévus ni ses
  vérifications (son exclusion des tiers est gardée), à adapter ;
- **Copier dans une autre bibliothèque…** : la même zone dans une autre
  bibliothèque (de votre bibliothèque personnelle vers celle de l'équipe,
  par exemple). Les deux restent liées : une mission préparée sur l'une
  retrouve l'autre chez un collègue ; leurs contours se modifient séparément ;
- **Supprimer…** : après confirmation, qui dit combien de missions, de vols
  et de données d'autres extensions désignent la zone ; dans une bibliothèque d'équipe, la
  zone est supprimée pour tout le monde.

Quand deux personnes modifient la même zone en même temps, la seconde doit
confirmer avant d'écraser les modifications de la première ; un conflit de
synchronisation (Nextcloud) montre les deux fichiers.
