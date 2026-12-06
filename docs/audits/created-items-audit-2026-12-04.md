# Audit: all Wikidata items that the project account created (2026-12-04)

Geagea reported defects on 13 person items, and the community deleted them on 2026-12-02.
This audit checks every item that `Alexander Goldberg IL` created for the same defects.
The audit is read-only. It made no edit on Wikidata.

- Script: `backend/scripts/audit_created_wikidata_items.py` (public API reads, cached).
- Item list: `backend/scripts/list_created_wikidata_items.py`, `ucshow=new`.
- J9U names: the local Mazal index (copy of 2026-06-25), compared as word sets so that "סגל, נתנאל" equals "נתנאל סגל".
- Data: [created-items-audit-2026-12-04/](created-items-audit-2026-12-04/) — `report.json`, `j9u_check.json`, `affected_persons.csv`.

## 1. Scope

| Count | What |
|---|---|
| 2,658 | items created by the account |
| 7 | of them are redirects after a merge |
| 2,651 | live items: 288 persons, 2,363 other items |
| 112 | live items that other editors also edited |

## 2. Checks with no finding

| Check | Rule | Result |
|---|---|---|
| NLI catalogue record (99…) in an authority property | W-404 | 0 |
| P3959 value that is not a catalogue record | W-404 | 0 |
| J9U ID from the known wrong-match table | W-397 | 0 |
| Link to a deleted or missing item | — | 0 (the 3 links were repaired on 2026-12-02) |
| Link to a redirect | — | 0 |
| Item that another user created links to an affected person | — | 0 |

## 3. Findings

### 3.1 Persons with a wrong J9U ID (same defect as the 13 deleted items)

Of the 101 persons with P8189, the J9U record names:

| Result | Count | Meaning |
|---|---|---|
| exact | 52 | a name form of the record equals a label or alias |
| mismatch | 25 | a different person, for example "שבתי מולכו" → "מולכו, שרה"; "אליהו דלפוגיט" → "אליהו-קאולי, דליה"; "אברהם עדאני" → "עדני, אברהם" (born 1938) |
| partial | 16 | the names overlap only in part; most are a different person, for example "שמואל בן אברהם מונדולפו" → "פירקוביץ, אברהם בן שמואל" (1786–1874) |
| not in the local copy | 8 | a record newer than the copy; a person must check it by hand |

Almost every mismatch and partial person also has a P214 (VIAF) value with P887 ("based on heuristic"). DifoolBot added these from the J9U ID, so they belong to the wrong person too. Some also have P213, P244, P269 or P1006 from the same VIAF cluster.

Three "duplicate" findings are this defect, not duplicates: Q141953242 (the ID of Q8055907), Q141953253 (the ID of Q118161349) and Q141953262 (the ID of Q2390259, Abraham Firkovich).

### 3.2 Persons with no independent source (the notability objection)

139 persons have no external identifier, no reference URL outside the project site and NLI, and no "stated in" other than Ktiv.
138 of them have the description "person associated with Hebrew manuscripts". This is the profile of the 13 deleted items.

With 3.1, 180 persons are affected (`affected_persons.csv`):

- 156 have no link from any item: an item with a name only.
- 24 are linked by 60 claims on 56 of our items (P11603 43, P3342 8, P50 7, P127 1, P170 1).

### 3.3 A claim that an editor removed is on the item again (W-402)

| Item | Claim | History | Result |
|---|---|---|---|
| Q141953226 | P8189 = 987007270155705171 (deprecated) | אביעדר removed it on 2026-11-10; the pipeline added it again on 2026-11-11 and deprecated it on 2026-11-23. The ID belongs to Rabbi Yitzhak Yosef (Q8053935) | defect |
| Q139085657 | P973 Ktiv URL | Geagea removed and added the same URL himself | no defect |
| Q141175654 | P21 = male | KrBot removed one of two equal values | no defect |
| Q141175604 | P1889 | Difool changed it; our later edit changed only the Hebrew label | no defect |

