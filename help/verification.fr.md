# Vérification

La section **Vérifications** de l'onglet [Mission](mission.md) dit ce que
disent les données en un point de décollage ou sur une zone, vérification
par vérification : les zones géographiques UAS du SIA, les restrictions
drones de la catégorie Ouverte, les ZICAD, les espaces protégés, la distance
aux zones d'habitation, les zones d'activité ou d'intérêt et les obstacles
alentour, la base Centipède RTK la plus proche, et les heures du soleil.

!!! warning "Rien trouvé n'est pas une autorisation"
    L'onglet ne rapporte que ce qu'il a trouvé dans chaque source, au
    moment où il l'a interrogée. « Rien trouvé » ne veut rien dire de
    plus : les données peuvent être incomplètes ou en retard, certaines
    règles ne sont dans aucune donnée (rassemblements de personnes, arrêté
    préfectoral, NOTAM, accord du propriétaire du terrain), et la
    réglementation en vigueur, la décision de voler et sa responsabilité
    restent au télépilote. Rien ici ne dit jamais qu'un vol est autorisé.

## Utilisation

1. En haut de l'onglet [Mission](mission.md), choisissez le **lieu** : un
   point de décollage ou une zone.
2. Choisissez le **jour** du vol : il fixe les heures du soleil et le
   cycle des zones UAS du SIA utilisé. Le changer ensuite refait ces deux
   vérifications, sans nouvelle requête.
3. Choisissez le **drone** du vol (facultatif) : les démarches à prévoir
   suivent sa classe et sa fiche.
