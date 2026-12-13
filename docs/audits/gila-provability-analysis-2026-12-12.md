# Why the open cases are hard to prove — analysis of 12 December 2026

Baseline: audit `5ae12151` (1,995 cases for review, 5,590 passages without proof). The analysis is read-only. It compares each open case with the MARC record, the Mazal authority index, and the live Wikidata item.

## 1. The six root causes

1. **MARC names have no identifier.** None of the 356 open person fields has a `$0` with a VIAF, NLI or GND identifier. A name alone does not identify a person.
2. **The authority files do not decide the identity.** In the Mazal person index, 142 of the 356 names have no record, and 115 have three or more records (homonyms). KIMA is a place authority and has no persons.
3. **Many source fields are free text.** A MARC 500, 581 or 957 note is a sentence of the cataloguer. It states no single fact with one value.
4. **The proof standard is strict.** A case is verified only when the live claim has the exact value, cites the record, and the item has the audited revision.
5. **The source does not state the scope.** A role without folios, a place without a role, and a title that describes one record cannot become an exact claim.
6. **Earlier removals block a new claim.** Rule W-402 holds a claim that an earlier revision had, until a person reviews it.

## 2. Each open class: provable or not

| Class | Cases | Finding | Result |
| --- | ---: | --- | --- |
| Person role, no Mazal record | 142 | no identifier in MARC, no authority record | **not provable** — closed |
| Person role, homonym in Mazal | 115 | three or more persons have the name | **not provable** — closed |
| Person role, one or two Mazal records | 99 | 76 agree on the life dates | provable after a person item is linked or created |
| Descriptive title of one record | 234 | the title names no work | **not provable** — closed |
| Role without folios | 148 | the source gives no part of the manuscript | **not provable** — closed |
| Place without one stated role | 73 | MARC 751 has no role, or two roles | **not provable** — closed |
| Extent that is not a number | 20 | the text has no count of leaves | **not provable** — closed |
| Place in the reviewed table, one role | 174 | 73 planned, about 100 held by W-402 | provable after the place batches and a decision on the held cases |
| Place not in the reviewed table | about 105 | 58 headings wait for a review of the candidate | provable after the review |
| Subject or genre without a mapping | 200 | 66 distinct headings have no Wikidata item in the crosswalk | provable after a reviewed mapping |
| Inscription: the item has another text | 147 | the published text differs from the note | needs a review of each manuscript |
| Inscription: two equal claims | 91 | the item has the text twice | provable after the duplicate is removed |
| Inscription: no claim | 11 | the note is not on the item | provable after a write |
| Access link | 62 | 42 items already have the same URL | provable with an exact rule |
| Holdings | 117 | holder and shelfmark pairs need a correction table | provable after the user's review |
| Uniform titles | 55 | need a reviewed work item | provable after a review |
| Scribes, dates, languages, work targets, stale edits | about 100 | small groups | review each |
| Model decision | 1 | separate manuscript and work items | Gila |

## 3. What was closed on 12 December (user instruction)

The user asked to find the cases that cannot be proved and to remove them from the open list. They are closed with the state `closed` and a reason that starts with `not_provable_`. No Wikidata item was edited.

- By rule (in `wikidata_gila_final_states.py`): descriptive titles, roles without folios, and extents that are not a number.
- By reviewed decision (in `app/data/gila_final_decisions.json`, each bound to the record and the source value, with its evidence): 142 names with no authority record, 115 homonyms, and 73 places without one stated role.

A decision is void when the source value changes. A person item with a proved identifier changes the reason of the case, so the case then leaves the closure.

## 4. What stays open, and why it can be proved

About 1,260 cases stay open because evidence exists or a review can supply it: the places of the reviewed table, the subject and genre mappings, the inscriptions, the access links, the holdings, the uniform titles, the 99 person names with one or two authority records, and the model decision.

## 5. Measured result: audit `369823e4` (12 December, 13:44 UTC, release v958)

| Result | Audit `5ae12151` | Audit `369823e4` |
| --- | ---: | ---: |
| Verified cases | 12,889 | 12,887 |
| Closed with evidence | 2,993 | 3,725 |
| Outside the write scope | 169 | 170 |
| For review | 1,995 | 1,264 |
| Passages without proof | 5,590 | 5,281 |

