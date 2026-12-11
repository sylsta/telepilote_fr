# Télépilote FR (TPF) – idées en réserve

État au 11 décembre 2026 : patches TFR 0001 à 0035 appliqués ; CI verte ; miroir GitHub à jour (`2c31d89`). Le mode hors ligne (onglet dédié) attend encore un essai réel dans QGIS. Il manque aussi un retour sur la lecture GDAL WFS du réseau de détail et du nivellement (0034) : temps de chargement et emprise demandée.

## Couche vent (Météo-France AROME) – en réserve
- Source envisagée : API du modèle AROME sur portail-api.meteofrance.fr (gratuite, compte + clé). AROME 1,3 km ; AROME-PI mis à jour toutes les heures, au pas de 15 min jusqu'à 6 h.
- Paramètres utiles : vitesse du vent et rafales à hauteur donnée au-dessus du sol (10 m, 100 m).
- WCS/GeoTIFF confirmé ; un WMS reste à vérifier. Il faut le GetCapabilities obtenu avec la clé de Sylvain.
- Proposition :
  - thème « Météo » de trois couches (vent 10 m, rafales 10 m, vent 100 m) ;
  - échéance la plus proche de l'heure actuelle, puis contrôleur temporel de QGIS pour les heures suivantes ;
  - clé dans le gestionnaire d'authentification de QGIS ;
  - jamais cochées par défaut, jamais emportées hors ligne.
- Réserves à écrire dans la doc : c'est une prévision, pas une mesure ; les rafales comptent plus que le vent moyen ; l'anémomètre sur place reste la référence.
- Les WMS sans clé trouvés ne conviennent pas : vent 850 hPa mondial de l'ECMWF, IRM limité à la Belgique, Meteomatics payant.

## Publication 0.1.0
- Textes relus (0031) : CHANGELOG resserré, description et about de metadata.txt, README, accueil de la doc.
- Reste à faire :
  - essai hors ligne réel ;
  - captures d'écran éventuelles ;
  - vérifier les secrets OSGEO_USER / OSGEO_PASSWORD sur GitHub ;
  - tag `0.1.0` sur GitLab.
- FPP dépend de TPF (`plugin_dependencies`) : publier TPF avant FPP.

## Autres points ouverts
- Hors ligne : comparer le poids réel des tuiles aux estimations (l'onglet affiche maintenant la taille réelle de chaque zone).
- Cadastre (objets) : remplissage léger possible, pour que le symbole ne ressemble pas à une case vide. Proposé, non retenu pour l'instant.
- Vérification de zone (zones UAS et restrictions pour un point ou une emprise) : plus tard.
- FPP : revérifier le patch 0026 de FPP face à l'API de TPF 0.1.0, puis rendre privé le site Read the Docs de FPP.
