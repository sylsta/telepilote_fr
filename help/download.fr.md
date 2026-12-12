# Téléchargement

L'onglet **Téléchargement** récupère des données sources à garder et à
traiter pour votre propre travail, dans votre bibliothèque personnelle. Il
complète l'onglet **Hors ligne**, qui emporte des couches de cartes sur le
terrain.

## Zones géographiques UAS du SIA

Le SIA publie les zones géographiques UAS **gratuitement, tous les 28
jours** (cycle AIRAC), sous forme d'un fichier ZIP dans sa boutique :
*Produits numériques en libre disposition > Données zones géographiques
UAS*. Chaque fichier fait référence pendant 28 jours ; à l'approche d'un
changement de cycle, le cycle en cours et le suivant sont proposés. La
boutique ne se prête pas à un téléchargement automatique fiable : le
fichier se télécharge à la main.

1. Cliquez sur **Page de téléchargement du SIA**, choisissez le jeu en
   vigueur (ses dates sont indiquées) et téléchargez le fichier ZIP
   (gratuit ; la boutique peut demander de valider une commande à 0 €).
2. Cliquez sur **Importer le jeu du SIA…** et choisissez le fichier ZIP
   (ou le fichier JSON qu'il contient).

Télépilote FR convertit les zones (les cercles deviennent des polygones, un
objet par volume) dans votre bibliothèque personnelle (dossier `sia`). La
ligne en haut du cadre indique le cycle importé et jusqu'à quand il est
en vigueur ; elle devient un avertissement une fois le cycle terminé. Si le
projet affiche déjà les zones, la couche passe au nouveau cycle quand c'est
celui en vigueur.

Limites du jeu de données, selon le SIA : pas d'horaires d'activation
(seulement « permanente » oui ou non), ni NOTAM ni suppléments AIP ; les
zones publiées sans limites latérales sont figurées par des cercles. Il
sert uniquement à la géovigilance.

La même ligne, sous la liste des couches de l'onglet **Couches**, indique
le cycle en vigueur pendant que vous choisissez les couches.

## À venir

Les données d'altitude et LiDAR HD d'une zone (modèles de terrain, de
surface et de hauteur, nuages de points, RGE ALTI) seront ajoutées à cet
onglet : voir la [feuille de route](roadmap.md).
