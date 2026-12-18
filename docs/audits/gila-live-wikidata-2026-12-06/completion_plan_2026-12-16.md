# Gila audit — plan to complete all 9 requirements (2026-12-16)

Source: audit job `13509731` (after write batches 12–13). Open = manual_review + repair_required.
Passages = MARC passages without proof (`not_checked`). Decisions D1–D3 and the approved review
tables still apply. Gila is the last step: only her four questions wait for her.

| # | Requirement | Open now | Target after phase A | Waits for |
|---|---|---:|---:|---|
| 1 | Labels and shelfmarks | 29 | 19 | Q3 (10 label conflicts) |
| 2 | Physical form and model | 1 | 1 | Q1 (the model) |
| 3 | Work identity and links | 0 | 0 | — |
| 4 | Ktiv project | 0 | 0 | — |
| 5 | Persons and roles | 28 | ≤ 7 | Q2 ("(ממנו)" not in a letter) |
| 6 | Content and folios | 1 | 0 | — |
| 7 | Dates, places, languages, script, extent | 11 | 0 | — |
| 8 | Sources, bibliography, inscriptions | 9 | 0 | — |
| 9 | All MARC passages | 206 passages | ≈ 75–90 | Q4 (942 indicator 6) and the cases above |

## Phase A — finish everything that does not need Gila

Each step: read-only preview → one item → batch of ≤ 50 → contribution check (only items created by
Alexander Goldberg IL, no re-add after a removal by another editor).

### A1. Requirement 1 (29 → 19)
- **Q141747252** (2 cases): remove the placeholder P217 `Ms. EMC ----` that batch 12 wrote (W-447). One edit by the user.
- **Q141747146, Q141747638** (4 cases): not Gila conflicts. Check the MARC 942/710 pairing; write the
  missing holding claim or close by D3 with the reason.
- **Q141175885, Q141748124** (4 cases): MARC has only a microfilm number (F 32325 / F 32326) and no
  resolved current holder (W-336). Close by D3: `not_provable: no current holder in MARC`.
- **10 conflict records** (19 cases): wait for Q3.

### A2. Requirement 5 (28 → ≤ 7)
- **21 person-authority cases**: one last authority round (Mazal, VIAF, LC, GND). Link when one exact
  authority proves the person (W-438); else close by D3 (`not_provable: no authority record` or `homonym`).
  No new person items.
- **7 role cases**: the cases whose role term is `(ממנו)` in a record that is not a letter wait for Q2;
  the others get the reviewed role (W-420) or close by D3.

### A3. Requirement 6 (1 → 0)
- **Q141747640**: the approved uniform title has the state `approved_uniform_title_waits_for_write`, but
  the planner made no patch. Find why, fix the planner, write the claim.

### A4. Requirement 7 (11 → 0)
- **10 MARC 751 place cases** (Hamburg, Buchach, Mayen, Chełm, Radomsko, …): link through the reviewed
  place table when the Wikidata place has the matching LC ID (W-437); else close by D3
  (`not_provable: no place role` or `no matching place item`).
- **1 production place**: the same rule.

### A5. Requirement 8 (9 → 0)
- **3 heading cases** (MARC 650 on Q141746950 and Q141175772): the P921 claims were removed by another
  editor (W-402) or have no Wikidata item. Close by D3. (Q141175772 is a conflict record; the heading
  case does not depend on Q3.)
- **4 inscription cases** (957): verify one cited P1684 with the exact text (W-428/W-439), or add it
  (W-440), or close by D3 when the note is a description and not a transcription.
- **2 access links** (856): the IRHT link → P973 with the record reference (W-441). The Sotheby's
  auction link is not a holding link → close as catalogue evidence (D1).

### A6. Requirement 9 — passages (206 → ≈ 75–90)
- **59 passages with an open source case** follow their case: they close with A1–A5.
- **13 MARC 740 + 1 MARC 730 titles**: D2 — link to an existing work (P1574, W-433) or close.
- **14 MARC 710 owners without a case**: extend the approved holder table (W-436) or close by D3.
- **MARC 942 passages without a case**, other than indicator 6: indicator-4 numbers that the planner
  held (Schocken KAB/SH, Prague INV, Eilat, the placeholder, the microfilm items) → write the second
  number when the holder resolves (W-432) or close by D3.
- **1 MARC 880 passage**: close as evidence (the romanized form of a linked field, W-276).
- **71 MARC 942 indicator-6 passages**: wait for Q4.

### A7. Audit
Run the full audit (`gila_start.py`). Expected: about 27 open cases (19 for Q3, 1 for Q1, ≤ 7 for Q2)
and about 75–90 passages (71 for Q4 plus their linked cases).

## Phase B — the mail to Gila (last step)
Update the report and the mail with the phase A numbers. Send only the four questions. Each question
names the items, the MARC evidence, and the proposed default decision:
1. **Q1 — the model**: one item for the manuscript and one item for each work (WikiProject Manuscripts).
2. **Q2 — "(ממנו)" outside a letter**: 165 MARC 700 fields in 106 records (for example `לוריא, יצחק (ממנו)`).
   Corrected 2026-12-17: the proposed default is "the manuscript has a text by this person" — P50 on an
   existing work item with the record reference, no claim on the manuscript. Not former owner.
3. **Q3 — 10 label conflicts**: proposed default: the label follows the resolved current MARC 942 (W-399).
4. **Q4 — 942 indicator 6**: proposed default: another number at the same holder, like indicator 4 (W-432).

## Phase C — apply the answers
Write or close per answer (same write procedure), run the final audit, and confirm all 9 rows at
`הושלם`: 0 open cases and 0 passages without proof.

## Result of phase A (audit `eec5e172`, 2026-12-18)

Write batches 14–15 (13 verified edits, 0 problems) and the audit fixes W-451 and the W-447 passage
closure. Phase A is complete. Every open row waits for one of the four questions.

| # | Requirement | Open cases | Passages | Waits for |
|---|---|---:|---:|---|
| 1 | Labels and shelfmarks | 23 | 91 | Q3 (19 cases in 10 records), Q4 (4 cases, RSL) |
| 2 | Physical form and model | 1 | 0 | Q1 |
| 5 | Persons and roles | 0 | 7 | Q3 (710 fields of the conflict records) |
| 8 | Sources, bibliography, inscriptions | 2 | 92 | Q3 (Q141175772 headings) |
| 3, 4, 6, 7 | — | 0 | 0 | — |
| all | total | 26 | 99 | 69 passages with 942 indicator 6 and 5 with indicator 2 or 7 (Q4); 4 RSL (Q4); 19 conflict and 2 unknown-holder passages (Q3) |

A passage can count for several points (1 and 8), so the point columns add up to more than 99.

On 2026-12-17 Prof. Prebor edited the work Q141175530 herself (16 edits as "Gila BIU"). Her edits
stay; the audit follows them (W-451).
