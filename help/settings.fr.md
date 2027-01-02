# Réglages et bibliothèques

Les réglages de Télépilote FR se trouvent dans les options de QGIS :
*Préférences > Options… > Télépilote FR* (*QGIS > Préférences… >
Télépilote FR* sous macOS). *Extensions > Télépilote FR > Réglages…* ouvre
directement cette page. Les modifications s'appliquent quand vous cliquez
sur *OK*.

[![La page Télépilote FR des options de QGIS](img/screenshots/fr/settings-window.png)](img/screenshots/fr/settings-window.png)

## Bibliothèques

Télépilote FR range ses données dans des **bibliothèques** : des dossiers
avec un sous-dossier par type de données : `drones` (l'[inventaire des
drones](drones.md)), `flights` (le [carnet de vol](flights.md)),
`zones` (les [zones de vol](zones.md)), `pilots` (les
[télépilotes](pilots.md)) et `missions` (les
[missions](mission.md#enregistrer-une-mission)).

- La **bibliothèque personnelle** est dans votre profil QGIS
  (`<profil>/telepilote_fr`). Elle existe toujours, ne peut pas être
  retirée, et vous seul la voyez. Elle n'est *pas* dans le dossier de
  l'extension, que QGIS remplace à chaque mise à jour.
- Une **bibliothèque d'équipe** est un dossier partagé par votre équipe,
  typiquement un dossier synchronisé par le client de bureau
  [Nextcloud](https://nextcloud.com/) (tout dossier partagé convient :
  lecteur réseau, autre outil de synchronisation). Toutes les personnes qui
  ajoutent le même dossier voient et modifient les mêmes données. Sur un
  lecteur réseau, chacun a besoin du droit d'écrire dans ce dossier ; les
  fichiers prennent les permissions que l'ordinateur donne aux nouveaux
  fichiers.

D'autres extensions peuvent ranger leurs propres données dans les mêmes
bibliothèques, chacune dans son sous-dossier : une seule liste de
bibliothèques pour toutes.

Le tableau de la page des réglages liste les bibliothèques :

| Colonne | |
| --- | --- |
| Nom | double-cliquez pour renommer une bibliothèque d'équipe. **Le nom d'une bibliothèque d'équipe est partagé** : la renommer la renomme pour toute l'équipe |
| Description | texte libre, partagé avec l'équipe de la même façon (la colonne apparaît dès que vous avez une bibliothèque d'équipe) |
| Dossier | le dossier de la bibliothèque. Un long chemin est raccourci au milieu ; survolez-le pour le voir en entier |
| État | la façon dont la bibliothèque est partagée sur cet ordinateur (voir ci-dessous) ; une icône d'avertissement signale les états qui demandent votre attention ; survolez-le pour une explication |

- **Ajouter depuis Nextcloud…** liste les dossiers synchronisés par le client
  de bureau Nextcloud sur cet ordinateur (lus dans la configuration du
  client, sans connexion au serveur), puis permet de choisir ou de créer le
  dossier d'équipe à l'intérieur, et demande un nom. C'est la façon la plus
  simple d'ajouter une bibliothèque d'équipe.
- **Ajouter une bibliothèque d'équipe…** demande le dossier. Si le dossier
  est déjà une bibliothèque d'équipe, son nom partagé est utilisé ; sinon un
  nom est demandé, et Télépilote FR écrit l'identité de la bibliothèque
  (voir [Identité partagée](#identite-partagee-dune-bibliotheque-dequipe))
  quand vous cliquez sur *OK*. Un dossier vide convient.
- **Trouvées dans vos dossiers Nextcloud** liste les bibliothèques d'équipe
  présentes dans vos dossiers Nextcloud mais pas encore dans votre liste,
  typiquement créées par un collègue, avec leur nom et leur créateur.
  Sélectionnez-en une et cliquez sur **Ajouter la bibliothèque
  sélectionnée** (ou double-cliquez). Cette liste n'apparaît que s'il y a
  quelque chose à ajouter. Quelques secondes après le démarrage de QGIS, un
  message signale aussi une fois chaque nouvelle bibliothèque trouvée, avec
  un bouton qui ouvre cette page ; les [Premiers
  pas](installation.md#premiers-pas) la proposent aussi, avec un bouton pour
  l'ajouter.
- **Utiliser le nouveau dossier** : quand le dossier d'une bibliothèque
  d'équipe a été déplacé (votre dossier Nextcloud a été déplacé ou renommé,
  par exemple), son état indique *déplacée : trouvée dans …* ;
  sélectionnez-la et cliquez sur ce bouton pour utiliser le nouveau dossier.
  Un message au démarrage de QGIS le rappelle tant que ce n'est pas fait.
- **Retirer** enlève la bibliothèque d'équipe sélectionnée de la liste.
  **Aucun fichier n'est supprimé** : le dossier reste en place, et vous
  pouvez l'ajouter de nouveau plus tard. La bibliothèque personnelle ne peut
  pas être retirée.
- **Enregistrer les nouveaux éléments dans** choisit la bibliothèque
  proposée par défaut quand vous ajoutez quelque chose (un drone, par
  exemple).

### Les liens entre les fiches

Les fiches d'une bibliothèque se désignent entre elles :

![Un vol désigne sa mission et le jeu de paramètres volé ; une mission et un jeu de paramètres désignent chacun une zone de vol et un drone](img/liens_bibliotheques_fr.svg)

Un vol désigne aussi directement sa zone et son drone, et l'[exclusion des
tiers](zones.md#exclusion-des-tiers) d'une zone le drone du calcul. Le
télépilote n'est désigné que par son nom. Les jeux de paramètres sont ceux de
l'extension FlyPath Plus, si vous l'avez.

Un lien ne dépend pas du nom : renommer une zone ou un drone ne casse rien.

**Une copie dans une autre bibliothèque est une deuxième fiche**, indépendante :
modifier l'une ne change pas l'autre. Elle retient de quelle fiche elle vient,
et un lien cherche d'abord la fiche exacte, puis sa copie. Une mission préparée
sur votre zone personnelle retrouve ainsi, chez un collègue, la copie de
l'équipe.

Quand vous enregistrez ou copiez une mission dans une bibliothèque d'équipe,
Télépilote FR propose d'y copier aussi la zone et le drone qui manquent. La
fiche du télépilote, avec ses attestations, n'est jamais copiée.

Si rien n'est trouvé, la mission s'ouvre sur l'emplacement qu'elle a gardé, et
un vol garde les noms de sa zone et de son drone.

!!! tip "Pour une équipe"
    Créez les zones et les drones de l'équipe **directement dans sa
    bibliothèque** : choisissez-la dans **Enregistrer les nouveaux éléments
    dans**. Vous évitez des fiches en double, qui finissent par différer.

!!! note "Les copies plus anciennes"
    Une copie faite avant la version 0.4.0 ne sait pas d'où elle vient. Deux
    fiches d'un même drone se reconnaissent à leur modèle et à leur numéro de
    série ; pour une zone, choisissez de nouveau celle de l'équipe dans la
    mission.

### État d'une bibliothèque

| État | Signification |
| --- | --- |
| *profil QGIS* | la bibliothèque personnelle |
| *Nextcloud (utilisateur@serveur)* | le dossier est synchronisé par le client de bureau Nextcloud : vos collègues voient les mêmes données |
| *Nextcloud (macOS)* | le dossier est géré par le client macOS à fichiers virtuels |
| ⚠ *… fichiers virtuels* | le client ne télécharge les fichiers qu'à leur ouverture : sur le terrain, sans réseau, des fichiers peuvent manquer. Dans le client Nextcloud, rendez ce dossier **toujours disponible hors ligne** |
| ⚠ *… N fichiers non téléchargés* | ces fichiers sont sur le serveur mais pas encore sur cet ordinateur ; ils sont ignorés avant d'être téléchargés (même remède) |
| ⚠ *… conflit d'identité* | Nextcloud a conservé deux versions du fichier d'identité de la bibliothèque ; le fichier principal est utilisé, et la copie indiquée au survol peut être supprimée |
| ⚠ *… synchronisation en pause* | reprenez la synchronisation dans le client Nextcloud |
| ⚠ *dossier local, non partagé* | le dossier n'est pas synchronisé par Nextcloud : vos collègues ne le verront pas (sauf s'il est partagé autrement, par un lecteur réseau par exemple) |
| ⚠ *déplacée : trouvée dans …* | le dossier n'est plus à son emplacement, mais la même bibliothèque a été trouvée ailleurs dans votre Nextcloud : utilisez *Utiliser le nouveau dossier* |
| ⚠ *introuvable* | le dossier n'existe pas sur cet ordinateur |

Télépilote FR ne se connecte jamais au serveur Nextcloud et ne demande aucun
mot de passe : il lit seulement ce que le client de bureau laisse sur cet
ordinateur.

### Identité partagée d'une bibliothèque d'équipe

Chaque dossier de bibliothèque d'équipe contient un petit fichier,
`telepilote-library.json`, avec l'identifiant, le nom, la description, le
créateur et le dernier auteur de la bibliothèque :

```json
{
  "format": "telepilote-library",
  "format_version": 1,
  "id": "9f8e7d6c5b4a39281706f5e4d3c2b1a0",
  "name": "Drones lab",
  "description": "Drones de l'équipe drone de l'UMR ART-Dev",
  "created": "2026-12-10T19:00:00+00:00",
  "created_by": "Sylvain",
  "modified": "2026-12-10T19:00:00+00:00",
  "modified_by": "Sylvain"
}
```

C'est ce qui rend la bibliothèque identique pour tout le monde :

- tout le monde voit le même nom et la même description, et renommer la
  bibliothèque la renomme pour toute l'équipe. Si un collègue l'a renommée
  entre-temps, l'extension demande avant d'écraser sa modification ;
- Télépilote FR trouve les bibliothèques de vos dossiers Nextcloud et les
  propose : un nouveau collègue n'a besoin que du partage Nextcloud ;
- une bibliothèque dont le dossier a été déplacé est reconnue à son nouvel
  emplacement, car l'identifiant ne dépend pas du dossier.

Ce qui reste personnel (dans vos réglages QGIS) : le chemin du dossier sur
votre ordinateur, le fait d'utiliser la bibliothèque, et la bibliothèque par
défaut. Les clés inconnues du fichier sont conservées quand Télépilote FR le
réécrit, et un fichier d'une version de format plus récente est signalé
plutôt que lu à moitié.

## Utilisateur

**Votre nom** est inscrit comme *modifié par* dans les fichiers que vous
enregistrez, pour que vos collègues sachent qui a modifié quoi. Laissez vide
pour utiliser votre identifiant de connexion (affiché en gris).

## Panneau

Quand le [panneau](panel.md#onglets) est assez large, chacun de ses onglets
montre son icône et son nom. **Onglets d'un panneau étroit** dit ce
qu'il fait sinon :

- **Icônes et noms, flèches pour défiler** (par défaut) : tous les onglets, deux
  flèches au bout de la barre donnant accès à ceux qui sont hors de vue ;
- **Noms seuls** ;
- **Nom de l'onglet ouvert, icônes des autres** : le plus court avec un nom,
  mais les onglets se décalent quand vous en changez ;
- **Icônes seules**.

Un onglet sans son nom le dit quand la souris passe dessus.

**Afficher les textes d'introduction des onglets** : décochez la case pour gagner une
ou deux lignes dans chaque onglet et chaque section. Les textes qui avertissent, comme
« Rien trouvé ne veut jamais dire autorisé », restent toujours affichés.

## Couches des zones et du carnet de vol

Les couches des [zones de vol](zones.md#le-fichier-des-couches) et du
[carnet de vol](flights.md) sont des fichiers GeoPackage en lecture seule,
réécrits à partir des bibliothèques. **Leurs fichiers** :

- **Dans le dossier de l'extension** (par défaut) :
  `<profil QGIS>/telepilote_fr/map/`, que le projet soit enregistré ou non ;
- **À côté du projet** : dans le dossier du fichier projet, pour le partager
  ou l'emporter avec ses zones. Tant que le projet n'est pas enregistré, ou
  s'il est rangé dans une base de données, les fichiers restent dans le
  dossier de l'extension.

Changer le réglage déplace les couches du projet ouvert. Un projet qui a
déjà ses fichiers à côté de lui les y garde quand il est ouvert sur un poste
réglé autrement.

!!! warning "Projet dans un dossier synchronisé"
    Un GeoPackage est une base de données : si le projet est dans un dossier
    Nextcloud partagé et que deux personnes l'ouvrent en même temps, la
    synchronisation peut créer des copies en conflit. Les zones ne sont pas
    perdues (elles sont dans les bibliothèques), mais préférez dans ce cas
    le dossier de l'extension.

## Zones hors ligne

Le volume estimé d'une [zone hors ligne](offline.md)
est comparé à deux limites avant tout téléchargement : au-delà de
**Demander confirmation au-delà de** (250 Mo par défaut), la question vous
est posée ; au-delà de **Refuser au-delà de** (1 000 Mo par défaut), le
téléchargement est refusé. Les photographies aériennes pèsent le plus :
réduisez la zone plutôt que de relever ces limites.

## Téléchargements

Les deux mêmes limites pour un téléchargement de
[données](download.md), dans l'onglet Mission (modèles LiDAR HD) : **Demander confirmation
au-delà de** (1 024 Mo par défaut) et **Refuser au-delà de** (5 120 Mo par
défaut). Une dalle LiDAR HD de 1 km² pèse environ 16 Mo par modèle, une dalle de nuage de points de 500 Mo à 2 Go
(comptée 1 Go).

## Centipède RTK

*Portée des bases* (50 km par défaut, de 5 à 100 km) est le rayon du cercle
dessiné autour de chaque base Centipède par la couche *Bases RTK Centipède*
(son entrée *Portée* dans la légende masque ou affiche les cercles). 50 km est la portée affichée par la carte Centipède ; la précision
RTK baisse avec la distance à la base (environ 1 cm par 10 km) : 20 à 30 km
est plus prudent pour un travail centimétrique. Les cercles sont redessinés
aussitôt avec la nouvelle valeur, sans recharger la couche.

*Cercles affichés à partir de* (1:3 000 000 par défaut) est l'échelle à
partir de laquelle les cercles sont dessinés. Au 1:3 000 000, un cercle de
50 km mesure environ 3 cm avec la France métropolitaine à l'écran ; à plus
petite échelle, les quelque 2 000 cercles se superposent en une tache. Il
n'y a pas de limite quand on zoome : même quand un cercle dépasse l'écran,
sa teinte dit si le lieu est à portée d'une base. Avec une portée plus
petite, une échelle plus grande (un nombre plus petit, comme 1:1 000 000)
garde les cercles lisibles.

## Courbes de niveau (objets)

*Affichées à partir de* (1:25 000 par défaut) est l'échelle à partir de
laquelle la couche *Courbes de niveau (objets)* est affichée et demandée
au service. Une échelle plus petite (un nombre plus grand) montre les
courbes plus tôt, mais en montagne elles deviennent lentes à charger et
difficiles à lire. Les couches déjà dans le projet suivent la nouvelle
valeur à l'enregistrement des réglages.

## Météo

- **Afficher la section Météo (prévision et cartes)** : activé par défaut ;
  désactivé, la section [Météo](weather.md) de l'onglet Mission n'envoie plus
  aucune requête.
- **Mettre en évidence le vent au-delà de** : la limite indicative (36 km/h
  par défaut ; *aucune* pour ne rien mettre en évidence). Seulement
  indicative : la limite est celle du manuel du drone.

Puis un bloc par service, chacun avec sa **Clé d'API**. Une clé est
conservée chiffrée dans la base d'authentification de QGIS (QGIS demande son
mot de passe principal, ou d'en créer un) et n'est jamais réaffichée ; un
champ vide garde la clé enregistrée, **Oublier la clé** la supprime.

### Prévision heure par heure (Open-Meteo)

Sans clé, le service gratuit d'Open-Meteo est utilisé : il est réservé à un
**usage non commercial**. Pour un usage professionnel, saisissez la clé d'un
abonnement Open-Meteo.

### Cartes AROME (Météo-France)

Facultative. Une clé gratuite de
[portail-api.meteofrance.fr](https://portail-api.meteofrance.fr) (API
*Modèle AROME*, [comment l'obtenir](weather.md#arome-par-meteo-france)), usage
professionnel compris. Elle donne les [cartes](weather.md#les-cartes) dont le nom finit par *AROME* : le
vent sur chaque maille du modèle, et la
[température, les précipitations et la visibilité](weather.md#temperature-precipitations-et-visibilite).
La prévision heure par heure reste sur Open-Meteo.
