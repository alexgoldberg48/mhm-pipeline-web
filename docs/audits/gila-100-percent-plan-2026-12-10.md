# Plan: close all nine requests of Gila's audit — 10 December 2026

Status: proposal. No step of this plan started. Each phase needs an approval before it starts.

Baseline: audit `85ae6629` (9 December). A new audit on the build of 10 December (`source-aware-works-v47`, `hmo-wikidata-v52`) replaces these counts in phase 1.

## 1. What "100%" means

The audit has 26,088 cases. 12,225 are verified, 5,813 need a manual review, 8 are not checked, and 20,266 source passages have no proof.

A count of 100% "verified on Wikidata" is not possible and is not correct. Many cases are correct because the project publishes nothing: the source has no value, or the text is a catalogue note and not a work. A claim without source evidence breaks W-72 and W-170.

Thus 100% means: **each case has one of four final states, and each state has evidence.**

| Final state | Meaning | Evidence that the audit keeps |
| --- | --- | --- |
| Verified | The public item has the claim, with the reference, at the current revision. | QID, revision, claim hash |
| Closed by source | The source has no value, or the builder rule rejects the text. No public claim is correct. | Record, MARC field and occurrence, rule number |
| Closed by decision | A person reviewed the case and decided. | Decision, reviewer, date, MARC fingerprint, item revision |
| Outside the write scope | Another account created the item. The project reports the case and does not edit. | QID, first-revision user, date of the report |

A decision is void when the MARC fingerprint or the item revision changes. Then the case opens again.

## 2. Safeguards

These rules apply to each edit of this plan. A step that cannot obey a rule stops.

1. **Creator proof (W-324).** The executor reads the first revision of the item immediately before each POST. It writes only when the user ID is `6935067` (Alexander Goldberg IL). A different, hidden or unreadable creator stops the item.
2. **Scope file (new).** Each batch has a file with its permitted QIDs and the creator proof of each QID. The executor refuses a QID that is not in the file.
3. **Other accounts' items are link targets only (W-339).** The project never sends a write request with the QID of such an item.
4. **Revision-bound edits (W-307).** Each POST has `baserevid`. The executor saves the intent first, sends one POST, and compares the live item with the planned result. A difference gives the status `uncertain` and stops the batch.
5. **Removal ledger (W-402, W-410).** The planner never adds a claim that a revision removed, also a revision of the project account.
6. **Additions first.** A removal needs its own plan, and proof that a kept claim has all its references.
7. **No new items.** This plan creates no person and no work (W-403, W-405, W-406). A case that needs a new item closes by decision or stays open.
8. **Order of work:** plan, approval, one item, check, batch. A batch has 50 items at most. The first `blocked` or `uncertain` receipt stops the batch.
9. **maxlag 5 and 50.** A different value needs the user's word for one run.
10. **Contribution check (new).** After each batch, read the contributions of the project account from the start of the batch. Each edited title must be in the scope file. One title outside the file stops all work.
11. **Regression gate.** Run the audit after each phase. A lower verified count on a request stops the next phase until the cause is known.
12. **No posts.** The pipeline posts nothing on talk pages or request pages. The user posts the deletion requests.
13. **Records.** Each step adds its plan file, its receipts and a paragraph to the audit document. No push to GitHub without the user's word.

## 3. Phases

### Phase 1 — True baseline (no Wikidata edit)

1. Sign in, rebuild the source, run the audit.
2. Export all open cases. Add the creator of the item to each case: project, other account, or no item.
3. Result: one table of open cases by request, reason and creator. This table is the work list.

### Phase 2 — Final states in the audit (code only, no Wikidata edit)

| Step | Cases | Change |
| --- | ---: | --- |
| 2a. Passage inventory | 20,266 | Give each passage one fate: matched to a public claim with a reference to the record (verified), a field with the fate `evidence` or `out_of_model` in `marc_field_map.py` (closed by source), or a real gap (goes to phase 3). |
| 2b. Replaced receipts | 67 | Count a receipt as replaced when a verified project receipt covers each later edit. |
| 2c. Decision ledger | — | Store reviewed decisions with evidence. The audit reads them (extends W-363). |
| 2d. Outside the write scope | 26 + 468 blocks | Show items of other accounts as reported, not as open project work. |
| 2e. Not checked | 8 | 7 snapshot mismatches go away with a new audit. Check the 1 record identity case. |

Check for 2a: review 200 random passages by hand before the matcher counts. The matcher must be correct on 99% or more.