### 3.4 A true duplicate

Q141757106 "חזקיה מרדכי בן שמואל חיים בסן" and Q118924043 "בסן, חזקיה מרדכי בן שמואל חיים" have the same VIAF ID 61512894. Q118924043 is older and another user created it.

### 3.4a Copies of our own items

The account created the same entity several times. 136 items are extra copies (finding `duplicate_of_own_item`; each group keeps its oldest QID):

| Person | Copies |
|---|---|
| אהרן אמטו | 29 |
| יום טוב ליפמן חזן בן וייבלמן | 27 |
| חזקיה מרדכי בן שמואל חיים בסן | 23 (all duplicate Q118924043 too) |
| דוד בן אהרן נשיא | 21 |
| מאוריציו | 6 |
| דוד סולל | 5 (a sixth copy, Q141412152, was one of the 13 deleted items) |
| ויטוריו אמדיאו | 5 |
| משה יהודה בן מהללאל | 3 |
| יהודה שאול בן דוד איש קוסטליץ | 2 |

Also 21 groups of work items (45 items) have the same label and the same English description, for example 3 × "שלחן ערוך (יורה דעה)" and 2 × "בשורת מרקוס" from record 990001011060205171.
The edit summaries give the cause (Rule W-406). Each summary names the `local_id` and the request `<execution>:<local_id>:<attempt>`:

| Copies | Cause | Status |
|---|---|---|
| 108 | The retry loop in executions `9d18c5c3` (54), `c8bcb3f9` (48) and `de4d7d72` (6): the recovery read the CREATE without its QID, reported "not applied", and the runner sent a new CREATE with the next attempt number. | closed on 2026-11-09; a W-406 test pins it |
| 18 | A new Publication execution created the same `local_id` again. A person without identifiers had no duplicate check. | closed by W-272 (2026-10-18) and W-405 |
| 5 | The bulk upload path created the same authorless work again (2026-11-03…05). | closed on 2026-11-14 (a work needs author evidence) |
| 5 | Two `local_id` values for one entity (projection), in both paths. | the W-406 P2888 and title-and-description search |

The alternate QIDs were not parallel shards: the runner went through the failed persons once for each attempt.
All checks read WDQS, which can lag by hours. W-406 adds the search API and the CREATE memory of the process to the last gate before CREATE.

Correction to the groups: Q141952983 "תוצאות חיים" (P2888 Q21988, author Q5362066) is a different work. Only Q141990357 and Q141990513 (both P2888 Q21990) are copies. The redirect plan groups by P2888 first.

An exact-name search in the local Mazal index found exactly one NLI person record for 22 of the 180 affected persons. All 22 are copies of Bassani (987007305629605171, Q118924043). The other 158 persons have no NLI person record with the same name.

### 3.5 Labels with a control number

- 26 work items have a label of the form "תכלאל (MS 990000403660205171)". Most titles are generic genre names: תכלאל, תורה, דרושים, תפלות, פיוטים.
- Q141950175 "סוד שם המפורש — 990000672460205171" and Q141953226 "יוסף יצחק עמר — 990001089360205171".
- 3 manuscript labels contain a record number because the record has no shelfmark. W-269 allows this designation, so they are not defects.

## 4. Fix plan

Each fix is a live write on wikidata.org, or a deletion request that Alexander posts. Each needs explicit approval.
Every edit goes only to an item that the account created (W-324), as an exact, revision-bound repair with creator proof (W-307).

