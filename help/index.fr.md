# Télépilote FR

**Télépilote FR** est une extension QGIS 3 / QGIS 4 pour préparer des vols
de drone en France.

Elle ajoute à QGIS un **panneau Télépilote FR**. Quand le planificateur de
missions [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) est installé,
le panneau s'ouvre en onglet à côté de celui de FlyPath ; Télépilote FR
fonctionne aussi sans FlyPath.

## Ce qui arrive

La version 0.1.0 pose les fondations. Les prochaines versions ajoutent :

- l'**inventaire des drones** de l'équipe : modèle, classe, numéro de série,
  immatriculation, numéros d'exploitant et AlphaTango, conservés dans une
  bibliothèque personnelle ou dans des dossiers d'équipe partagés avec
  Nextcloud ;
- les **couches** utiles pour préparer un vol, ajoutées au projet en un
  clic : zones géographiques UAS et restrictions, fonds et relief IGN,
  repères géodésiques et de nivellement, bases RTK Centipède, cadastre.

!!! warning "Outil non officiel"
    Télépilote FR affiche des données ouvertes officielles mais ne donne
    aucune autorisation. Vérifier la réglementation en vigueur, y compris
    les zones géographiques UAS, reste de la responsabilité du télépilote.

## Par où commencer

- [Installation](installation.md)
- [Le panneau](panel.md)
- [En cas de problème](troubleshooting.md)