### Phase 3 — Repairs on project items, by request

Each row is one stream with its own plan and approval.

| Request | Open | Largest reasons | Path |
| --- | ---: | --- | --- |
| 1. Labels and shelfmarks | 131 | 63 holding associations, 61 current holding, 7 no MARC 942 | Check the 942 occurrences (W-336, W-399). Repair the labels that the source proves. The 7 close by source. |
| 2. Physical form and model | 98 | 97 image name does not prove form, 1 model decision | Use the form only when MARC states it. The 97 close by source. **The model decision is Gila's.** |
| 3. Work identities and links | 317 | 237 descriptive titles, 24 targets not resolved, builder rejections | Resolve the 24 targets. Review the 4 held D3 links, D4 and D5. Fix the 63 ledger gaps in the database. Merge the two `עץ חיים` items (both are project items). The 237 need one decision on the class. |
| 4. Ktiv membership | 1 | 1 manuscript without a QID | Find the record. Probably the Hannover record. |
| 5. People and roles | 1,573 | 1,317 role needs evidence, 248 scribe identity, 8 authority | Prove each role with the exact MARC occurrence and an authority (W-372 to W-398). A proved role goes on the project manuscript. An unproved identity stays a name string and closes by decision. |
| 6. Contents and folios | 358 | 152 role scope, 59 uniform titles, 6 stale catalogue edits | Component proof for the uniform titles. Review the 6 stale edits (W-356). The builder rejections close by source. |
| 7. Dates, places, script, extent | 748 | 546 source identity or scope, 104 extent, 81 place | Review by reason class. The 83 without an extent close by source. |
| 8. Sources and inscriptions | 2,668 | 909 subjects, 552 bibliography, 465 catalogue status, 383 inscriptions, 228 genres | Start with the 22 exact historical proposals (W-307). Then one decision for each reason class, with a sample review. |
| 9. Complete report | 20,266 | Passages without proof | Follows from phase 2a and the other requests. |

Order: phase 2 first, because it changes no public data and shows the real size of phase 3. Then request 8 (22 proposals), request 3, request 1, request 5, and the rest.

### Phase 4 — Proof and reply

1. Run the final audit. Each request shows 0 open cases.
2. Read the full contributions of the project account for the time of this plan. Prove that each edited item has the project account as its creator.
3. Give Gila the report: verified claims, closures with the rule for each class, and the list of items of other accounts that the project did not edit.

## Phase 1 result — baseline of 10 December

Audit `b2e3df8c-79a3-4526-89d4-e8fd0cf88341` (18:07–18:15 UTC), on the Studio build `a1b2f07e` of 18:07 UTC. The first audit `8320ab8d` stopped on the old build, as designed.

| State | Audit `85ae6629` | Audit `b2e3df8c` |
| --- | ---: | ---: |
| Verified | 12,225 | 12,225 |
| Manual review | 5,813 | 5,812 |
| Repair required | 0 | 1 |
| Not checked | 8 | 8 |
| Passages without proof | 20,266 | 20,266 |

Changes: the note on Q141746974 now has the reason `cross_reference_note` (W-410). One case asks for P921 (Karaites) on the work Q141754956 (record `990001514710205171`, MARC 650). On 10 December the project removed this work from the works deletion request, because the build links it. Thus it is a valid repair on a project work. (A first version of this paragraph said that the work is in the request. That was wrong.)

Open work by the creator of the item (first revision, read on 10 December for 903 items):

| Creator of the item | Open cases | Open passages |
| --- | ---: | ---: |
| Alexander Goldberg IL (user ID 6935067) | 5,634 | 19,885 |
| Another account (22 items) | 167 | 370 |
| No public item (the Hannover record and the model decision) | 21 | 11 |

The 22 items of other accounts: 16 manuscripts of Lapon-Kandelshein Essi (Q133214943, Q134585455, Q134593320, Q134595167, Q134603946, Q134604699, Q134605231, Q134610828, Q134619072, Q134624941, Q134688454, Q134688667, Q134696535, Q134885243, Q134925976, Q134926101), and Q124636964, Q1479285, Q1673256, Q193196, Q299200, Q458707. The 22 exact historical proposals of request 8 are all on these items, so the project does not run them.

All 8 "not checked" cases are the Hannover record `990001680850205171` (Q141754492 of the project and Q134926101 of another account).

