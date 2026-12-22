# Remote pilots

The **Pilots** section of the **Drones** tab keeps the remote pilots of
the team and their certificates, with their ends of validity, so that a
certificate or a paper is renewed before it expires. Each pilot is a small
file of a [library](settings.md): in a team library, everyone sees the
certificates of the team.

!!! note "Indicative"
    The validities and the checks below are reminders: the regulations
    change, and for a flight in the specific category it is its
    operational authorisation that says which competence it needs.

## A pilot

**New pilot…** opens the form: the name (as it is written in the
[flight log](flights.md)), the certificates, and notes. Each certificate
has its kind, its number, the day it was obtained and its end of validity
(dates as `YYYY-MM-DD`; leave empty what you do not know):

| Kind | Validity |
| --- | --- |
| OPEN A1/A3 certificate | 5 years: the end is proposed from the day obtained |
| OPEN A2 (BAPD) | 5 years; covers A2, and A1 and A3 by equivalence |
| CATS (standard scenarios) | 5 years |
| CATT (former national certificate), practical training, other | not known here: type the end of validity if there is one |

The validity of 5 years was read on 22 December 2026 in the map of the
theoretical exams of the DGAC
([PDF](https://www.ecologie.gouv.fr/sites/default/files/documents/Cartographie_examens_theoriques_telepilotes_0.pdf)).

In the list, each pilot shows their certificates: ⚠ for one ending within
60 days, ✕ for one out of date. **Edit…** (or a double click) and
**Delete…** work as for the drones.

## The papers of the drones

The [drone card](drones.md) has a **Deadlines** table of the same kind:
liability insurance, AlphaTango registration, maintenance, other, with
their ends of validity. A drone with a paper to renew shows it in the
inventory.

## What expires

Above the sections of the Drones tab, a line in orange lists every
certificate and paper out of date or ending within 60 days, with whom or
what it concerns. It is hidden when there is none.

## When a flight is logged

The form of a flight ([flight log](flights.md)) offers the names of the
pilots, and warns, without preventing the flight from being saved:

- when the pilot holds no valid certificate for the category of the
  flight on its day (OPEN A1/A3 or A2 for A1 and A3, A2 for A2, CATS for
  STS; nothing is checked for PDRA and authorisations, nor for a C0 drone
  in A1, for which the training is only recommended);
- when the pilot is not in the Pilots section;
- when a paper of the drone is out of date on the day of the flight.
