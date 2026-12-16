"""Reviewed holders and title links for the Gila audit (Rule W-436).

The user approved three review tables on 2026-12-13: the holders of MARC 942 and 710
(`gila_reviewed_holders.json`), the MARC 730 uniform titles and the MARC 740 and 880
added titles (`gila_approved_title_links.json`). A row either links a Wikidata item or
closes with its reason.

A linked holder gets P195 (an institution or a collection) or P127 (a private
collector) with the current shelfmark as a P217 qualifier. A linked title gets P1574
to the work. Each new claim cites the record. The reviewed holders serve the Gila
audit only: they never change a manuscript label (W-161).
"""

from __future__ import annotations

import json
import re
import unicodedata
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from app.pipeline import marc_occurrences as marc
from app.pipeline.wikidata_gila_final_states import _snak_text, _title_key, cited_claims
from app.pipeline.wikidata_gila_people_batch import PlannedEdit, _load_items
from app.pipeline.wikidata_reference_reader import ReferenceItemReader
from app.pipeline.wikidata_reviewed_person_roles import reviewed_roles
from app.pipeline.wikidata_source_choices import _claim_values
from converter.wikidata.holding_institutions import resolve_holder
from converter.wikidata.item_models import WikidataStatement
from converter.wikidata.property_mapping import Q_COLOPHON, nli_reference

_DATA = Path(__file__).resolve().parents[1] / "data"
_CURRENT = ("current owner", "בעלים נוכחיים")
_TITLE_TAGS = frozenset({"730", "740", "880"})


