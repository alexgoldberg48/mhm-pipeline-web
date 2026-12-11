# Plan: the remaining work for Gila's nine requests — 11 December 2026

Baseline: audit `2dc35c99` (release v951). State of the work: [gila-100-percent-plan-2026-12-10.md](gila-100-percent-plan-2026-12-10.md). Review tables: [review_tables_2026-12-11.html](gila-live-wikidata-2026-12-06/review_tables_2026-12-11.html).

## 1. Where each request stands

| Request | Verified | Closed or outside scope | Open | Status |
| --- | ---: | ---: | ---: | --- |
| 1. Labels and current shelfmarks | 2,921 | 16 | 117 | review |
| 2. Physical form and model | 1,680 | 98 | 1 | Gila's decision |
| 3. Work identities and links | 708 | 51 | 265 | review |
| 4. Ktiv membership | 896 | 1 | 0 | **complete** |
| 5. People and roles | 917 | 831 | 740 | review |
| 6. Contents and folios | 755 | 118 | 241 | review |
| 7. Dates, places, script, extent | 3,794 | 92 | 470 | review |
| 8. Sources and inscriptions | 1,790 | 1,116 | 1,215 | review |
| 9. Complete report (passages) | 10,104 | 2,100 | 9,279 | open |

"Fixed" means: each case is verified on Wikidata, closed with evidence, or outside the write scope (rule W-411).

## 2. Rules for every step

1. Edit only items that Alexander Goldberg IL (user ID 6935067) created. The run checks the creator again before each write.
2. Order of each write: read-only preview, one item, check, then batches of 50 items at most with `only_qids`.
3. After each batch: check that the contributions of the project account have only the items of the batch.
4. Never add a claim that an earlier revision had (W-402). Never create an item in this plan.
5. A class closes only with evidence: an exact rule, or a reviewed decision in `app/data/gila_final_decisions.json` that binds the record and the source value.
6. After each step: run the audit, record the counts in the plan file, commit. No push to GitHub without the user's word.

## 3. Steps

### Step A — Finish the former holdings (in progress)

- **What:** MARC 942 former holders with their old shelfmark (rule W-419). Preview `631d66ff`: 106 claims on 86 manuscripts. One item is done (Q141175738).
- **How:** run batch 1 (50) and batch 2 (35) with `only_qids`; check the contributions; run the audit.
- **Effect:** about 100 passages of MARC 942 and 710 become verified.
- **Needs:** nothing. Approved on 11 December.

### Step B — Request 5: the other person roles (740 open)

| Class | Count | How to fix |
| --- | ---: | --- |
| Other roles with a role term (signatory `חותם`, approver `מסכים`, attributed author `מיוחס לו`, translator, editor, censor, annotator, witness) | 177 | **Decision B1:** approve the list of roles. Then extend the named-role planner (W-413): P3342 with the role item in P3831, the credited name, the record reference. Each role needs a verified role item (Rule W-26). Write with the batch procedure. |
| Marker `ממנו` without letter evidence | 170 | **Decision B2 (Gila):** what does `ממנו` mean in a record that is not correspondence? If "a text by this person": treat as author of a part, which needs a work. If no claim is correct: add the closure `ambiguous_source_role_W-391` to the audit. |
| No role term (`unassigned`) | 150 | **Decision B3:** close as "no role in the source" (a new closure with the MARC field as evidence), or Gila gives the roles in the review table. |
| Author without a proved work | 114 | Depends on step D. When the work item is decided, the existing author planner links the author (W-311). The rest close with the work decision. |
| Person as subject (MARC 600) | 106 | Publish P921 only when the person item has proof (existing authority rules W-372 to W-398). Else **decision B4:** close as "subject person without a proved item"; W-405 forbids a new person item. |
| Scribe identity | 23 | Review each with the colophon (W-377 to W-381); a named unknown scribe closes by W-413. |

### Step C — Request 8: sources, inscriptions, subjects (1,215 open)

| Class | Count | How to fix |
| --- | ---: | --- |
| Bibliography entries (MARC 581, 510) | 534 | The builder keeps a catalogue code as P528 and the note as evidence. **Decision C1:** (a) close a note without a known publication item by the field fate `evidence`, and (b) for the notes that name a known publication, make a reviewed table "citation → publication item" (like `gila_reviewed_source_proof.json`) and publish P1343 with pages. Start with the 20 most frequent citations. |
| Inscriptions without one pure quotation | 379 | **Corrected on 11 December:** a sample showed that 334 of these notes contain real colophon quotations with omissions, so they must not close as descriptions. Rule W-421 verifies a note when one P1684 claim has its whole text (about 230 cases). The rest (another text on Wikidata, two equal claims, or no claim) need a review of each manuscript. |
| Inscriptions that overlap | 33 | Review each pair in the table; record the one text to publish as a reviewed source proof. |
| Subjects without a mapping or with a copy limit | 118 | Add the missing headings to `SUBJECT_TO_QID` after a live check of each item (W-26). **Decision C2:** approve the mapping list (about 60 headings). A heading with a copy limit stays on the part and closes by decision. |
| Genres without a mapping | 82 | Same as subjects, with `GENRE_LABEL_TO_INSTANCE_QID`. `Censored manuscripts` and `Illustrated works` need evidence (W-73). |
| Access links (MARC 856) | 62 | Compare the URL with P953 on the item; a link that the item has verifies by an exact rule; the others need the holding proof. |
| Smaller groups | 7 | Review each. |

