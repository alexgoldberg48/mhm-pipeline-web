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


def _plan(record, manuscript, heading):
    from app.pipeline.wikidata_gila_people_batch import repair_claim_builder
    from app.pipeline.wikidata_gila_places import place_patch

    return place_patch(record, manuscript, CN, heading, repair_claim_builder())


def _identified(**claims):
    snak = {"snaktype": "value", "datavalue": {"value": CN}}
    return {"id": "Q1", "lastrevid": 3, "claims": {"P3959": [{"mainsnak": snak}], **claims}}


def test_a_place_of_writing_of_the_reviewed_table_becomes_one_p1071_claim():
    record = _record(("Safed (Israel)", "place of writing"))
    patch, held = _plan(record, _identified(), "Safed (Israel)")
    assert held is None and patch["mainsnak"]["property"] == "P1071"
    assert patch["mainsnak"]["datavalue"]["value"]["id"] == "Q188336"
    live = {**_manuscript("Q188336"), "id": "Q1"}
    assert proved_place_of_writing(record, "Safed (Israel)", live, {}, CN) == "Q188336"


def test_a_related_place_becomes_p7153_with_the_role_and_then_verifies():
    from app.pipeline.wikidata_gila_facts import proved_related_place
    from converter.wikidata.property_mapping import Q_PLACE_OF_ATTESTATION

    record = _record(("Safed (Israel)", "related place"))
    patch, held = _plan(record, _identified(), "Safed (Israel)")
    assert held is None and patch["mainsnak"]["property"] == "P7153"
    assert patch["qualifiers"]["P3831"][0]["datavalue"]["value"]["id"] == Q_PLACE_OF_ATTESTATION
    assert proved_related_place(record, "Safed (Israel)", _identified(), CN) is None
    after = _identified(P7153=[{**patch, "id": "Q1$place"}])
    assert proved_related_place(record, "Safed (Israel)", after, CN) == "Q188336"
    assert _plan(record, after, "Safed (Israel)") == (None, "related_place_claim_exists")


def test_a_place_outside_the_table_or_without_one_role_makes_no_claim():
    assert _plan(_record(("Nowhere (Utopia)", "place of writing")), _identified(), "Nowhere (Utopia)") == (
        None, None,
    )
    two = _record(("Safed (Israel)", "place of writing"), ("Safed (Israel)", "related place"))
    assert _plan(two, _identified(), "Safed (Israel)") == (None, "place_role_not_stated")
    existing = {**_manuscript("Q641"), "id": "Q1"}
    existing["claims"]["P3959"] = _identified()["claims"]["P3959"]
    record = _record(("Safed (Israel)", "place of writing"))
    assert _plan(record, existing, "Safed (Israel)") == (None, "production_place_claim_exists")