4. Cliquez sur **Vérifier**. Une quinzaine de requêtes partent en
   arrière-plan (l'avancement est dans la barre des tâches de QGIS) ; le
   panneau reste utilisable.

Sur une zone, un objet compte dès qu'il la touche, et les distances se
mesurent depuis son bord (0 à l'intérieur) ; la base Centipède la plus
proche et le soleil sont ceux de son centre. Une zone de 10 km de côté au
plus peut être vérifiée.

Quand le point ou la zone est une [zone de vol](zones.md), ses
vérifications sont gardées avec elle (résultat et jour), et les démarches
trouvées qui sont une demande à quelqu'un sont ajoutées à ses
[démarches](zones.md#demarches-et-echeances).

Pour une zone avec contour, une ligne **Exclusion des tiers**, au-dessus des
sous-onglets, donne le périmètre. Une seconde signale par ⚠ ce qui le traverse,
et un vol différent de celui du calcul : autre drone, autre catégorie, ou
hauteur maximale de la zone supérieure ; survolez-la pour le détail. **Définir…**
ou **Modifier…** ouvre le [calcul](zones.md#exclusion-des-tiers) ; **Reprendre** donne
à la mission le drone et la catégorie du calcul.

Chaque vérification est un encadré, marqué par son statut ; les encadrés
sont empilés, les plus graves d'abord, le soleil en dernier, sous une
ligne qui compte chaque statut :

| Marque | Sens |
| --- | --- |
| ⛔ | les données l'interdisent au point (vol interdit, ZICAD) |
| ⚠ | une contrainte s'applique (hauteur limitée, conditions d'une zone, zone d'habitation à moins de 150 m) |
| 🛈 | quelque chose à lire (espace protégé, site ou obstacle proche, base Centipède éloignée) ; affiché ℹ quand aucune police de l'ordinateur n'a ce symbole |
| ○ | rien trouvé dans cette source |
| ? | la source n'a pas pu être lue (pas de réseau, service en panne, zones UAS non importées) : rien ne peut être dit |

Chaque encadré donne ce qui a été trouvé, puis le détail (zones, sites,
distances). Survolez un encadré pour la source où elle a été lue. Un
détail qui a une page (la fiche INPN d'un espace protégé, le site de
l'autorité d'une zone UAS) est un lien. Rien n'est conservé : relancez
les vérifications le jour du vol.

[![La section Vérifications, un encadré par source](img/screenshots/fr/mission-checks-panel.png)](img/screenshots/fr/mission-checks-panel.png)

## Les vérifications

| Vérification | Source | Ce qui est cherché |
| --- | --- | --- |
| Zones UAS (SIA) | le jeu de données importé dans l'onglet [Couches](layers.md#zones-geographiques-uas-du-sia), cycle en vigueur le jour choisi | les zones dont le contour horizontal contient le point, avec leur restriction, leurs limites verticales et le site de leur autorité ; un cycle périmé est signalé, et l'absence de zone y est « à lire », pas « rien trouvé » ; sans jeu importé, ou s'il est périmé, **Importer…** est proposé sur place |
| Restrictions drones | WFS de la Géoplateforme, `carte_restriction_drones_lf` (DGAC) | la restriction qui contient le point : vol interdit, ou la hauteur maximale lue dans son texte (`limite`), et sa remarque ; près d'un aérodrome, la remarque donne son altitude de référence, d'où se compte la hauteur (pas depuis le sol) |
| ZICAD | WFS de la Géoplateforme (SGDSN) | une zone où la captation de données depuis un aéronef est interdite sans dérogation, même là où le vol est permis |
| Espaces protégés | WFS de la Géoplateforme, les neuf types d'objets PatriNat de l'onglet [Couches](layers.md#espaces-proteges-patrinat-geoplateforme-wfs) | les espaces protégés qui contiennent le point, avec leur fiche INPN, où sont leurs règles |
| Forêts publiques | WFS de la Géoplateforme, `ONF.FORETS_PUBLIQUES` (ONF) | les forêts publiques qui contiennent le point : forêts de l'État (domaniales) ou autres forêts publiques (communales…) |
| Zones d'habitation | BD TOPO, `zone_d_habitation` | la zone d'habitation la plus proche à moins de 1 km ; à moins de 150 m, c'est signalé |
| Zones d'activité ou d'intérêt | BD TOPO, `zone_d_activite_ou_d_interet` | les zones à moins de 500 m (hôpitaux, écoles, prisons, sites industriels…), les plus proches d'abord |
| Obstacles | BD TOPO, `ligne_electrique` et `construction_ponctuelle` | les lignes électriques et constructions ponctuelles (antennes, pylônes, éoliennes…) à moins de 500 m, avec leur hauteur quand la BD TOPO la donne |
| Centipède RTK | carte Centipède (ODbL) | la base active la plus proche, son point de montage et sa distance, et le contrôle de sa position ; au-delà de 30 km c'est signalé, la précision RTK baissant avec la distance |
| Soleil | calculé (algorithme de la NOAA, à une minute près) | lever, coucher et crépuscule civil (soleil à 6° sous l'horizon) le jour choisi, à l'heure de l'ordinateur |

Les 150 m sont la distance horizontale que la sous-catégorie A3 de la
catégorie Ouverte garde avec les zones résidentielles, commerciales,
industrielles ou récréatives (règlement (UE) 2019/947, UAS.OPEN.040) ;
seules les zones d'habitation de la BD TOPO sont cherchées, les autres
types de zones sont à vérifier sur la carte. Les distances sont mesurées
du point au contour des objets.

### Changer de lieu après une vérification

Les résultats sont ceux du lieu vérifié. Quand vous choisissez un autre lieu
(ou modifiez le contour de la zone), ils restent lisibles mais **grisés**, sous
la ligne « Résultats d'un autre lieu : vérifier de nouveau ». Rien ne les
utilise alors : ni la fiche PDF, ni les hauteurs limites du
[profil](profile.md) et de FlyPath Plus. Revenir au premier lieu les rend de
nouveau utilisables, sans nouvelle requête.

### Sans réseau

Les vérifications demandent du réseau. Sur le terrain sans réseau :

- si le lieu a déjà été vérifié depuis l'ouverture de la mission, ces résultats
  restent affichés, avec leur heure ;
- sinon, les zones UAS et le soleil sont toujours donnés, les autres encadrés
  sont marqués ?.

Dans les deux cas, le dernier résultat gardé avec la mission et la zone de vol
n'est pas remplacé.

## Adresse la plus proche et contacts

Après les démarches, l'**adresse la plus proche du point** (du centre de la zone,
pour une zone) vient de la Base Adresse Nationale, par le service de géocodage de
la Géoplateforme de l'IGN, interrogé avec les vérifications. Avec les
coordonnées, elle dit où vous êtes à qui doit venir (secours, propriétaire).
C'est la plus proche à vol d'oiseau, avec sa distance : ce n'est pas le chemin
pour venir, qu'une rivière ou une falaise peut couper. La fiche PDF la donne sous
les coordonnées.

**Contacts** donne ensuite la mairie (et les mairies
déléguées), la police municipale, la brigade de gendarmerie et le
commissariat compétents pour la commune du point, ou pour chaque commune
que touche la zone (20 au plus) : téléphone (un lien pour appeler),
courriel, site, adresse et fiche sur service-public.gouv.fr. Ils viennent
de l'[Annuaire de l'administration](https://www.data.gouv.fr/datasets/service-public-gouv-fr-annuaire-de-ladministration-base-de-donnees-locales)
de Service-Public.gouv.fr (DILA, Licence Ouverte 2.0), interrogé avec les
vérifications ; les communes viennent d'Admin Express (IGN). Ils sont
donnés pour information : prévenir une mairie est une courtoisie, pas une
démarche de la catégorie Ouverte. La fiche PDF les emporte sur le terrain.

## Fiche PDF

**Fiche PDF…** enregistre ce qui est affiché dans un fichier PDF (A4), à
emporter ou à joindre à un dossier (pour une
[mission enregistrée](mission.md#les-fichiers-gardes-avec-la-mission), une copie
est aussi gardée avec elle) : jour et heure des vérifications,
jour du vol, le point ou la zone, l'adresse la plus proche, le drone choisi, l'avertissement, un
extrait de la carte du projet (ses couches visibles) avec le point ou la
zone dessinés dessus, chaque vérification avec son statut en toutes
lettres et sa source, et les démarches à prévoir avec leurs liens et
leurs sources ; dans l'onglet Mission, le [profil](profile.md) du vol
FlyPath quand il a été calculé ; pour une zone de vol, son
[exclusion des tiers](zones.md#exclusion-des-tiers) et ce qui la
traverse. Rien n'est redemandé aux services : relancez d'abord les
vérifications pour une fiche à jour. La carte est dessinée au moment de
la fiche, à partir des couches affichées : les couches en ligne peuvent
prendre un moment.

## RETEX

**RETEX 🙂** ouvre le [carnet de vol](flights.md) sur un nouveau vol
rempli à partir des vérifications affichées : jour du vol, point ou zone,
première commune trouvée, drone choisi, résultat le plus grave, et la
fiche PDF si elle a été enregistrée. Pour une
[mission enregistrée](mission.md#enregistrer-une-mission), il est disponible
sans refaire les vérifications : le résultat et la fiche sont ceux gardés avec
la mission, si le lieu n'a pas changé.

## Démarches à prévoir

Sous les vérifications, **Démarches à prévoir** liste ce qui découle de ce
qui a été trouvé et du drone choisi, chacune avec le lien vers la page
officielle et, dans son infobulle, la source où elle a été lue et le jour
(21 décembre 2026 ; 22 décembre pour l'agglomération et les zones de vol
à basse hauteur militaires). Ce sont des rappels pour la catégorie
Ouverte, jamais une autorisation : la réglementation change, et seuls les
textes officiels font foi.

| Constat | Démarche | Source |
| --- | --- | --- |
| ZICAD | dérogation pour capter des données, à demander au moins deux mois avant | [démarche du Haut fonctionnaire de défense](https://demarche.numerique.gouv.fr/commencer/derogation-zicad) |
| Cœur de parc national | autorisation individuelle du directeur du parc pour un survol à moins de 1 000 m (jusqu'à deux mois aux Écrins) | décret du parc ; [exemple des Écrins](https://demarche.numerique.gouv.fr/commencer/demande-d-autorisation-de-survol-drone-dans-le-coe) |
| Autre espace protégé | son propre décret ou arrêté, sur sa fiche INPN | INPN |
| Forêt publique | prises de vue diffusées ou commerciales (ou toute opération de communication) : accord écrit de l'ONF, obtenu avant toute autre demande, demandé au moins deux mois avant ; prises de vue privées dispensées ; des règles locales peuvent interdire décollage ou survol (réserves, Natura 2000) | [démarche ONF, forêts de l'Est francilien](https://demarche.numerique.gouv.fr/commencer/gestiondesautorisationsenforet) ; ailleurs, l'agence ONF de la forêt |
| Zone UAS soumise à conditions ou interdite | ses conditions et son autorité, d'après le jeu de données | SIA |
| Vol interdit sur la carte des restrictions, autrement que pour une agglomération | seulement hors catégorie Ouverte (catégorie Spécifique) ; une interdiction due au réseau militaire à très basse altitude (RTBA) ne vaut que pendant ses horaires d'activité, publiés la veille (cartes AZBA du SIA) | [catégorie Spécifique](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-specifique) |
| Agglomération (remarque de la carte) | en agglomération ou à moins de 50 m, la catégorie Ouverte ne permet qu'un vol pour une activité professionnelle, déclaré au préfet de 10 à 30 jours ouvrables avant le premier jour des vols (sans compter dimanches et jours fériés ; CERFA 15476, AlphaTango en catégorie Spécifique ; arrêté du 23 décembre 2025) ; le préfet peut l'interdire ou l'encadrer ; en loisir, jamais en espace public | [CERFA 15476](https://entreprendre.service-public.fr/vosdroits/R42699), [guide DSAC catégorie Spécifique, § 19.5](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf) |
| Zone de vol à basse hauteur militaire (remarque de la carte) | un drone de plus de 900 g (ou non choisi) est notifié au ministère des Armées sur AlphaTango : au plus tôt deux jours avant le vol à 4 h, au plus tard le jour même à 4 h (heure de Paris), 12 heures au plus par notification ; active du lundi au vendredi ; les autres restrictions restent applicables : là où la carte interdit le vol, cette notification ne lève pas l'interdiction | [guide DSAC catégorie Spécifique, § 18.1 c et 19.6](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf) |
| Zone d'habitation à moins de 150 m | selon la classe : A1 en C0 ou C1, ou sans classe à moins de 250 g ; A2 en C2 avec le certificat A2 (30 m des tiers, 5 m en mode basse vitesse) ; sinon l'A3 exige les 150 m | [catégorie Ouverte](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-ouverte) |
| Toujours | pas de vol de nuit en catégorie Ouverte ; dérogation du préfet au moins 30 jours avant | [fiche réflexe catégorie Ouverte](https://www.ecologie.gouv.fr/sites/default/files/documents/Fiche_Reflexe_categorie_Ouverte.pdf) |
| Toujours | arrêtés du préfet : certains départements soumettent le décollage et le vol dans les espaces naturels à autorisation (par exemple l'[arrêté de l'Ariège du 28 juillet 2026](https://www.parc-pyrenees-ariegeoises.fr/wp-content/uploads/2026/08/2026_AP_ARIEGE_reglementation-survol-drones-espaces-nat.pdf) : massifs au-dessus de 1 000 m, réserves, Natura 2000), et des interdictions temporaires sont prises (prisons, événements), publiées au recueil des actes administratifs de la préfecture et dans aucun jeu de données ; les départements des communes et forêts trouvées sont nommés | [les préfectures](https://www.interieur.gouv.fr/prefectures) |
| Toujours | jamais au-dessus d'un rassemblement de personnes en catégorie Ouverte | [formation catégorie Ouverte](https://www.ecologie.gouv.fr/politiques-publiques/formation-categorie-ouverte-uas) |
| Toujours | propriétés privées : survol permis s'il n'entrave pas le propriétaire (code des transports, L. 6211-3) ; accord du propriétaire pour y décoller ou la survoler à basse hauteur | [notice de la préfecture d'Indre-et-Loire](https://www.indre-et-loire.gouv.fr/index.php/contenu/telechargement/40881/288412/file/Notice_Aeronef_Sans_Equipage_a_Bord.pdf) |
| Toujours | AlphaTango : exploitant dès 250 g ou avec une caméra, drone enregistré avec signalement électronique dès 800 g ; avec un drone choisi, ce qui manque à sa fiche | [catégorie Ouverte](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-ouverte) |
