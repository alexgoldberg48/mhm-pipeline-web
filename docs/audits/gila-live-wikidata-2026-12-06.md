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

## Work links and work authors (read-only check, 6 December)

This check reads the canonical build, the production ledger and live Wikidata. It changed nothing.

### The Hamburg link

The current builder gives Q141747170 a P1574 link to the Hamburg account with `P958 = 70ב-71א`. The link is not on Wikidata because the ledger key format changed:

- The ledger maps the work items from 3–4 November 2026 with the old key `work:<title>`.
- The current builder names the same works `work:<title>:source:<record>`.
- Thus the build cannot resolve the target to [Q141990625](https://www.wikidata.org/wiki/Q141990625) and keeps a `__LOCAL:` value.

The same cause affects the corpus:

| Manuscript work links with only the old ledger key | Links |
| --- | ---: |
| Total, on 70 manuscripts | 138 |
| Live work has the same title with a reference to the same record | 123 |
| No title and source match | 8 |
| The old key maps to more than one QID | 7 |
| Link already on the live manuscript | 120 |
| Link missing on the live manuscript (one on each of 18 manuscripts) | 18 |

The 18 missing links (manuscript → work): Q141748075 → Q141991870, Q141747199 → Q141755137, Q141747100 → Q141755336, Q141175778 → Q141990229, Q141746974 → Q141990682, Q141747170 → Q141990625, Q141748413 → Q141755361, Q141748150 → Q141755334, Q141747238 → Q141990960, Q141746927 → Q141992139, Q141747237 → Q141990827, Q141746860 → Q141990718, Q141746929 → Q141990632, Q141746930 → Q141990617, Q141746953 → Q141990258, Q141175902 → Q141990832, Q141747811 → Q141755188, Q141747222 → Q141990232.

Some of these targets are not works. The project account created them from descriptive phrases in MARC 500 notes, for example a year (`שנת הת"ו`), person names (`מהרב פנציירי`, `בער זצ"ל בעל מתנות כהונה`) and a description of a colophon. The current builder still accepts such phrases as work candidates. Do not add a link to such an item. A read-only check of all work items that the account created comes first.

### Duplicate link

Q141747170 has two P1574 statements to [Q142031614](https://www.wikidata.org/wiki/Q142031614). The build has one statement, with `P1480 = Q18122778`. The statement `Q141747170$78E8C0DF-4B95-496B-9285-AA3E384FCF0E` has no P1480 and is the copy.

### Author strings on work items

55 live work items on 32 manuscripts have a P2093 author string that the current build does not give. Neither the build nor Wikidata has P50 on these items. On the Hizzuk Emunah components Q141990625, Q141990649 and Q141990798, the string `יצחק בן אברהם` is the author of the main work. The old record-author fallback put it on the parts (W-300 removed that fallback). The other 52 items need a review, because a main work can have a correct record author.

## Work items that the project account created (read-only check, 6 December)

The check read the 2,651 standalone items from the [created-items list](created-items-audit-2026-12-04/created_qids_standalone.txt) on Wikidata. 1,448 are work items. It counted the backlinks of each work item, found its source manuscript through the production ledger, and compared the live state with the current canonical build. The full list is in [work_orphans.csv](gila-live-wikidata-2026-12-06/work_orphans.csv).

**575 of the 1,448 work items (40%) have no backlink.** No item links to them. None has a sitelink.

| Orphan work items | Items | Meaning |
| --- | ---: | --- |
| The current builder no longer links the work from its manuscript | 278 | The builder dropped these works. |
| The source manuscript is not in the current build | 38 | The builder dropped these works. |
| The current builder links the work from a manuscript of the project account | 231 | The link is missing on Wikidata (on 161 manuscripts). |
| The current builder links the work from a manuscript of another account | 24 | The creator-only rule blocks the link (W-324). |
| **Total** | **575** | |

### Works that the builder dropped (316)

- 301 of the 316 have only P31, P1476 and the exact-match link P2888 to the project Wikibase. The first upload created them on 16–17 October 2026.
- The group includes **all 100 work items with the title `תכלאל`**. The original labels had the record number, for example `תכלאל (MS 990000403660205171)`. The current builder gives the Tiklal manuscripts no `תכלאל` work.
- Other repeated titles: `דרשות` (7), `תורה` (6), `עברונות` (6).
- Five items have P50. Seven have the same title as a work that their manuscript links.

These items have the same profile as the 154 persons in the deletion request: no external identifier, no sitelink and no backlink.

### Missing links (231)

The second upload pass did not write these links. For example, Q141746834 has no P1574 edit in its history. The 18 links with only the old ledger key (see above) are part of this group.

Six of the target items are not works: Q141755188 (`מהרב פנציירי`), Q141755336 (a person name), Q141755361 (`שנת הת"ו`), Q141990229 (a description of a colophon), Q141990232 (`בער זצ"ל בעל מתנות כהונה`) and Q141990827 (`והחכם ר' יהודה אחי יצ"ו פי`). The current builder still produces these candidates. Do not add a link to them.

### Builder check of the titles

The builder test `assess_work_candidate` (MARC 500 path) rejects only 16 of the 1,448 live titles: 14 Latin-script titles without an authority, one person name and one title that is too short. The test does not detect the six non-works above.

## Ledger alignment of the old work keys (applied 6 December)

`scripts/align_legacy_work_ledger.py` adds the source-scoped key `work:<title>:source:<record>` to a work that has only the old key `work:<title>:author:<author>`. It checks the live title, the record reference and the creator first. It changes only the project ledger, not Wikidata.

- Plan: 164 ready, 9 held, 13 without an old key ([ledger_plan.json](gila-live-wikidata-2026-12-06/ledger_plan.json)).
- Held: two old keys point to items that other accounts created (Q40157677, Q131447887). Q141990832 is a redirect. Six have a different title or record reference.
- Apply: the dyno made the plan again and applied it only because the checksum of the 164 (key, QID) pairs was equal to the approved plan. 164 of 164 rows were recorded ([ledger_receipts.json](gila-live-wikidata-2026-12-06/ledger_receipts.json)).
- Verification: a new plan has 0 ready rows. The build now resolves the Hamburg work to Q141990625.

Only 18 of the 164 works were orphans. The other works are already linked on Wikidata. With the new key, a later upload finds them and does not create them again. The other missing links already had the new key; the second upload pass did not write them.

## Second ledger alignment and the link plan (6 December)

The first link plan found only 29 links, because 269 build links still did not resolve. The ledger had the old key `work:<title>:author:<author>` for works that the current builder names `work:<title>` without an author (W-300). The alignment script now also covers these works. For them, the live title reference must cite only records of the build work.

- Plan: 215 ready, 21 held, 59 without an old key ([ledger_plan_2.json](gila-live-wikidata-2026-12-06/ledger_plan_2.json)).
- Apply with the same checksum check: 215 of 215 rows recorded ([ledger_receipts_2.json](gila-live-wikidata-2026-12-06/ledger_receipts_2.json)). A new plan has 0 ready rows.

`scripts/plan_missing_work_links.py` then compared the build with live Wikidata ([link_plan.md](gila-live-wikidata-2026-12-06/link_plan.md)):

| Result | Count |
| --- | ---: |
| Links to add | 263 on 171 manuscripts |
| Links held | 16 |
| Build links without one QID (not in scope) | 81 |

The held links: 2 manuscripts of other accounts, 7 non-works (W-408, W-264), 4 Latin titles without an authority, 3 redirects and 4 occurrence conflicts.

The plan includes the Hamburg link (Q141747170 → Q141990625, `P958 = 70ב-71א`). It also links Q141990856 `כרוניקה על גזירות תתנ"ו (קצור)` (MARC 740) from the same manuscript. The review of 11 November says that this chronicle and the passage at 72א–72ב (Q141991992) can be the same text, so this link needs a decision.

## First link: Hamburg (6 December, 14:37 UTC)

`scripts/add_missing_work_links.py --qid Q141747170 --target Q141990625` added one claim. Receipt: `verified`, [revision 2578597709](https://www.wikidata.org/w/index.php?title=Q141747170&diff=2578597709&oldid=2573622257) by Alexander Goldberg IL.

An independent read of both revisions through the public API shows:

- Only P1574 changed: 8 claims before, 9 after. The 8 earlier claims are unchanged.
- The new claim `Q141747170$0207208C-9E81-4BD6-9181-C7F17803FEAF` links Q141990625 with P1932 (the source text with `[...]`), `P958 = 70ב-71א`, `P1480 = Q18122778` and the NLI reference (P248, P3959, P854, P813).

The chronicle link Q141990856 on the same manuscript was not added. It waits for a comparison with Q141991992.

## First batch of links: 10 manuscripts (6 December)

Before the run, a check of the plan found links that must not be added:

- Five links to works with `(מוזכר)` ("mentioned"): Q141175745 → Q141990767 and Q141990764, Q141746968 → Q141990711, Q141747615 → Q141990637 and Q141992142. The catalogue says only that the manuscript mentions these works, so P1574 ("exemplar of") is wrong. The builder still produces these links; it needs a fix.
- Q141175783 → Q141990795 `הערות בהלכה בערבית`: a description of the content, not a title.

Links to works with `(לקוטים)` or `(קטע)` stay in the plan, because the manuscript contains a part of the work.

The batch had 15 links on 10 manuscripts (Q141175735, Q141175738, Q141175743, Q141175769, Q141175776, Q141175783, Q141175785, Q141175790, Q141175798, Q141175804). All 10 receipts are `verified` ([link_receipts_batch1.jsonl](gila-live-wikidata-2026-12-06/link_receipts_batch1.jsonl)). An independent read of each revision pair shows the project account as editor, the planned parent revision, a change only in P1574, the earlier P1574 claims unchanged and exactly the planned new links.

## Second batch of links: 157 manuscripts (6 December, 14:45–15:06 UTC)

The batch had 240 links on 157 manuscripts: the rest of the plan without the six held links and without the chronicle link Q141990856. It ran in four chunks of up to 40 manuscripts. Each chunk ran only after all receipts of the earlier chunk were `verified`.

- Chunks 1–3 (120 manuscripts): 120 executor receipts `verified`.
- Chunk 4 (37 manuscripts): the dyno finished at 15:06 UTC, but the local `heroku run` client hung, so the executor receipts did not arrive. The receipts for chunk 4 are reconstructed from Wikidata and marked `found_on_wiki`: each manuscript has exactly one new revision by the project account with the link summary, on top of the planned revision.
- An independent read of each revision pair for all 157 manuscripts shows the project account as editor, the planned parent revision, a change only in P1574, the earlier P1574 claims unchanged and exactly the planned new links: 157 of 157.

Receipts: [link_receipts_batch2.jsonl](gila-live-wikidata-2026-12-06/link_receipts_batch2.jsonl).

In total, 256 links on 168 manuscripts are now on Wikidata: Hamburg, 15 in the first batch and 240 in the second batch. Seven planned links wait: five `(מוזכר)` links, one description and the chronicle link.

## Removal of wrong work links: the first two items (7 December)

Rule W-409 rejects mentioned works as P1574 links. A Query Service search found nine such links on project manuscripts. `scripts/plan_work_link_removals.py` planned their removal and the removal of the duplicate link on Q141747170 ([link_removal_plan.json](gila-live-wikidata-2026-12-06/link_removal_plan.json)). All ten manuscripts are items that the project account created.

The first two runs were rejected before the edit applied, because Wikidata reported maxlag: the Query Service server `wdqs1011` was 818–859 seconds behind. A POST request shows this lag; a GET request shows only the database lag. On the user's decision, the third run used a one-time maxlag of 1000 for these two edits only. The code and Rule W-353 (maxlag 50) did not change.

- Q141175801: the link to Q205388 (`זהר (מוזכר)`) was removed, [revision 2578793896](https://www.wikidata.org/w/index.php?title=Q141175801&diff=2578793896&oldid=2574420994).
- Q141747170: the duplicate link `$78E8C0DF…` to Q142031614 was removed, [revision 2578793901](https://www.wikidata.org/w/index.php?title=Q141747170&diff=2578793901&oldid=2578597709). The link with P1480 and P1932 stays.

Both receipts are `verified` ([link_removal_receipts_1.jsonl](gila-live-wikidata-2026-12-06/link_removal_receipts_1.jsonl)). An independent read shows the project account as editor, the planned parent revision, exactly the planned claim gone and every other claim unchanged.

## Removal of wrong work links: the other eight items (7 December)

On the user's decision, the other eight removals also used the one-time maxlag of 1000, because the Query Service lag stayed above 850 seconds. The removed links: Q141747158 → Q131068, Q141747352 → Q141990839, Q141747237 → Q141991644, Q141175900 → Q141991843, Q141748098 → Q141991843, Q141747257 → Q141755104, Q141362082 → Q141755060 and Q141175745 → Q141755217.

All eight receipts are `verified` ([link_removal_receipts_2.jsonl](gila-live-wikidata-2026-12-06/link_removal_receipts_2.jsonl)). An independent read of each revision pair shows the project account as editor, the planned parent revision, exactly the planned claim gone and every other claim unchanged: 8 of 8.

A Query Service search directly after the edits still showed the nine links, because the Query Service was about 14 minutes behind. The Action API is the source for the result. Repeat the search after the lag ends.

Some target works now have no backlink, for example Q141755217 (`בור סיד`). They go to the list for the second deletion request (works).

## Deploy and Gila audit after the link work (7 December)

- Deploy: Heroku `8b8f842a..8d35c47a` (release v938) and the Modal app `mhm-jobs` (W-243). The full backend unit suite passed (4,341 passed, 1 skipped). Docs: `blocks/wikidata-studio/rules.md`, `key-files.md`, `tests.md`.
- Canonical Studio build `b71510db` (approved records, forced rebuild, `source-aware-works-v46`, `hmo-wikidata-v51`): 2,342 items. The build before had 2,360 items. W-408 and W-409 drop the non-works and the mentioned works.
- Audit `08d8e6a7`, compared with `b8b5a998` of 6 December:

| Gila’s request | Verified 6 Dec | Verified 7 Dec | Manual review 6 Dec | Manual review 7 Dec |
| --- | ---: | ---: | ---: | ---: |
| 3. Work identities and links | 680 | **708** | 352 | **317** |
| 5. People, roles, and authority evidence | 915 | 891 | 1,573 | 1,597 |
| 6. Contents and folios | 727 | **755** | 364 | 358 |
| 8. Sources, bibliography, and inscriptions | 1,448 | 1,453 | 2,673 | 2,668 |
| **All requests** | **12,192** | **12,201** | **5,831** | **5,837** |

Requests 1, 2, 4 and 7 did not change in verified checks. The case comparison shows:

- 28 cases `public_target_requires_resolution` (requests 3 and 6) are closed by the new links.
- 5 cases `reviewed_work_scope_changed` (request 8) are closed.
- 12 new cases `mentioned_work_not_contained` (request 6): the builder now reports each 740 mentioned work as a review case instead of a link (W-409).
- 24 new cases in request 5 (`person_authority_needs_evidence`, `person_role_needs_evidence`). Verified NLI authority links went from 910 to 886. 13 of these manuscripts had no edit on 6 or 7 December, so the edits are not the cause.
  - A second audit (`e1baac7d`, 11:58 UTC) gave the same counts, so a failed NLI read is not the cause.
  - The audit of 6 December used the Studio build of 30 November (`fb0eeb3a`). The audits of 7 December use the fresh build `b71510db`. The MARC source fingerprint is the same (`74d991a1…`).
  - The new cases are former owners (MARC 700), for example Q141746853 → Q20609177. The live claims did not change.
  - ~~Thus the cause is the builder and approval changes of 2 December.~~ This conclusion was wrong. See the next section.

## Request 5: the real cause of the 24 cases (7 December)

The 24 cases are 17 former owners, 6 authors (MARC 100) and 1 commentator (`מעיר`). The person proof code did not change after 2 December, so the stricter person rules (W-403, W-405, the 15 unapproved rows) are not the cause.

- The live claims cite the NLI BIBFRAME record of the manuscript, for example `…/bf/entity/instance/990000464670205171`. The audit reads it to get the NLI authority ID of the exact MARC field.
- NLI changed the BIBFRAME record. The Work node now has its own number (`…/bf/works/9019491349731656825`), not the record number. The Instance still has the record number.
- `parse_frame` required `/bf/works/<record>`, so it returned nothing for all 24 records. The audit then had no proof.
- A failed read is not saved in the authority cache, so the second audit read the same empty result. The note above that "a failed NLI read is not the cause" was also wrong: the read succeeded, but the parse failed.

Fix: `parse_frame` keeps the old match. Else the exact Instance must name one Work with `bf:instanceOf`, and that Work must name the Instance with `bf:hasInstance`. With the fix, all 24 live records give one authority ID for each person field, for example Q141746853 700:2 → 987007304962305171, the P8189 of Q20609177. The fix makes no Wikidata edits.

Audit `4fc08f9d` (commit `9d36bbe8`, 7 December) after the fix:

| Count | `e1baac7d` | `4fc08f9d` |
| --- | ---: | ---: |
| Verified claims | 12,201 | 12,223 |
| Request 5 verified / manual review | 891 / 1,597 | 913 / 1,575 |
| Verified NLI authority links | 886 | 908 |

- 22 cases changed to verified. No other count changed. 16 not-checked passage cases on Q141747953 have new case IDs, but their count is the same.
- 2 cases stay open: Q141747466 and Q141362080, author `חנין, יהודה בן יעקב` (MARC 100). Their cause is different:
  - The MARC title `מנחת יהודה` differs from the item title of Q141175558, so the audit uses the reviewed work title. That fallback required that Q141175558 is the only live P1574 link. Before 6 December this was true (the old link to Q133459046 has deprecated rank).
  - Link batch 2 of 6 December added correct catalogue works with other titles (`שמן`, `קטרת`; `אצילות הודך על מיחדך`). After that, the guard failed, although the author claim did not change.
  - Fix (`cb68c647`): no other linked work can have the source title or the item title. Other works can stay on the manuscript.

Audit `409a6d50` (commit `cb68c647`): verified claims 12,224, request 5 914 / 1,574, verified NLI authority links 909. The 2 Hanin cases are verified. One new case appeared: Q141747654 (`מנחם עזריה`, MARC 100). This manuscript has two live links to the same work Q141754946, which differ only in the P1932 name (`מאמר שבתות ה` and `מאמר שבתות ה'`). The first fix required exactly one link, which was too strict. The correction: each link to the reviewed work must be source-bound, as in the old guard. Two links to the same work are not ambiguous. The double link itself is a separate cleanup item.

Audit `0d9e50ce` (commit `95f59416`, 7 December 18:24 UTC): Q141747654 is verified again. Request 5 has the same counts as on 6 December:

| Count | `b8b5a998` (6 Dec) | `e1baac7d` | `0d9e50ce` |
| --- | ---: | ---: | ---: |
| Verified claims (all requests) | 12,192 | 12,201 | 12,225 |
| Request 5 verified / manual review | 915 / 1,573 | 891 / 1,597 | 915 / 1,573 |
| Person roles verified | 1,145 | 1,143 | 1,145 |
| Verified NLI authority links | 910 | 886 | 910 |

Open: verified repair receipts went from 129 (`4fc08f9d`) to 123 (`409a6d50`), and request 9 not-checked passages went from 20,328 to 20,334. The code changes of this section do not touch receipts or passages. Check which 6 receipts changed.
- Repair receipts: 129 verified (6 December: 169). The new links changed manuscripts that have older Gila receipts, so those receipts are now historical.
- The 468 repeated reference blocks did not change.

## Second deletion request: work items (draft, 7 December)

A fresh check of all candidates on Wikidata (backlinks, sitelinks, external identifiers, P50, creator and other editors) found 320 work items that pass every check ([works_deletion_check.csv](gila-live-wikidata-2026-12-06/works_deletion_check.csv), [works_deletion_request.json](gila-live-wikidata-2026-12-06/works_deletion_request.json)):

| Group | Items |
| --- | ---: |
| No manuscript links the work, and the current builder does not link it (includes all 100 `תכלאל`) | 307 |
| The manuscript belongs to another account, so the link is blocked (W-324) | 6 |
| Not a work (W-408) | 5 |
| Only mentioned (W-409) | 2 |
| **Total** | **320** |

Kept out of the request:

- 17 works that the current builder links from project manuscripts. They were not in the link plan. Check why, then link them.
- 244 candidates for review: 231 now have a backlink, 11 have the same title as a linked work (redirect candidates), 7 have P50, and 3 have an external ID or edits by other accounts. Q141754502 is a work item with a manuscript designation label.

The draft text is [works_deletion_request.wiki](gila-live-wikidata-2026-12-06/works_deletion_request.wiki). It needs the same outside review as the persons request before anyone posts it. Post it after the persons request.

### Update: the 17 kept works (7 December)

The current build of their manuscripts was checked again:

- 11 works: the build links other works from their manuscripts, not these items. The orphan check of 6 December had matched them too loosely. They are added to the request as works that no manuscript links.
- 2 works (Q141990637, Q141992142) are mentioned works (W-409). They are added to the request.
- 2 Latin-script titles (Q141990266 `Dialogos Burlescos`, Q141990267 `Entretenimentes Gustosos`) are link candidates on Q141747776. The link plan held them with the MARC 500 title check.
- Decisions: Q141991240 `Index` (probably an index, not a work) and the chronicle Q141990856.

The request now has **333 work items**: 318 that no manuscript links, 6 of manuscripts of other accounts, 5 not works and 4 only mentioned.

## Handoff: open steps (7 December)

State: all Wikidata writes of 6–7 December are verified and recorded above. Heroku and Modal `mhm-jobs` run commit `95f59416` (W-408, W-409, the BIBFRAME and reviewed-title fixes). Later commits are documentation only. Nothing is pushed to GitHub.

Waiting for the user or the reviewer:

1. The persons deletion request (154 items, [created-items audit](created-items-audit-2026-12-04/deletion_request.wiki)): posted? Then check the post and record it.
2. The works deletion request (333 items, [works_deletion_request.wiki](gila-live-wikidata-2026-12-06/works_deletion_request.wiki)): outside review, then post after the persons request.
3. Decisions: the Hannover duplicate (Q141754492 and Q134926101); the chronicle Q141990856 (compare with Q141991992); `Index` Q141991240 (work or index?); the two Latin-script titles Q141990266 and Q141990267 on Q141747776 (link or hold).

Work, each with a plan and one item first:

4. ~~Request 5: check the 24 former owners.~~ Done: the cause is the NLI BIBFRAME format change and the reviewed-title guard, see "Request 5: the real cause". Fixed and deployed (`95f59416`); audit `0d9e50ce` has the counts of 6 December. New small items: the double P1574 link on Q141747654, and the 6 repair receipts that changed between `4fc08f9d` and `409a6d50`.
5. ~~The 468 repeated reference blocks.~~ Done: all 468 are on items of other accounts (audit `e92b3747`). The 19 project items outside the Gila audit are repaired (288 blocks, 8 December).
6. ~~Wrong author strings.~~ Done: 8 strings are removed (3 on 8 December, 5 on 9 December). The other 264 component strings stay (user decision, 9 December), see "Step 6" and "Removals of 9 December".
7. ~~Small checks.~~ No `(מוזכר)` link remains; the 9 duplicate links and the copy on Q141747654 are removed (9 December). The 80 build links to works without a QID are planned and partly done (10 December), see "Step D".
8. At the end: audit status for project decisions (about 1,900 checks), the reply to Gila, and a GitHub push when the user asks.

Tools: `scripts/plan_missing_work_links.py` + `scripts/add_missing_work_links.py` (links), `scripts/plan_work_link_removals.py` + `scripts/remove_wrong_authority_ids.py` (removals), `scripts/align_legacy_work_ledger.py` (ledger). On Heroku, copy a changed script to the one-off dyno, or deploy first. The Query Service lag counts for edits; a POST read with `maxlag=0` shows it.

## Step 5: the repeated references (8 December)

All 468 repeated reference blocks of the audit are on items of other accounts. Audit `e92b3747` (commit `a382e536`) checked the first creator of each item:

| Group | Items | Blocks |
| --- | ---: | ---: |
| Project items | 0 | 0 |
| Items of other accounts | 25 | 468 |
| Creator unknown | 0 | 0 |

The 18 items of the remaining reference queue (16 by Lapon-Kandelshein Essi, plus Q193196 and Q299200) hold 459 of the blocks. The other 9 blocks are on 7 more items of other accounts. W-324 forbids these edits. All other counts of `e92b3747` are the same as in `0d9e50ce`.

A scan of all 2,507 project ledger items (read-only) found 22 more project items with repeated blocks outside the Gila audit: 14 works, 5 manuscripts (230 blocks, Q141175884 alone 119) and 3 persons (7 blocks). Their sources are in the June test runs (`48ba6c13`), not in the Gila run `47e03437`. The repeats are the same NLI citation with other retrieval dates, and some exact copies.

- Preview of `scripts/run_gila_reference_queue.py` with run `48ba6c13` and build `431e497a`: all 19 items that cite an NLI record are `ready`. The 3 persons cite no NLI record; this tool does not cover them.
- The edit waits for the Query Service lag: on 8 December the lag was 1,020 seconds, and the queue uses maxlag 5.
- The audit now splits the count by the first creator (`reference_blocks_by_creator`). The admin page shows the project count and the count that the project cannot edit.

### Reference repairs on project items outside the Gila audit (8 December)

`scripts/run_gila_reference_queue.py` (W-323) with run `48ba6c13` and build `431e497a` removed 288 repeated reference blocks from 19 project items: 14 works and 5 manuscript items (Q141175800, Q141175806, Q141175884, Q141175898, Q141175906). Each kept citation has its latest retrieval date.

- One item first (Q141175538), then 18 items. All 19 items were created by Alexander Goldberg IL (user ID 6935067); the queue checks the creator again before each edit.
- The Query Service lag was 200–1,040 seconds. The user approved one-time maxlag overrides: 150, and then 1000 for the last 11 items. The code and the defaults (5 for the queue, 50 for Studio writes) did not change. A waiting queue was stopped only while it could not send an edit, and its next item had no new revision.
- An independent check of both revisions of each item: the editor is the project account, the parent is the planned revision, only references changed, each new reference is one of the old references, no citation is lost, and the kept block has the latest date.
- Receipts: [reference_receipts_2026-12-08.json](gila-live-wikidata-2026-12-06/reference_receipts_2026-12-08.json).
- Not covered: 3 person items (Q141175654, Q141175721, Q141175734, 7 blocks). Their references cite no NLI record.

## Step 6: author strings (P2093) on work items (8 December)

A read-only comparison of all 1,353 build works with QIDs against live Wikidata and the MARC person fields of the 897 records found 435 live P2093 claims that the current build does not give. The plan is [author_strings_plan.csv](gila-live-wikidata-2026-12-06/author_strings_plan.csv).

| Class | Rows | Action |
| --- | ---: | --- |
| Record author (MARC 100) on a component work (500/505/740) | 272 (170 manuscripts) | Decision needed (see below) |
| In a deletion request | 118 | None |
| Form only (a final comma in the build) | 25 | None |
| Record author on the main work, no build author | 7 | Keep; check the builder |
| Manual review | 11 | Review |
| Name-title proof in MARC (700 `$t`) | 1 | Keep |
| Item of another account | 1 | None (W-324) |

The 3 certain cases are removed (the parts of `חזוק אמונה` on Q141747170, from the old record-author fallback, W-300): Q141990625 (2564473298 → 2579380947), Q141990649 (2564473569 → 2579381125) and Q141990798 (2564474774 → 2579381159). The executor `scripts/remove_wrong_authority_ids.py` used maxlag 1000 (one-time override). An independent check of both revisions found only the planned P2093 claim removed. Receipts: [author_removal_receipts_2026-12-08.json](gila-live-wikidata-2026-12-06/author_removal_receipts_2026-12-08.json); plan: [author_removal_plan_3.json](gila-live-wikidata-2026-12-06/author_removal_plan_3.json).

Open decision: the other 269 component strings. The cited NLI record does not name the author of the part, but many strings are probably true (for example Chaim Vital on the parts of his `פרי עץ חיים`). Review a sample first.

## Read-only checks (9 December)

**Deletion requests.** The persons request was posted and processed: on 7 December at 15:32 UTC the administrator Lymantria deleted all 154 items ("RfD: Author request"). All 333 items of the works request are still live.

**The 6 repair receipts.** The audit counts a receipt only while the live item is at the receipt revision. Of 190 receipts, 123 are current. 56 items have later edits, all by the project account (the person-link replacements of 2 and 5 December, the link batches of 6 December and the removals of 7 December). 11 items are deleted: 4 by Epìdosis on 2 December (notability) and 6 of the persons request on 7 December. The deletion on 7 December explains the drop from 129 to 123 between audits `4fc08f9d` and `409a6d50`.

**Component author strings: a sample.** Of the 269 remaining strings, a spread sample of 20 and a title check show that most are parts of the record author's own work (for example the parts of Lonzano's `שתי ידות` or Vital's `פרי עץ חיים`). The title names another author in 5 rows, so these 5 are wrong: Q141385079 (`חברו … כמה"ר אברהם`), Q141748753 (`מפי רבני מנטובה`), Q141754930 and Q141755268 (`תלמידי דוד כרמי`), and Q141991823 (`אשר קבל הרמ"ע מפאנו מהר"ר ישראל סרוק`).

**Work links on the 897 manuscripts.** No link to a mentioned work (`(מוזכר)`, `(נזכר)`) remains. 9 duplicate links remain on 7 manuscripts: a second claim to the same work with a subset of the qualifiers. The plan [link_removal_plan_3.json](gila-live-wikidata-2026-12-06/link_removal_plan_3.json) removes the claim with fewer qualifiers; all 7 manuscripts pass the creator check. 26 more pairs link the same work twice with different qualifiers (mostly distinct folios, W-305); they stay. Q141747654 links Q141754946 twice with different P1932 names; the build gives `מאמר שבתות ה'`, so `Q141747654$F4453E7E…` (`מאמר שבתות ה`) is the copy.

**Build links without a QID.** 80 build links on 63 manuscripts point to build works without a Wikidata item (37 main works, 43 parts). Many of these works probably exist on Wikidata already, so a reconcile step must come before any CREATE (W-406).

**Audit `93e8b4b7` (9 December).** All counts are the same as in `e92b3747`: 12,225 verified claims, request 5 915 / 1,573, 123 current receipts, and 468 repeated reference blocks, all on items of other accounts. The 3 removed author strings were on component works, and the audit has no case for a component P2093, so the counts did not change.

## Removals of 9 December (maxlag 1000)

The user approved proposals A, B and C, with a one-time maxlag of 1000 (the `remove150.py` wrapper; the code default stays 50). Before each run, a fresh read confirmed the planned revision, the planned claim and value, and the first creator (UID 6935067) of each item. The executor was `scripts/remove_wrong_authority_ids.py`, one item first and then the rest. An independent check compared the planned revision and the new revision of each item: the new revision is the direct child, the editor is Alexander Goldberg IL, and only the planned claims are gone. Labels, descriptions, aliases and the other claims did not change.

**A. 5 component author strings (P2093).** The title of the part names another author, so the record author is wrong. Q141991823 (2564504048 → 2579973385, first item), Q141385079 (2564437425 → 2579973719), Q141748753 (2574537242 → 2579973729), Q141754930 (2572074101 → 2579973751) and Q141755268 (2572079992 → 2579973763). Q141385079 is also in the draft works deletion request. Plan: [author_removal_plan_5.json](gila-live-wikidata-2026-12-06/author_removal_plan_5.json); receipts: [author_removal_receipts_2026-12-09.json](gila-live-wikidata-2026-12-06/author_removal_receipts_2026-12-09.json).

**B. The other 264 component author strings stay.** Most are parts of the record author's own work. The builder adds no new string of this type (W-300).

**C. 10 duplicate work links (P1574) on 8 manuscripts.** Each removed link has a kept link to the same work with the same P1932 name and more qualifiers (P1480 or a P958 folio), and the kept link has every reference of the removed link. On Q141747654 the removed link has the name form `מאמר שבתות ה` and the kept link has the build form `מאמר שבתות ה'`. Q141746944 (2578602215 → 2579974160, first item), Q141746950 (2 links, 2578602283 → 2579974461), Q141746959 (2578602322 → 2579974475), Q141746974 (2 links, 2578602413 → 2579974491), Q141747074 (2573622109 → 2579974505), Q141747098 (2573622202 → 2579974550), Q141747213 (2574405435 → 2579974565) and Q141747654 (2574380067 → 2579974579). Plan: [link_removal_plan_4.json](gila-live-wikidata-2026-12-06/link_removal_plan_4.json); receipts: [link_removal_receipts_2026-12-09.json](gila-live-wikidata-2026-12-06/link_removal_receipts_2026-12-09.json).

**Audit `85ae6629` (9 December, after the 13 edits).** All counts are the same as in `93e8b4b7`: 12,225 verified claims, 8 not checked, 5,813 manual review, request 5 915 / 1,573, 123 current receipts, and 468 repeated reference blocks, all on items of other accounts. None of the 13 items had a current repair receipt, and the audit has no case for a component P2093 or a duplicate P1574 link with a subset of the qualifiers, so the counts did not change.

## Step D: build links to works without a QID (10 December)

A read-only reconcile of the 80 build links (67 build works, 63 manuscripts) searched Wikidata by title (`wbsearchentities` and full-text search), compared the cited NLI records, read the first creator of each manuscript and each candidate, and read the P1574 removals in each manuscript history. Plan: [links_without_qid_plan.csv](gila-live-wikidata-2026-12-06/links_without_qid_plan.csv).

| Class | Links | Action |
| --- | ---: | --- |
| The manuscript already links the work on Wikidata | 63 | None on Wikidata; only the build ledger lacks the QID |
| Manuscript of another account (Lapon-Kandelshein Essi: Q134585455, Q134619072) | 2 | None (W-324) |
| D1: own work item, own manuscript | 2 | Added |
| D2: own work item in the draft deletion request | 2 | Added; removed from the request |
| D3: work item of another account (link only, the item does not change) | 7 | 3 added on 10 December; 4 held (an earlier removal, see below) |
| D4: not clear which work | 2 | Hold (`באר הגולה` on Q141748162, `כתר מלכות` on Q141747201) |
| D5: no item on Wikidata | 2 | Hold (`ספר ההקדמות` on Q141748333, `Ledger` on Q141748440); CREATE needs W-405 and W-406 |

No hinted ledger QID was deleted by the community: the 8 missing ones are redirects from the project's own merges.

**Edits (maxlag 50).** The plan used `scripts.plan_missing_work_links` with a mapping for only the 4 approved build works; all its checks applied (manuscript creator, P3959, live project work target, work-title checks). The executor was `scripts.add_missing_work_links`, one item first. An independent check of both revisions found exactly one new P1574 claim with the build P1932 and the NLI reference of the record, and no other change.

* Q141746980 → Q141991841 `עץ חיים` (2574379290 → 2580386874, first item)
* Q141747223 → Q141754891 `מכלל יופי` (2571964061 → 2580387060)
* Q141747604 → Q141754966 `פרוש כתובים ליפת בן עלי (שיר השירים)` (2574406592 → 2580387073)
* Q141747780 → Q141754956 `פרוש כתובים ליפת בן עלי (תהלים, ספר ב)` (2572012428 → 2580387082)

The works deletion request now has 331 items: Q141754956 and Q141754966 are out. The earlier deletion check compared by QID, and the build works of these two had no QID. A new check found no other request item that a build manuscript links, except the 4 in the group "manuscripts of another account". Q141754625 (`עזר האמונה`) stays in the request: it is a duplicate of Q141754617, which the manuscript links.

**E. A catalogue note linked again.** On 26 November the project account removed the link Q141746974 → Q141990682 (`ההוראות לתפילת שחרית שלפני פסוקי דזמרא; …כבר הועתק לעיל (דף 3ב-4א)`), a note and not a work. The link batch of 6 December added it again, because the build still has this work. It is removed again: 2579974491 → 2580387311, verified from both revisions. Plans: [link_add_plan_2026-12-10.json](gila-live-wikidata-2026-12-06/link_add_plan_2026-12-10.json), [link_removal_plan_5.json](gila-live-wikidata-2026-12-06/link_removal_plan_5.json); receipts: [link_receipts_2026-12-10.json](gila-live-wikidata-2026-12-06/link_receipts_2026-12-10.json).

**Code fix (Rule W-410, not deployed yet).** The builder rejects a catalogue cross-reference such as `כבר הועתק לעיל` (`cross_reference_note`). The link planner reads the history of each manuscript and holds a link that any revision removed, also a removal by the project account. A read-only run of the new check on the 11 manuscripts of D1 to D3 gave this result:

| Link | Earlier removal | Result |
| --- | --- | --- |
| D1 Q141746980 → Q141991841 | revision 2568069830 (11 November, bulk build update) | added again on 10 December |
| D2 Q141747223 → Q141754891 | revisions 2565014959 (5 November) and 2568069870 (11 November), bulk build updates | added again on 10 December |
| D2 Q141747604 → Q141754966, Q141747780 → Q141754956 | none | — |
| D3 `ספר יצירה` Q1147199 on Q141746950 and Q141746902 | revisions 2565010264 and 2565010005 (5 November), bulk build updates | the new planner holds them |
| D3 `ספר הדרושים` Q133501514 on Q141748426 and Q141175740 | revisions 2568070302 and 2568062359 (11 November), bulk build updates | the new planner holds them |
| D3 Q12403414, Q113484103, Q4764710 | none | added on 10 December, see below |

No reviewed removal touched these links. The bulk updates of 4 to 11 November replaced the link set with each build. Q141991841 cites the record of Q141746980 (990000654070205171). Q141754891 cites the record 990000829710205171 of another manuscript; the record of Q141747223 (990000990260205171) has the same title and author in the build. So the current source supports the two links of 10 December.

**D3: 3 links to work items of other accounts (10 December, approved by the user).** The links change only the project manuscripts (W-339). The 3 targets are live piyyutim (P31 Q781402), not redirects, and their Hebrew labels are the build titles. No account of the project edited them. Each claim has the build P1932 title, P1480 = Q18122778 and the NLI reference of the manuscript record. Maxlag 50; each edit checked from both revisions (1 claim added, nothing else changed):

| Manuscript | Work | Revisions |
| --- | --- | --- |
| Q141175802 | Q4764710 `שיר הכבוד` | 2578174924 → 2580420131 |
| Q141746974 | Q12403414 `אגדלך אלהי כל נשמה` | 2580387311 → 2580420208 |
| Q141747201 | Q113484103 `יום אכפי הכבדתי` | 2574021594 → 2580420211 |

Plan: [link_add_plan_d3_2026-12-10.json](gila-live-wikidata-2026-12-06/link_add_plan_d3_2026-12-10.json); receipts: [link_receipts_2026-12-10.json](gila-live-wikidata-2026-12-06/link_receipts_2026-12-10.json). The other 4 D3 links (Q1147199 and Q133501514, 2 each) stay held. Q141950179 and Q141991841 are two project items `עץ חיים` (Vital): probably duplicates.
