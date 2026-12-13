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
| 13 Dec | `6c4516c6` (v969: LC places and headings) | 804 | 1,222 |
| 13 Dec | `99c26ae4` (v970: W-437, person closures) | 690 | 1,134 |
| 13 Dec | `ec0b804b` (v971: W-438 to W-440) | 662 | 1,106 |
| 13 Dec | `6d3a0749` (v972: W-441, field closures) | 600 | 1,020 |
| 13 Dec | `96b637ca` (v973: W-439 fix, W-442) | 574 | 971 |

## Review tables (step 4), 13 December

- `gila-live-wikidata-2026-12-06/uniform_titles_review_2026-12-13.md` — 55 base works of MARC 730: 40 link, 15 close (about 223 passages and cases).
- `gila-live-wikidata-2026-12-06/added_titles_review_2026-12-13.md` — 38 added titles with a work candidate.
- `gila-live-wikidata-2026-12-06/holder_table_review_2026-12-12.md` — the holders, with the collector update of 13 December.
- `gila-live-wikidata-2026-12-06/places_review_2026-12-13.md` — 53 place headings: 38 with an LC-matched item, 4 by search, 11 close.
- `gila-live-wikidata-2026-12-06/headings_review_2026-12-13.md` — 52 subject and genre headings: 23 with an LCSH-matched item, 14 by label, 15 close.

## Handoff (13 December, afternoon)

Done without writes: D1, D2, D3 closures; approved holder, title, place, heading and person tables (W-435, W-436, W-437). Latest deploy: v970.

Next steps, in order:

1. **Person links (37 cases, approved).** `persons_link_plan_2026-12-13.json` has 27 names with one Mazal record and one Wikidata item (P8189 = Mazal ID). Add each case to `app/pipeline/wikidata_reviewed_role_sources.json` (`ReviewedPersonRole`: field, name, field_digest and note_digest from the full MARC on the server, property and role from `_ROLE_QUALIFIERS` and `ROLE_PROPERTIES`, `person_qid`, `authority_id` = Mazal ID). Uncertain roles (`מיוחס לו`, `מעתיק?`) close by D3.
2. **Inscriptions (87 cases):** 55 `inscription_requires_transcription_proof`, 32 `inscription_text_overlap`. Compare each P1684 text with the note; prepare a table (replace the text on a project item, or close).
3. **Holding cases (51):** 26 `holding_associations_require_original_occurrences`, 25 `current_holding_requires_review` (10 wait for Gila).
4. **Small groups (about 78):** access links (17), stale catalogue edits (6), dates (9), language scope (8), work targets (about 30), citations (3); 958 scripts (31 passages), 008 (20 passages).
5. **The write run** (Chrome and the user's sign-in): places, headings, second numbers, volume sets, approved holder and title links. Preview first, then one item, then batches of 50 or fewer.
6. **Gila:** the model, `ממנו`, 10 holder conflicts. Mail: `docs/audits/gila-mail-draft-2026-12-12.md`.
7. **Final D3 closure** of what still has no proof, then the last audit.

## Status before the mail (13 December, evening)

- Everything that needs no write and no answer from Gila is done (rules W-435 to W-442).
- Write preview `5121d599` (v974): 470 project items; 245 eligible cases in requirement 7 and 99 in requirement 8; 51 + 3 planned edits held for review (W-402 guard or history). The write run needs Chrome and the user's sign-in: preview, one item, then batches of 50 or fewer.
- The mail (`gila-mail-draft-2026-12-12.md`) asks four questions: the model, `ממנו`, the 10 holder conflicts, and MARC 942 indicator 6 (about 70 passages).
- After the writes and the answers: one final audit, then D3 for what still has no proof.

