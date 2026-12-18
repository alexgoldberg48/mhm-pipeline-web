"""Two holding forms that the general holding rule cannot pair (Rule W-427).

A volume set: one NLI record describes several volumes at one current holder, so
MARC 942 has several current shelfmarks. Each shelfmark is a P217 claim that cites the
record, and the English label uses the first shelfmark.

An unknown current holder: MARC 710 names `Unknown Library` or `Private Collection` as
the current owner, and every shelfmark belongs to a former holder. The item is correct
when it has no P195, its English label names no holder, and each former holder is a
cited P3342 claim.

The user approved both forms on 2026-12-12.
"""

from __future__ import annotations

from copy import deepcopy
import re
import unicodedata

from app.pipeline import marc_occurrences as marc
from app.pipeline.marc_ingest import prepare_record_for_pipeline
from app.pipeline.wikidata_gila_final_states import (
    _name_words,
    _snak_text,
    cited_claims,
    claim_names_holder,
)
from app.pipeline.wikidata_gila_people_batch import PlannedEdit, _load_items
from app.pipeline.wikidata_reference_reader import ReferenceItemReader
from app.pipeline.wikidata_source_choices import _claim_values
from converter.wikidata.holding_institutions import STATUS_PLACEHOLDER, resolve_holder
from converter.wikidata.item_builder import manuscript_en_label
from converter.wikidata.item_models import WikidataStatement
from converter.wikidata.property_mapping import Q_FORMER_OWNER_ROLE, nli_reference

_CURRENT = ("current owner", "בעלים נוכחיים")
_FORMER = ("former owner", "בעלים קודמים")
_SECONDARY = re.compile(r"\((old no\.|alternative)\)\s*$", re.IGNORECASE)
_UNNAMED = frozenset({_name_words("Private Collection")})
# MARC 942 first indicator: `1` the current shelfmark, `4` another number at the current
# holder (an accession number). `6` is held for review: its meaning is not certain.
_SHELFMARK, _OTHER_NUMBER = "1", "4"
# Gila question Q4 (2026-12-17): the proposal treats indicators `6`, `2` and `7` like `4`.
# Empty until she approves; add the approved indicators here (for example {"6", "2", "7"}).
APPROVED_OTHER_INDICATORS: frozenset[str] = frozenset()
# Volume sets whose only P217 was the MARC 090 film number (Rule W-336). The user approved
# on 2026-12-17 that the film P217 becomes deprecated and the 942 shelfmarks are published.
REVIEWED_FILM_SETS = frozenset({"990001827870205171", "990001827880205171"})


def _holders(record, roles) -> list[str]:
    return [
        name.strip() for row in marc.occurrences(record)
        if row["tag"] == "710" and any(term in " ".join(marc.values(row, "e")).casefold() for term in roles)
        for name in marc.values(row, "a")
    ]


def _label(entity) -> str:
    return unicodedata.normalize("NFC", ((entity.get("labels") or {}).get("en") or {}).get("value") or "")


def volume_set(record):
    """Return (holder, shelfmarks) for a set of volumes at one current holder, else None."""
    current = _holders(record, _CURRENT)
    if len(current) != 1 or _name_words(current[0]) in _UNNAMED:
        return None
    holder = _name_words(current[0])
    marks = []
    for row in marc.occurrences(record):
        # Only the first indicator `1` marks a current shelfmark; `4` and `6` are other numbers.
        if row["tag"] != "942" or row["indicators"][0] != _SHELFMARK:
            continue
        names, values = marc.values(row, "a"), [value.strip() for value in marc.values(row, "z")]
        if len(names) != 1 or _name_words(names[0]) != holder or not values:
            continue
        if len(values) != 1 or _SECONDARY.search(values[0]):
            return None
        if values[0] not in marks:
            marks.append(values[0])
    if len(marks) < 2:
        return None
    return current[0], marks


def volume_set_label(record, holder, marks) -> str:
    """The label of the first volume, with the city and the country of its MARC 942."""
    first = next(
        row for row in marc.occurrences(record) if row["tag"] == "942"
        and [value.strip() for value in marc.values(row, "z")] == [marks[0]]
    )
    full = prepare_record_for_pipeline({**record, "reviewed_holding_occurrence": marc.source_key(first)})
    return unicodedata.normalize("NFC", manuscript_en_label(marks[0], holder, full))


