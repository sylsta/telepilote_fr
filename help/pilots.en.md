# Remote pilots

The **Pilots** section of the **Team** tab keeps the remote pilots of
the team and their certificates, with their ends of validity, so that a
certificate or a paper is renewed before it expires. Each pilot is a small
file of a [library](settings.md): in a team library, everyone sees the
certificates of the team.

!!! note "Indicative"
    The validities and the checks below are reminders: the regulations
    change, and for a flight in the specific category it is its
    operational authorisation that says which competence it needs.

[![The Pilots section of the Team tab, with the certificates to renew](img/screenshots/en/team-pilots-panel.png)](img/screenshots/en/team-pilots-panel.png)

## A pilot

**New pilot…** opens the form: the name (as it is written in the
[flight log](flights.md)), the certificates, and notes. Each certificate
has its kind, its number, the day it was obtained and its end of validity
(dates typed as `YYYY-MM-DD`, or chosen with the calendar button; leave empty
what you do not know):

| Kind | Validity |
| --- | --- |
| OPEN A1/A3 certificate | 5 years: the end is proposed from the day obtained |
| OPEN A2 (BAPD) | 5 years; covers A2, and A1 and A3 by equivalence |
| CATS (standard scenarios) | 5 years |
| Practical training STS-01, STS-02 | none given: the certificate of practical training of a training centre declared to the DSAC, which names the scenario; a standard scenario needs it besides the CATS |
| CATT (former national certificate) | no longer valid since 1 January 2026 (New Caledonia apart), like the practical trainings S-1 to S-3: kept for the record, it covers nothing |
| Practical training (other), other | not known here: type the end of validity if there is one |

The validity of 5 years was read on 22 December 2026 in the map of the
theoretical exams of the DGAC
([PDF](https://www.ecologie.gouv.fr/sites/default/files/documents/Cartographie_examens_theoriques_telepilotes_0.pdf)),
and the rules of the standard scenarios in the DSAC guide of the specific
category, edition 2 version 1.1 of 9 March 2026, § 2.2, 13 and 15.1
([PDF](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf)).

In the list, each pilot shows their certificates: ⚠ for one ending within
60 days, ✕ for one out of date. **Edit…** (or a double click) and
**Delete…** work as for the drones.

## The papers of the drones

The [drone card](drones.md) has a **Deadlines** table of the same kind:
liability insurance, AlphaTango registration (valid 5 years: the end is
proposed from the day of the registration, DSAC guide § 9.2), maintenance,
other, with their ends of validity. A drone with a paper to renew shows
it in the inventory.

## What expires

Above the sections of the Team tab, a line in orange lists every
certificate and paper out of date or ending within 60 days, with whom or
what it concerns. It is hidden when there is none.

## When a flight is logged

The form of a flight ([flight log](flights.md)) offers the names of the
pilots, and warns, without preventing the flight from being saved:

- when the pilot holds no valid certificate for the category of the
  flight on its day (OPEN A1/A3 or A2 for A1 and A3, A2 for A2; for STS,
  the CATS and the practical training of the scenario of the drone:
  STS-01 with a C5 drone, STS-02 with a C6 drone, either one when the
  class says nothing; nothing is checked for PDRA and authorisations, nor
  for a C0 drone in A1, for which the training is only recommended);
- when the pilot is not in the Pilots section;
- when a paper of the drone is out of date on the day of the flight.
