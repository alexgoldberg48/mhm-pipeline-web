"""A former holding from MARC 942 is published once, with its old shelfmark (Rule W-419)."""

from app.pipeline.wikidata_gila_former_holdings import former_holders, former_holding_patches
from app.pipeline.wikidata_gila_people_batch import repair_claim_builder
from converter.wikidata.property_mapping import Q_FORMER_OWNER_ROLE

CN = "990000413710205171"


def _field(tag, occurrence, *subfields):
    return {"tag": tag, "occurrence": occurrence, "indicators": [" ", " "],
            "subfields": [{"code": code, "value": value} for code, value in subfields]}


def _record(role="former owner"):
    return {"001": CN, "marc_occurrences": [
        _field("942", 1, ("a", "The National Library of Israel"), ("z", "Ms. Heb. 7063=4")),
        _field("942", 2, ("a", "Allony, Nehemia"), ("z", "Ms. 161")),
        _field("710", 1, ("a", "The National Library of Israel"), ("e", "current owner")),
        _field("700", 1, ("a", "Allony, Nehemia"), ("e", role)),
    ]}


def _snak(value):
    data = {"id": value} if str(value).startswith("Q") else value
    return {"snaktype": "value", "datavalue": {"value": data}}


def _manuscript(*owners):
    reference = [{"snaks": {"P3959": [_snak(CN)]}}]
    return {"id": "Q1", "lastrevid": 9, "claims": {
        "P3959": [{"mainsnak": _snak(CN)}],
        "P3342": [{**claim, "references": reference} for claim in owners],
    }}


def _owner(name, mark=None):
    qualifiers = {"P1932": [_snak(name)], "P3831": [_snak(Q_FORMER_OWNER_ROLE)]}
    if mark:
        qualifiers["P217"] = [_snak(mark)]
    return {"id": "Q1$owner", "mainsnak": {"snaktype": "somevalue"}, "qualifiers": qualifiers}


def _plan(record, manuscript):
    return former_holding_patches(record, manuscript, CN, {}, repair_claim_builder())


def test_only_a_holder_with_the_role_former_owner_is_a_former_holder():
    assert len(former_holders(_record())) == 1
    assert former_holders(_record("scribe")) == set()
    assert _plan(_record("scribe"), _manuscript()) == ([], [])


def test_a_missing_former_holding_becomes_one_named_claim_with_its_shelfmark():
    (patch,), held = _plan(_record(), _manuscript())
    assert held == [] and "id" not in patch
    assert patch["mainsnak"]["snaktype"] == "somevalue"
    values = {
        pid: [snak["datavalue"]["value"] for snak in rows]
        for pid, rows in patch["qualifiers"].items()
    }
    assert values["P1932"] == ["Allony, Nehemia"] and values["P217"] == ["Ms. 161"]
    assert values["P3831"][0]["id"] == Q_FORMER_OWNER_ROLE


def test_an_existing_former_owner_claim_gets_the_shelfmark_and_is_not_doubled():
    (patch,), _ = _plan(_record(), _manuscript(_owner("Allony, Nehemia")))
    assert patch["id"] == "Q1$owner"
    assert patch["qualifiers"]["P217"][0]["datavalue"]["value"] == "Ms. 161"
    assert patch["qualifiers"]["P1932"] and patch["references"]


def test_a_published_holding_or_a_different_shelfmark_makes_no_patch():
    assert _plan(_record(), _manuscript(_owner("Allony, Nehemia", "Ms. 161"))) == ([], [])
    patches, held = _plan(_record(), _manuscript(_owner("Allony, Nehemia", "Ms. 9")))
    assert patches == [] and held == [("942:2", "former_owner_claim_needs_review")]


def test_a_shelfmark_on_a_claim_with_another_spelling_of_the_holder_makes_no_patch():
    other_spelling = {"id": "Q1$qafih", "mainsnak": _snak("Q2911194"), "qualifiers": {
        "P3831": [_snak(Q_FORMER_OWNER_ROLE)], "P217": [_snak("Ms. 161")],
    }}
    assert _plan(_record(), _manuscript(other_spelling)) == ([], [])


def _marks(patch):
    return [snak["datavalue"]["value"] for snak in patch["qualifiers"]["P217"]]


def test_several_old_shelfmarks_of_one_holder_make_one_patch():
    # Q141747640: Sassoon `Ms. 1037` to `Ms. 1040`. Two patches of one claim conflict, and the
    # merge then held every claim of the item.
    record = _record()
    record["marc_occurrences"].append(_field("942", 3, ("a", "Allony, Nehemia"), ("z", "Ms. 162")))
    (patch,), held = _plan(record, _manuscript(_owner("Allony, Nehemia")))
    assert held == [] and patch["id"] == "Q1$owner"
    assert _marks(patch) == ["Ms. 161", "Ms. 162"] and patch["qualifiers-order"].count("P217") == 1
    (new,), _ = _plan(record, _manuscript())
    assert "id" not in new and _marks(new) == ["Ms. 161", "Ms. 162"]


def _stern(indicator="5"):
    return {"001": CN, "marc_occurrences": [
        _field("942", 1, ("a", "The Palatina Library"), ("z", "Cod. Parm. 3497")),
        {**_field("942", 2, ("a", "Stern, Salomon Gottlieb"), ("z", "102")), "indicators": [indicator, " "]},
        _field("710", 1, ("a", "The Palatina Library"), ("e", "current owner")),
        _field("700", 1, ("a", "שטרן, שלמה זלמן בן גוטליב"), ("e", "בעלים קודמים")),
    ]}


def test_an_indicator_5_holding_adds_its_shelfmark_to_the_reviewed_holder_claim():
    # Q141746942: MARC 700 spells the holder in Hebrew; the reviewed holder table links
    # `Stern, Salomon Gottlieb` to Q55131124, the target of the existing claim.
    owner = {"id": "Q1$stern", "mainsnak": _snak("Q55131124"), "qualifiers": {
        "P1932": [_snak("שטרן, שלמה זלמן בן גוטליב")], "P3831": [_snak(Q_FORMER_OWNER_ROLE)],
    }}
    (patch,), held = _plan(_stern(), _manuscript(owner))
    assert held == [] and patch["id"] == "Q1$stern" and _marks(patch) == ["102"]
    # Without the indicator, or without an existing claim, the other spelling makes no claim.
    assert _plan(_stern(" "), _manuscript(owner)) == ([], [])
    assert _plan(_stern(), _manuscript()) == ([], [])
