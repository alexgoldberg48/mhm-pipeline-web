from app.pipeline import wikidata_gila_holding_sets as holding_sets
from app.pipeline.wikidata_gila_holding_sets import (
    unknown_holder_proof,
    volume_set,
    volume_set_label,
    volume_set_patches,
    volume_set_proof,
)
from converter.wikidata.property_mapping import Q_FORMER_OWNER_ROLE

CN = "990000559760205171"
REF = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"value": CN}}]}}]


def _field(tag, occurrence, *subfields):
    return {"tag": tag, "occurrence": occurrence, "indicators": ["1", " "],
            "subfields": [{"code": code, "value": value} for code, value in subfields]}


def _record(*fields):
    return {"001": CN, "marc_occurrences": list(fields)}


def _snak(pid, value):
    data = {"entity-type": "item", "id": value} if str(value).startswith("Q") else value
    return {"property": pid, "snaktype": "value", "datavalue": {"value": data}}


def _claim(pid, value, qualifiers=None, refs=REF):
    return {"rank": "normal", "mainsnak": _snak(pid, value), "references": refs,
            "qualifiers": {key: [_snak(key, v) for v in values] for key, values in (qualifiers or {}).items()}}


def _entity(label, **claims):
    return {"id": "Q1", "lastrevid": 5, "labels": {"en": {"language": "en", "value": label}},
            "claims": {"P3959": [_claim("P3959", CN)], **claims}}


SET = _record(
    _field("942", 1, ("a", "The Ben Zvi Institute"), ("x", "Jerusalem"), ("c", "Israel"), ("z", "Ms. 2220")),
    _field("942", 2, ("a", "The Ben Zvi Institute"), ("x", "Jerusalem"), ("c", "Israel"), ("z", "Ms. 2224")),
    _field("710", 1, ("a", "The Ben Zvi Institute"), ("e", "current owner")),
)


def test_a_set_of_volumes_gets_each_shelfmark_and_keeps_the_first_label():
    holder, marks = volume_set(SET)
    assert marks == ["Ms. 2220", "Ms. 2224"]
    label = volume_set_label(SET, holder, marks)
    assert label.endswith("Ms. 2220") and "Jerusalem" in label
    one = _entity(label, P217=[_claim("P217", "Ms. 2220")])
    patches, new_label = volume_set_patches(SET, one, CN, lambda statement: statement)
    assert [patch.value for patch in patches] == ["Ms. 2224"] and new_label is None
    assert not volume_set_proof(CN, SET, one)
    both = _entity(label, P217=[_claim("P217", "Ms. 2220"), _claim("P217", "Ms. 2224")])
    assert volume_set_proof(CN, SET, both)


def test_an_old_number_or_another_shelfmark_form_is_not_a_set():
    old = _record(*SET["marc_occurrences"][:1], _field(
        "942", 2, ("a", "The Ben Zvi Institute"), ("z", "Ms. 918 (old no.)"),
    ), SET["marc_occurrences"][2])
    assert volume_set(old) is None
    other = _entity("x", P217=[_claim("P217", "Fond 182, no. 26")])
    assert volume_set_patches(SET, other, CN, lambda statement: statement) == ([], None)


def test_a_reviewed_film_number_is_deprecated_and_the_shelfmarks_are_published(monkeypatch):
    film_set = _record(*SET["marc_occurrences"], _field("090", 1, ("a", "F 32325")))
    item = _entity("F 32325", P217=[_claim("P217", "F 32325")])
    assert volume_set_patches(film_set, item, CN, lambda statement: statement) == ([], None)
    monkeypatch.setattr(holding_sets, "REVIEWED_FILM_SETS", frozenset({CN}))
    patches, label = volume_set_patches(film_set, item, CN, lambda statement: statement)
    assert [patch.value for patch in patches[:2]] == ["Ms. 2220", "Ms. 2224"]
    assert patches[2]["rank"] == "deprecated" and patches[2]["mainsnak"]["datavalue"]["value"] == "F 32325"
    assert label.endswith("Ms. 2220")
    marks = [_claim("P217", "Ms. 2220"), _claim("P217", "Ms. 2224")]
    assert not volume_set_proof(CN, film_set, _entity(label, P217=[*marks, _claim("P217", "F 32325")]))
    deprecated = {**_claim("P217", "F 32325"), "rank": "deprecated"}
    assert volume_set_proof(CN, film_set, _entity(label, P217=[*marks, deprecated]))


UNKNOWN = _record(
    _field("942", 1, ("a", "Unknown Library")),
    _field("942", 2, ("a", "Kapah, Joseph"), ("z", "Ms. 33")),
    _field("710", 1, ("a", "Unknown Library"), ("e", "current owner")),
    _field("710", 2, ("a", "Kapah, Joseph"), ("e", "former owner")),
)


def test_an_unknown_current_holder_verifies_without_a_collection_and_with_each_former_holder():
    owner = _claim("P3342", "Q2911194", {"P3831": [Q_FORMER_OWNER_ROLE], "P217": ["Ms. 33"]})
    item = _entity("F 31992", P3342=[owner])
    assert unknown_holder_proof(CN, UNKNOWN, item, {})
    assert not unknown_holder_proof(CN, UNKNOWN, _entity("Kapah, Joseph. Ms. 33", P3342=[owner]), {})
    assert not unknown_holder_proof(CN, UNKNOWN, _entity("F 31992", P3342=[owner], P195=[_claim("P195", "Q9")]), {})
    assert not unknown_holder_proof(CN, UNKNOWN, _entity("F 31992"), {})
    uncited = _claim("P3342", "Q2911194", {"P3831": [Q_FORMER_OWNER_ROLE], "P217": ["Ms. 33"]}, refs=[])
    assert not unknown_holder_proof(CN, UNKNOWN, _entity("F 31992", P3342=[uncited]), {})


def test_a_named_current_holder_is_not_an_unknown_holder():
    named = _record(*UNKNOWN["marc_occurrences"][:2], _field(
        "710", 1, ("a", "The Jewish Theological Seminary of America"), ("e", "current owner"),
    ), UNKNOWN["marc_occurrences"][3])
    owner = _claim("P3342", "Q2911194", {"P3831": [Q_FORMER_OWNER_ROLE], "P217": ["Ms. 33"]})
    assert not unknown_holder_proof(CN, named, _entity("F 31992", P3342=[owner]), {})


def test_indicator_6_is_a_second_number_only_after_the_q4_approval(monkeypatch):
    bodleian = "The Bodleian Libraries, University of Oxford"
    other = _field("942", 2, ("a", bodleian), ("z", "Ms. Opp. 1007"))
    other["indicators"] = ["6", " "]
    record = _record(
        _field("942", 1, ("a", bodleian), ("z", "Ms. Heb. e. 1")), other,
        _field("710", 3, ("a", bodleian), ("e", "current owner")),
    )
    assert holding_sets.second_numbers(record) is None
    found = holding_sets.second_numbers(record, {"6"})
    assert found and found[1] == ["Ms. Heb. e. 1", "Ms. Opp. 1007"]
    monkeypatch.setattr(holding_sets, "APPROVED_OTHER_INDICATORS", frozenset({"6"}))
    assert holding_sets.second_numbers(record) == found
