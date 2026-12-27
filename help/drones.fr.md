# Inventaire des drones

La section **Drones** de l'onglet **Équipe** liste les drones de votre équipe, avec ce
dont un télépilote a besoin en France : modèle, classe, masse, numéro de
série, numéro d'exploitant, enregistrement AlphaTango et dispositif de
signalement électronique. Les drones sont rangés dans les
[bibliothèques](settings.md) : ceux d'une bibliothèque d'équipe sont
partagés par tous ceux qui l'utilisent.

[![La section Drones de l'onglet Équipe, avec le détail du drone sélectionné](img/screenshots/fr/team-drones-panel.png)](img/screenshots/fr/team-drones-panel.png)

## La liste

Chaque ligne affiche le nom du drone, puis son modèle, sa classe et son
enregistrement AlphaTango (ou son numéro de série), et le nombre de ses
vols et ses heures dans le [carnet de vol](flights.md). Une icône ⇄ signale
les drones d'une bibliothèque d'équipe. Le **filtre** cherche dans les noms,
modèles, classes, numéros de série, enregistrements, numéros d'exploitant et
notes.

Sous la liste, le détail du drone sélectionné : tous ses champs, les
[rappels](#rappels) le concernant, ses notes, et la date et l'auteur de sa
dernière modification.

Double-cliquez sur un drone (ou cliquez sur **Modifier…**) pour le modifier.
Le bouton **⋯**, et un clic droit sur un drone, proposent les autres
actions :

| Action | |
| --- | --- |
| **Dupliquer…** | une nouvelle fiche pour **un autre drone du même modèle**, dans la même bibliothèque : le modèle, la classe, la masse et le numéro d'exploitant sont repris ; le numéro de série, l'enregistrement et l'identifiant du signalement restent vides, car ils sont propres à un appareil |
| **Copier vers une autre bibliothèque…** | le **même drone** dans une autre bibliothèque (tous les champs repris), par exemple de votre bibliothèque personnelle vers celle de l'équipe. Les deux fiches restent liées : ce qui désigne l'une (mission, exclusion des tiers…) retrouve l'autre, et leurs vols s'additionnent |
| **Importer…** | ajoute des fichiers de drones (`.json`) reçus de quelqu'un d'autre |
| **Exporter…** | enregistre la fiche dans un fichier. L'extension demande s'il faut inclure le numéro de série, le numéro d'exploitant, l'enregistrement et l'identifiant du signalement : répondez *Non* pour partager la fiche hors de votre équipe |
| **Supprimer…** | supprime la fiche, après confirmation. Dans une bibliothèque d'équipe, elle est supprimée pour tout le monde |

Le bouton **▤** ouvre le dossier de la bibliothèque, **⚙** les
[réglages](settings.md).

## La fiche d'un drone

| Champ | |
| --- | --- |
| **Nom** | le nom que votre équipe donne à ce drone (« Mavic 3E n°2 ») ; unique dans sa bibliothèque |
| **Fabricant**, **Modèle** | quand [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) est chargé, sa liste de modèles de drones est proposée, et le drone choisi dans FlyPath est proposé pour une nouvelle fiche ; tout autre modèle peut être saisi |
| **Classe** | la mention de classe (étiquette CE) C0 à C6, ou *Sans classe* pour un drone acheté avant 2024 ou construit à titre privé |
| **Masse au décollage** | masse maximale au décollage en grammes, déclarée par le fabricant ; *Non renseigné* si elle est inconnue |
| **Distance après arrêt du vol** | pour un drone C6, la distance la plus probable qu'il parcourt encore après le déclenchement de l'arrêt du vol, donnée par le fabricant : la zone tampon du STS-02 autour d'une [zone de vol](zones.md) |
| **Numéro de série** | le numéro de série du fabricant |
| **Numéro d'exploitant** | le numéro d'enregistrement d'exploitant UAS délivré par AlphaTango (`FRA` et 13 caractères), apposé sur tous les drones de l'exploitant. Le numéro déjà utilisé par vos autres drones est proposé |
| **Enregistrement AlphaTango** | l'enregistrement de l'appareil (`UAS-FR-…`), à partir de 800 g ou pour un drone équipé d'un dispositif de signalement électronique |
| **Dispositif de signalement** | le dispositif de signalement électronique français : intégré au drone, balise ajoutée, ou aucun ; et son **identifiant**, tel que déclaré sur AlphaTango |
| **Échéances** | les documents du drone avec leur date de fin de validité : assurance responsabilité civile, enregistrement AlphaTango (valable 5 ans), entretien, autre (voir [Télépilotes](pilots.md#les-documents-des-drones)) ; un document qui expire dans les 60 jours ou périmé est signalé dans la liste |
| **Notes** | texte libre (rangement, batteries…) |

[![La fiche d'un drone](img/screenshots/fr/drone-form-window.png)](img/screenshots/fr/drone-form-window.png)

## Rappels

Télépilote FR vérifie quelques points de la fiche et affiche des rappels,
dans la fenêtre pendant la saisie et dans le détail du drone :

- pas de numéro d'exploitant, pour un drone de 250 g ou plus ;
- pas d'enregistrement AlphaTango, pour un drone de 800 g ou plus ou équipé
  d'un dispositif de signalement électronique ;
- un drone de 800 g ou plus déclaré sans dispositif de signalement
  électronique ;
- une balise ajoutée sans son identifiant ;
- une masse incompatible avec la classe (C0 sous 250 g, C1 sous 900 g, C2
  sous 4 kg, C3 à C6 sous 25 kg) ;
- un numéro d'exploitant ou un enregistrement qui ne ressemble pas à
  `FRA…` / `UAS-FR-…`.

Rien n'est supposé sur ce qui n'est pas renseigné : aucun rappel ne dépend
de la masse tant qu'elle n'est pas indiquée. Les rappels n'empêchent jamais
d'enregistrer.

!!! warning "Rappels indicatifs"
    Les rappels suivent les règles françaises connues de cette version de
    l'extension. La réglementation évolue, et seuls les textes officiels
    font foi.

## Drones partagés

Dans une bibliothèque d'équipe, tout le monde voit les mêmes drones. Comme
pour tout ce qui est rangé dans les bibliothèques :

- chaque fiche indique qui l'a modifiée en dernier, et quand ;
- si un collègue a modifié un drone depuis que vous l'avez ouvert,
  l'extension demande avant d'écraser sa modification ;
- quand Nextcloud a conservé deux versions d'une fiche (deux modifications
  simultanées), la copie est signalée par ⚠ et **Résoudre…** montre les
  différences et permet de garder une version, l'autre, ou les deux.

Les modifications des collègues apparaissent quand la page est affichée de
nouveau.

## Autres extensions

D'autres extensions peuvent lire l'inventaire et ajouter leurs propres
informations à chaque drone (quelques mots en fin de ligne, des lignes dans
le détail, un avertissement avant suppression). Voir
[l'interface pour les autres extensions](development/api.md) (en anglais).