Finding for step 2a: the audit has a proof rule only for MARC `001` and `957`. Each other field counts as "not checked". Open passages by field: `500` 4,231; `700` 1,746; `942` 1,660; `650` 1,394; `710` 1,129; `008`, `245`, `260` 897 each; `041` 899; `300` 817; `958` 786; `581` 722; `740` 678; `561` 601; `751` 550; `590` 465; `100` 456; `957` 411; `655` 382; `340` 196; `730` 188; `856` 124; `600` 107; others 33.

### Design for step 2a (proposal)

A passage is one MARC field occurrence. The audit already makes cases for the values of that field (a fact, a role, a subject, an evidence note). The rule:

1. A passage is **verified** when each case from its occurrence is verified at the current revision, and at least one case exists.
2. A passage is **closed** when each case from its occurrence has a final state (verified, closed by source, closed by decision), and at least one is not verified.
3. A passage is **closed by source** without a case when `marc_field_map.py` gives the field the fate `evidence` or `out_of_model`.
4. A passage on an item of another account is **outside the write scope**.
5. Each other passage stays open, with a reason that names the missing case.

The passage never gets a state that is better than the state of its cases. Thus step 2a cannot hide an open case.

## Phase 2 result — the audit code (10 December, not deployed)

Rule W-411. Files: `backend/app/pipeline/wikidata_gila_final_states.py`, `backend/app/data/gila_final_decisions.json` (485 items of the two deletion requests, no reviewed decision yet), `ReferenceItemReader.later_revision_users`, the audit job, the case filter of the API, and the audit page.

| Step | Status |
| --- | --- |
| 2a. Passage states from the cases of the same occurrence | Done |
| 2b. Receipts replaced by later project revisions | Done |
| 2c. Decision file with binding to the revision and source value | Done; empty until a person reviews cases |
| 2d. `outside_scope` for items of other accounts and items in a deletion request | Done |
| 2e. Not checked | No code. The 8 cases are the Hannover record and need the Hannover decision. |

Estimate from the data of audit `b2e3df8c` (the next audit gives the real counts): about 1,800 passages are verified through the exact occurrence, and about 4,000 more through a single field occurrence. About 540 cases and passages move to `outside_scope`. About 290 cases close by source (187 source gaps and image names, and about 100 builder rejections). The passages without a case (`008`, most of `500`, `710`, `740`, `561`, `340`) stay open with the reason `no_case_for_passage`. They need new audit cases, not a Wikidata edit.

### Measured result: audit `6d49ba1d` (10 December, 20:30–20:56 UTC, release v944)

The code `383069de` is deployed. The audit read the creators of 908 items: 883 are project items, and 25 are items of other accounts.

| Result | Audit `b2e3df8c` | Audit `6d49ba1d` |
| --- | ---: | ---: |
| Verified cases | 12,225 | 12,225 |
| Manual review | 5,812 | 5,358 |
| Repair required | 1 | 1 |
| Not checked | 8 | 8 |
| Closed (cases) | — | 285 |
| Outside the write scope (cases) | — | 169 |
| Verified passages | 1,196 | 7,601 |
| Closed passages | — | 133 |
| Outside the write scope (passages) | — | 169 |
| Passages without proof | 20,266 | 13,559 |
| Receipts that need a new check | 67 | 10 (57 replaced by later project revisions) |

The verified case count did not change, so no case became verified by the new code. Closed cases by reason: 93 image names without an extent (request 2), 87 source gaps, 84 builder rejections of W-408, 15 of W-409, 4 of W-264, and 2 of W-410. The 338 `outside_scope` rows are cases and passages on items of other accounts. No open case is on an item in a deletion request.

Status of each request: 1 `not_checked` (the Hannover record), 2 `not_checked` (the Hannover record; 1 model decision remains), 3 `manual_review` (265), 4 `not_checked` (the Hannover record), 5 `manual_review` (1,524), 6 `manual_review` (241), 7 `not_checked` (the Hannover record; 655 for review), 8 `repair_required` (the Karaites case; 2,585 for review), 9 `not_checked` (13,559 passages, 10 receipts).

Open passages by field and reason: `500` 4,137 without a case; `700` 1,274 with an open case; `942` 1,256 without a case; `710` 966 without a case; `650` 893 with an open case; `008` 882 without a case; `740` 671 without a case; `561` 584 without a case; `581` 534 with an open case; `590` 456 with an open case; `957` 407 with an open case; `751` 302 with an open case and 240 without a case; others 1,957.

## 4. Items that the project cannot close alone

