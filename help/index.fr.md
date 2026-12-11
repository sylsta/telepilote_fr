# Télépilote FR

**Télépilote FR** est une extension QGIS 3 / QGIS 4 pour préparer des vols
de drone en France.

Elle ajoute à QGIS un **panneau Télépilote FR**. Quand le planificateur de
missions [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) est installé,
le panneau s'ouvre en onglet à côté de celui de FlyPath ; Télépilote FR
fonctionne aussi sans FlyPath.

Ses données sont rangées dans des **bibliothèques** : une bibliothèque
personnelle dans votre profil QGIS, et des bibliothèques d'équipe, dossiers
partagés par votre équipe (typiquement avec Nextcloud), que Télépilote FR
trouve dans vos dossiers Nextcloud. Voir
[Réglages et bibliothèques](settings.md).

## Ce qui arrive

La version 0.1.0 pose les fondations. Les prochaines versions ajoutent :

- l'**inventaire des drones** de l'équipe : modèle, classe, numéro de série,
  immatriculation, numéros d'exploitant et AlphaTango, conservés dans ces
  bibliothèques ;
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
- [Réglages et bibliothèques](settings.md)
- [En cas de problème](troubleshooting.md)
