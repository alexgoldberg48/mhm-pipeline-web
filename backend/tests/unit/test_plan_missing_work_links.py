"""The link plan adds only proved links to work items of the project account."""

from scripts import plan_missing_work_links as pl
from scripts.redirect_own_duplicates import CREATOR

RECORD = "990000885680205171"
QUALIFIERS = [
    {"type": "string", "value": "לזכרון אכתוב [...] כמה\"ר אברהם", "property": "P1932"},
    {"type": "string", "value": "70ב-71א", "property": "P958"},
    {"type": "item", "value": "Q18122778", "property": "P1480"},
]


def _work(title: str = "לזכרון אכתוב", classes: tuple = ("Q47461344",)) -> dict:
    return {
        "id": "Q2",
        "claims": {
            "P31": [{"mainsnak": {"datavalue": {"value": {"id": c}}}} for c in classes],
            "P1476": [{"mainsnak": {"datavalue": {"value": {"text": title, "language": "he"}}}}],
        },
    }


def _manuscript(links: list | None = None, record: str = RECORD) -> dict:
    return {
        "id": "Q1",
        "lastrevid": 7,
        "claims": {
            "P3959": [{"mainsnak": {"datavalue": {"value": record}}}],
            "P1574": links or [],
        },
    }


def _live_link(target: str, title: str, folios: str) -> dict:
    return {
        "mainsnak": {"datavalue": {"value": {"id": target}}},
        "qualifiers": {
            "P1932": [{"datavalue": {"value": title}}],
            "P958": [{"datavalue": {"value": folios}}],
        },
    }


def _plan(entity: dict, *, user: str = CREATOR, target: dict | None = None,
          target_user: str = CREATOR) -> dict:
    return pl.plan_manuscript(
        "Q1", RECORD, entity, user, [{"target": "Q2", "qualifiers": QUALIFIERS}],
        {"Q2": target or _work()}, {"Q2": target_user},
    )


def test_the_claim_has_the_build_qualifiers_and_the_nli_reference() -> None:
    claim = pl.link_claim("Q2", QUALIFIERS, RECORD)
    assert claim["mainsnak"]["datavalue"]["value"]["id"] == "Q2"
    assert set(claim["qualifiers"]) == {"P1932", "P958", "P1480"}
    assert claim["qualifiers"]["P958"][0]["datavalue"] == {"value": "70ב-71א", "type": "string"}
    assert claim["qualifiers"]["P1480"][0]["datavalue"]["value"]["id"] == "Q18122778"
    reference = claim["references"][0]["snaks"]
    assert set(reference) == {"P248", "P3959", "P854", "P813"}
    assert reference["P3959"][0]["datavalue"]["value"] == RECORD
    assert reference["P813"][0]["datavalue"]["value"]["precision"] == 11
    assert "id" not in claim


def test_a_proved_missing_link_is_added() -> None:
    item = _plan(_manuscript())
    assert [a["target"] for a in item["adds"]] == ["Q2"] and item["held"] == []


def test_an_existing_link_is_not_planned_again() -> None:
    item = _plan(_manuscript([_live_link("Q2", "x", "")]))
    assert item["adds"] == [] and item["held"] == []


def test_the_same_occurrence_on_another_target_is_held() -> None:
    item = _plan(_manuscript([_live_link("Q9", QUALIFIERS[0]["value"], "70ב-71א")]))
    assert item["held"][0]["reasons"] == ["the same occurrence links Q9"]


def test_a_manuscript_of_another_account_holds_every_link() -> None:
    item = _plan(_manuscript(), user="Someone else")
    assert item["adds"] == [] and item["reasons"] == ["another account created the manuscript"]


def test_a_foreign_target_or_a_non_work_is_held() -> None:
    assert _plan(_manuscript(), target_user="Someone else")["held"][0]["reasons"] == [
        "another account created the target"
    ]
    held = _plan(_manuscript(), target=_work(title='שנת הת"ו'))["held"][0]["reasons"]
    assert held == ["the target title fails the work check (year_not_work)"]
    assert "the target is not a work" in _plan(
        _manuscript(), target=_work(classes=("Q87167",))
    )["held"][0]["reasons"]


def test_a_redirected_target_is_held() -> None:
    held = _plan(_manuscript(), target={"id": "Q2", "redirects": {"to": "Q3"}})["held"]
    assert held[0]["reasons"] == ["the target is missing or a redirect"]