Open cases by request: 1 — 117; 2 — 1; 3 — 31; 5 — 127; 6 — 93; 7 — 376; 8 — 551. Request 4 is complete.

Request 5 has two verified cases less than in `5ae12151` (915, was 917). The cause is not yet checked.

## 6. Decisions of 12 December and their result

- **Duplicate inscriptions (approved).** The "91 equal claims" were 113 pairs on 113 project manuscripts. One copy had the clean text, the role qualifier P3831 and the record reference. The other copy had doubled quote marks (`""`) from an older export, or no qualifier, and the same reference. 113 copies were removed (one item first, then batches of 50, 50 and 12). All 113 receipts are verified, and the contributions of the project account show only these 113 removals. Plan and receipt: `gila-live-wikidata-2026-12-06/inscription_duplicate_removal_*_2026-12-12.json`.
- **Subject and genre mapping (approved, with `Miscellaneous prayers` → Q1777205).** 15 headings in `app/data/gila_reviewed_headings.json` (Rule W-426). The claims are written later with the batch procedure.
- **Place claims removed in November (approved to add again).** `readd_after_removal` in `app/data/gila_final_decisions.json` names P1071 and P7153 (Rule W-426).

## 7. Inscriptions and passages (12 December, evening)

**Inscriptions (Rule W-428).** 84 open colophon notes were one exact part of a merged P1684 claim (the uploader joins lines with ` | `), and 13 differed only in the outer quote marks or a terminal period. The audit now verifies them. The search also found 78 more duplicate copies in the old export form (`""…""`, no qualifier) on 77 project manuscripts. The user approved the removal; all 77 receipts are verified, and the contributions show only these edits. Plan and receipt: `gila-live-wikidata-2026-12-06/inscription_copy_removal_*_2026-12-12.json`.

**Passages (requirement 9), audit `939ecfd9`: 5,117 open.**

| Group | Passages | Finding | What closes it |
| --- | ---: | --- | --- |
| Unknown holder (`Unknown Library`, `Private Collection`) | 66 | the record already verifies by W-427 | Rule W-429 (done) |
| Holders without an audited Wikidata item | 321 | 78 holders; 30 are private collectors, which the table abstains for by policy | reviewed holder table, then P195 or P127 writes |
| Second numbers of the current holder (`Ms. EMC 852`, `ALM 312`, `Tamani 67`) | 245 | the item has another number of the same holder | decision: publish as more P217 claims, or close as catalogue evidence |
| Catalogue numbers in MARC 942 | 279 | 268 are already a cited P528 claim, without P972 | no catalogue has a Wikidata item; decision: close as evidence, or create 32 catalogue items |
| MARC 561, 340, 500 notes | 2,403 | 1,272 fit proposed types; 927 `500` notes are free descriptions | type decision (`note_types_review_2026-12-12.md`) |
| MARC 740, 730 added titles | 784 | each title needs a work case | linking rule; a title without a work closes as descriptive (W-424) |
| MARC 751 places | 240 | follow the place write | the approved place batches |
| Open cases | 665 | follow their case | the case work |

## 8. Measured result: audit `c3a300ea` (12 December, 20:51 UTC, release v963)

| Result | Audit `939ecfd9` | Audit `d3fe35f2` | Audit `c3a300ea` |
| --- | ---: | ---: | ---: |
| Cases for review or repair | 1,034 | 928 | 928 |
| Passages without proof | 5,117 | 5,011 | 3,400 |
| Verified passages | 10,569 | 10,675 | 10,741 |
| Closed passages | 5,637 | 5,637 | 7,184 |

Rules W-429 to W-431 moved 1,611 passages to a final state (66 verified, 1,545 closed with evidence). W-432 and the volume sets are planned writes; they take effect after the write run.

## 9. Measured result: audits `8075ac31` and `b550ba00` (13 December, releases v964 and v965)

| Passages | `c3a300ea` | `8075ac31` (W-433) | `b550ba00` (W-434, 880) |
| --- | ---: | ---: | ---: |
| Without proof | 3,400 | 2,830 | 2,786 |
| Verified | 10,741 | 11,311 | 11,356 |
| Closed | 7,184 | 7,184 | 7,185 |

W-433 verified exactly the 570 added titles that the measurement found. W-434 and the 880 extension verified 45 more passages: most place passages in records with several 751 fields link to a place case that is still open, because its claim waits for the approved place write.