def _film_numbers(record) -> set[str]:
    """The MARC 090 microfilm numbers of the record."""
    return {
        value.strip() for row in marc.occurrences(record) if row["tag"] == "090"
        for value in marc.values(row, "a")
    } - {""}


def volume_set_proof(cn, record, entity) -> bool:
    """Each shelfmark is a cited P217 claim and the label uses the first shelfmark."""
    found = volume_set(record) if record and entity else None
    if not found or set(_claim_values(entity, "P3959")) != {cn}:
        return False
    holder, marks = found
    published = {_snak_text(claim.get("mainsnak")) for claim in cited_claims(entity, "P217", cn)}
    film = cn in REVIEWED_FILM_SETS and any(
        claim.get("rank") != "deprecated" and _snak_text(claim.get("mainsnak")) in _film_numbers(record)
        for claim in (entity.get("claims") or {}).get("P217", [])
    )
    return (set(marks) <= published and not film
            and _label(entity) == volume_set_label(record, holder, marks))


def unknown_holder_proof(cn, record, entity, entities) -> bool:
    """The item states no current holder and states each former holder."""
    if not record or not entity or set(_claim_values(entity, "P3959")) != {cn}:
        return False
    current = _holders(record, _CURRENT)
    if not current or any(
        resolve_holder(name).status != STATUS_PLACEHOLDER and _name_words(name) not in _UNNAMED
        for name in current
    ):
        return False
    unknown = {_name_words(name) for name in current}
    if any(
        _name_words(" ".join(marc.values(row, "a"))) in unknown and marc.values(row, "z")
        for row in marc.occurrences(record) if row["tag"] == "942"
    ):
        return False
    if any(claim.get("rank") != "deprecated" for claim in (entity.get("claims") or {}).get("P195", [])):
        return False
    label = _name_words(_label(entity))
    named = [
        _name_words(name) for row in marc.occurrences(record) if row["tag"] in {"710", "942"}
        for name in marc.values(row, "a")
    ]
    if any(words and words <= label for words in named):
        return False
    owners = [
        claim for claim in cited_claims(entity, "P3342", cn)
        if [_snak_text(s) for s in (claim.get("qualifiers") or {}).get("P3831", [])] == [Q_FORMER_OWNER_ROLE]
    ]
    former = [name for name in _holders(record, _FORMER) if _name_words(name) not in unknown]

    def stated(name) -> bool:
        # The old shelfmark identifies the holding also when the item spells the holder
        # in another way ("Kapah, Joseph" and Yosef Qafih), as in Rule W-419.
        marks = {
            value.strip() for row in marc.occurrences(record) if row["tag"] == "942"
            and _name_words(" ".join(marc.values(row, "a"))) == _name_words(name)
            for value in marc.values(row, "z")
        } - {""}
        return any(
            claim_names_holder(claim, _name_words(name), resolve_holder(name).qid, entities)
            or marks & {_snak_text(s) for s in (claim.get("qualifiers") or {}).get("P217", [])}
            for claim in owners
        )

    return bool(former) and all(stated(name) for name in former)


def volume_set_patches(record, manuscript, cn, build_claim):
    """Return (patches, English label) that complete a volume set, else ([], None)."""
    found = volume_set(record)
    if not found or set(_claim_values(manuscript, "P3959")) != {cn}:
        return [], None
    holder, marks = found
    claims = [
        claim for claim in (manuscript.get("claims") or {}).get("P217", [])
        if claim.get("rank") != "deprecated"
    ]
    active = {_snak_text(claim.get("mainsnak")) for claim in claims}
    films = _film_numbers(record) if cn in REVIEWED_FILM_SETS else set()
    if not active <= set(marks) | films:
        # Another shelfmark form (for example a reviewed `Fond 182, no. 26`) needs a review.
        return [], None
    patches = [
        build_claim(WikidataStatement("P217", mark, "string", references=nli_reference(cn)))
        for mark in marks if mark not in active
    ]
    for claim in claims:
        if _snak_text(claim.get("mainsnak")) in films - set(marks):
            film = deepcopy(claim)
            film["rank"] = "deprecated"
            patches.append(film)
    label = volume_set_label(record, holder, marks)
    return patches, (label if label != _label(manuscript) else None)


