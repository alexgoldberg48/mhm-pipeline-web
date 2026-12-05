"""Links to unproved persons become named unknown values on our own items only."""

import json
from copy import deepcopy

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts import unlink_unproved_persons as ul
from scripts.redirect_own_duplicates import CREATOR


def _item_snak(prop: str, qid: str) -> dict:
    return {
        "snaktype": "value",
        "property": prop,
        "hash": "h",
        "datatype": "wikibase-item",
        "datavalue": {
            "type": "wikibase-entityid",
            "value": {"entity-type": "item", "numeric-id": int(qid[1:]), "id": qid},
        },
    }


def _claim(claim_id: str, person: str = "Q50", name: str | None = "אליהו דלפוגיט") -> dict:
    qualifiers = {}
    if name is not None:
        qualifiers["P1932"] = [
            {
                "snaktype": "value",
                "property": "P1932",
                "datatype": "string",
                "datavalue": {"type": "string", "value": name},
            }
        ]
    return {
        "id": claim_id,
        "type": "statement",
        "rank": "normal",
        "mainsnak": _item_snak("P11603", person),
        "qualifiers": qualifiers,
        "references": [{"snaks": {"P248": [_item_snak("P248", "Q118384267")]}}],
    }


def _entity() -> dict:
    return {
        "id": "Q1",
        "lastrevid": 10,
        "labels": {"he": {"language": "he", "value": "כתב יד עברי"}},
        "descriptions": {},
        "aliases": {},
        "sitelinks": {},
        "claims": {
            "P11603": [_claim("Q1$a"), _claim("Q1$b", person="Q77")],
            "P31": [
                {
                    "id": "Q1$t",
                    "type": "statement",
                    "rank": "normal",
                    "mainsnak": _item_snak("P31", "Q87167"),
                }
            ],
        },
    }


def _plan() -> dict:
    return ul.plan_item("Q1", _entity(), [{"user": CREATOR}], {"Q50"})


class FakeGateway:
    def __init__(self) -> None:
        self.entity = _entity()
        self.posts: list[dict] = []
        self.allowed: list[str] = []
        self.reject_next: list[str] = []
        self.comment = ""
        self.tamper = False

    def fetch(self, qid):
        return deepcopy(self.entity)

    def latest_revision(self, qid):
        return {"user": CREATOR, "comment": self.comment}

    def assert_allowed(self, qid):
        self.allowed.append(qid)

    def post(self, parameters):
        if self.reject_next:
            raise WriteRejectedError(
                "rejected", code=self.reject_next.pop(0), retry_after_seconds=1
            )
        self.posts.append(dict(parameters))
        assert parameters["baserevid"] == self.entity["lastrevid"]
        for after in json.loads(parameters["data"])["claims"]:
            rows = self.entity["claims"][after["mainsnak"]["property"]]
            rows[:] = [after if row["id"] == after["id"] else row for row in rows]
        if self.tamper:
            self.entity["claims"].pop("P31")
        self.entity["lastrevid"] += 1
        self.comment = parameters["summary"]
        return {"success": 1, "entity": {"id": "Q1", "lastrevid": self.entity["lastrevid"]}}


def test_only_links_to_scope_persons_change_and_keep_qualifiers_and_references() -> None:
    plan = _plan()
    assert plan["status"] == "ready"
    assert [c["claim_id"] for c in plan["changes"]] == ["Q1$a"]
    after = plan["changes"][0]["after"]
    assert after["mainsnak"] == {
        "snaktype": "somevalue",
        "property": "P11603",
        "datatype": "wikibase-item",
    }
    assert after["qualifiers"] == _claim("Q1$a")["qualifiers"]
    assert after["references"] == _claim("Q1$a")["references"]
    assert plan["changes"][0]["name"] == "אליהו דלפוגיט"


def test_the_run_writes_one_revision_bound_edit_and_verifies() -> None:
    gateway = FakeGateway()
    receipt = ul.unlink_item(gateway, _plan(), sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert len(gateway.posts) == 1 and gateway.allowed == ["Q1"]
    rows = {c["id"]: c for c in gateway.entity["claims"]["P11603"]}
    assert rows["Q1$a"]["mainsnak"]["snaktype"] == "somevalue"
    assert rows["Q1$b"]["mainsnak"]["datavalue"]["value"]["id"] == "Q77"


def test_a_finished_item_is_already_done() -> None:
    gateway = FakeGateway()
    ul.unlink_item(gateway, _plan(), sleep=lambda s: None)
    assert ul.unlink_item(gateway, _plan(), sleep=lambda s: None)["status"] == "already_done"
    assert len(gateway.posts) == 1


def test_an_item_that_changed_after_the_plan_is_not_edited() -> None:
    gateway = FakeGateway()
    gateway.entity["lastrevid"] = 11
    assert ul.unlink_item(gateway, _plan(), sleep=lambda s: None)["status"] == "blocked"
    assert gateway.posts == []


def test_maxlag_waits_and_sends_again() -> None:
    gateway = FakeGateway()
    gateway.reject_next = ["maxlag"]
    waits: list[float] = []
    assert ul.unlink_item(gateway, _plan(), sleep=waits.append)["status"] == "verified"
    assert waits == [1]


def test_another_change_on_the_item_is_uncertain_and_stops_the_batch(tmp_path) -> None:
    gateway = FakeGateway()
    gateway.tamper = True
    second = {**_plan(), "item": "Q2"}
    receipts = ul.run(gateway, [_plan(), second], tmp_path / "r.json")
    assert [r["status"] for r in receipts] == ["uncertain"]


def test_hold_without_a_name_a_reference_or_with_another_editor() -> None:
    entity = _entity()
    entity["claims"]["P11603"][0] = _claim("Q1$a", name=None)
    entity["claims"]["P11603"][0]["references"] = []
    held = ul.plan_item("Q1", entity, [{"user": CREATOR}, {"user": "Geagea"}], {"Q50"})
    assert held["status"] == "held"
    assert len(held["reasons"]) == 3
    foreign = ul.plan_item("Q1", _entity(), [{"user": "Someone"}], {"Q50"})
    assert foreign["status"] == "held"


def test_scope_skips_redirects_and_persons_with_an_identifier() -> None:
    entities = {
        "Q50": {"id": "Q50", "claims": {}},
        "Q51": {"id": "Q9", "claims": {}},
        "Q52": {"id": "Q52", "claims": {"P214": [{"mainsnak": {"datatype": "external-id"}}]}},
    }
    assert ul.deletion_scope(entities, ["Q50", "Q51", "Q52"]) == ["Q50"]
