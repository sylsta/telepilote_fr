# En cas de problème

## Où sont les messages de l'extension ?

*Vue > Panneaux > Journal des messages*, onglet **Télépilote FR**. Joignez
son contenu à un signalement de bug, avec la version de QGIS.

## Le panneau n'est pas à côté de celui de FlyPath

Le panneau n'est placé à côté de celui de FlyPath qu'une fois, la première
fois que les deux sont présents ; ensuite, votre propre disposition est
conservée. Pour le remettre, faites glisser la barre de titre
*Télépilote FR* sur le panneau de FlyPath : QGIS les empile en onglets.

## Le panneau a disparu

Cliquez sur le bouton de la barre d'outils, ou sur *Extensions >
Télépilote FR > Télépilote FR*.

## L'interface est en anglais alors que QGIS est en français

Les traductions sont compilées (fichiers `.qm`) lors de la création du
paquet de l'extension. Une installation depuis le gestionnaire d'extensions
ou depuis un zip publié les contient. Une copie du code source (un
`git clone`, un lien symbolique) ne les contient pas : lancez `make dev`,
ou `make i18n-compile`, puis redémarrez QGIS ou rechargez l'extension. Voir
[Contribuer](development/contributing.md).

## Une bibliothèque d'équipe manque, ou est « introuvable »

Ouvrez les réglages (*Extensions > Télépilote FR > Réglages…*) et regardez
la colonne **État** : survolez-la pour une explication. Une bibliothèque
dont le dossier a été déplacé est reconnue dans vos dossiers Nextcloud
(*déplacée : trouvée dans …*) : sélectionnez-la et cliquez sur **Utiliser le
nouveau dossier**. Voir
[Réglages et bibliothèques](settings.md#etat-dune-bibliotheque).

## Des fichiers d'une bibliothèque d'équipe manquent sur le terrain

Le client Nextcloud utilise des *fichiers virtuels* pour ce dossier : les
fichiers ne sont téléchargés qu'à leur ouverture. Dans le client Nextcloud,
rendez le dossier de la bibliothèque **toujours disponible hors ligne**
avant de partir.

## Une vérification indique « n'a pas pu être lue »

Le service de cette source n'a pas répondu (pas de réseau, service arrêté
ou modifié) : on ne peut rien en dire, et ce n'est jamais présenté comme
« rien trouvé ». Relancez les vérifications plus tard ; le message de la
carte donne l'erreur. Sans réseau, seules les zones UAS du SIA (fichier
importé) et le soleil peuvent être vérifiés.

## Les zones UAS sont « ? » dans les vérifications

Aucun jeu de données du SIA n'a été importé, ou son cycle est périmé :
importez le fichier en vigueur dans l'onglet
[Couches](layers.md#zones-geographiques-uas-du-sia).

## Les contacts sont vides

L'Annuaire de l'administration n'a pas répondu, ou ne contient ni mairie,
ni gendarmerie, ni police pour ces communes : la carte le dit. Sur une
grande zone, seules les 20 premières communes sont interrogées.

## Le profil indique « Aucune mission FlyPath affichée »

La section Profil lit les points de passage de la mission que FlyPath
affiche sur la carte : préparez (ou ouvrez) la mission dans FlyPath, puis
cliquez sur ⟳. Une mission d'un FlyPath antérieur à sa version 7 peut ne
pas nommer sa couche de points de passage : la section cherche alors une
couche avec des champs `seq` et `mission` dans le groupe de FlyPath.

Quand le lieu est une **zone de vol**, le message le dit autrement : la zone
donne un contour, pas un trajet. Il faut préparer la mission sur cette zone
dans FlyPath, puis la relire avec ⟳.

Avec un drone DJI Enterprise en mode *System* (Matrice 4E…), FlyPath ne
dessine que le point de décollage parmi les points de passage : le Profil lit
alors le vol le long de la ligne du trajet.

## Un bouton Afficher de la météo est grisé

Sous le tableau, les **flèches du vent** utilisent les heures du tableau :
cliquez d'abord sur **Actualiser**. Dans le bloc **Cartes AROME**, le point
est peut-être hors de la zone du modèle (outre-mer). Les deux sont grisés
pendant la demande d'une carte, et quand la section Météo est désactivée
dans les réglages.

## Pas de carte AROME

La ligne sous le bouton **Afficher** du bloc en donne la raison. *Météo-France refuse la clé* :
la clé a expiré, ou le compte n'est pas abonné à l'API **Modèle AROME**
(générez la clé après l'abonnement). *Trop de requêtes* : attendez une
minute. *AROME ne va pas jusqu'à cette heure* : choisissez une heure plus
proche. Sans carte AROME, les flèches du vent d'Open-Meteo, sous le
tableau, restent disponibles.

La liste *Vent / Température / Précipitations / Visibilité* n'apparaît
qu'avec une [clé de Météo-France](weather.md#arome-par-meteo-france). Une
couche de précipitations ou de visibilité qui semble vide est normale par
beau temps : la ligne sous le bouton donne les chiffres.

## Les démarches d'une zone n'ont pas d'échéance

Les échéances se comptent depuis le premier jour des vols : dans
**Démarches…**, cochez **Vols prévus** et donnez les jours. Certaines
démarches n'ont pas de délai connu (les conditions d'une zone UAS, une
démarche saisie à la main) : leur *Quand* indique « à faire », voyez
avec l'autorité.

## Ce qui traverse le périmètre indique « certains peuvent manquer »

La recherche demande à la BD TOPO les objets du rectangle autour des
anneaux, 5 000 au plus de chaque type : au cœur d'une ville, les bâtiments
peuvent être plus nombreux. Resserrez les anneaux ou la zone, ou regardez sur la carte
les couches BD TOPO de l'onglet [Couches](layers.md). « Lecture
impossible » signifie que la Géoplateforme n'a pas répondu : recherchez à
nouveau plus tard.

## Un fond de carte cache mes zones ou mes couches

Dans l'arbre des couches, ce qui est en haut cache ce qui est en dessous.
Les fonds de carte ajoutés avant la version 0.4.0 pouvaient se retrouver
au-dessus. Cliquez sur **Ranger** dans l'onglet *Couches* : les couches de
Télépilote FR reprennent [leur place](layers.md#ou-vont-les-couches-dans-le-projet),
les vôtres ne bougent pas.

## Les couches des zones sont introuvables à l'ouverture d'un projet

Le fichier des couches est resté dans le dossier de l'extension d'un autre
poste. Si QGIS signale des couches indisponibles, gardez-les : à
l'ouverture, l'extension les relie au fichier de ce poste, avec vos zones. Pour qu'un projet emporte ses zones,
choisissez **À côté du projet** dans les
[réglages](settings.md#couches-des-zones-et-du-carnet-de-vol) avant de le
partager, et transmettez le dossier entier.

## « Le fichier de ces couches… est laissé tel quel »

Le fichier à côté du projet contient des zones (ou des vols) d'une
bibliothèque que vous n'avez pas ou qui n'est pas accessible : le réécrire
les effacerait. Rebranchez le dossier d'équipe, ajoutez la bibliothèque
dans les [réglages](settings.md), ou cliquez sur **Remplacer par les
miens** si ces objets ne vous servent pas.

## Un vol ou un drone affiche « conflit »

Deux personnes ont modifié en même temps le même fichier d'une
bibliothèque d'équipe, et Nextcloud a gardé les deux versions. Pour un
drone, **Résoudre…** montre les différences et garde une version ; pour
un vol, supprimez la copie dont vous ne voulez pas (⋯ > **Supprimer…**).