1. **Wrong IDs (3.1, 3.3):** remove each wrong P8189 claim and each VIAF, ISNI, LC, BnF or NKC value that a bot derived from it. Review the 16 partial matches first; keep a partial match only when the record agrees in name and period.
2. **Links (3.2):** change the 60 claims to "unknown value" with P1932 (the name as stated) and the NLI record reference, like the 3 repaired links (W-400).
3. **Persons with no source (3.2):** prepare one deletion request with the list. Alexander posts it.
4. **Duplicates (3.4, 3.4a):** decision 2026-12-04: each copy becomes a redirect, and only our items change. For each copy: move the links on our items to the item that stays, clear the copy (`wbeditentity` with `clear`), then `wbcreateredirect`. Wikibase creates a redirect only from an empty item; the target does not change. The Bassani copies redirect to Q118924043. A group of a person with no source redirects to its oldest copy, and only that copy goes to the deletion request.
   Before each step, check again that the account made the first revision of the edited item.
   The pipeline must also stop the copies at the source: a shared person must be created once per upload, across all shards, and the check before CREATE must match inverted headings ("בסן, חזקיה …") and aliases.
5. **Labels (3.5):** remove the control number from each label. The English descriptions already name the record, so English label and description stay unique. Where the Hebrew description equals the title (for example "דיואן"), Wikibase refuses a label that equals the description, so the Hebrew description must change too, for example to "חיבור בכתב יד 990001062450205171".
6. **Pipeline:** a label must not contain a control number; add the audit to the release checks.

## 5. Step 2 dry-run plan: redirects (2026-12-04)

`backend/scripts/plan_own_duplicate_redirects.py` read the live items and wrote [redirect_plan.json](created-items-audit-2026-12-04/redirect_plan.json) and [redirect_plan.md](created-items-audit-2026-12-04/redirect_plan.md). It made no edit.