- **The model decision (request 2).** Gila asked for one item for the manuscript and the work. The project uses two items. Only Gila can accept this.
- **Items of other accounts.** 26 cases, 468 repeated reference blocks on 25 items, and the Hannover duplicate (Q134926101). The project reports them. Their creators or Gila can edit them.
- **The deletion requests.** 154 persons and 331 works. The user posts them, and the Wikidata administrators decide.
- **People without an authority.** The community deleted project persons on 2 December. These roles stay name strings.

## 5. Decisions that the user must make

1. Accept the four final states as the meaning of 100%.
2. Approve phase 1 and phase 2 (no Wikidata edit).
3. Decide who reviews the samples: the user, Gila, or both.

## Phase 3, first repairs: the Yefet ben Ali works (10 December, 21:51 UTC)

The read-only preview `8a474d89` (audit `5c8f0b21`) found 3 eligible changes on 2 project works. Every other case needs evidence or a review. Before the write, a read of the full histories showed that the project account made each revision of both works, and that no revision had P50 or P921.

The repair cycle `9a69dc41` checked the creators again and made two revision-bound edits:

| Item | Record | Revision | Added |
| --- | --- | --- | --- |
| Q141754956 | `990001514710205171` | 2564458469 → 2580707373 | P921 = Q208398 (Karaite Judaism); P50 = Q194803 (Yefet ben Ali) with P1932 `יפת בן עלי` |
| Q141754966 | `990001291720205171` | 2564458866 → 2580707388 | P50 = Q194803 with P1932 `יפת בן עלי` |

Each claim cites the NLI record. No existing claim changed; the P2093 strings stay (decision of 9 December). The contributions of the project account from 21:37 UTC have these 2 edits and no other. Receipts: [repair_receipts_2026-12-10.json](gila-live-wikidata-2026-12-06/repair_receipts_2026-12-10.json).

Final audit `c5c42241`: 12,228 verified claims (+3), 5,356 manual review (−2), 0 repair required (−1), 125 verified receipts (+2), 7,604 verified passages (+3). Request 8 is now `manual_review`.

## Decisions of 11 December

- **Commit and deploy** W-412 (subjects and genres on the described item), W-413 (named unknown roles are final; the role planner), and W-414 (the place-of-writing proof).
- **Role batch:** run the read-only preview, write one manuscript, check it, then write batches of at most 50.
- **Hannover duplicate:** the project item Q141754492 has the NLI record `990001680850205171`, like Q134926101, which another account created on 15 June 2025. The user decided to add Q141754492 to a deletion request. `app/data/gila_final_decisions.json` binds the entry to the record, so its 8 cases become `outside_scope`. The deletion request still needs a post by the user; the pipeline does not post.

## Status and handoff — 11 December, after audit `b63d96ed`

Deployed: release v947 (`6d6d4a52`). Rules W-411 to W-415 are in the code. Nothing is pushed to GitHub.

| Result | Audit `c5c42241` | Audit `b63d96ed` |
| --- | ---: | ---: |
| Verified cases | 12,228 | 12,752 |
| Closed with evidence | 285 | 1,545 |
| Outside the write scope | 169 | 174 |
| Manual review | 5,356 | 3,572 |
| Repair required | 0 | 3 |
| Not checked (cases) | 8 | 0 |
| Passages without proof | 13,556 | 11,809 |

Request 4 is `complete`. The other requests are open.

**Waiting for the user:** a sign-in on the app. The session expired, and a write needs the saved credential of the signed-in administrator.

**Next steps, in order:**

1. Write the former owner role on Q141746831 only: `POST /api/admin/wikidata-gila-repairs/repair-all` with `{"scope": "all_requirements", "only_qids": ["Q141746831"]}`. Check the live item and the contributions of the project account.
2. Write the other planned roles in batches of 50 items at most (preview `d5992c7c`: 434 roles on 265 manuscripts, 1 subject on Q141747662). The item Q141747170 is now held by the W-402 guard. After each batch, do the contribution check.
3. Run an audit. About 430 role cases must close by W-413.
4. Open cases after that, by size: 840 other roles (sender 175, unassigned 150, mentioned 123, author 114, subject 106, others); 534 bibliography entries (MARC 581); 412 inscriptions; 353 places (related places and spellings that differ from the labels); 234 descriptive work titles; 148 role scopes; 200 subjects and genres without a mapping or with a copy limit; 117 holdings; 62 access links; 55 uniform titles.
5. Open passages: `500` 4,136 without a case; `942` 1,254; `700` 1,054 (follow the role cases); `710` 965; `008` 881; `740` 671; `561` 584; `581` 534; `957` 407. Each field without a case needs an audit rule that names its cases, like W-412 and W-414.
6. Outside the pipeline: Gila's answer on the model decision (request 2); the user posts the deletion requests (persons, works, and Q141754492).

