"""Publish a MARC 751 place through the reviewed place table (Rule W-423).

A place of writing is P1071. A related place is P7153 with the role "place of
attestation" (Rule W-294). The table maps the exact catalogue heading to one place
item; the user approved each row. No item is created.
"""

from __future__ import annotations

from app.pipeline import marc_occurrences as marc
from app.pipeline.wikidata_gila_facts import _live_claims
from app.pipeline.wikidata_gila_people import _qualifier_values
from app.pipeline.wikidata_gila_people_batch import PlannedEdit, _load_items
from app.pipeline.wikidata_gila_reviewed_places import reviewed_places
from app.pipeline.wikidata_reference_reader import ReferenceItemReader
from app.pipeline.wikidata_source_choices import _claim_values
from converter.wikidata.item_models import WikidataStatement
from converter.wikidata.property_mapping import Q_PLACE_OF_ATTESTATION, nli_reference

PLACE_OF_WRITING, RELATED_PLACE = "place of writing", "related place"


def place_role(record, heading: str) -> str | None:
    """Return the one role of the one MARC 751 field with this heading, else None."""
    rows = [
        row for row in marc.occurrences(record)
        if row["tag"] == "751" and [v.strip() for v in marc.values(row, "a")] == [heading]
    ]
    roles = [v.strip().casefold() for row in rows for v in marc.values(row, "e")]
    return roles[0] if len(rows) == 1 and len(roles) == 1 else None


def place_patch(record, manuscript, cn, heading, build_claim):
    """Return (patch, held reason) for one catalogue place of one manuscript."""
    qid = reviewed_places().get(heading.strip())
    role = place_role(record, heading.strip())
    if not qid or set(_claim_values(manuscript, "P3959")) != {cn}:
        return None, None
    if role == PLACE_OF_WRITING:
        if _live_claims(manuscript, "P1071"):
            return None, "production_place_claim_exists"
        places = [
            row for row in marc.occurrences(record) if row["tag"] == "751"
            and [v.strip().casefold() for v in marc.values(row, "e")] == [PLACE_OF_WRITING]
        ]
        if len(places) != 1:
            return None, "several_places_of_writing"
        statement = WikidataStatement("P1071", qid, "item", references=nli_reference(cn))
    elif role == RELATED_PLACE:
        if any(claim["value"] == qid for claim in _live_claims(manuscript, "P7153")):
            return None, "related_place_claim_exists"
        statement = WikidataStatement(
            "P7153", qid, "item",
            qualifiers=[{"property": "P3831", "value": Q_PLACE_OF_ATTESTATION, "type": "item"}],
            references=nli_reference(cn),
        )
    else:
        return None, "place_role_not_stated"
    return build_claim(statement), None


def related_place_claim(manuscript, qid: str):
    """Return the claims that state this related place with the role of Rule W-294."""
    return [
        claim for claim in _live_claims(manuscript, "P7153")
        if claim["value"] == qid
        and _qualifier_values(claim, "P3831") == [Q_PLACE_OF_ATTESTATION]
    ]


def _place_cases(cases):
    return [
        case for case in cases
        if case.get("reason") == "source_identity_or_scope_requires_review"
        and case.get("points") == [7] and str(case.get("source_field")) == "751"
        and case.get("qid") and case.get("source_value")
    ]


def place_plans(cases, records, entities, build_claim, inventory=None):
    groups: dict[str, list] = {}
    for case in _place_cases(cases):
        cn, qid = case["control_number"], case["qid"]
        manuscript = entities.get(qid)
        if cn not in records or not manuscript:
            continue
        heading = str(case["source_value"])
        patch, held = place_patch(records[cn], manuscript, cn, heading, build_claim)
        if held and inventory is not None and case["case_id"] in inventory:
            inventory[case["case_id"]].update(reason=held, status="needs_review")
        if patch:
            groups.setdefault(qid, []).append((patch, case["case_id"]))
    return [
        PlannedEdit(
            entities[qid], [patch for patch, _ in rows], [case_id for _, case_id in rows],
            {qid: entities[qid]["lastrevid"]},
        )
        for qid, rows in groups.items()
    ]


async def plan_places(cases, records, *, check, build_claim, inventory=None, reader=None):
    reader = reader or ReferenceItemReader()
    entities: dict[str, dict] = {}
    await _load_items(reader, {case["qid"] for case in _place_cases(cases)}, entities, check)
    return place_plans(cases, records, entities, build_claim, inventory)
