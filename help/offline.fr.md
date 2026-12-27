# Travailler hors ligne

Sur le terrain, il n'y a souvent pas de réseau. Avant de partir, préparez
une **zone hors ligne** : les couches en ligne du projet sont téléchargées
pour elle, et le projet peut ensuite utiliser ces copies sans réseau.
Ajoutez d'abord au projet les couches utiles, depuis l'onglet **Couches**,
puis ouvrez la section **Terrain** de l'onglet
[Mission](mission.md), page **Couches hors ligne**. Ce sont les couches **visibles** du
projet qui sont emportées (celles cochées dans l'arbre des couches, donc
[un seul fond de carte](layers.md#ou-vont-les-couches-dans-le-projet) par défaut ; les
coches de l'onglet Couches ne comptent pas) : décochez celles dont vous
n'avez pas besoin sur le terrain, l'estimation suit.

Le haut de la page indique si le projet utilise les services en ligne ou
une zone hors ligne (avec un avertissement si la zone est ancienne), avec
**Repasser en ligne**.

[![La section Terrain, page Couches hors ligne](img/screenshots/fr/mission-field-offline-panel.png)](img/screenshots/fr/mission-field-offline-panel.png)

## Préparer une zone

Dans **Préparer une zone** :

1. **Zone** : choisie en haut de l'onglet [Mission](mission.md) (rectangle
   tracé, vue de la carte, mission FlyPath, zone de vol, ou carré autour d'un
   point). Une marge de 1 km est
   ajoutée autour. Tant que la page est affichée, la zone, marge
   comprise, est **entourée de pointillés bleus sur la carte** (couche *Zone hors ligne*,
   que l'on peut décocher) : ce qui est entouré
   est ce qui est téléchargé.
2. **Nommez** la zone (rempli avec le nom de la zone de vol ou de la mission
   FlyPath ; pour un autre lieu, par défaut *Zone* et la date).
3. Lisez l'estimation (taille de la zone, nombre de couches, tuiles,
   volume, durée ; survolez-la pour le détail par couche, de la plus
   lourde à la plus légère) et cliquez sur **Préparer la zone**. Le téléchargement se
   fait en arrière-plan : une barre d'avancement et **Annuler le
   téléchargement** remplacent le bouton (il peut aussi être annulé depuis
   la barre des tâches de QGIS ; un téléchargement annulé ne laisse aucun
   fichier) ; un message indique quand la zone est prête et
   quelles couches, le cas échéant, n'ont pas pu être téléchargées.

## Utiliser une zone

**Zones préparées** liste les zones, les plus récentes d'abord, avec leur
date, leur nombre de couches, leur taille sur le disque, *utilisée* pour
celle qu'utilise le projet, et leur âge quand elles ont plus de 28 jours
(dans la couleur d'avertissement).

- **Utiliser hors ligne** (ou un double clic) : les couches du projet
  lisent désormais les fichiers de la zone. Enregistrez le projet : il se
  rouvre hors ligne. Les couches du projet absentes de la zone restent en
  ligne (un message les liste).
- **Repasser en ligne** (en haut de la section) les fait pointer de nouveau
  vers leurs services.
- **Supprimer** efface les fichiers d'une zone, après confirmation. La
  zone qu'utilise le projet ne peut pas être supprimée : repassez d'abord
  en ligne.
- **Ouvrir le dossier** affiche ses fichiers.

## Ce qui est téléchargé

| Couches | Conservé pour l'usage hors ligne |
| --- | --- |
| Couches images (cartes, photographies, relief, réglementation, plan cadastral, données géodésiques publiques) | leurs tuiles (une couche WMS, comme les données géodésiques publiques, est demandée tuile par tuile dans la même grille) du zoom 8 (une région entière) au zoom 16, zoom 17 pour le Plan IGN et le plan cadastral (16 pour une zone de plus de 10 km de côté) ; photographies aériennes jusqu'au zoom 18 (environ 0,6 m par pixel) pour une zone de 10 km de côté au plus, zoom 17 au-delà sauf si *Photographies aériennes jusqu'au zoom 18* est coché ; seulement les niveaux de zoom auxquels la couche est affichée |
| Objets (WFS, dont les espaces protégés) | les objets de la zone |
| Zones UAS du SIA | déjà un fichier local : rien à télécharger |
| OpenStreetMap | jamais : ses règles d'usage des tuiles interdisent le téléchargement en masse ; il reste en ligne. Pour avoir un fond de carte sur le terrain, ajoutez et cochez le Plan IGN (ou les photographies aériennes) avant de préparer la zone |

Ordres de grandeur, surtout les photographies aériennes : environ 30 Mo
pour un carré de 3 km, 150 Mo pour un carré de 7 km, 700 Mo pour un carré
de 15 km au zoom 18. Au-delà de 250 Mo, une confirmation est demandée ;
au-delà de 1 Go, le téléchargement est refusé (limites des
[réglages](settings.md#zones-hors-ligne)).

Une couche images dont il manque plus de 5 % des tuiles est signalée à la fin
(en dessous, seulement dans le journal des messages) : la mer et le bord des
données n'en ont pas, mais une coupure du réseau laisse aussi des trous.
Regardez-la avant de partir. S'il en manque plus de la moitié, la couche
n'est pas gardée.

Les zones sont conservées dans la bibliothèque personnelle, dossier
`offline`, un sous-dossier par zone (un fichier MBTiles par couche image,
un GeoPackage par couche d'objets, et `offline.json`). Une zone de plus de
28 jours (un cycle de l'information aéronautique) est signalée : **les
couches réglementaires ont pu changer depuis**, préparez-la de nouveau
avant un vol important. Les couches ajoutées au projet pendant qu'il est
hors ligne viennent de leurs services.