## Role batch of 11 December: former owners and recipients as named unknown values

After the user signed in, the repair run wrote the planned roles (W-400, W-413), with `only_qids`:

| Run | Items | Result |
| --- | ---: | --- |
| One item first, Q141746831 (2575762456 → 2580898372) | 1 | Verified |
| Batches 1 to 5 | 250 | 250 receipts verified |
| Batch 6 | 15 | 15 receipts verified |

266 edits on 266 project manuscripts. Each edit adds P3342 with an unknown value, the credited name (P1932), the role (P3831) and the NLI record as reference. No existing claim changed, and no person item was created. After each batch, the contributions of the project account had only the items of the batch. The first run of batch 4 made no edit, because Wikidata requested a pause. Q141747170 stays held by the W-402 guard. Receipts: [role_receipts_2026-12-11.json](gila-live-wikidata-2026-12-06/role_receipts_2026-12-11.json).

Audit `88f5c92b` (11 December, 11:24 UTC): 12,753 verified, 1,979 closed (+434), 174 outside the write scope, 3,138 manual review (−434), 2 repair required, 11,377 passages without proof (−432). Request 5: 917 verified, 661 closed, 861 for review.

## Audit `c0df740c` (11 December, 11:55 UTC, release v948, rule W-416)

Cases: 12,753 verified, 1,979 closed, 174 outside the write scope, 3,138 manual review, 2 repair required (both on Q141747170, held by W-402). Passages: 8,970 verified (+875 MARC 008 fields), 1,817 closed, 10,516 without proof.

## Decisions of 11 December (second set)

- **Q141747170:** the subject `Jewish sermons, Hebrew` and the genre `Personal correspondence` stay removed. Two reviewed decisions in `app/data/gila_final_decisions.json` close the cases; each binds the record and the source value.
- **Other roles:** publish a mentioned person and a sender as a named unknown value. A sender needs letter evidence (W-391). Only 5 of the 175 sender cases have it; the other 170 stay open, because `ממנו` without a letter does not state a sender.
- **Bibliography and inscriptions:** wait; passage rules first.

## Mentioned people and senders (11 December, 14:24–15:42 UTC)

Preview `bcffa1ad`: 121 claims on 73 project manuscripts (116 mentioned people, 5 senders with letter evidence); the W-402 guard held 10 claims. One item first (Q141175745, verified), then batches of 50 and 22: 73 edits on 73 manuscripts, each receipt verified, and no edit outside the batches. Receipts: [mentioned_sender_receipts_2026-12-11.json](gila-live-wikidata-2026-12-06/mentioned_sender_receipts_2026-12-11.json).

Audit `44665159` (15:41 UTC): 12,753 verified, 2,102 closed, 174 outside the write scope, 3,017 manual review, 0 repair required. Passages: 8,970 verified, 1,940 closed, 10,393 without proof. Request 5: 740 for review. Requests 1 to 8 have no status `not_checked` or `repair_required`.

## Audit `eb5a13ba` (11 December, 16:16 UTC, release v950, rule W-417)

Cases: 12,753 verified, 2,102 closed, 174 outside the write scope, 3,017 manual review. Passages: 9,492 verified (+522 MARC 942 holdings), 1,940 closed, 9,880 without proof.