async def plan_volume_sets(cases, records, *, check, build_claim, reader=None):
    reader = reader or ReferenceItemReader()
    manuscripts = {
        case["control_number"]: case["qid"] for case in cases
        if case.get("qid") and 1 in (case.get("points") or [case.get("point")])
        and case.get("control_number") in records and volume_set(records[case["control_number"]])
    }
    entities: dict[str, dict] = {}
    await _load_items(reader, set(manuscripts.values()), entities, check)
    plans = []
    for cn, qid in sorted(manuscripts.items()):
        manuscript = entities.get(qid)
        if not manuscript:
            continue
        patches, label = volume_set_patches(records[cn], manuscript, cn, build_claim)
        if patches or label:
            plans.append(PlannedEdit(manuscript, patches, [], {qid: manuscript["lastrevid"]}, en_label=label))
    return plans


_ALTERNATIVE = re.compile(r"\s*\(alternative\)\s*$", re.IGNORECASE)
_OLD_NUMBER = re.compile(r"\(old no\.\)\s*$", re.IGNORECASE)
# `Ms. EMC ----` or `Ms. ?`: the catalogue does not know the number (Rule W-447).
_PLACEHOLDER = re.compile(r"-{2,}|\?")


def current_number(mark: str) -> str | None:
    """The value of a current number: without `(alternative)`; None for an old or unknown number."""
    mark = mark.strip()
    if not mark or _OLD_NUMBER.search(mark) or _PLACEHOLDER.search(mark):
        return None
    return _ALTERNATIVE.sub("", mark).strip() or None


def second_numbers(record, other_indicators=None):
    """Return (holder QID, numbers) for the current numbers of one audited current holder."""
    other = {_OTHER_NUMBER, *(APPROVED_OTHER_INDICATORS if other_indicators is None else other_indicators)}
    current = _holders(record, _CURRENT)
    if len(current) != 1 or volume_set(record):
        return None
    holder = resolve_holder(current[0])
    if not holder.qid:
        return None
    main: list[str] = []
    others: list[str] = []
    for row in marc.occurrences(record):
        names, marks = marc.values(row, "a"), marc.values(row, "z")
        indicator = row["indicators"][0] if row["tag"] == "942" else None
        if ((indicator == _SHELFMARK or indicator in other)
                and len(names) == 1 and len(marks) == 1
                and _name_words(names[0]) == _name_words(current[0])
                and (number := current_number(marks[0]))):
            (main if indicator == _SHELFMARK else others).append(number)
    if len(main) != 1 or not others:
        return None
    return holder.qid, [main[0], *dict.fromkeys(number for number in others if number != main[0])]


def second_number_patches(record, manuscript, cn, build_claim):
    """Return the patches that add the other current numbers of the holder (Rule W-432).

    Each number becomes a P217 claim with the P195 holder qualifier and the record
    reference. The one existing shelfmark gets preferred rank, so it stays the main one.
    """
    found = second_numbers(record)
    if not found or set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    holder_qid, numbers = found
    active = [
        claim for claim in (manuscript.get("claims") or {}).get("P217", [])
        if claim.get("rank") != "deprecated"
    ]
    published = {_snak_text(claim.get("mainsnak")) for claim in active}
    if len(active) != 1 or not published <= set(numbers):
        # No single main shelfmark, or another form of it: a review decides.
        return []
    patches = [
        build_claim(WikidataStatement(
            "P217", number, "string",
            qualifiers=[{"property": "P195", "value": holder_qid, "type": "item"}],
            references=nli_reference(cn),
        ))
        for number in numbers if number not in published
    ]
    if patches and active[0].get("rank") == "normal":
        main = deepcopy(active[0])
        main["rank"] = "preferred"
        patches.append(main)
    return patches


async def plan_second_numbers(cases, records, *, check, build_claim, reader=None):
    reader = reader or ReferenceItemReader()
    manuscripts = {
        case["control_number"]: case["qid"] for case in cases
        if case.get("qid") and case.get("control_number") in records
        and second_numbers(records[case["control_number"]])
    }
    entities: dict[str, dict] = {}
    await _load_items(reader, set(manuscripts.values()), entities, check)
    plans = []
    for cn, qid in sorted(manuscripts.items()):
        manuscript = entities.get(qid)
        if manuscript and (patches := second_number_patches(records[cn], manuscript, cn, build_claim)):
            plans.append(PlannedEdit(manuscript, patches, [], {qid: manuscript["lastrevid"]}))
    return plans
