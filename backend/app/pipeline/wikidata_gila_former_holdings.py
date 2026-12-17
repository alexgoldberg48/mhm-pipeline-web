"""Publish a former holding from MARC 942: the former holder and its old shelfmark.

A record has one MARC 942 for each holder. A holder is a former owner only when a
MARC 710 or 700 field with the same name has the role "former owner" (the rule of
`_extract_942_holdings`). The claim is P3342 with the role "former owner", the old
shelfmark (P217), the credited name and the record reference (Rules W-294, W-400).
An existing claim for the same former owner gets the shelfmark; no claim is doubled.
A MARC 942 field with the first indicator `5` also names a former holder; when no 700 or
710 field has its spelling, it only adds the shelfmark to an existing claim (W-419).
"""

from __future__ import annotations

from copy import deepcopy

from app.pipeline import marc_occurrences as marc
from app.pipeline.wikidata_gila_final_states import (
    _name_words,
    _snak_text,
    cited_claims,
    claim_names_holder,
    holding_passage_proof,
)
from app.pipeline.wikidata_gila_people_batch import PlannedEdit, _load_items
from app.pipeline.wikidata_reference_reader import ReferenceItemReader
from app.pipeline.wikidata_source_choices import _claim_values
from converter.wikidata.holding_institutions import resolve_holder
from converter.wikidata.item_models import WikidataStatement
from converter.wikidata.property_mapping import Q_FORMER_OWNER_ROLE, nli_reference

_FORMER = ("former owner", "בעלים קודמים")
_CURRENT = ("current owner", "בעלים נוכחיים")


def _holder_roles(record) -> tuple[set[frozenset[str]], set[frozenset[str]]]:
    former, current = set(), set()
    for row in marc.occurrences(record):
        if row["tag"] not in {"700", "710"}:
            continue
        roles = " ".join(marc.values(row, "e")).casefold()
        names = {_name_words(name) for name in marc.values(row, "a")}
        if any(term in roles for term in _CURRENT):
            current |= names
        elif any(term in roles for term in _FORMER):
            former |= names
    return former, current


def former_holders(record) -> set[frozenset[str]]:
    """Return the names with the role "former owner" and without the role "current owner"."""
    former, current = _holder_roles(record)
    return former - current - {frozenset()}


def _shelfmark_snak(mark: str) -> dict:
    return {"snaktype": "value", "property": "P217", "datatype": "string",
            "datavalue": {"value": mark, "type": "string"}}


def _add_shelfmark(patch: dict, mark: str) -> None:
    if not mark:
        return
    shelfmarks = patch.setdefault("qualifiers", {}).setdefault("P217", [])
    if mark not in {_snak_text(snak) for snak in shelfmarks}:
        shelfmarks.append(_shelfmark_snak(mark))
    order = patch.setdefault("qualifiers-order", [])
    if "P217" not in order:
        order.append("P217")


def _published_shelfmarks(manuscript) -> set[str]:
    """Return each shelfmark that an active claim of the manuscript has."""
    claims = manuscript.get("claims") or {}
    marks = {
        _snak_text(claim.get("mainsnak")) for claim in claims.get("P217", [])
        if claim.get("rank") != "deprecated"
    }
    for pid in ("P3342", "P195", "P127", "P276"):
        for claim in claims.get(pid, []):
            if claim.get("rank") != "deprecated":
                marks.update(
                    _snak_text(snak) for snak in (claim.get("qualifiers") or {}).get("P217", [])
                )
    return marks - {""}


def former_holding_patches(record, manuscript, cn, entities, build_claim):
    """Return (patches, held reasons) for the former holdings of one record."""
    from app.pipeline.wikidata_gila_reviewed_links import reviewed_holder_qid

    held = []
    # One patch for each owner: several old shelfmarks of one holder (Sassoon `Ms. 1037` to
    # `Ms. 1040`) are qualifiers of one claim, never two patches of the same claim.
    by_owner: dict[object, dict] = {}
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return [], held
    former, current = _holder_roles(record)
    for row in marc.occurrences(record):
        if row["tag"] != "942":
            continue
        names = [value.strip() for value in marc.values(row, "a")]
        marks = [value.strip() for value in marc.values(row, "z")]
        if len(names) != 1 or len(marks) > 1:
            continue
        name, mark = names[0], (marks[0] if marks else "")
        words = _name_words(name)
        # The first indicator `5` states a former holding (W-432). Without a MARC 700 or 710
        # field of the same spelling, it only adds the shelfmark to an existing claim.
        by_indicator = row["indicators"][0] == "5" and words not in current
        if words in current or not (words in former or by_indicator):
            continue
        if holding_passage_proof(row, manuscript, cn, entities, ("P3342", "P127")):
            continue
        if mark and mark in _published_shelfmarks(manuscript):
            # The shelfmark identifies the holding. A claim with it exists, also when its
            # holder has another spelling (Q141175885: "Kapah, Joseph" and Yosef Qafih).
            continue
        holder_qid = resolve_holder(name).qid
        # Rule W-436: the reviewed holder table names the item of a collector, as in the proof.
        named_qid = holder_qid or reviewed_holder_qid(name)
        owners = [
            claim for claim in cited_claims(manuscript, "P3342", cn)
            if [_snak_text(s) for s in (claim.get("qualifiers") or {}).get("P3831", [])]
            == [Q_FORMER_OWNER_ROLE]
            and claim_names_holder(claim, words, named_qid, entities)
        ]
        if len(owners) > 1 or (owners and (owners[0].get("qualifiers") or {}).get("P217")):
            held.append((marc.source_key(row), "former_owner_claim_needs_review"))
            continue
        if owners and not mark:
            continue
        if owners:
            _add_shelfmark(by_owner.setdefault(owners[0]["id"], deepcopy(owners[0])), mark)
            continue
        if words not in former:
            continue
        key = (holder_qid, words)
        if key in by_owner:
            _add_shelfmark(by_owner[key], mark)
            continue
        statement = WikidataStatement(
            "P3342", holder_qid, "item" if holder_qid else "somevalue",
            qualifiers=[
                {"property": "P1932", "value": name, "type": "string"},
                {"property": "P3831", "value": Q_FORMER_OWNER_ROLE, "type": "item"},
                *([{"property": "P217", "value": mark, "type": "string"}] if mark else []),
            ],
            references=nli_reference(cn),
        )
        by_owner[key] = build_claim(statement)
    return list(by_owner.values()), held


async def plan_former_holdings(cases, records, *, check, build_claim, reader=None):
    reader = reader or ReferenceItemReader()
    manuscripts = {
        case["control_number"]: case["qid"] for case in cases
        if case.get("qid") and case.get("control_number") in records
    }
    entities: dict[str, dict] = {}
    await _load_items(reader, set(manuscripts.values()), entities, check)
    owners = {
        _snak_text(claim.get("mainsnak"))
        for entity in list(entities.values()) for claim in entity.get("claims", {}).get("P3342", [])
    }
    await _load_items(reader, {qid for qid in owners if qid.startswith("Q")}, entities, check)
    plans = []
    for cn, qid in sorted(manuscripts.items()):
        manuscript = entities.get(qid)
        if not manuscript:
            continue
        patches, _ = former_holding_patches(records[cn], manuscript, cn, entities, build_claim)
        if patches:
            plans.append(PlannedEdit(manuscript, patches, [], {qid: manuscript["lastrevid"]}))
    return plans