| What | Count |
|---|---|
| copies to redirect | 134 (136 in the audit, less the 2 items that are different works) |
| Bassani copies → Q118924043 (another user's item; it does not change) | 23 |
| copies of 8 persons with no source | 90 (the 8 kept items go to the deletion request) |
| copies of 21 works | 21 |
| links on our items to repoint first | 3 (P1574 on Q141746848, Q141747237, Q141747018) |
| links from other users' items to a copy | 0 (for "תוצאות חיים", Q141990513 stays because Q133214943 links to it) |
| edits | 271 (a clear and a redirect for each copy, and 3 repoints) |

Every copy and every repointed item has its first revision by the account. Each step is bound to the revision in the plan.
Notes: אביעדר edited 4 copies, but only to remove wrong P8189 claims; the redirect keeps them removed. The Bassani copies lose only P1559 (the name in Hebrew). Two work copies lose only a short author name form, because the target has P50 and the full name.
Items with the same title but another HMO link stay separate: the third "מנחה חדשה", the third "שלחן ערוך (יורה דעה)" and Q141952983 "תוצאות חיים".

Decision 2026-12-04: the 90 copies of the 8 persons with no source get no edit. All 98 items (the 8 kept items and the 90 copies) go into the deletion request.
The approved scope is 44 copies and 91 edits: 23 Bassani copies → Q118924043, 21 work copies → the kept work, and the 3 repoints first.
`backend/scripts/redirect_own_duplicates.py` runs the plan. Before each edit, it checks the plan revision and the creator. After each edit, it reads the item again. An uncertain result stops the run. The script runs first on test.wikidata.org (`--site test --self-test`).

Result 2026-12-04/05: test.wikidata.org asked for a CAPTCHA on each new item, so the self-test could not run. Alexander approved one live step first (Q141991779 → Q141990854, with the repoint on Q141746848), then the other 43.
Maxlag refused some edits before they applied, and two attached Heroku sessions timed out; the reruns skipped the finished steps. A read-only check with the public API confirms: all 44 copies redirect to the planned target, the 3 repointed claims keep their claim IDs and point to the target, and all 22 targets are live items. Q118924043 did not change (latest revision by OBender12, 2026-07-17).

## 6. Step 3 plan: wrong J9U IDs (2026-12-05)

`backend/scripts/plan_wrong_authority_removals.py` read the 49 persons of section 3.1 and the VIAF cluster of each J9U ID, and wrote [authority_plan.json](created-items-audit-2026-12-04/authority_plan.json) and [authority_plan.md](created-items-audit-2026-12-04/authority_plan.md). It made no edit.
A claim is derived from a wrong J9U ID only when its value is an ID of the VIAF cluster of that J9U ID, or its reference cites the VIAF ID of the cluster.

The full VIAF headings decided most partial matches. Alexander's review (2026-12-05):

| Result | Items |
|---|---|
| keep: the full heading matches | Q142258566, Q142271124, Q142323836, Q142323841, Q142258526, Q142258542, Q142322855, Q142322865 |
| keep: another editor's correction | Q141953228 (אביעדר set the current J9U ID) |
| remove: another person | 25 mismatches, 12 partial matches, Q141748463, Q141748504, Q141953226 |

The approved removal: 40 items, 78 claims (P8189 40, P214 31, P213 3, P244 2, P1006 1, P269 1), one `wbremoveclaims` edit per item.
DifoolBot or LeoGe25 added the derived IDs from the wrong J9U ID.
`backend/scripts/remove_wrong_authority_ids.py` runs the plan with the revision and creator checks, and the 40 pairs are in `_REJECTED_MAZAL_MATCHES` (W-397), so the pipeline never adds them again.
Q142258566, Q142271124 and Q142323836 are on the list of 180 persons, but they now have a proved authority (W-405), so they come off the deletion request.

### Step 3 result (2026-12-05)

The script ran Q141175594 alone first (revision 2578070961). Alexander approved the result, and a detached Heroku dyno (`run.6814`) ran the plan for all 40 items.
The run ended with exit code 0: 39 items `verified` and Q141175594 `already_done`. No item was blocked or uncertain.
A second check read each item with the public API. For each item, the planned claims are gone, the planned values are gone, the last revision equals the receipt revision, and Alexander Goldberg IL made it with the removal summary.
The run removed 78 claims: P8189 40, P214 31, P213 3, P244 2, P1006 1, P269 1. No other claim, label, description, alias or sitelink changed.

## 7. Step 4 plan: links to unproved persons (2026-12-05)

`backend/scripts/unlink_unproved_persons.py` read the live state after steps 2 and 3, and wrote [unlink_plan.json](created-items-audit-2026-12-04/unlink_plan.json) and [unlink_plan.md](created-items-audit-2026-12-04/unlink_plan.md). It made no edit.

Of the 180 persons in `affected_persons.csv`, 22 are now redirects (step 2), and 4 have a proved authority: Q142258566, Q142271124, Q142323836, Q142323841.
The other 154 persons are the deletion scope. 19 of them are linked by 49 claims on 45 project items (P11603 42, P3342 6, P127 1). No item of another account links to them.
The audit counted 60 claims on 56 items. The difference comes from the 4 persons with a proved authority, which keep their links, and from the links that step 2 moved.

For each claim, the value becomes "unknown value" (`somevalue`). The claim ID, rank, qualifiers and references do not change. P1932 keeps the name as stated in the catalogue record (W-400).
One `wbeditentity` edit per item, revision-bound, with the creator check and a full check of the item after the edit (W-307).

| Result | Items | Claims |
|---|---|---|
| ready | 44 | 47 |
| held | 1 | 2 |

Held: Q139085943 ("Jerusalem, NLI, F 4699"). The account איש הישראלי set both links by hand in June 2026: P127 → Q139085277 and P11603 → Q139168574. The P11603 claim has no P1932 and no reference.
Proposal: do not change Q139085943, and take Q139085277 and Q139168574 off the deletion request, because a community editor uses them.
Decision (Alexander, 2026-12-05): run the 44 ready items, one item first. Q139085943 does not change, and Q139085277 and Q139168574 come off the deletion request.

### Step 4 result (2026-12-05)

The script ran Q141175772 alone first (revision 2578172480). Alexander approved the result, and a detached Heroku dyno (`run.5760`) ran the plan for all 44 ready items.
The run ended with exit code 0: 43 items `verified` and Q141175772 `already_done`. No item was blocked or uncertain.
A second check read each item with the public API. Each planned claim now equals the planned result: "unknown value" with the same qualifiers, references and rank. On each item, the planned revision is the parent of the last revision, and Alexander Goldberg IL made the last revision with the step 4 summary.
The run changed 47 claims: P11603 41, P3342 6. Q139085943 did not change (revision 2506082512).
No project item now links to the 152 persons of the deletion request: the 154 persons of the deletion scope, minus Q139085277 and Q139168574.

## 8. Step 5 plan: labels with a record number (2026-12-05)

The live state has 26 work or person items with a record number in the label: 24 works with "(MS <record>)", Q141950175 and the person Q141953226. The 3 manuscripts with a record number in the label keep it (W-269).
The other 2 of the 26 works that the audit counted are now redirects (step 2).

The pipeline: Rule W-407. The canonical builder removes the `(MS …)` and `— …` suffixes, the export quality gate blocks `LABEL_RECORD_NUMBER`, and the canonical salt is now `hmo-wikidata-v49`. The `— …` suffix came from the HMO label-collision override, and the canonical builder still kept it until this change.

`backend/scripts/fix_record_number_labels.py` takes the new label from the builder function `_strip_ms_scope_suffix`, and wrote [label_plan.json](created-items-audit-2026-12-04/label_plan.json) and [label_plan.md](created-items-audit-2026-12-04/label_plan.md). It made no edit.

| Result | Items |
|---|---|
| ready | 25 works and the person Q141953226 |
| held | none |

- 9 works have a Hebrew description equal to the new label, and Wikibase refuses that. Their Hebrew description becomes "חיבור בכתב יד <record>".
- Q141755081 and Q141755149 lose a Hebrew alias that equals the new label.
- No other item has the same new label and the same description.
- One `wbeditentity` edit per item, revision-bound, with the creator check and a full check of the item after the edit (W-307).
Decision (Alexander, 2026-12-05): run the 26 items, one item first. Q141953226 changes too: the account אביעדר removed a wrong J9U ID on it and did not change the label (`APPROVED_OTHER_EDITORS`).
First try (Q141755081): the API refused the edit with `modification-failed`, and nothing changed (revision 2568052540). Wikibase checks each part of an edit against the item before the edit, so the new label "אשמורות" equalled the current Hebrew description. The script now changes the description and the alias in a first edit and the label in a second edit, and a refusal now shows the API error text.

### Step 5 result (2026-12-05)

The script ran Q141755081 alone first (revisions 2578238478 and 2578238489). Alexander approved the result, and a detached Heroku dyno (`run.2348`) ran the plan for all 26 items.
The run ended with exit code 0: 25 items `verified` and Q141755081 `already_done`. No item was blocked or uncertain.
A second check read each item with the public API. On each item, the labels, descriptions and aliases equal the plan, and no label has a record number. The edits after the planned revision are exactly the planned edits (two for the 9 items with a description change, one for the others), and Alexander Goldberg IL made them with the step 5 summary.
The run made 35 edits on 26 items: 25 works and the person Q141953226.

## 9. Step 6: the deletion request text (2026-12-06)

A read-only check of the 152 persons of the deletion scope (2026-12-06): each is a live item with only P31 = human, the account made its first revision, and none has a sitelink, an external ID or a link from another item.
Their claims: P31 152, P1559 152, P2888 151, P21 20, P106 4, P1412 1, P973 1.
Other accounts edited 45 of them: DifoolBot 31 and LeoGe25 25 (derived IDs that step 3 removed), אביעדר 13 (removed wrong P8189 claims), Geagea 1.

Geagea curated Q139085657 "אליעזר בן גדליה ליפשיץ" by hand on 2026-06-07: a merge into it, the label and P973 links. Proposal: keep it out of the request, as Q139085277 and Q139168574.

The draft: [deletion_request.wiki](created-items-audit-2026-12-04/deletion_request.wiki), with the list in [deletion_request.json](created-items-audit-2026-12-04/deletion_request.json). It asks to delete 151 persons:

| Group | Items |
|---|---|
| duplicates: 8 persons with no source, all copies | 98 |
| the wrong NLI ID removed in step 3 | 37 |
| no independent source | 16 |

Alexander posts it on [[Wikidata:Requests for deletions]]. The pipeline does not post.
After the deletion: add the deleted QIDs to `COMMUNITY_DELETED` (W-403), so the pipeline blocks a new CREATE for them.

### Review of the drafts (2026-12-06)

An outside review compared the drafts with live Wikidata. A live check of all 265 persons that the account created confirmed one gap:

- Q141748463, Q141748504 and Q141953226 have the same profile (P31, P1559, P2888 only) but were not in the scope. Step 3 removed their wrong IDs on 2026-12-05, after the audit wrote `affected_persons.csv`, so the scope did not contain them. All 154 persons with this profile are now in the request: duplicates 98, wrong NLI ID removed 40, no external identifier 16.
- Two project items still link to two of them: Q141175777 P11603 → Q141748463 and Q141175788 P11603 → Q141953226. Plan: [unlink_plan_2.json](created-items-audit-2026-12-04/unlink_plan_2.json), from [persons_after_step3.csv](created-items-audit-2026-12-04/persons_after_step3.csv); both items are ready (account creator, no other editor, one P1932 name, 3 references). The request is true only after these two edits.
- The request now names the P2888 link to the project Wikibase, instead of "no source". The duplicate names are quoted as live labels.
- The 3 other labels with a record number are manuscript designations (Q141747467, Q141362083, Q141175906), allowed by W-269. The reply says so.
- Review counts not confirmed: 94 duplicates in 7 names and 17 other persons. The live labels give 98 items in 8 names.

### Result of the two last links (2026-12-06)

Alexander approved the plan, one item first. Commit 8b8f842a went to Heroku, and two detached dynos ran `unlink_plan_2.json`:

| Item | Claim | Person | Dyno | Before revision | After revision | Status |
|---|---|---|---|---|---|---|
| Q141175777 | `$F9E683D1-CE0F-4A7F-A8E5-E681BBFE9C82` | Q141748463 | run.4391 | 2574789222 | 2578513547 | verified |
| Q141175788 | `$370360C8-AF4F-4A01-97C6-D54326D9BE80` | Q141953226 | run.9354 | 2573961091 | 2578514636 | verified |

Alexander Goldberg IL made the first revision of both items (2026-08-25, parent 0), and no other account edited them.
A second check read each item with the public API: without the snak hashes, each claim equals the planned claim ("unknown value", the same claim ID, the P1932 name, 3 references, normal rank), and the new revision is the only one after the planned revision.
A live check after the two edits found no item that links to any of the 154 persons, and all 154 are live items. The deletion request text is now true. Alexander posts it and the reply.

### Outside review of the final texts (2026-12-06 11:30)

The reviewer checked the zip (`deletion_request.wiki`, `geagea_reply.wiki`, `unlink_claims.md`, commit 538f8dea) against live Wikidata and found nothing to fix:

- The 49 claims in `unlink_claims.md` exist on 46 items; each is "unknown value" with its P1932 name and a reference.
- The 154 persons: each is only human, with no external identifier, no sitelink and no incoming link. The earlier count of 151 missed 3 items.
- The groups 98 / 40 / 16 have no overlap; the 98 duplicates have 8 names.
- 44 redirects (23 to Q118924043), 26 cleaned labels and the 3 manuscript designations without a shelfmark are correct.
- The link in the reply equals the request heading letter for letter. It stays red until the request exists, so the request goes first.
- "אמטו" appears only as a quote of the live label.

Not verifiable from outside, so recorded as the account owner's report: the deployment of W-406 and W-407, and the cause of the copies (the retry loop, section 3.4a).
Not checked by anyone in this audit: the content of the NLI URLs in the references. Steps 4 and 6 did not change the references.
If the texts are posted on a later day, check the 154 persons and their links again first.
