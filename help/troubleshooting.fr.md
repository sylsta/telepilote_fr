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
