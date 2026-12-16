from app.pipeline import wikidata_gila_corpus_repair as corpus
from app.pipeline.wikidata_gila_final_states import holding_passage_proof
from app.pipeline.wikidata_gila_holding_sets import current_number, second_number_patches, second_numbers
from app.pipeline.wikidata_gila_people_batch import PlannedEdit, repair_claim_builder

CN = "990001029300205171"
JTS = "The Jewish Theological Seminary of America"
REF = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value",
                             "datavalue": {"value": CN, "type": "string"}}]}}]


def _field(tag, occurrence, *subfields, indicator="1"):
    return {"tag": tag, "occurrence": occurrence, "indicators": [indicator, " "],
            "subfields": [{"code": code, "value": value} for code, value in subfields]}


RECORD = {"001": CN, "marc_occurrences": [
    _field("942", 1, ("a", JTS), ("z", "Ms. 2945")),
    _field("942", 2, ("a", JTS), ("z", "Ms. EMC 852"), indicator="4"),
    _field("942", 3, ("a", JTS), ("z", "Ms. 918 (old no.)"), indicator="4"),
    _field("942", 4, ("a", JTS), ("z", "Acc. 41648 (alternative)"), indicator="4"),
    _field("942", 5, ("a", JTS), ("z", "Ms. 3001"), indicator="6"),
    _field("710", 1, ("a", JTS), ("e", "current owner")),
]}


def _item(*marks):
    return {"id": "Q1", "lastrevid": 4, "claims": {
        "P3959": [{"id": "Q1$cn", "rank": "normal", "references": [],
                   "mainsnak": {"property": "P3959", "snaktype": "value",
                                "datavalue": {"value": CN, "type": "string"}}}],
        "P217": [{"id": f"Q1$m{i}", "rank": "normal", "references": REF, "qualifiers": {},
                  "mainsnak": {"property": "P217", "snaktype": "value",
                               "datavalue": {"value": mark, "type": "string"}}}
                 for i, mark in enumerate(marks)],
    }}


def test_the_current_numbers_skip_an_old_number_and_drop_the_alternative_suffix():
    assert current_number("Ms. 918 (old no.)") is None
    assert current_number("Acc. 41648 (alternative)") == "Acc. 41648"
    qid, numbers = second_numbers(RECORD)
    assert qid == "Q107722626"
    assert numbers == ["Ms. 2945", "Ms. EMC 852", "Acc. 41648"]


def test_a_placeholder_number_is_not_a_second_number():
    assert current_number("Ms. EMC ----") is None
    assert current_number("Ms. ?") is None
    record = {"001": CN, "marc_occurrences": [
        _field("942", 1, ("a", JTS), ("z", "Ms. 8088")),
        _field("942", 2, ("a", JTS), ("z", "Ms. EMC ----"), indicator="4"),
        _field("710", 1, ("a", JTS), ("e", "current owner")),
    ]}
    assert second_numbers(record) is None
    assert second_number_patches(record, _item("Ms. 8088"), CN, repair_claim_builder()) == []


def test_each_other_number_becomes_a_qualified_p217_and_the_main_one_is_preferred():
    item = _item("Ms. 2945")
    patches = second_number_patches(RECORD, item, CN, repair_claim_builder())
    added = [patch for patch in patches if not patch.get("id")]
    assert sorted(patch["mainsnak"]["datavalue"]["value"] for patch in added) == ["Acc. 41648", "Ms. EMC 852"]
    assert all(patch["qualifiers"]["P195"][0]["datavalue"]["value"]["id"] == "Q107722626" for patch in added)
    main, = [patch for patch in patches if patch.get("id")]
    assert main["id"] == "Q1$m0" and main["rank"] == "preferred"
    assert corpus.preserves_claim_evidence(PlannedEdit(item, patches, [], {"Q1": 4}))


def test_another_form_of_the_main_number_or_two_main_numbers_is_held():
    assert second_number_patches(RECORD, _item("Fond 2945"), CN, repair_claim_builder()) == []
    assert second_number_patches(RECORD, _item("Ms. 2945", "Ms. EMC 852"), CN, repair_claim_builder()) == []


def test_the_holding_passage_of_an_alternative_number_verifies_through_the_new_claim():
    item = _item("Ms. 2945")
    item["claims"]["P217"].append({
        "id": "Q1$acc", "rank": "normal", "references": REF,
        "qualifiers": {"P195": [{"property": "P195", "snaktype": "value",
                                 "datavalue": {"value": {"entity-type": "item", "id": "Q107722626"}}}]},
        "mainsnak": {"property": "P217", "snaktype": "value", "datavalue": {"value": "Acc. 41648", "type": "string"}},
    })
    assert holding_passage_proof(RECORD["marc_occurrences"][3], item, CN, {}) == ["Q1$acc"]


def test_an_indicator_6_number_is_held_and_one_current_shelfmark_is_not_a_volume_set():
    from app.pipeline.wikidata_gila_holding_sets import volume_set

    assert "Ms. 3001" not in second_numbers(RECORD)[1]
    assert volume_set(RECORD) is None


def test_the_holding_label_check_accepts_a_preferred_main_shelfmark_with_its_second_numbers():
    from app.pipeline.wikidata_gila_audit import current_holding_label

    record = {**RECORD, "_control_number": CN}
    label = current_holding_label(CN, record, _item("Ms. 2945"))
    assert label == f"{JTS}, Ms. 2945"
    item = _item("Ms. 2945", "Ms. EMC 852", "Acc. 41648")
    assert current_holding_label(CN, record, item) is None
    item["claims"]["P217"][0]["rank"] = "preferred"
    assert current_holding_label(CN, record, item) == label
    item["claims"]["P217"][1]["rank"] = "preferred"
    assert current_holding_label(CN, record, item) is None
    unknown = _item("Ms. 2945", "Ms. 3001")
    unknown["claims"]["P217"][0]["rank"] = "preferred"
    assert current_holding_label(CN, record, unknown) is None


def test_a_record_with_only_passage_rows_still_gets_its_second_numbers():
    import asyncio
    from contextlib import asynccontextmanager

    from app.pipeline.wikidata_gila_holding_sets import plan_second_numbers

    class Reader:
        @asynccontextmanager
        async def _public_client(self):
            yield None

        async def fetch_batch(self, client, qids):
            return {qid: _item("Ms. 2945") for qid in qids}

    async def check():
        return None

    passage = {"case_id": "passage:abc", "points": [1, 8], "qid": "Q1", "control_number": CN}
    plans = asyncio.run(plan_second_numbers(
        [passage], {CN: RECORD}, check=check, build_claim=repair_claim_builder(), reader=Reader(),
    ))
    assert [plan.target["id"] for plan in plans] == ["Q1"]
    assert sorted(
        patch["mainsnak"]["datavalue"]["value"] for patch in plans[0].patches if not patch.get("id")
    ) == ["Acc. 41648", "Ms. EMC 852"]
