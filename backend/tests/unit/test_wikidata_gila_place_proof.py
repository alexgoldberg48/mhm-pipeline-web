"""A place of writing verifies only with one source place and one cited live claim (Rule W-414)."""

from app.pipeline.wikidata_gila_facts import proved_place_of_writing

CN = "990000403370205171"


def _record(*places):
    return {"001": CN, "marc_occurrences": [
        {"tag": "751", "occurrence": index, "indicators": [" ", " "], "subfields": [
            {"code": "a", "value": name}, {"code": "e", "value": role},
        ]}
        for index, (name, role) in enumerate(places, 1)
    ]}


def _manuscript(*targets, cn=CN):
    return {"id": "Q1", "claims": {"P1071": [{
        "mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": target}}},
        "references": [{"snaks": {"P3959": [{"snaktype": "value", "datavalue": {"value": cn}}]}}],
    } for target in targets]}}


PLACES = {
    "Q682544": {"labels": {"en": {"value": "Mikulov"}}, "aliases": {}},
    "Q641": {"labels": {"en": {"value": "Venice"}}, "aliases": {"he": [{"value": "ונציה"}]}},
}


def test_the_exact_place_of_writing_is_proved_without_its_qualifier():
    record = _record(("Mikulov (Jihomoravský kraj, Czech Republic)", "place of writing"))
    assert proved_place_of_writing(
        record, "Mikulov (Jihomoravský kraj, Czech Republic)", _manuscript("Q682544"), PLACES, CN,
    ) == "Q682544"


def test_a_different_place_a_second_claim_or_another_record_is_not_proved():
    record = _record(("Mikulov (Czech Republic)", "place of writing"))
    name = "Mikulov (Czech Republic)"
    assert proved_place_of_writing(record, name, _manuscript("Q641"), PLACES, CN) is None
    assert proved_place_of_writing(record, name, _manuscript("Q682544", "Q641"), PLACES, CN) is None
    assert proved_place_of_writing(record, name, _manuscript("Q682544", cn="1"), PLACES, CN) is None


def test_a_related_place_or_two_places_of_writing_are_not_proved():
    related = _record(("Venice (Italy)", "related place"))
    assert proved_place_of_writing(related, "Venice (Italy)", _manuscript("Q641"), PLACES, CN) is None
    two = _record(("Venice (Italy)", "place of writing"), ("Mikulov", "place of writing"))
    assert proved_place_of_writing(two, "Venice (Italy)", _manuscript("Q641"), PLACES, CN) is None
