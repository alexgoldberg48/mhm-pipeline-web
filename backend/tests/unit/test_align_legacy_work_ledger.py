"""The ledger alignment adds a source key only for a proved work of the same record."""

from app.pipeline.wikidata_qid_ledger import ledger_key_for_item, lookup_ledger_qid
from scripts import align_legacy_work_ledger as al
from scripts.redirect_own_duplicates import CREATOR

NS = "wikidata"
RECORD = "990000885680205171"
TITLE = "לזכרון אכתוב המעשה העצום"
LOCAL = f"work:לזכרון_אכתוב_המעשה_העצום:source:{RECORD}"


def _work(local_id: str = LOCAL, title: str = TITLE) -> dict:
    return {
        "local_id": local_id,
        "entity_type": "work",
        "statements": [{"property": "P1476", "value": {"text": title, "language": "he"}}],
    }


def _rows(ledger: dict, items: list | None = None) -> list:
    return al.candidate_rows(
        items or [_work()], ledger, NS, ledger_key_for_item, lookup_ledger_qid
    )


def _entity(
    title: str = TITLE, records: tuple = (RECORD,), classes: tuple = ("Q47461344",)
) -> dict:
    return {
        "id": "Q1",
        "lastrevid": 5,
        "claims": {
            "P31": [{"mainsnak": {"datavalue": {"value": {"id": c}}}} for c in classes],
            "P1476": [{
                "mainsnak": {"datavalue": {"value": {"text": title, "language": "he"}}},
                "references": [
                    {"snaks": {"P3959": [{"datavalue": {"value": r}}]}} for r in records
                ],
            }],
        },
    }


def test_an_old_author_key_with_one_qid_is_a_candidate() -> None:
    rows = _rows({f"{NS}:work:work:לזכרון_אכתוב_המעשה_העצום:author:": "Q1"})
    assert [(r["status"], r["qids"], r["new_key"]) for r in rows] == [
        ("ready", ["Q1"], f"{NS}:work:{LOCAL}")
    ]


def test_a_work_with_the_new_key_is_skipped() -> None:
    assert _rows({f"{NS}:work:{LOCAL}": "Q1"}) == []


def test_two_qids_for_the_old_key_are_held() -> None:
    rows = _rows({
        f"{NS}:work:work:לזכרון_אכתוב_המעשה_העצום": "Q1",
        f"{NS}:work:work:לזכרון_אכתוב_המעשה_העצום:author:X": "Q2",
    })
    assert rows[0]["status"] == "held"


def test_a_qid_of_another_record_is_held() -> None:
    rows = _rows({
        f"{NS}:work:work:לזכרון_אכתוב_המעשה_העצום:author:": "Q1",
        f"{NS}:work:work:other:source:990000000000205171": "Q1",
    })
    assert rows[0]["reasons"] == ["another record's source key uses the QID"]


def test_a_work_without_an_old_key_is_reported_only() -> None:
    assert _rows({})[0]["status"] == "no_old_key"


def test_the_live_work_of_the_same_record_passes() -> None:
    assert al.live_reasons(_entity(), CREATOR, [TITLE], [RECORD]) == []


def test_live_checks_stop_every_unproved_case() -> None:
    assert al.live_reasons({"missing": ""}, CREATOR, [TITLE], [RECORD]) == [
        "the item is missing or a redirect"
    ]
    assert "the item is not a work" in al.live_reasons(
        _entity(classes=("Q87167", "Q47461344")), CREATOR, [TITLE], [RECORD]
    )
    assert al.live_reasons(_entity(title="אחר"), CREATOR, [TITLE], [RECORD]) == [
        "the P1476 title differs from the build title"
    ]
    assert al.live_reasons(
        _entity(records=(RECORD, "990000000000205171")), CREATOR, [TITLE], [RECORD]
    ) == ["the P1476 references do not cite exactly this record"]
    assert al.live_reasons(_entity(), "Someone else", [TITLE], [RECORD]) == [
        "the project account did not make the first revision"
    ]


def test_a_work_without_a_record_in_its_id_uses_the_build_records() -> None:
    item = {**_work(local_id="work:גורלות"), "record_ids": [RECORD]}
    rows = _rows({f"{NS}:work:work:גורלות:author:משה בן מימון": "Q1"}, [item])
    assert [(r["status"], r["records"], r["exact"]) for r in rows] == [("ready", [RECORD], False)]
    assert al.live_reasons(_entity(), CREATOR, [TITLE], [RECORD, "990000000000205171"], False) == []
    assert al.live_reasons(
        _entity(records=("990000000000205171",)), CREATOR, [TITLE], [RECORD], False
    ) == ["the P1476 references cite a record outside the build work"]


def test_a_work_without_any_record_is_held() -> None:
    rows = _rows({f"{NS}:work:work:גורלות:author:X": "Q1"}, [_work(local_id="work:גורלות")])
    assert rows[0]["reasons"] == ["the build work has no record"]
