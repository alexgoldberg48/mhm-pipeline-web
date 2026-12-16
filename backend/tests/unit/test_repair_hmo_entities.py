from converter.wikibase.hmo_exporter import _move_mazal_from_viaf
from converter.wikibase.models import WikibaseEntityDraft, WikibaseStatementDraft
from scripts import repair_hmo_entities as repair


def _claim(claim_id, pid, value):
    return {"id": claim_id, "mainsnak": {"property": pid, "snaktype": "value",
                                         "datavalue": {"value": value, "type": "string"}}}


def _entity(qid="Q10", descriptions=None, labels=None, **claims):
    return {
        "id": qid, "lastrevid": 7,
        "labels": {lang: {"language": lang, "value": text} for lang, text in (labels or {}).items()},
        "descriptions": {lang: {"language": lang, "value": text} for lang, text in (descriptions or {}).items()},
        "claims": {pid: [_claim(f"{qid}${pid}{i}", pid, value) for i, value in enumerate(values)]
                   for pid, values in claims.items()},
    }


def test_the_description_loses_only_the_linked_manuscripts_prefix():
    entity = _entity(descriptions={
        "en": "Linked to 4 manuscripts (990000597080205171, 990000927260205171, 990001026150205171, +1 more). "
              "Epistemological evidence chain for manuscript 990000927260205171",
        "he": "שער שברי לוחות",
    })
    assert repair.description_fixes(entity) == {
        "en": "Epistemological evidence chain for manuscript 990000927260205171"}


def test_a_rest_that_equals_the_label_removes_the_description():
    entity = _entity(labels={"he": "פרי עץ חיים"},
                     descriptions={"he": "Linked to 2 manuscripts (1, 2). פרי עץ חיים"})
    assert repair.description_fixes(entity) == {"he": ""}
    person = _entity(labels={"he": "נתן"}, descriptions={"he": "Linked to 2 manuscripts (1, 2). נתן ·"})
    assert repair.description_fixes(person) == {"he": ""}


def test_a_mazal_number_leaves_viaf_and_becomes_p296_once():
    entity = _entity(P272=["987007440949105171"], P290=["https://viaf.org/viaf/987007440949105171",
                                                        "https://www.wikidata.org/entity/Q1"])
    remove, add = repair.mazal_fixes(entity)
    assert remove == ["Q10$P2720", "Q10$P2900"]
    assert add == ["987007440949105171"]
    assert repair.mazal_fixes(_entity(P272=["987007440949105171"], P296=["987007440949105171"]))[1] == []


def test_a_disproved_mazal_number_is_only_removed():
    hmo, number = "Q1095", "987007451406105171"
    remove, add = repair.mazal_fixes(_entity(hmo, P272=[number]))
    assert remove == [f"{hmo}$P2720"] and add == []


def test_only_the_duplicate_form_of_a_boolean_or_a_year_is_removed():
    entity = _entity(P204=["False", "false"], P142=["True"], P77=["1697", "+1697-00-00T00:00:00Z"], P219=["1600"])
    assert repair.twin_fixes(entity, "boolean") == ["Q10$P2040"]
    assert repair.twin_fixes(entity, "year") == ["Q10$P770"]


def test_the_edit_removes_claims_adds_p296_and_sets_the_description():
    row = repair.plan_item(_entity(descriptions={"en": "Linked to 2 manuscripts (1, 2). Place X"},
                                   P272=["987007440949105171"]), repair.CHECKS)
    data = repair.edit_data(row)
    assert data["descriptions"] == {"en": {"language": "en", "value": "Place X"}}
    assert {"id": "Q10$P2720", "remove": ""} in data["claims"]
    assert data["claims"][-1]["mainsnak"]["property"] == "P296"
    assert row["base_revid"] == 7 and repair.has_work(row)


def test_two_items_that_would_share_label_and_description_are_refused():
    a = _entity("Q1", labels={"en": "X"}, descriptions={"en": "Linked to 2 manuscripts (1, 2). Same"})
    b = _entity("Q2", labels={"en": "X"}, descriptions={"en": "Linked to 3 manuscripts (1, 2, 3). Same"})
    plan = [repair.plan_item(a, ["description"]), repair.plan_item(b, ["description"])]
    repair.refuse_label_conflicts(plan, {"Q1": a, "Q2": b})
    assert plan[0]["refused"] == [] and plan[1]["refused"] == ["en label and description would equal Q1"]


def _statement(name, value):
    return WikibaseStatementDraft(name, f"urn:{name}", value, "literal")


def test_the_exporter_moves_a_mazal_number_out_of_viaf():
    draft = WikibaseEntityDraft(
        local_id="P1", labels={}, descriptions={}, entity_type="Person", class_uri="urn:c", source_uri="urn:s",
        statements=[_statement("viaf_id", "987007440949105171"),
                    _statement("sameAs", "https://viaf.org/viaf/987007440949105171"),
                    _statement("viaf_id", "12345678")],
    )
    names = [(s.property_name, s.value) for s in _move_mazal_from_viaf(draft).statements]
    assert names == [("mazal_id", "987007440949105171"), ("viaf_id", "12345678")]


def test_a_label_suffix_gets_the_items_own_record_number():
    own, other = "990000612200205171", "990000403370205171"
    entity = _entity("Q27280", labels={"he": f"תורה — {other}", "en": "תורה"},
                     P293=[f"https://w3id.org/mhm/ontology#Expression_תורה_in_{own}"])
    assert repair.label_fixes(entity) == {"he": f"תורה — {own}"}
    counted = _entity("Q1", labels={"he": f"תכלאל — {other} (44)"},
                      P293=[f"https://w3id.org/mhm/ontology#Expression_תכלאל_in_{own}"])
    assert repair.label_fixes(counted) == {"he": f"תכלאל — {own}"}


def test_a_label_without_an_own_record_number_or_with_the_right_one_is_left():
    own = "990000612200205171"
    work = _entity(labels={"he": f"מלאכת שלמה — {own} (2)"}, P293=["https://w3id.org/mhm/ontology#Work_x_by_y"])
    right = _entity(labels={"he": f"אונקלוס — {own}"}, P293=[f"https://w3id.org/mhm/ontology#Person_MS_{own}"])
    assert repair.label_fixes(work) == {} and repair.label_fixes(right) == {}


def test_two_new_labels_with_the_same_description_get_a_counter():
    own, other = "990001192130205171", "990000403370205171"
    uri = [f"https://w3id.org/mhm/ontology#Expression_תכלאל_in_{own}"]
    a = _entity("Q1", labels={"he": f"תכלאל — {other}"}, descriptions={"he": "x"}, P293=uri)
    b = _entity("Q2", labels={"he": f"תכלאל — {other} (2)"}, descriptions={"he": "x"}, P293=uri)
    plan = [repair.plan_item(a, ["label"]), repair.plan_item(b, ["label"])]
    repair.number_label_collisions(plan, {"Q1": a, "Q2": b})
    assert plan[0]["labels"] == {"he": f"תכלאל — {own}"} and plan[1]["labels"] == {"he": f"תכלאל — {own} (2)"}
    assert plan[0]["override"] and repair.edit_data(plan[0])["labels"]["he"]["value"] == f"תכלאל — {own}"
