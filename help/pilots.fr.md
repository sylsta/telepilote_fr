# Télépilotes

La section **Télépilotes** de l'onglet **Équipe** garde les télépilotes de
l'équipe et leurs certificats, avec leurs dates de fin de validité, pour
renouveler un certificat ou un document avant qu'il n'expire. Chaque
télépilote est un petit fichier d'une [bibliothèque](settings.md) : dans
une bibliothèque d'équipe, tout le monde voit les certificats de
l'équipe.

!!! note "À titre indicatif"
    Les durées de validité et les vérifications ci-dessous sont des
    rappels : la réglementation évolue, et pour un vol en catégorie
    spécifique, c'est son autorisation d'exploitation qui dit quelle
    compétence il demande.

[![La section Télépilotes de l'onglet Équipe, avec les certificats à renouveler](img/screenshots/fr/team-pilots-panel.png)](img/screenshots/fr/team-pilots-panel.png)

## Un télépilote

**Nouveau télépilote…** ouvre le formulaire : le nom (tel qu'il est écrit
dans le [carnet de vol](flights.md)), les certificats et des notes. Chaque
certificat a son type, son numéro, sa date d'obtention et sa date de fin
de validité (dates à saisir, `JJ/MM/AAAA`, ou à choisir avec le bouton du
calendrier ; laissez vide ce que vous ne savez pas) :

| Type | Validité |
| --- | --- |
| Attestation OPEN A1/A3 | 5 ans : la fin est proposée depuis la date d'obtention |
| OPEN A2 (BAPD) | 5 ans ; couvre A2, et A1 et A3 par équivalence |
| CATS (scénarios standard) | 5 ans |
| Formation pratique STS-01, STS-02 | non précisée : l'attestation de formation pratique d'un centre déclaré à la DSAC, qui nomme le scénario ; un scénario standard l'exige en plus du CATS |
| CATT (ancien certificat national) | plus valable depuis le 1er janvier 2026 (sauf en Nouvelle-Calédonie), comme les formations pratiques S-1 à S-3 : gardé pour mémoire, il ne couvre rien |
| Formation pratique (autre), autre | inconnue ici : saisissez la fin de validité s'il y en a une |

La validité de 5 ans a été lue le 22 décembre 2026 dans la cartographie
des examens théoriques de la DGAC
([PDF](https://www.ecologie.gouv.fr/sites/default/files/documents/Cartographie_examens_theoriques_telepilotes_0.pdf)),
et les règles des scénarios standard dans le guide de la DSAC sur la
catégorie Spécifique, édition 2 version 1.1 du 9 mars 2026, § 2.2, 13 et
15.1 ([PDF](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf)).

Dans la liste, chaque télépilote montre ses certificats : ⚠ pour un
certificat qui expire dans les 60 jours, ✕ pour un certificat périmé.
**Modifier…** (ou un double-clic) et **Supprimer…** fonctionnent comme
pour les drones.

## Les documents des drones

La [fiche d'un drone](drones.md) a un tableau **Échéances** du même
type : assurance responsabilité civile, enregistrement AlphaTango (valable
5 ans : la fin est proposée depuis la date de l'enregistrement, guide de
la DSAC § 9.2), entretien, autre, avec leurs dates de fin de validité. Un
drone dont un document est à renouveler le signale dans l'inventaire.

## Ce qui expire

Au-dessus des sections de l'onglet Équipe, une ligne en orange liste
chaque certificat et document périmé ou qui expire dans les 60 jours,
avec la personne ou le drone concerné. Elle est masquée quand il n'y en a
aucun.

## Quand un vol est noté

Le formulaire d'un vol ([carnet de vol](flights.md)) propose les noms des
télépilotes, et prévient, sans empêcher d'enregistrer le vol :

- quand le télépilote n'a aucun certificat valide pour la catégorie du vol
  le jour du vol (OPEN A1/A3 ou A2 pour A1 et A3, A2 pour A2 ; pour STS,
  le CATS et la formation pratique du scénario du drone : STS-01 avec un
  drone C5, STS-02 avec un drone C6, l'une ou l'autre quand la classe ne
  dit rien ; rien n'est vérifié pour les PDRA et les autorisations, ni
  pour un drone C0 en A1, pour lequel la formation est seulement
  recommandée) ;
- quand le télépilote n'est pas dans la section Télépilotes ;
- quand un document du drone est périmé le jour du vol.