### Step D — Request 3: work identities and links (265 open)

| Class | Count | How to fix |
| --- | ---: | --- |
| Descriptive titles that belong to one record | 234 | **Decision D1 (Gila):** a descriptive title ("collection of sermons") stays on the manuscript and gets no shared work item. Then add the closure `descriptive_title_stays_on_manuscript`. |
| Link targets not resolved | 20 | Resolve each target (redirects, merged items) with the ledger alignment script; re-plan the link. |
| Held links D3, D4, D5 | 8 | Review each with its history; record a decision (add again or stay removed). |
| 63 links only in the ledger | 63 | Database fix only: write the QIDs to the build ledger with `align_legacy_work_ledger.py`. No Wikidata edit. |
| Duplicate `עץ חיים` (Q141950179, Q141991841) | 1 | Both are project items. Merge after a review of their links; the redirect keeps the links. |
| Works deletion request (331 items) and persons request (154), Q141754492 | — | The user posts the requests; record the post. These items are `outside_scope` now. |
| Other | 11 | Review each. |

### Step E — Request 7: places, dates, extent (470 open)

| Class | Count | How to fix |
| --- | ---: | --- |
| Places: related place, or spelling differs from the label | 357 | (1) Related places: an exact rule like W-414 for the role `related place` → P7153 or P1071 with the role "place of attestation" (W-294). (2) Spellings: add a reviewed place table "MARC heading → place item" (start from the live P1071 values; about 60 places); the user approves the table once. |
| Production place without an item | 80 | Same place table; a place without an item stays unpublished and closes by decision. |
| Extent not numeric | 20 | Review; a non-numeric extent closes as source evidence. |
| Date conflicts | 9 | Review each record with Gila. |
| Language scope | 8 | Review each against the scan. |

### Step F — Request 6: contents (241 open)

| Class | Count | How to fix |
| --- | ---: | --- |
| Role with an unclear part | 148 | **Decision F1:** publish the role for the whole manuscript when the record has one work; else it needs the folios from Gila. |
| Uniform titles (MARC 730) | 55 | Extend `gila_reviewed_uniform_titles.json` with the reviewed work item for each title. |
| Stale catalogue edits | 6 | Review each (W-356). |
| Other | 32 | Follow step D. |

### Step G — Request 1: holdings (117 open)

- **What:** 59 records where the shelfmark and the holder cannot be paired, and 58 current holdings for review. Example: Q141746934 has the label of a former holder.
- **How:** make a table of the 117 records with MARC 942 and 710 next to the live label and P217. The user approves the corrections. Then use the existing label and shelfmark repair (`plan_holding_labels`), one item first.

### Step H — Request 9: the passages (9,279 open)

| Field | Open | How to fix |
| --- | ---: | --- |
| `500` notes | 4,141 | Classify each note by its opening words (contents note, colophon description, binding, owner note, general remark). Add the note type to the audit: a type that states a fact links to its case; the other types close as `catalogue_note`. Review 200 random notes first; the user approves the type list. |
| `700`, `600`, `100` | about 1,400 | Follow step B: a passage takes the state of its role case. |
| `581`, `957`, `650`, `655`, `856` | about 1,300 | Follow step C. |
| `942`, `710` former holders | about 1,000 | Step A, and then a rule for the `710` former owner that has the claim from step A. |
| `740` added titles | 671 | Follow step D: an added title links to its work case; a title without a work closes with decision D1. |
| `561` provenance notes | 584 | An exact rule: the note is verified when each owner that it names has a verified former-owner case; else it stays evidence (fate `evidence` after the user's approval). |
| `751` | about 390 | Follow step E. |
| `340`, `730`, `958`, `880`, others | about 380 | `340` (material): link to the P186 case; `880`: follows its linked field (W-276); the others by field fate. |

### Step I — Request 2 and the reply

- **Model decision:** write to Gila: the project keeps one item for the manuscript and one for each work, because the WikiProject Manuscripts model separates them. Her answer goes into the decision file and closes the last case of request 2.
- **Reply to Gila:** a report of each request with the verified claims, the closures and their rules, the items of other accounts that the project did not edit, and the review tables.

## 4. Order and size

| Order | Step | Type | Wikidata edits |
| --- | --- | --- | --- |
| 1 | A. Former holdings | write | 85 manuscripts |
| 2 | H (`561`, `340`, `880`) and C (access links) | audit rules | none |
| 3 | C1, C2 mapping tables; E place table | reviewed tables, then writes | a few hundred claims |
| 4 | B1 other roles | write | about 170 claims |
| 5 | D, F | decisions, then rules and small writes | under 100 claims |
| 6 | G | reviewed corrections | up to 117 items |
| 7 | H (`500` notes) | classification and review | none |
| 8 | I | Gila's answer and the reply | none |

## 5. Decisions that only a person can make

| ID | Who | Question |
| --- | --- | --- |
| B1 | user | Which other roles get a named unknown value? |
| B2 | Gila | The meaning of `ממנו` without a letter. |
| B3 | user or Gila | Close people with no role term, or give the roles. |
| B4 | user | Close subject persons without a proved item. |
| C1 | user | Close bibliography notes as evidence; approve the publication table. |
| C2 | user | Approve the subject and genre mappings. |
| D1 | Gila | Descriptive titles stay on the manuscript. |
| F1 | user or Gila | Roles without folios: whole manuscript or wait. |
| Model | Gila | Separate manuscript and work items. |
