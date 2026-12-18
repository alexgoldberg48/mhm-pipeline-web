"""Give each open case of Gila's audit a final state that has evidence (Rule W-411).

The audit keeps four final states:

* ``verified``: the public item has the claim at the current revision.
* ``closed``: the source has no value, a builder rule rejects the text, or a
  reviewed decision closes the case.
* ``outside_scope``: another account created the target item, or the item is in
  a deletion request. The project reports the case and does not edit the item.

A state never becomes better than the evidence. A passage is never better than
the cases from the same MARC occurrence, so this module cannot hide an open case.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from converter.wikidata.holding_institutions import STATUS_PLACEHOLDER, resolve_holder
from converter.wikidata.marc_field_map import EVIDENCE, MARC_FIELD_TARGETS, OUT_OF_MODEL
from converter.wikidata.work_identity import reference_control_numbers

FINAL = frozenset({"verified", "closed", "outside_scope"})
OPEN_SEVERITY = {"manual_review": 1, "repair_required": 2, "not_checked": 3}

# A builder rule rejects the text, or the source has no value. No public claim is correct.
SOURCE_CLOSURES = {
    "mentioned_work_not_contained": "W-409",
    "generic_manuscript_title": "W-264",
    "folio_range_title": "W-264",
    "person_name_not_work": "W-264",
    "descriptive_note": "W-408",
    "bibliographic_fragment": "W-408",
    "catalogue_prose": "W-408",
    "year_not_work": "W-408",
    "person_reference_not_work": "W-408",
    "cross_reference_note": "W-410",
    "catalogue_noise_title": "W-408",
    "generic_subject_withheld": "W-138",
    # MARC 590 has the fate `evidence` in marc_field_map.py: a local note, never a claim.
    "catalogue_status_evidence": "field_fate_evidence",
    # Decision of 2026-12-11: a free-text bibliography note (MARC 581, 510) without a
    # known publication item is catalogue evidence. A catalogue code stays in P528.
    "bibliographic_source_identity_unresolved": "bibliography_note_evidence",
    # Instruction of 2026-12-12: close what MARC and the authority files cannot prove.
    # The title describes one record and names no work, so no work identity exists.
    "descriptive_work_identity_is_source_scoped": "not_provable_title_describes_one_record",
    # The source gives no folios for the role, so its part of the manuscript is unknown.
    "person_role_scope_unresolved": "not_provable_source_has_no_folios",
    # The extent text has no number of leaves.
    "physical_extent_not_numeric": "not_provable_extent_is_not_a_number",
    "no_physical_extent_in_source": "source_gap",
    "no_current_942_shelfmark_in_source": "source_gap",
    "image_name_does_not_prove_form": "source_gap",
    # Rule W-436: every 730 heading of the case closes in the approved title table.
    "uniform_title_closed_by_reviewed_table": "reviewed_title_table_W-436",
}
_DATA = Path(__file__).resolve().parents[1] / "data" / "gila_final_decisions.json"
_DECISION_STATES = {"closed", "outside_scope"}
# The role is on Wikidata with the credited name and a record reference, and no public
# person has proof. W-400 forbids a guessed identity, and W-405 forbids a new person item.
# Decisions of 2026-12-11. A MARC 700 field without a role term states no role, and a
# MARC 600 person is a subject only through a proved person item (W-405 forbids a new one).
# A proved role or item changes the reason, so the case then leaves this closure.
_ROLE_CLOSURES = {
    "unassigned": "no_role_in_source_decision_2026-12-11",
    "subject": "subject_person_without_proved_item_decision_2026-12-11",
}
_NAMED_UNKNOWN_REASONS = {"person_authority_needs_evidence", "named_scribe_identity_unresolved"}


def load_final_decisions(path: Path = _DATA) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("The decision file needs version 1.")
    deletion = {}
    deletion_controls = set()
    for row in data["deletion_requests"]["items"]:
        qid = str(row.get("qid") or "")
        if not qid.startswith("Q") or not qid[1:].isdigit() or qid in deletion:
            raise ValueError("Each deletion request item needs one exact QID.")
        deletion[qid] = str(row["request"])
        if control := str(row.get("control_number") or ""):
            deletion_controls.add(control)
    decisions = {}
    for row in data["decisions"]:
        case_id = str(row.get("case_id") or "")
        if (
            not case_id or case_id in decisions or row.get("state") not in _DECISION_STATES
            or not row.get("reason") or not row.get("reviewer") or not row.get("date")
        ):
            raise ValueError(
                "Each decision needs a case ID, a state, a reason, a reviewer and a date."
            )
        decisions[case_id] = dict(row)
    readd = data.get("readd_after_removal") or {}
    if readd and not (readd.get("reviewer") and readd.get("date") and readd.get("properties")):
        raise ValueError("A re-add approval needs properties, a reviewer and a date.")
    return {
        "readd_properties": frozenset(readd.get("properties") or ()),
        "deletion_requests": deletion,
        "deletion_controls": frozenset(deletion_controls),
        "decisions": decisions,
    }


def item_qids(row: Mapping[str, object]) -> set[str]:
    """Return each item that a repair of this case would edit."""
    qids = {str(row.get(key) or "") for key in ("qid", "repair_target_qid")}
    qids.update(str(qid) for qid in row.get("qids") or ())
    repair = row.get("source_repair")
    if isinstance(repair, Mapping):
        qids.add(str(repair.get("qid") or ""))
    return {qid for qid in qids if qid.startswith("Q") and qid[1:].isdigit()}


def _decision_matches(decision: Mapping[str, object], row: Mapping[str, object]) -> bool:
    return all(
        decision[key] == row.get(key)
        for key in ("live_revision", "source_value", "control_number")
        if key in decision
    )


def case_final_state(
    row: Mapping[str, object],
    *,
    foreign: frozenset[str],
    deletion: Mapping[str, str],
    decisions: Mapping[str, Mapping[str, object]],
    deletion_controls: frozenset[str] = frozenset(),
) -> tuple[str, str] | None:
    """Return (state, reason) for an open case, or None when the case stays open."""
    if row.get("disposition") in FINAL:
        return None
    targets = item_qids(row)
    # A record whose project item is in a deletion request (for a duplicate of another
    # account's item, the audit cannot resolve one QID for the record).
    if targets & deletion.keys() or str(row.get("control_number") or "") in deletion_controls:
        return "outside_scope", "item_in_deletion_request"
    if targets & foreign:
        return "outside_scope", "item_has_other_creator"
    if row.get("classification") == "absent_in_source":
        return "closed", "source_has_no_value"
    if row.get("role_value") == "somevalue" and row.get("reason") in _NAMED_UNKNOWN_REASONS:
        return "closed", "role_published_without_public_person_W-413"
    if row.get("reason") == "person_role_needs_evidence" and (
        closure := _ROLE_CLOSURES.get(str(row.get("person_role") or ""))
    ):
        return "closed", closure
    rule = SOURCE_CLOSURES.get(str(row.get("reason") or ""))
    if rule and row.get("disposition") != "repair_required":
        return "closed", f"closed_by_source_{rule}"
    decision = decisions.get(str(row.get("case_id") or ""))
    if decision and _decision_matches(decision, row):
        return str(decision["state"]), f"closed_by_decision:{decision['reason']}"
    return None


def _field_fate(tag: str) -> str | None:
    fates = {target.fate for target in MARC_FIELD_TARGETS if target.tag[:3] == tag}
    if fates and fates <= {EVIDENCE, OUT_OF_MODEL}:
        return EVIDENCE if EVIDENCE in fates else OUT_OF_MODEL
    return None


def _field_tags(row: Mapping[str, object]) -> set[str]:
    text = str(row.get("source_field") or "").replace("$", "/")
    return {part[:3] for part in text.split("/") if part[:3].isdigit()}


def _snak_text(snak: object) -> str:
    value = (snak.get("datavalue") or {}).get("value") if isinstance(snak, Mapping) else None
    return str(value.get("id") or "") if isinstance(value, Mapping) else str(value or "")


def _name_words(text: object) -> frozenset[str]:
    clean = unicodedata.normalize("NFC", str(text or "")).casefold()
    return frozenset("".join(ch if ch.isalnum() else " " for ch in clean).split())


def _entity_names(entity: object) -> set[frozenset[str]]:
    if not isinstance(entity, Mapping):
        return set()
    names = [row.get("value") for row in (entity.get("labels") or {}).values()]
    names += [row.get("value") for rows in (entity.get("aliases") or {}).values() for row in rows]
    return {_name_words(name) for name in names if name}


def cited_claims(entity, pid: str, cn: str) -> list:
    """Return the active claims of a property that cite the record."""
    return [
        claim for claim in (entity.get("claims") or {}).get(pid, [])
        if claim.get("rank") != "deprecated"
        and any(reference_control_numbers([ref]) == {cn} for ref in claim.get("references", []))
    ]


def claim_names_holder(claim, holder: frozenset[str], holder_qid, entities) -> bool:
    """The audited holder table, the credited name, or a label of the target names the holder."""
    target = _snak_text(claim.get("mainsnak"))
    credited = [_snak_text(s) for s in (claim.get("qualifiers") or {}).get("P1932", [])]
    return bool(
        (holder_qid and target == holder_qid)
        or any(_name_words(name) == holder for name in credited)
        or holder in _entity_names((entities or {}).get(target))
    )


_HOLDER_PROPERTIES = ("P195", "P3342", "P127", "P276")
# MARC 710 `$e`: the properties that state this holder role (Rule W-418).
_HOLDER_ROLE_PROPERTIES = {
    "current owner": ("P195", "P127", "P276"),
    "former owner": ("P3342", "P127"),
}


def holder_role_properties(occurrence) -> tuple[str, ...] | None:
    """Return the claim properties for a MARC 710 holder field, or None for another role."""
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list):
        return None
    roles = [str(row["value"]).strip().casefold() for row in subfields if row.get("code") == "e"]
    return _HOLDER_ROLE_PROPERTIES.get(roles[0]) if len(roles) == 1 else None


def _shelfmark_key(text: object) -> str:
    """A shelfmark as the builder publishes it.

    Rule W-432: an alternative number loses its `(alternative)` suffix. The MARC ingest
    removes the terminal punctuation (`Ms. B 73 Sup.` is published as `Ms. B 73 Sup`).
    """
    mark = re.sub(r"\s*\(alternative\)\s*$", "", unicodedata.normalize("NFC", str(text or "")), flags=re.IGNORECASE)
    return mark.strip().rstrip(" .,;:/-")


def holding_passage_proof(
    occurrence, entity, cn: str, entities, properties: tuple[str, ...] = _HOLDER_PROPERTIES,
) -> list[str] | None:
    """Return the statements that prove one MARC 942 holding, or None (Rule W-417).

    The field names one holder (`$a`) and at most one shelfmark (`$z`). A claim proves
    it when the claim cites the record, has the shelfmark, and names the holder: the
    audited holder table gives its target, or its credited name or a label of its
    target has the same words as `$a`.
    """
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list) or not isinstance(entity, Mapping):
        return None
    holders = [str(row["value"]).strip() for row in subfields if row.get("code") == "a"]
    marks = [str(row["value"]).strip() for row in subfields if row.get("code") == "z"]
    if len(holders) != 1 or len(marks) > 1 or not holders[0]:
        return None
    holder, mark = _name_words(holders[0]), _shelfmark_key(marks[0] if marks else "")
    if marks and marks[0] and not mark:
        return None
    from app.pipeline.wikidata_gila_reviewed_links import reviewed_holder_qid

    # Rule W-436: a holder of the approved review table proves like an audited one.
    holder_qid = resolve_holder(holders[0]).qid or reviewed_holder_qid(holders[0])

    def active(pid):
        return cited_claims(entity, pid, cn)

    def qualifiers(claim, pid):
        return [unicodedata.normalize("NFC", _snak_text(snak)) for snak in (claim.get("qualifiers") or {}).get(pid, [])]

    def names_holder(claim):
        return claim_names_holder(claim, holder, holder_qid, entities)

    for pid in properties:
        for claim in active(pid):
            if (not mark or mark in map(_shelfmark_key, qualifiers(claim, "P217"))) and names_holder(claim):
                return [str(claim.get("id"))]
    if mark and holder_qid:
        collections = {_snak_text(claim.get("mainsnak")) for claim in active("P195")}
        for claim in active("P217"):
            if _shelfmark_key(_snak_text(claim.get("mainsnak"))) == mark and holder_qid in (
                collections | set(qualifiers(claim, "P195"))
            ):
                return [str(claim.get("id"))]
    return None


def language_passage_proof(code: str, entity, cn: str) -> list[str] | None:
    """Return the cited P407 claim of a MARC 041 language code, or None (Rule W-446)."""
    from converter.wikidata.property_mapping import LANG_TO_QID

    qid = LANG_TO_QID.get(code)
    if not qid or not isinstance(entity, Mapping):
        return None
    proof = [str(claim.get("id")) for claim in cited_claims(entity, "P407", cn) if _snak_text(claim.get("mainsnak")) == qid]
    return proof[:1] or None


# Rule W-422 (decision of 2026-12-11): MARC 500 note types that state no claim. The
# user approved them after a sample review (marc500_note_types_2026-12-11.md).
_CATALOGUE_NOTE_TYPES = (
    ("additional_subject", re.compile(r"^נושא נוסף")),
    ("title_in_manuscript", re.compile(r'^בכה"י')),
    ("completeness", re.compile(
        r"^(בלתי שלם|לא שלם|ההתחלה|הסוף חסר|חסר|דפים אחדים|קטע|קטעים|שלם)")),
    ("features", re.compile(r"^עם ")),
    ("copy_relation", re.compile(r"^(העתק|המשך|הועתק|נעתק|מועתק|חלק מ)")),
)


# Rule W-430 (decision of 2026-12-12, note_types_review_2026-12-12.md): more note types
# of MARC 561, 340 and 500 that close as catalogue evidence. A free note stays open.
_LOCATED = r"^(דף|בדף|בדפים|דפים|בסוף|בסופו|בראש|בראשו|בשער|על|במקומות|בתחילת|בשוליים|בגליונות|בגליון)"
_FIELD_NOTE_TYPES = {
    "500": (
        *_CATALOGUE_NOTE_TYPES,
        ("contents_list", re.compile(r"^כולל")),
        ("located_note", re.compile(_LOCATED)),
    ),
    "561": (
        ("former_owner_note", re.compile(
            r"^(לפנים|Formerly|לשעבר|היה שייך|מעזבון|מאוסף|אוסף|נקנה|נרכש|מספריית|מתנת)")),
        ("owner_mark", re.compile(r"^(ציון|ציוני|חתימ|חותמ|רישום|רישומי|הערת בעלים|בעלים)")),
        ("located_mark", re.compile(
            r"^(בראש|בסוף|בסופו|בדף|בשער|על|בכריכה|בדפי|בדפים|כה\"י|בגב|בתחילת)")),
    ),
    "340": (
        ("autograph", re.compile(r"^אוטוגרף")),
        ("leaves_and_foliation", re.compile(r"^(דפים|הדפים|ספרור|דף|חלק|במקומות)")),
        ("hands_and_script", re.compile(r"^(בכתיבות|בשתי|כתיבה|כתב|בכתב|בשני)")),
        ("material", re.compile(r"^(קלף|נייר|Paper|Parchment|כריכ)")),
    ),
}


def catalogue_note_type(text: object, tag: str = "500") -> str | None:
    """Return the approved note type of a MARC 500, 561 or 340 note, or None."""
    clean = str(text or "").strip()
    types = _FIELD_NOTE_TYPES.get(tag, ())
    return next((name for name, pattern in types if pattern.search(clean)), None)


def catalogue_number_proof(occurrence, entity, cn: str) -> list[str] | None:
    """A MARC 942 catalogue number that one cited P528 claim states (Rule W-431).

    No catalogue publication has a Wikidata item, so the claim has no P972. The user
    decided on 2026-12-12 that the passage closes with this evidence.
    """
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list) or not isinstance(entity, Mapping):
        return None
    names = [str(row["value"]).strip() for row in subfields if row.get("code") == "a"]
    numbers = [unicodedata.normalize("NFC", str(row["value"]).strip()) for row in subfields if row.get("code") == "z"]
    if len(names) != 1 or not names[0].casefold().startswith("catalogue") or len(numbers) != 1:
        return None
    claims = [
        claim for claim in cited_claims(entity, "P528", cn)
        if unicodedata.normalize("NFC", _snak_text(claim.get("mainsnak"))) == numbers[0]
    ]
    return [str(claims[0].get("id"))] if len(claims) == 1 else None


def fixed_field_cases(text: str, record_cases) -> list | None:
    """Return the cases that prove a MARC 008 field, or None when they do not cover it.

    The field has two values that the project publishes: the language (positions 35-37)
    and, for the date type `s`, one year (positions 7-10). The language must equal the
    source value of a P407 case, and the year must equal the year of a P571 case. Each
    other date type stays open, because one year does not state it (Rule W-416).
    """
    if len(text) < 38 or text[6] != "s" or not text[7:11].isdigit():
        return None
    language, year = text[35:38], text[7:11]
    languages = [
        row for row in record_cases
        if row.get("property") == "P407" and str(row.get("source_value") or "") == language
    ]
    dates = [
        row for row in record_cases
        if row.get("property") == "P571"
        and str(row.get("expected_value") or "").startswith(f"+{year}-")
    ]
    if not languages or not dates:
        return None
    return [*languages, *dates]


def _title_key(text) -> str:
    clean = re.sub(r"[\u0591-\u05C7]", "", unicodedata.normalize("NFC", str(text or "")))
    return " ".join("".join(ch if ch.isalnum() else " " for ch in clean).split()).casefold()


def added_title_proof(
    occurrence, entity, cn: str, entities, deleted: frozenset[str] = frozenset(),
) -> list[str] | None:
    """A MARC 740 title that one cited P1574 work link states (Rule W-433).

    The work item has the exact title as a label, an alias or a P1476 title. A work in
    the deletion request is not a proof, and two matching works leave the passage open.
    """
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list) or not isinstance(entity, Mapping):
        return None
    titles = [str(row["value"]) for row in subfields if row.get("code") == "a"]
    if len(titles) != 1 or not (key := _title_key(titles[0])):
        return None
    found = []
    for claim in cited_claims(entity, "P1574", cn):
        work = (entities or {}).get(target := _snak_text(claim.get("mainsnak")))
        if not isinstance(work, Mapping) or target in deleted:
            continue
        names = [row.get("value") for row in (work.get("labels") or {}).values()]
        names += [row.get("value") for rows in (work.get("aliases") or {}).values() for row in rows]
        names += [
            (snak.get("datavalue") or {}).get("value", {}).get("text")
            for row in (work.get("claims") or {}).get("P1476", []) if row.get("rank") != "deprecated"
            for snak in [row.get("mainsnak") or {}]
            if isinstance((snak.get("datavalue") or {}).get("value"), Mapping)
        ]
        if any(_title_key(name) == key for name in names if name):
            found.append(str(claim.get("id")))
    return found if len(found) == 1 else None


def _romanized_title(occurrence) -> bool:
    """A MARC 880 field whose `$6` links it to a title field (Rule W-276, W-433)."""
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list) or occurrence.get("tag") != "880":
        return False
    links = [str(row["value"]) for row in subfields if row.get("code") == "6"]
    return len(links) == 1 and links[0][:3] in {"245", "246", "740"}


_PLACE_TAG = "751"


def _place_heading(occurrence) -> str | None:
    """The one `$a` heading of a MARC 751 field, with its spaces normalized."""
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list):
        return None
    headings = [" ".join(str(row["value"]).split()) for row in subfields if row.get("code") == "a"]
    return headings[0] if len(headings) == 1 and headings[0] else None


_HOLDING_CASE_REASONS = frozenset({
    "holding_associations_require_original_occurrences", "current_holding_requires_review",
})
_UNNAMED_HOLDERS = frozenset({_name_words("Private Collection")})


def _unknown_holder(occurrence) -> bool:
    """A MARC 942 or 710 field that names no holder: `Unknown Library` or a private holder."""
    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    if not isinstance(subfields, list):
        return False
    names = [str(row["value"]).strip() for row in subfields if row.get("code") == "a"]
    marks = [row for row in subfields if row.get("code") == "z"]
    return (
        len(names) == 1 and not marks
        and (resolve_holder(names[0]).status == STATUS_PLACEHOLDER
             or _name_words(names[0]) in _UNNAMED_HOLDERS)
    )


def _placeholder_shelfmark(occurrence) -> bool:
    """A MARC 942 field whose only shelfmark is a placeholder such as `Ms. EMC ----` (W-447)."""
    from app.pipeline.wikidata_gila_holding_sets import current_number

    subfields = occurrence.get("subfields") if isinstance(occurrence, Mapping) else None
    marks = [str(row["value"]) for row in subfields or [] if row.get("code") == "z"]
    return len(marks) == 1 and "(old no.)" not in marks[0].lower() and current_number(marks[0]) is None


def _closed_holder(occurrence):
    from app.pipeline.wikidata_gila_reviewed_links import closed_holder

    return closed_holder(occurrence)


def _approved_title_update(passage, occurrence, cn, tag, entities):
    """Rule W-436: the approved table links a title to a work, or closes it."""
    from app.pipeline.wikidata_gila_reviewed_links import approved_title, title_link_proof

    approved = approved_title(occurrence, cn, tag, passage.get("source_text"))
    if not approved:
        return None
    if approved["action"] == "close":
        return {"disposition": "closed", "status": "closed_passage",
                "reason": f"title_closed_by_reviewed_table:{approved['reason']}"}
    entity = (entities or {}).get(str(passage.get("qid") or ""))
    if proof := title_link_proof(entity, cn, approved["qid"]):
        return {"disposition": "verified", "status": "verified_passage",
                "reason": "approved_title_link_verified", "proof_statement_ids": proof}
    return None


def passage_final_states(
    passages: list[dict[str, object]],
    cases: Iterable[Mapping[str, object]],
    *,
    foreign_controls: frozenset[str] = frozenset(),
    entities: Mapping[str, object] | None = None,
    deleted: frozenset[str] = frozenset(),
    decisions: Mapping[str, Mapping[str, object]] | None = None,
) -> None:
    """Derive each unverified passage state from the cases of the same MARC occurrence.

    A reviewed decision (Rule W-435) closes only a passage that has no case and no
    proof, and only while its record and its source value are the reviewed ones.

    A case with an ``occurrence`` links to its own occurrence. A case with only a
    field tag links to the passage only when the record has one occurrence of that
    field, because otherwise the case cannot name its passage.
    """
    by_occurrence: dict[tuple[str, str], list[Mapping[str, object]]] = defaultdict(list)
    by_field: dict[tuple[str, str], list[Mapping[str, object]]] = defaultdict(list)
    by_record: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    holding_cases: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in cases:
        cn = str(row.get("control_number") or "")
        if row.get("property") in {"P407", "P571"}:
            by_record[cn].append(row)
        if row.get("reason") in _HOLDING_CASE_REASONS:
            holding_cases[cn].append(row)
        occurrence = str(row.get("occurrence") or "")
        if occurrence:
            parts = occurrence.split(":")
            by_occurrence[(cn, ":".join(parts[:2]))].append(row)
        else:
            for tag in _field_tags(row):
                by_field[(cn, tag)].append(row)
    field_counts = Counter(
        (str(row.get("control_number") or ""), str(row.get("source_field") or ""))
        for row in passages
    )
    # Rule W-434: a field-level place case names its heading. It links to the one 751
    # passage of the record with that exact `$a`, also when the record has several 751s.
    heading_counts = Counter(
        (str(row.get("control_number") or ""), heading)
        for row in passages if row.get("source_field") == _PLACE_TAG
        and (heading := _place_heading(row.get("source_occurrence")))
    )
    for passage in passages:
        if passage.get("disposition") == "verified":
            continue
        cn = str(passage.get("control_number") or "")
        tag = str(passage.get("source_field") or "")
        key = str(passage.get("source_key") or "")
        linked = by_occurrence.get((cn, key)) or (
            by_field.get((cn, tag), []) if field_counts[(cn, tag)] == 1 else []
        )
        if not linked and tag == _PLACE_TAG and (
            heading := _place_heading(passage.get("source_occurrence"))
        ) and heading_counts[(cn, heading)] == 1:
            linked = [
                row for row in by_field.get((cn, tag), [])
                if " ".join(str(row.get("source_value") or "").split()) == heading
            ]
        if not linked and tag == "041":
            # A record with two language codes has two 041 passages: each links to the
            # P407 case with its own code (Rule W-435).
            code = str(passage.get("source_text") or "").strip()
            linked = [row for row in by_record[cn]
                      if row.get("property") == "P407" and str(row.get("source_value") or "") == code]
            if not linked and entities is not None and (
                proof := language_passage_proof(code, entities.get(str(passage.get("qid") or "")), cn)
            ):
                # Rule W-446: a code without a case verifies through its cited P407 claim.
                passage.update(disposition="verified", status="verified_passage",
                               reason="language_claim_verified", proof_statement_ids=proof)
                continue
        if not linked and tag == "008":
            linked = fixed_field_cases(str(passage.get("source_text") or ""), by_record[cn]) or []
        if not linked and tag in {"942", "710"} and _unknown_holder(passage.get("source_occurrence")):
            # Rule W-429: the record's holding cases state the unknown holder (W-427).
            linked = holding_cases.get(cn, [])
        proof = None
        occurrence = passage.get("source_occurrence")
        properties = _HOLDER_PROPERTIES if tag == "942" else (
            holder_role_properties(occurrence) if tag == "710" else None
        )
        if not linked and properties and entities is not None:
            entity = entities.get(str(passage.get("qid") or ""))
            proof = holding_passage_proof(occurrence, entity, cn, entities, properties)
            # The passage is never better than the holding cases of its record.
            linked = by_field.get((cn, tag), []) if proof else []
            if proof and not linked:
                passage.update(disposition="verified", status="verified_passage",
                               reason="holding_claim_verified", proof_statement_ids=proof)
                continue
        states = {str(row.get("disposition")) for row in linked}
        case_ids = sorted(str(row.get("case_id")) for row in linked)
        if linked and states == {"verified"}:
            update = {"disposition": "verified", "status": "verified_passage",
                      "reason": "every_source_case_verified", "proof_case_ids": case_ids}
        elif linked and states <= FINAL:
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": "every_source_case_final", "proof_case_ids": case_ids}
        elif cn in foreign_controls:
            update = {"disposition": "outside_scope", "status": "outside_scope_passage",
                      "reason": "item_has_other_creator"}
        elif not linked and tag == "942" and entities is not None and (
            catalogue := catalogue_number_proof(
                occurrence, entities.get(str(passage.get("qid") or "")), cn,
            )
        ):
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": "catalogue_number_published_catalogue_has_no_item",
                      "proof_statement_ids": catalogue}
        elif not linked and (tag == "740" or _romanized_title(occurrence)) and entities is not None and (
            title := added_title_proof(
                occurrence, entities.get(str(passage.get("qid") or "")), cn, entities, deleted,
            )
        ):
            update = {"disposition": "verified", "status": "verified_passage",
                      "reason": "added_title_states_linked_work", "proof_statement_ids": title}
        elif not linked and (tag in {"730", "740"} or _romanized_title(occurrence)) and (
            approved_update := _approved_title_update(passage, occurrence, cn, tag, entities)
        ):
            update = approved_update
        elif not linked and tag == "942" and _placeholder_shelfmark(occurrence):
            # Rule W-447: the catalogue does not know the number, so there is no claim to prove.
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": "placeholder_shelfmark_W-447"}
        elif not linked and tag in {"942", "710"} and (holder := _closed_holder(occurrence)):
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": f"holder_closed_by_reviewed_table:{holder['reason']}"}
        elif not linked and tag in _FIELD_NOTE_TYPES and (
            note := catalogue_note_type(passage.get("source_text"), tag)
        ):
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": f"catalogue_note_{note}"}
        elif not linked and tag in _FIELD_NOTE_TYPES:
            # Decision D1 of 2026-12-13 (Rule W-435): no Wikidata property holds a free
            # cataloguer note, so the note is catalogue evidence of its record.
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": "catalogue_note_free_text_has_no_property"}
        elif not linked and (fate := _field_fate(tag)):
            update = {"disposition": "closed", "status": "closed_passage",
                      "reason": f"field_fate_{fate}"}
        elif linked:
            update = {"reason": "source_case_open", "open_case_ids": case_ids}
        elif (decision := (decisions or {}).get(f"passage:{passage.get('passage_id')}")) and (
            _decision_matches(decision, {"control_number": cn, "source_value": passage.get("source_text")})
        ):
            update = {"disposition": str(decision["state"]), "status": f"{decision['state']}_passage",
                      "reason": f"closed_by_decision:{decision['reason']}"}
        else:
            update = {"reason": "no_case_for_passage"}
        passage.update(update)


def superseded_receipts(
    unproven: list[Mapping[str, object]],
    later_users: Mapping[str, list[int] | None],
    creator_uid: int,
    open_repair_qids: set[str],
) -> set[str]:
    """A receipt is historical when only the project account edited the item later.

    The audit then checks the current revision with its own cases, so an open
    repair on the same item keeps the receipt open.
    """
    return {
        str(row["qid"])
        for row in unproven
        if (users := later_users.get(str(row["qid"]))) is not None
        and users
        and set(users) == {creator_uid}
        and str(row["qid"]) not in open_repair_qids
    }


def point_status(counts: Mapping[str, int]) -> str:
    open_states = [state for state in counts if counts[state] and state not in FINAL]
    if open_states:
        return max(open_states, key=OPEN_SEVERITY.__getitem__)
    if not any(counts.values()):
        return "not_checked"
    present = {state for state in counts if counts[state]}
    return "verified" if present == {"verified"} else "complete"


def apply_final_states(
    packet: dict[str, object],
    additional_cases: list[dict[str, object]],
    *,
    foreign: frozenset[str],
    decisions: Mapping[str, object],
    superseded: set[str] = frozenset(),
    entities: Mapping[str, object] | None = None,
) -> dict[str, int]:
    """Move open cases, passages and receipts to final states, and recount each point."""
    deletion = decisions["deletion_requests"]
    reviewed = decisions["decisions"]
    points = {row["point"]: row for row in packet["email_points"]}
    totals = packet["disposition_counts"]
    moved: Counter = Counter()

    def move(row, old, new):
        for point in row.get("points") or ():
            counts = points[point]["counts"]
            counts[old] -= 1
            if not counts[old]:
                del counts[old]
            counts[new] = counts.get(new, 0) + 1

    for row in [*packet["cases"], *additional_cases]:
        result = case_final_state(
            row, foreign=foreign, deletion=deletion, decisions=reviewed,
            deletion_controls=decisions.get("deletion_controls", frozenset()),
        )
        if result is None:
            continue
        state, reason = result
        old = str(row["disposition"])
        move(row, old, state)
        totals[old] -= 1
        if not totals[old]:
            del totals[old]
        totals[state] = totals.get(state, 0) + 1
        row["disposition"] = state
        row["completion_reason"] = reason
        moved[f"case_{state}"] += 1

    # Rule W-437: the record place (751/260) states the same fact as the 751 place cases
    # of the record, so it closes when each of them is final.
    places: dict[str, set[str]] = defaultdict(set)
    for row in [*packet["cases"], *additional_cases]:
        if str(row.get("source_field") or "") == "751":
            places[str(row.get("control_number") or "")].add(str(row["disposition"]))
    for row in [*packet["cases"], *additional_cases]:
        cn = str(row.get("control_number") or "")
        if (row.get("reason") != "production_place_not_resolved" or row["disposition"] in FINAL
                or not places.get(cn) or not places[cn] <= FINAL):
            continue
        old = str(row["disposition"])
        move(row, old, "closed")
        totals[old] -= 1
        if not totals[old]:
            del totals[old]
        totals["closed"] = totals.get("closed", 0) + 1
        row["disposition"] = "closed"
        row["completion_reason"] = "record_place_follows_its_final_751_cases_W-437"
        moved["case_closed"] += 1

    records = {row["control_number"]: row.get("qid") for row in packet["checked_manuscripts"]}
    foreign_controls = frozenset(cn for cn, qid in records.items() if qid in foreign) | frozenset(
        decisions.get("deletion_controls", ()),
    )
    passages = packet["source_passages"]
    before = Counter(str(row["disposition"]) for row in passages)
    passage_final_states(passages, [*packet["cases"], *additional_cases],
                         foreign_controls=foreign_controls, entities=entities,
                         deleted=frozenset(deletion), decisions=reviewed)
    after = Counter(str(row["disposition"]) for row in passages)
    counts = points[9]["counts"]
    for state in set(before) | set(after):
        delta = after[state] - before[state]
        counts[state] = counts.get(state, 0) + delta
        if not counts[state]:
            del counts[state]
        if state != "not_checked" and delta > 0:
            moved[f"passage_{state}"] += delta

    receipts = packet["receipts_requiring_verification"]
    for row in receipts:
        if row["qid"] in superseded:
            row["reason"] = "receipt_superseded_by_project_revisions"
            counts["not_checked"] -= 1
            if not counts["not_checked"]:
                del counts["not_checked"]
            counts["closed"] = counts.get("closed", 0) + 1
            moved["receipt_closed"] += 1

    for row in packet["email_points"]:
        row["status"] = point_status(row["counts"])
    coverage = packet["requirement_coverage"]
    coverage["verified_passages"] = after["verified"]
    coverage["unchecked_passages"] = after["not_checked"]
    coverage["closed_passages"] = after["closed"]
    coverage["outside_scope_passages"] = after["outside_scope"]
    coverage["superseded_repair_receipts"] = len(superseded & {row["qid"] for row in receipts})
    coverage["repair_receipts_needing_review"] = (
        len(receipts) - coverage["superseded_repair_receipts"]
    )
    coverage["closed_cases"] = totals.get("closed", 0)
    coverage["outside_scope_cases"] = totals.get("outside_scope", 0)
    packet["all_requirements_final"] = all(
        row["status"] in {"verified", "complete"} for row in packet["email_points"]
    )
    return dict(moved)
