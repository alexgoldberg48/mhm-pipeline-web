# Plan to get 0 open cases and 0 passages without proof — 13 December 2026

**Goal.** Audit result: 0 cases for review or repair, and 0 passages without proof. Each case and each passage ends as `verified`, `closed` with evidence, or `outside_scope`.

**Start point:** audit `b550ba00` (release v965): 928 open cases (865 `manual_review`, 63 `repair_required`), 2,786 passages without proof.

**The constraints stay the same.** Only items that Alexander Goldberg IL created are edited. No new person or work items. No claim is added again after a removal, except P1071 and P7153. Each write: preview, one item, batches of 50 or fewer.

## Why 0 needs a closure rule

A write or a review proves most cases. Some cases can never be proved: no Wikidata property holds the value, or the value needs an item that we may not create. Without a final closure rule, these cases stay open forever. So the plan has a final step (step 6): a case that still has no proof after its review closes with a `not_provable_` reason and its evidence. Nothing on Wikidata changes for it.

## Where the 928 cases and 2,786 passages are

| Group | Cases | Passages | What brings it to 0 | Step |
| --- | ---: | ---: | --- | --- |
| Free notes MARC 500, 561, 340 (no Wikidata property) | — | 1,126 | close as catalogue evidence (decision D1) | 1 |
| Added titles 740 and 730 without a work item | 55 uniform titles | about 250 | link to an existing work, else close (decision D2) | 1, 4 |
| Places 751 (reviewed table and production places) | 359 | about 290 | the approved place write; review 58 headings; close the rest | 3, 4, 6 |
| Subjects and genres 650, 655 | 107 | 169 | the approved write (15 headings); review the others; close the rest | 3, 4, 6 |
| Holdings 942 and 710 | 51 | about 590 | second numbers and volume sets (write); holder table (review, then write); Gila conflicts | 3, 4, 5 |
| Inscriptions 957 | 150 | 83 | add missing notes (write); review 87 different texts | 3, 4 |
| Persons 100 and 700 | 127 | 121 | link to an existing person item after a date check; close the rest | 4, 6 |
| Small fields (958, 008, 880, 041, 541, 246, 110) | — | about 82 | a rule for each field, or close | 2 |
| Small case groups (access links, stale edits, dates, language, work targets, citation) | about 78 | about 40 | a rule or a review of each case | 2, 4 |
| The model decision | 1 | — | Gila | 5 |
| Passages that follow an open case | — | (inside the rows above) | close with their case | — |

## Steps

**Step 1 — Your decisions (no writes).** D1, D2 and D3 below. I write them into `gila_final_decisions.json` and the rules. Effect: about 1,380 passages close.

**Step 2 — Rules for the small groups (code, no writes).** Scripts (958 → P9302 or close), date types other than `s` (008), languages (041), sources of acquisition (541), the 21 romanized titles not on Wikidata, access links that wait for a holding, the 6 stale catalogue edits, the 3 citations that differ. Then deploy and audit.

**Step 3 — The approved write run (needs Chrome and your sign-in).** Places with the re-added P1071 and P7153 (about 171 claims), subjects and genres (62), second numbers with ranks (127 + 115), volume shelfmarks (14), missing inscriptions. Then audit.

**Step 4 — Your reviews, then writes.** The holder table (78 holders). The 58 place headings and the subject and genre headings without a mapping. The 55 uniform titles. The 87 inscriptions with another text. The 127 persons (link only to an existing item). I prepare each table; you approve rows; I write the approved rows. Then audit.

**Step 5 — Gila.** The model, `ממנו`, and the 10 holder conflicts (25 cases). The mail is ready: `docs/audits/gila-mail-draft-2026-12-12.md`.

**Step 6 — Final closure.** Each case that still has no proof gets a `not_provable_` reason with its evidence (D3). Final audit: 0 and 0.

## Decisions (approved by the user on 13 December 2026)

- **D1.** Close the 1,126 free notes (MARC 500, 561, 340) as catalogue evidence. Wikidata has no property for a free note.
- **D2.** A 740 or 730 title without an existing work item closes as `not_provable_no_work_item`. We may not create work items (W-405, W-406).
- **D3.** After its review, a case without proof closes with a `not_provable_` reason (step 6).

## Progress

| Date | Audit | Open cases | Passages without proof |
| --- | --- | ---: | ---: |
| 13 Dec | `b550ba00` | 928 | 2,786 |
| 13 Dec | `72457020` (v966: D1, D2 titles, collectors) | 929 | 1,550 |
| 13 Dec | `4b07944f` (v968: approved holders and titles, W-436) | 903 | 1,321 |

## Review tables (step 4), 13 December

- `gila-live-wikidata-2026-12-06/uniform_titles_review_2026-12-13.md` — 55 base works of MARC 730: 40 link, 15 close (about 223 passages and cases).
- `gila-live-wikidata-2026-12-06/added_titles_review_2026-12-13.md` — 38 added titles with a work candidate.
- `gila-live-wikidata-2026-12-06/holder_table_review_2026-12-12.md` — the holders, with the collector update of 13 December.
- `gila-live-wikidata-2026-12-06/places_review_2026-12-13.md` — 53 place headings: 38 with an LC-matched item, 4 by search, 11 close.
- `gila-live-wikidata-2026-12-06/headings_review_2026-12-13.md` — 52 subject and genre headings: 23 with an LCSH-matched item, 14 by label, 15 close.