@lru_cache(maxsize=1)
def reviewed_holders() -> dict[str, dict]:
    data = json.loads((_DATA / "gila_reviewed_holders.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("reviewer") or not data.get("date"):
        raise ValueError("The reviewed holder file needs version 1, a reviewer and a date.")
    return data["holders"]


@lru_cache(maxsize=1)
def approved_title_links() -> dict[str, dict]:
    data = json.loads((_DATA / "gila_approved_title_links.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("reviewer") or not data.get("date"):
        raise ValueError("The approved title file needs version 1, a reviewer and a date.")
    return data


def _holder_key(name: object) -> str:
    return " ".join(str(name or "").split()).strip(" ,.;:\"'").casefold()


def reviewed_holder(name: object) -> dict | None:
    return reviewed_holders().get(_holder_key(name))


def reviewed_holder_qid(name: object) -> str | None:
    row = reviewed_holder(name)
    return row["qid"] if row and row["action"] == "link" else None


def _subfields(occurrence) -> list:
    rows = occurrence.get("subfields") if isinstance(occurrence, dict) else None
    return rows if isinstance(rows, list) else []


def closed_holder(occurrence) -> dict | None:
    """The reviewed closure for the one holder (`$a`) of a MARC 942 or 710 field."""
    names = [row["value"] for row in _subfields(occurrence) if row.get("code") == "a"]
    row = reviewed_holder(names[0]) if len(names) == 1 else None
    return row if row and row["action"] == "close" else None


def _occurrence_text(occurrence) -> str:
    return " ".join(str(row["value"]) for row in _subfields(occurrence))


# The form subfield (`$k כתב יד`), the language code (`$9`) and the heading marker
# (`$8`) are the same for each heading, so the key of a uniform title omits them.
_HEADING_MARKERS = frozenset({"heb", "lat", "preferredlanguageheading", "manuscript"})


def uniform_title_key(text: object) -> str:
    words = _title_key(text).split()
    words = [word for word in words if word not in _HEADING_MARKERS]
    out: list[str] = []
    for word in words:
        if word == "יד" and out and out[-1] in {"כתב", "כתבי"}:
            out.pop()
            continue
        out.append(word)
    return " ".join(out)


def approved_title(occurrence, cn: str, tag: str, text: object = None) -> dict | None:
    """The approved row for a MARC 730 heading, or a MARC 740 or 880 title of the record."""
    text = text if text is not None else _occurrence_text(occurrence)
    data = approved_title_links()
    if tag == "730":
        return data["uniform_titles"].get(uniform_title_key(text)) if uniform_title_key(text) else None
    key = _title_key(text)
    return data["added_titles"].get(f"{cn}|{tag}|{key}") if key else None


def title_link_proof(entity, cn: str, qid: str) -> list[str] | None:
    """One active P1574 claim that cites the record and links the approved work."""
    if not isinstance(entity, dict):
        return None
    claims = [claim for claim in cited_claims(entity, "P1574", cn) if _snak_text(claim.get("mainsnak")) == qid]
    return [str(claims[0].get("id"))] if len(claims) == 1 else None


def uniform_title_case_state(cn: str, fields, entity) -> dict:
    """The evidence for a MARC 730 case whose headings are all in the approved table."""
    rows = [approved_title(field, cn, "730") for field in fields]
    if not rows or any(row is None for row in rows):
        return {}
    links = [row for row in rows if row["action"] == "link"]
    if not links:
        return {"reason": "uniform_title_closed_by_reviewed_table"}
    proofs = [title_link_proof(entity, cn, row["qid"]) for row in links]
    if all(proofs) and isinstance(entity, dict) and entity.get("lastrevid"):
        return {
            "verified": True, "reason": "verified_approved_uniform_title", "property": "P1574",
            "verified_matches": [{"statement_id": proof[0], "value": row["qid"]} for proof, row in zip(proofs, links)],
            "verified_target_qid": entity["id"], "verified_target_revision": entity["lastrevid"],
        }
    return {"reason": "approved_uniform_title_waits_for_write"}


def _record_qids(cases, records) -> dict[str, str]:
    return {
        case["control_number"]: case["qid"] for case in cases
        if case.get("qid") and case.get("control_number") in records
    }


def _active(manuscript, pid: str, qid: str) -> bool:
    return any(
        claim.get("rank") != "deprecated" and _snak_text(claim.get("mainsnak")) == qid
        for claim in (manuscript.get("claims") or {}).get(pid, [])
    )


def title_link_patches(record, manuscript, cn, build_claim) -> list:
    """P1574 claims for the approved titles that the manuscript does not link yet."""
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    targets: dict[str, str | None] = {}
    for row in marc.occurrences(record):
        tag = row["tag"]
        if tag == "880":
            links = [str(sf["value"]) for sf in _subfields(row) if sf.get("code") == "6"]
            if len(links) != 1 or links[0][:3] not in {"245", "246", "740"}:
                continue
        if tag not in _TITLE_TAGS or not (approved := approved_title(row, cn, tag)):
            continue
        if approved["action"] != "link":
            continue
        titles = [str(sf["value"]).strip() for sf in _subfields(row) if sf.get("code") == "a"]
        written = titles[0] if tag != "730" and len(titles) == 1 else None
        targets.setdefault(approved["qid"], written)
    return [
        build_claim(WikidataStatement(
            "P1574", qid, "item",
            qualifiers=[{"property": "P1932", "value": written, "type": "string"}] if written else [],
            references=nli_reference(cn),
        ))
        for qid, written in targets.items() if not _active(manuscript, "P1574", qid)
    ]


def _current_holders(record) -> list[str]:
    return [
        name.strip() for row in marc.occurrences(record)
        if row["tag"] == "710" and any(term in " ".join(marc.values(row, "e")).casefold() for term in _CURRENT)
        for name in marc.values(row, "a")
    ]


def holder_patches(record, manuscript, cn, build_claim) -> list:
    """P195 or P127 for the one reviewed current holder, with its current shelfmark."""
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    current = _current_holders(record)
    if len(current) != 1:
        return []
    # An audited institution (W-143) that MARC 710 names as the current owner gets P195 like a
    # reviewed one. W-75 forbids a default holder, not the holder that the record states.
    audited = resolve_holder(current[0]).qid
    row = reviewed_holder(current[0]) or ({"action": "link", "property": "P195", "qid": audited} if audited else None)
    if not row or row["action"] != "link":
        return []
    if _active(manuscript, row["property"], row["qid"]):
        return []
    marks = {
        value.strip() for occurrence in marc.occurrences(record)
        if occurrence["tag"] == "942" and occurrence["indicators"][0] == "1"
        and [_holder_key(name) for name in marc.values(occurrence, "a")] == [_holder_key(current[0])]
        for value in marc.values(occurrence, "z") if value.strip()
    }
    qualifiers = [{"property": "P217", "value": mark, "type": "string"} for mark in sorted(marks)][:1] if len(marks) == 1 else []
    if row["property"] == "P127":
        qualifiers.append({"property": "P1932", "value": current[0], "type": "string"})
    return [build_claim(WikidataStatement(
        row["property"], row["qid"], "item", qualifiers=qualifiers, references=nli_reference(cn),
    ))]


@lru_cache(maxsize=1)
def inscription_fixes() -> dict[str, list[dict]]:
    data = json.loads((_DATA / "gila_inscription_fixes.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("reviewer") or not data.get("date"):
        raise ValueError("The inscription fix file needs version 1, a reviewer and a date.")
    fixes: dict[str, list[dict]] = {}
    for row in data["fixes"]:
        fixes.setdefault(row["control_number"], []).append(row)
    return fixes


def _p1684_text(claim) -> str:
    value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
    return str(value.get("text") or "") if isinstance(value, dict) else ""


def inscription_patches(record, manuscript, cn, build_claim) -> list:
    """Rule W-440: the approved colophon text replaces a different text, or is added.

    A fix applies only while the record still has the reviewed note. A replacement keeps
    the claim, its qualifiers and its references, and changes only the text.
    """
    from app.pipeline.wikidata_gila_sources import _note_forms, _states_note

    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    notes = {
        " ".join(str(value) for value in marc.values(row, "a"))
        for row in marc.occurrences(record) if row["tag"] in {"957", "500"}
    }
    claims = [
        claim for claim in (manuscript.get("claims") or {}).get("P1684", [])
        if claim.get("rank") != "deprecated"
    ]
    patches = []
    for fix in inscription_fixes().get(cn, []):
        if fix["qid"] != manuscript.get("id") or fix["source_value"] not in notes:
            continue
        if any(_states_note(_p1684_text(claim), _note_forms(fix["text"])) for claim in claims):
            continue
        if fix["action"] == "replace":
            old = [claim for claim in claims if claim.get("id") == fix["claim_id"]]
            if len(old) != 1:
                continue
            patch = deepcopy(old[0])
            patch["mainsnak"]["datavalue"]["value"]["text"] = fix["text"]
            patches.append(patch)
        else:
            patches.append(build_claim(WikidataStatement(
                "P1684", fix["text"], "monolingualtext", language="he",
                qualifiers=[{"property": "P3831", "value": Q_COLOPHON, "type": "item"}],
                references=nli_reference(cn),
            )))
    return patches


@lru_cache(maxsize=1)
def access_links() -> dict[str, list[dict]]:
    data = json.loads((_DATA / "gila_access_links.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("reviewer") or not data.get("date"):
        raise ValueError("The access link file needs version 1, a reviewer and a date.")
    links: dict[str, list[dict]] = {}
    for row in data["links"]:
        links.setdefault(row["control_number"], []).append(row)
    return links


_URL_PROPERTIES = ("P953", "P973", "P6108", "P4765")


def _valid_url(url: str) -> bool:
    return bool(re.fullmatch(r"https?://\S+", url))


def access_link_patches(record, manuscript, cn, build_claim) -> list:
    """Rule W-441: an approved MARC 856 link is P973 with the exact URL (W-425 verifies it)."""
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    urls = {str(value).strip() for row in marc.occurrences(record) if row["tag"] == "856" for value in marc.values(row, "u")}
    patches = []
    for link in access_links().get(cn, []):
        if link["qid"] != manuscript.get("id") or link["url"] not in urls or not _valid_url(link["url"]):
            continue
        if any(_active(manuscript, pid, link["url"]) for pid in _URL_PROPERTIES):
            continue
        patches.append(build_claim(WikidataStatement("P973", link["url"], "url", references=nli_reference(cn))))
    return patches


def catalogue_number_patches(record, manuscript, cn, build_claim) -> list:
    """Rule W-442: a MARC 942 catalogue number without a cited P528 claim gets one (W-431)."""
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    existing = {
        unicodedata.normalize("NFC", _snak_text(claim.get("mainsnak")))
        for claim in (manuscript.get("claims") or {}).get("P528", []) if claim.get("rank") != "deprecated"
    }
    numbers = []
    for row in marc.occurrences(record):
        names = marc.values(row, "a")
        values = [unicodedata.normalize("NFC", value.strip()) for value in marc.values(row, "z")]
        if (row["tag"] == "942" and len(names) == 1 and names[0].strip().casefold().startswith("catalogue")
                and len(values) == 1 and values[0] and values[0] not in existing and values[0] not in numbers):
            numbers.append(values[0])
    return [
        build_claim(WikidataStatement("P528", number, "string", references=nli_reference(cn)))
        for number in numbers
    ]


# Rule W-446: the user approved Judeo-Arabic on 2026-12-16 for the MARC 041 codes that have
# no P407 case. Only the approved codes get a new language claim.
_APPROVED_LANGUAGE_CODES = frozenset({"jrb"})


def language_patches(record, manuscript, cn, build_claim) -> list:
    """Rule W-446: P407 for an approved MARC 041 language code, with the record reference."""
    from converter.wikidata.property_mapping import LANG_TO_QID

    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    codes = dict.fromkeys(
        value.strip() for row in marc.occurrences(record) if row["tag"] == "041"
        for value in marc.values(row, "a")
    )
    return [
        build_claim(WikidataStatement("P407", LANG_TO_QID[code], "item", references=nli_reference(cn)))
        for code in codes
        if code in _APPROVED_LANGUAGE_CODES and LANG_TO_QID.get(code)
        and not _active(manuscript, "P407", LANG_TO_QID[code])
    ]


@lru_cache(maxsize=1)
def approved_person_links() -> frozenset[tuple[str, str, str]]:
    """Rule W-438: only the person rows that the user approved on 2026-12-13 are planned."""
    data = json.loads((_DATA / "gila_person_links.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("reviewer") or not data.get("date"):
        raise ValueError("The person link file needs version 1, a reviewer and a date.")
    return frozenset((row["control_number"], row["field"], row["person_qid"]) for row in data["links"])


def _approved(cn, proof) -> bool:
    return (cn, proof.field, proof.person_qid) in approved_person_links()


def _qualifier_texts(claim, pid: str) -> list[str]:
    return [_snak_text(snak) for snak in (claim.get("qualifiers") or {}).get(pid, [])]


def person_role_patches(record, manuscript, cn, build_claim) -> list:
    """Rule W-438: the reviewed person of a manuscript role (P3342, P11603).

    A named unknown claim (W-400) with the same credited name and role gets the person
    and the reviewed reference block. Without such a claim, a new claim is added.
    """
    if set(_claim_values(manuscript, "P3959")) != {cn}:
        return []
    patches = []
    for proof in reviewed_roles(cn, record):
        if (not proof.person_qid or proof.excluded_qid or proof.property_id not in {"P3342", "P11603"}
                or not _approved(cn, proof)):
            continue
        claims = [
            claim for claim in (manuscript.get("claims") or {}).get(proof.property_id, [])
            if claim.get("rank") != "deprecated"
        ]
        if any(_snak_text(claim.get("mainsnak")) == proof.person_qid for claim in claims):
            continue
        new = build_claim(proof.statement(cn))
        role = [proof.role_qid] if proof.role_qid else []
        unknown = [
            claim for claim in claims
            if (claim.get("mainsnak") or {}).get("snaktype") == "somevalue"
            and _qualifier_texts(claim, "P1932") == [proof.name] and _qualifier_texts(claim, "P3831") == role
        ]
        if len(unknown) == 1:
            patch = deepcopy(unknown[0])
            patch["mainsnak"] = new["mainsnak"]
            patch["references"] = [*patch.get("references", []), *new.get("references", [])]
            patches.append(patch)
        elif not unknown:
            patches.append(new)
    return patches


async def plan_reviewed_links(cases, records, *, check, build_claim, reader=None):
    """Plan the approved holder and title claims on the project manuscripts."""
    reader = reader or ReferenceItemReader()
    manuscripts = _record_qids(cases, records)
    entities: dict[str, dict] = {}
    await _load_items(reader, set(manuscripts.values()), entities, check)
    plans = []
    for cn, qid in sorted(manuscripts.items()):
        manuscript = entities.get(qid)
        if not manuscript:
            continue
        patches = [
            *holder_patches(records[cn], manuscript, cn, build_claim),
            *title_link_patches(records[cn], manuscript, cn, build_claim),
            *person_role_patches(records[cn], manuscript, cn, build_claim),
            *inscription_patches(records[cn], manuscript, cn, build_claim),
            *access_link_patches(records[cn], manuscript, cn, build_claim),
            *catalogue_number_patches(records[cn], manuscript, cn, build_claim),
            *language_patches(records[cn], manuscript, cn, build_claim),
        ]
        if patches:
            plans.append(PlannedEdit(manuscript, patches, [], {qid: manuscript["lastrevid"]}))
    plans.extend(await _plan_reviewed_authors(manuscripts, records, entities, reader, check, build_claim))
    return plans


def _record_title(record) -> str | None:
    if record.get("title"):
        return str(record["title"])
    titles = [value for row in marc.occurrences(record) if row["tag"] == "245" for value in marc.values(row, "a")]
    return titles[0] if titles else None


async def _plan_reviewed_authors(manuscripts, records, entities, reader, check, build_claim):
    """Rule W-438: a reviewed author (P50) goes on the work that the audit checks."""
    from app.pipeline.wikidata_gila_people import _author_target

    wanted = {
        cn: proofs for cn in manuscripts
        if (proofs := [p for p in reviewed_roles(cn, records[cn])
                       if p.property_id == "P50" and p.person_qid and _approved(cn, p)])
    }
    works = {
        _snak_text(claim.get("mainsnak")) for cn in wanted
        for claim in (entities.get(manuscripts[cn], {}).get("claims") or {}).get("P1574", [])
    } - {""}
    await _load_items(reader, works, entities, check)
    patches: dict[str, dict] = {}
    for cn, proofs in sorted(wanted.items()):
        manuscript = entities.get(manuscripts[cn])
        if not manuscript:
            continue
        record = {**records[cn], "title": _record_title(records[cn])}
        fields = {marc.source_key(row): row for row in marc.occurrences(records[cn])}
        for proof in proofs:
            target = _author_target(fields[proof.field], record, manuscript, entities, cn) if proof.field in fields else {}
            if not target.get("id") or _active(target, "P50", proof.person_qid):
                continue
            claim = build_claim(proof.statement(cn))
            # One claim per work and person; each record adds its own reference block.
            if same := patches.setdefault(target["id"], {}).get(proof.person_qid):
                same["references"] = [*same.get("references", []), *claim.get("references", [])]
            else:
                patches[target["id"]][proof.person_qid] = claim
    return [
        PlannedEdit(entities[qid], list(rows.values()), [], {qid: entities[qid]["lastrevid"]})
        for qid, rows in sorted(patches.items())
    ]
