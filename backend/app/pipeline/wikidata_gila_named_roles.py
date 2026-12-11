"""Publish an attested former owner or recipient without a guessed identity.

Rule W-400 keeps an attested MARC 700 role as a named unknown value: the role
property, ``somevalue``, the exact credited name in P1932, the role in P3831, and
the record reference. No person item is created (W-405). Rule W-413 then makes the
audit case final. Rule W-402 holds a role whose name an earlier revision had.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from app.pipeline import marc_occurrences as marc
from app.pipeline.wikidata_gila_facts import _live_claims
from app.pipeline.wikidata_gila_linked_people import ROLE_PROPERTIES, _eligible_role
from app.pipeline.wikidata_gila_people import (
    _ROLE_QUALIFIERS,
    _heading,
    _qualifier_values,
    _row_roles,
)
from app.pipeline.wikidata_gila_people_batch import (
    PlannedEdit,
    _load_items,
    _preflight_reason,
    _source_fields,
)
from app.pipeline.wikidata_reference_reader import ReferenceItemReader
from app.pipeline.wikidata_source_choices import _claim_values
from converter.wikidata.item_models import WikidataStatement
from converter.wikidata.property_mapping import nli_reference

NAMED_UNKNOWN_ROLES = frozenset({
    "former owner", "recipient", "sender", "mentioned",
    # Decision of 2026-12-11: a signatory and an annotator have their own property;
    # the other roles are P3342 with a role item.
    "חותם", "מעיר", "מתרגם", "translator", "censor", "עורך", "עד", "מלקט",
})
_QUALIFYING_SUBFIELDS = ("0", "1", "3", "5", "j", "n", "p", "t", "u", "x", "y", "z")


def _role_ids(role: str) -> tuple[str, str | None]:
    """Return the property and the role qualifier; a mentioned person has no role qualifier."""
    return ROLE_PROPERTIES.get(role, "P3342"), _ROLE_QUALIFIERS.get(role)


def _has_letter_evidence(record) -> bool:
    """Rule W-391: `ממנו` is a sender only in a record that the catalogue calls correspondence."""
    return any(
        value.strip().rstrip(".").casefold() == "personal correspondence"
        for row in marc.occurrences(record) if row["tag"] == "655"
        for value in marc.values(row, "a")
    )


def _eligible_named_role(record, field, variants, role) -> bool:
    if role in ROLE_PROPERTIES:
        return _eligible_role(field, variants, role)
    return (
        field["tag"] == "700" and field["indicators"][1] != "2"
        and role in _row_roles(field, variants)
        and not any(marc.values(v, code) for v in variants for code in _QUALIFYING_SUBFIELDS)
        and not any("?" in name or "？" in name for v in variants for name in marc.values(v, "a"))
        and (role != "sender" or _has_letter_evidence(record))
    )


def _candidates(cases):
    return [
        case for case in cases
        if case.get("reason") == "person_role_needs_evidence"
        and case.get("person_role") in NAMED_UNKNOWN_ROLES and case.get("qid")
    ]


def _role_names(claims: Mapping[str, object], pid: str, role_qid: str | None) -> set[str]:
    entity = {"claims": claims}
    return {
        _heading(name) for claim in _live_claims(entity, pid)
        if _qualifier_values(claim, "P3831") == ([role_qid] if role_qid else [])
        for name in _qualifier_values(claim, "P1932")
    }


def history_role_names(revisions) -> set[tuple[str, str, str]] | None:
    """Reduce a history to the (property, role, name) keys that any revision had.

    The planner keeps only these keys, because the full history of each manuscript
    does not fit in the memory of the dyno.
    """
    if revisions is None:
        return None
    return {
        (*_role_ids(role), name)
        for row in revisions for role in NAMED_UNKNOWN_ROLES
        for name in _role_names(row["claims"], *_role_ids(role))
    }


def named_unknown_role_plans(cases, records, entities, histories, build_claim, inventory=None):
    """Return one append-only plan for each manuscript, or hold the case with a reason."""
    groups: dict[str, dict] = defaultdict(dict)
    selected = _candidates(cases)
    bound = set()
    for case, cn, role, display, record, field, variants, _ in _source_fields(selected, records):
        bound.add(case["case_id"])
        manuscript = entities.get(case["qid"]) or {}
        pid, role_qid = _role_ids(role)
        name = _heading(display)
        history = histories.get(case["qid"])
        exact = set(_claim_values(manuscript, "P3959")) == {cn}
        if not _eligible_named_role(record, field, variants, role) or not exact:
            _preflight_reason(inventory, case["case_id"], "named_role_scope_unproven", review=True)
            continue
        if any(
            _heading(value) == name for claim in _live_claims(manuscript, pid)
            for value in _qualifier_values(claim, "P1932")
        ):
            _preflight_reason(inventory, case["case_id"], "named_role_claim_exists", review=True)
            continue
        if history is None:
            _preflight_reason(
                inventory, case["case_id"], "manuscript_history_unavailable", review=True,
            )
            continue
        if (pid, role_qid, name) in history:
            _preflight_reason(inventory, case["case_id"], "removed_role_W-402", review=True)
            continue
        key = (pid, role_qid, name)
        rows = groups[manuscript["id"]]
        if key in rows:
            rows[key][1].append(case["case_id"])
            continue
        statement = WikidataStatement(
            pid, None, "somevalue",
            qualifiers=[
                {"property": "P1932", "value": display, "type": "string"},
                *([{"property": "P3831", "value": role_qid, "type": "item"}] if role_qid else []),
            ],
            references=nli_reference(cn),
        )
        rows[key] = (build_claim(statement), [case["case_id"]])
    for case in selected:
        if case["case_id"] not in bound:
            _preflight_reason(
                inventory, case["case_id"], "named_role_source_field_unbound", review=True,
            )
    return [
        PlannedEdit(
            entities[qid], [patch for patch, _ in rows.values()],
            [case_id for _, ids in rows.values() for case_id in ids],
            {qid: entities[qid]["lastrevid"]},
        )
        for qid, rows in groups.items() if rows
    ]


async def plan_named_unknown_roles(
    cases, records, *, check, build_claim, inventory=None, reader=None,
):
    reader = reader or ReferenceItemReader()
    qids = sorted({case["qid"] for case in _candidates(cases)})
    entities: dict[str, dict] = {}
    await _load_items(reader, qids, entities, check)
    histories = {}
    for qid in qids:
        await check()
        try:
            histories[qid] = history_role_names(await reader.revision_claims(qid))
        except ValueError:
            histories[qid] = None
    return named_unknown_role_plans(cases, records, entities, histories, build_claim, inventory)
