"""Phase A of the Gila completion plan: one read-only pass over the latest audit (2026-12-16).

For each open case and each passage without proof, the pass gives one outcome:

* ``decision`` — a D1/D2/D3 closure row for ``app/data/gila_final_decisions.json``,
  bound to the record, the source value and (for a case) the item;
* ``write`` — an edit that the repair job must make (listed, never sent from here);
* ``gila`` — the case waits for one of the four questions (Q1–Q4);
* ``follows`` — a passage that closes with its source case;
* ``user`` — a step only the user can do;
* ``review`` — no rule applies; the row prints its evidence.

Run on Heroku (Mazal and the audit job are in Postgres):
    python -m scripts.gila_phase_a --job <audit job id> --out /tmp/phase_a.json
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import uuid

import httpx

REVIEWER, DATE = "Alexander Goldberg", "2026-12-16"
USER_AGENT = "MHMPipeline-audit/1.0 (https://github.com/alexgoldberg/mhm-pipeline)"
CREATOR = "Alexander Goldberg IL"
# The ten records of Gila's question 3 (label conflicts).
CONFLICTS = frozenset({
    "Q141746934", "Q141746993", "Q141747255", "Q141747256", "Q141175772", "Q141747637",
    "Q141175886", "Q141748442", "Q141747633", "Q141748161",
})
PLACEHOLDER_QIDS = frozenset({"Q141747252"})  # W-447: the user removes `Ms. EMC ----`
HOLDING_REASONS = {"holding_associations_require_original_occurrences", "current_holding_requires_review"}
CURRENT_ROLE = ("current owner", "בעלים נוכחיים")
RELATION_ROLES = {"sender", "recipient"}  # from "(ממנו)" / "(אליו)": question 2 outside a letter


def _values(row, code):
    return [sub["value"] for sub in row.get("subfields") or [] if sub.get("code") == code]


def _occurrences(record):
    return record.get("marc_occurrences") or []


def _is_letter(record) -> bool:
    text = " ".join(
        value for row in _occurrences(record) if row["tag"] in ("245", "655", "300", "500")
        for sub in row.get("subfields") or [] for value in [sub.get("value") or ""]
    )
    return bool(re.search(r"מכתב|אגרת|letter|correspondence", text, re.IGNORECASE))


def _current_942(record) -> list[str]:
    current = {
        name.strip() for row in _occurrences(record) if row["tag"] == "710"
        and any(term in " ".join(_values(row, "e")).casefold() for term in CURRENT_ROLE)
        for name in _values(row, "a")
    }
    return [
        mark for row in _occurrences(record) if row["tag"] == "942" and (row.get("indicators") or [""])[0] == "1"
        and any(name.strip() in current for name in _values(row, "a")) for mark in _values(row, "z")
    ]


def decision(row, reason, state="closed"):
    out = {"case_id": row["case_id"], "state": state, "reason": reason, "reviewer": REVIEWER, "date": DATE,
           "control_number": row.get("control_number")}
    if row.get("source_value"):
        out["source_value"] = row["source_value"]
    else:
        out["source_value_absent"] = True
    if row.get("qid"):
        out["qid"] = row["qid"]
    return {"outcome": "decision", "decision": out}


async def mazal_counts(names: set[str]) -> dict[str, int]:
    from sqlalchemy import text

    from app.db import session_scope
    from converter.authority.mazal_index import MazalIndex

    normalized = {name: MazalIndex.normalize_name(name) for name in names}
    async with session_scope() as db:
        rows = await db.execute(text("""
            SELECT n.normalized_name, COUNT(DISTINCT n.nli_id)
            FROM mazal_name_index n
            WHERE n.normalized_name = ANY(CAST(:names AS text[])) AND n.entity_type = 'person'
            GROUP BY n.normalized_name
        """), {"names": sorted(set(normalized.values()))})
        found = dict(rows.all())
    return {name: int(found.get(norm, 0)) for name, norm in normalized.items()}


async def removed_by_other_editor(client: httpx.AsyncClient, qid: str, value: str) -> bool:
    """True when an editor other than the project account removed this claim value (W-402)."""
    response = await client.get("https://www.wikidata.org/w/api.php", params={
        "action": "query", "prop": "revisions", "titles": qid, "rvlimit": "50", "rvprop": "user|content",
        "rvslots": "main", "format": "json", "formatversion": "2",
    })
    revisions = response.json()["query"]["pages"][0].get("revisions") or []
    had = False
    for newer, older in zip(revisions, revisions[1:]):
        if f'"{value}"' in older["slots"]["main"]["content"] and f'"{value}"' not in newer["slots"]["main"]["content"]:
            had = True
            if newer.get("user") != CREATOR:
                return True
    return False


async def main(job_id: str, out: Path) -> int:
    from app.db import session_scope
    from app.models.run_job import RunJob
    from app.pipeline.wikidata_gila_audit_job import gila_cases, gila_people_marc
    from app.pipeline.wikidata_gila_holding_sets import second_numbers

    async with session_scope() as db:
        job = await db.get(RunJob, uuid.UUID(job_id))
        cases = gila_cases(job)
        records = gila_people_marc(job)
    open_cases = [c for c in cases if c.get("disposition") in ("manual_review", "repair_required")
                  and not c["case_id"].startswith("passage:")]
    passages = [c for c in cases if c["case_id"].startswith("passage:") and c.get("disposition") == "not_checked"]
    person_names = {c["source_value"] for c in open_cases if c["reason"] == "person_authority_needs_evidence"}
    counts = await mazal_counts(person_names) if person_names else {}

    results = []
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
        for c in open_cases:
            reason, qid, record = c["reason"], c.get("qid"), records.get(str(c.get("control_number")), {})
            if reason == "manuscript_work_model_requires_decision":
                outcome = {"outcome": "gila", "question": 1}
            elif reason in HOLDING_REASONS:
                if qid in CONFLICTS:
                    outcome = {"outcome": "gila", "question": 3}
                elif qid in PLACEHOLDER_QIDS:
                    outcome = {"outcome": "user", "action": "remove P217 `Ms. EMC ----` (W-447)"}
                elif not _current_942(record):
                    outcome = decision(c, "not_provable_no_current_holding_in_marc_W-336")
                else:
                    outcome = {"outcome": "review", "evidence": {"current_942": _current_942(record)}}
            elif reason == "person_authority_needs_evidence":
                n = counts.get(c["source_value"], 0)
                outcome = decision(c, "not_provable_no_authority_record" if n == 0 else
                                   "not_provable_homonym_in_authority_file" if n > 1 else
                                   "not_provable_no_wikidata_person_item_W-405")
                outcome["mazal_records"] = n
            elif reason == "person_role_needs_evidence":
                if c.get("person_role") in RELATION_ROLES and not _is_letter(record):
                    outcome = {"outcome": "gila", "question": 2}
                else:
                    outcome = decision(c, "not_provable_role_without_proof_D3")
            elif reason in ("source_identity_or_scope_requires_review", "production_place_not_resolved"):
                outcome = decision(c, "not_provable_place_without_lc_matched_item")
            elif reason == "source_statement_missing" and c.get("property") == "P921":
                removed = await removed_by_other_editor(client, qid, str(c.get("expected_value")))
                # A heading with a matched item and no removal by another editor is a write (W-412).
                outcome = (decision(c, "claim_removed_by_other_editor_stays_removed_W-402") if removed
                           else {"outcome": "gila", "question": 3} if qid in CONFLICTS
                           else {"outcome": "write", "property": "P921", "value": c.get("expected_value")})
            elif reason == "access_link_requires_holding_proof":
                outcome = ({"outcome": "write", "property": "P973", "value": c["source_value"]}
                           if "irht.cnrs.fr" in str(c.get("source_value")) else
                           decision(c, "auction_listing_is_catalogue_evidence_D1"))
            elif reason == "inscription_requires_transcription_proof":
                outcome = {"outcome": "review", "evidence": {"text": c.get("source_value")}}
            elif reason == "approved_uniform_title_waits_for_write":
                outcome = {"outcome": "write", "property": "P1574", "value": "approved uniform title (730)"}
            else:
                outcome = {"outcome": "review"}
            results.append({"kind": "case", "case_id": c["case_id"], "qid": qid, "reason": reason,
                            "points": c.get("points"), **outcome})

        for p in passages:
            tag = str(p.get("source_field") or "").split(":")[0]
            record = records.get(str(p.get("control_number")), {})
            if p.get("reason") == "source_case_open":
                outcome = {"outcome": "follows"}
            elif tag == "942":
                occ = int(str(p.get("source_key") or "942:0").split(":")[1])
                row = next((r for r in _occurrences(record) if r["tag"] == "942" and r.get("occurrence") == occ), None)
                indicator = (row.get("indicators") or [""])[0] if row else ""
                if indicator == "6":
                    outcome = {"outcome": "gila", "question": 4}
                elif indicator == "4" and second_numbers(record) is None:
                    outcome = decision(p, "not_provable_second_number_holder_not_resolved_W-432")
                elif p.get("qid") in CONFLICTS:
                    outcome = {"outcome": "gila", "question": 3}
                else:
                    outcome = {"outcome": "review", "evidence": {"indicator": indicator}}
            elif tag == "710":
                outcome = decision(p, "not_provable_owner_not_in_reviewed_holder_table_W-436")
            elif tag in ("740", "730"):
                outcome = decision(p, "not_provable_no_work_item")
            elif tag == "880":
                outcome = decision(p, "romanized_linked_field_evidence_W-276")
            else:
                outcome = {"outcome": "review"}
            results.append({"kind": "passage", "case_id": p["case_id"], "qid": p.get("qid"), "field": tag,
                            "points": p.get("points"), "source_value": p.get("source_value"), **outcome})

    summary = Counter((r["kind"], r["outcome"]) for r in results)
    by_point = defaultdict(Counter)
    for r in results:
        for point in r.get("points") or [9]:
            by_point[point if r["kind"] == "case" else 9][r["outcome"]] += 1
    out.write_text(json.dumps({"job": job_id, "results": results}, ensure_ascii=False, indent=1))
    print("SUMMARY", dict(summary))
    for point in sorted(by_point):
        print("POINT", point, dict(by_point[point]))
    for r in results:
        if r["outcome"] in ("review", "write", "user"):
            print("ROW", r["kind"], r["outcome"], r.get("qid"), r.get("reason") or r.get("field"),
                  json.dumps(r.get("evidence") or r.get("value") or r.get("action") or "", ensure_ascii=False)[:160])
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--job", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.job, args.out)))
