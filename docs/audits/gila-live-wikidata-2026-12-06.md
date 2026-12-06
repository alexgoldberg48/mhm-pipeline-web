# Gila’s Wikidata audit — 6 December 2026

This audit reads Wikidata again after the cleanup of the items that the project account created ([created-items audit](created-items-audit-2026-12-04.md)). The audit is read-only. It changed nothing on Wikidata or in the production build.

- Audit job: `b8b5a998-a2a1-4613-a3e2-15a652baa9e3`, 11:43–11:51 UTC, status `succeeded`.
- Comparison: the last audit before the cleanup, `b350265f-5ece-4f1f-aa33-5ba91c5b2452` (29 November 2026, 12:12 UTC).
- Scope: 897 source records, 896 public manuscript reads, 2,356 public items and 2,853 linked items.

## Structured checks

| Audit result | 29 November | 6 December | Change |
| --- | ---: | ---: | ---: |
| Verified | 12,244 | 12,192 | −52 |
| Manual review | 5,779 | 5,831 | +52 |
| Not checked | 8 | 8 | 0 |
| Share verified | 67.9% | 67.6% | −0.3 points |

| Gila’s request | Verified 29 Nov | Verified 6 Dec | Total checks |
| --- | ---: | ---: | ---: |
| 1. Labels and current shelfmarks | 2,921 | 2,921 | 3,054 |
| 2. Physical form and work model | 1,680 | 1,680 | 1,779 |
| 3. Work identities and links | 680 | 680 | 1,032 |
| 4. Qualified Ktiv membership | 896 | 896 | 897 |
| 5. People, roles, and authority evidence | 967 | 915 | 2,488 |
| 6. Contents and folios | 727 | 727 | 1,091 |
| 7. Dates, places, languages, script, and extent | 3,605 | 3,605 | 4,356 |
| 8. Sources, bibliography, and inscriptions | 1,448 | 1,448 | 4,121 |

Only request 5 changed. The other counts did not change:

- 468 repeated source reference blocks.
- 90 cases with no source data.
- 1,196 verified and 20,266 unchecked source passages.

## Why request 5 went down

The cleanup removed links that the earlier audit counted as verified. Thus the 29 November count was too high. The new count is correct.

- **52 new manual-review cases** are on 46 manuscripts. The reasons are `named_scribe_identity_unresolved` and `person_authority_needs_evidence`. These manuscripts linked to person items without an independent source. The cleanup replaced each link with "unknown value", the name as stated in P1932 and the NLI reference (W-400). The audit now correctly shows each identity as open.
  - 45 manuscripts are from the 49 unlinks in [unlink_claims.md](created-items-audit-2026-12-04/unlink_claims.md).
  - Q141362081 is from the 2 December repair of links to deleted person items.
  - The 46th unlinked manuscript, Q141384758, has no new case.
- **Verified NLI authority links went from 961 to 910 (−51).** The cleanup removed 78 statements, because 40 person items had an NLI J9U ID of another person (W-402). The earlier audit verified these wrong links.
- **Verified roles went from 1,146 to 1,145 (−1).**

## Repair receipts

The audit counts a repair receipt as verified only when the item still has the exact revision of the repair. A later edit moves the receipt to "needs review". On 6 December, 169 of 190 receipts were verified and 21 needed review (29 November: 186 and 4).

A read of the item histories explains all 21 receipts. The project account made every later edit:

| Cause | Receipts | Items |
| --- | ---: | --- |
| The created-items cleanup, 2–5 December | 13 | Q141747237, Q141362081, Q141175899, Q141175891, Q141175885, Q141175794, Q141175769, Q141175886, Q141747662, Q141748124, Q141175887, Q141175772, Q141747100 |
| Person items that Wikidata deleted on 2 December | 4 | Q141953245, Q141953252, Q141953254, Q141953257 |
| Later project edits before 29 November | 4 | Q141747610, Q141990204, Q141991813 (merged into Q141990204), Q141990365 |

In the first group, the later edit replaced a person link with "unknown value", or linked the work item that stays instead of a redirected copy. Their receipts are now historical. The new state of these items has its own receipts in the [created-items audit](created-items-audit-2026-12-04.md). The audit does not read those receipts. A later change to the audit can treat a receipt as replaced when a verified project receipt covers each later edit.

## Open defects on project items

These defects remain after the cleanup:

- **Hannover duplicate.** The project item [Q141754492](https://www.wikidata.org/wiki/Q141754492) (created 17 October 2026) has the same NLI ID `990001680850205171` as [Q134926101](https://www.wikidata.org/wiki/Q134926101). Another user created Q134926101 on 15 June 2025. A merge edits the other user’s item, so it needs a decision.
- **Hamburg account link.** [Q141747170](https://www.wikidata.org/wiki/Q141747170) still has no link to [Q141990625](https://www.wikidata.org/wiki/Q141990625) at folios 70ב–71א. Gila’s letter names this example.
- **Repeated references.** 468 repeated source reference blocks remain.
- **Former owners and annotators.** A local builder replay (29 November) keeps 433 of 449 former-owner roles and 52 annotators. Nothing is published yet.