Open after this audit: request 8, 1,215 cases; request 5, 740; request 7, 470; request 3, 265; request 6, 241; request 1, 117; request 2, 1 (Gila's model decision). Open passages: `500` about 4,130; `710` about 965; `942` about 730 (former holdings without a claim); `740` 671; `561` 584; `581` 534; `957` 407; `700` about 500; others.

## Audit `2dc35c99` (11 December, 16:34 UTC, release v951, rule W-418)

Cases: 12,753 verified, 2,102 closed, 174 outside the write scope, 3,017 manual review. Passages: 10,104 verified (+612 MARC 710 holders), 1,940 closed, 9,279 without proof.

## Review tables (11 December)

[review_tables_2026-12-11.html](gila-live-wikidata-2026-12-06/review_tables_2026-12-11.html) lists the 7,159 open items of audit `2dc35c99` in 20 classes, each with a proposed decision, for the user and Gila. It has the 3,018 cases for review and the 4,141 MARC 500 notes without a case. A class closes only after a person reviews it; the decision then goes into `app/data/gila_final_decisions.json` or into an audit rule.

## Audit `a9c174e8` (11 December, 19:34 UTC, release v954, rules W-419 to W-421)

Former holdings so far: one item (Q141175738) and batch 1 (50 manuscripts), each receipt verified; batch 2 (35 manuscripts) waits for a sign-in.

Cases: 12,885 verified, 2,892 closed, 171 outside the write scope, 2,098 manual review, 0 repair required. Passages: 10,355 verified, 2,727 closed, 8,241 without proof.

| Request | Verified | Closed | Outside scope | For review |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2,921 | 7 | 9 | 117 |
| 2 | 1,680 | 92 | 6 | 1 |
| 3 | 708 | 44 | 7 | 265 |
| 4 | 896 | 0 | 1 | 0 |
| 5 | 916 | 1,038 | 49 | 485 |
| 6 | 755 | 105 | 13 | 241 |
| 7 | 3,794 | 79 | 13 | 470 |
| 8 | 1,923 | 1,571 | 76 | 551 |

Rule W-421 verified 133 colophon notes (the estimate was about 230; the others have two equal claims or a claim without the record reference). Request 5 has one verified case less than in `2dc35c99` (916, was 917); the cause is not yet checked.

## Defect in the former-holdings batch (found 11 December)

Audit `a9c174e8` had one verified case less on request 5. Cause: on Q141175885 the planner added a former-owner claim for `Kapah, Joseph` with the shelfmark `Ms. 98` (claim `Q141175885$64AAF79F-9B29-4339-B1ED-2FA0806B36E2`, revision 2581119693), but the item already had this holding as a claim for Yosef Qafih (Q2911194) with the same shelfmark. The names have different spellings, so the name comparison found no match.

A check of all 51 manuscripts of the step (the parent revision of each edit against the new claims) found this one duplicate only. The planner now makes no patch when a claim already has the shelfmark. The duplicate claim on Q141175885 must be removed; a removal needs the user's approval.

## Removal of the duplicate holding on Q141175885 (12 December)

The user approved the removal. Plan: [holding_removal_plan_2026-12-12.json](gila-live-wikidata-2026-12-06/holding_removal_plan_2026-12-12.json). `scripts.remove_wrong_authority_ids` removed the one claim `Q141175885$64AAF79F-9B29-4339-B1ED-2FA0806B36E2` (2581119693 → 2581326703, verified). The claim for Yosef Qafih (Q2911194) with `Ms. 98` did not change. Receipt: [holding_removal_receipt_2026-12-12.json](gila-live-wikidata-2026-12-06/holding_removal_receipt_2026-12-12.json).

The user also approved the five MARC 500 note types of rule W-422.

## Audit `f8acf159` (12 December, 02:01 UTC, release v956, rule W-422)

Cases: 12,886 verified, 2,892 closed, 171 outside the write scope, 2,097 manual review. Request 5 has 917 verified cases again, after the removal of the duplicate on Q141175885. Passages: 10,355 verified, 5,231 closed (+2,504 approved MARC 500 note types), 5,737 without proof.

## Former holdings and extra roles finished (12 December)

- **Former holdings (W-419):** one item, then batches of 50 and 24 (11 of 35 held by the guards): 75 edits on 75 manuscripts, each receipt verified. Each new claim of the last batch was compared with the revision before the edit. Receipts: [former_holding_receipts_2026-12-12.json](gila-live-wikidata-2026-12-06/former_holding_receipts_2026-12-12.json).
- **Extra roles (W-420):** preview `6cc4cdc5` planned 95 claims on 66 manuscripts (50 with a role item, 36 signatories, 9 annotators). One item (Q141175739, compiler), then batches of 50 and 15: 66 edits, each receipt verified, no edit outside the batches. Receipts: [extra_role_receipts_2026-12-12.json](gila-live-wikidata-2026-12-06/extra_role_receipts_2026-12-12.json).

Audit `240a1a81` (05:01 UTC): 12,886 verified, 2,993 closed, 171 outside the write scope, 1,996 manual review. Passages: 10,403 verified, 5,330 closed, 5,590 without proof. Request 5: 383 for review (170 `ממנו` markers, 114 authors, 18 approvers, 25 attributed authors, scribes and others).
