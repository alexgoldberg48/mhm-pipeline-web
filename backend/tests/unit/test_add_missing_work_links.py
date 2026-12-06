"""The link executor adds exactly the planned claims, bound to the planned revision."""

import json
from copy import deepcopy

import pytest

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts import add_missing_work_links as ad
from scripts.plan_missing_work_links import link_claim
from scripts.redirect_own_duplicates import CREATOR

RECORD = "990000885680205171"
QUALIFIERS = [
    {"type": "string", "value": "לזכרון אכתוב", "property": "P1932"},
    {"type": "string", "value": "70ב-71א", "property": "P958"},
]


def _entity() -> dict:
    return {
        "id": "Q1",
        "lastrevid": 10,
        "claims": {
            "P3959": [{"id": "Q1$a", "mainsnak": {"datavalue": {"value": RECORD}}}],
            "P1574": [{"id": "Q1$b", "mainsnak": {"datavalue": {"value": {"id": "Q9"}}}}],
        },
    }


def _item(*targets: str) -> dict:
    return {
        "qid": "Q1", "lastrevid": 10, "reasons": [],
        "adds": [
            {"target": t, "claim": link_claim(t, QUALIFIERS, RECORD)} for t in targets or ("Q2",)
        ],
    }


class FakeGateway:
    def __init__(self) -> None:
        self.entity = _entity()
        self.posts: list[dict] = []
        self.comment = ""
        self.reject_next: list[str] = []
        self.tamper = False
        self.allowed: list[str] = []

    def fetch(self, qid):
        return deepcopy(self.entity)

    def latest_revision(self, qid):
        return {"user": CREATOR, "comment": self.comment}

    def assert_allowed(self, qid):
        self.allowed.append(qid)

    def post(self, parameters):
        if self.reject_next:
            code = self.reject_next.pop(0)
            raise WriteRejectedError("rejected", code=code, retry_after_seconds=1)
        assert parameters["baserevid"] == self.entity["lastrevid"]
        self.posts.append(parameters)
        for n, claim in enumerate(json.loads(parameters["data"])["claims"]):
            claim = {**claim, "id": f"Q1$new{n}"}
            claim["mainsnak"] = {**claim["mainsnak"], "hash": "h"}
            self.entity["claims"].setdefault("P1574", []).append(claim)
        if self.tamper:
            del self.entity["claims"]["P3959"]
        self.entity["lastrevid"] += 1
        self.comment = parameters["summary"]
        return {"success": 1, "entity": {"id": "Q1", "lastrevid": self.entity["lastrevid"]}}


def test_the_planned_link_is_added_and_verified() -> None:
    gateway = FakeGateway()
    receipt = ad.link_item(gateway, _item(), sleep=lambda s: None)
    assert receipt["status"] == "verified" and receipt["revision"] == 11
    assert gateway.allowed == ["Q1"]
    sent = json.loads(gateway.posts[0]["data"])["claims"]
    assert [c["mainsnak"]["datavalue"]["value"]["id"] for c in sent] == ["Q2"]
    assert all("id" not in c for c in sent)
    assert len(gateway.entity["claims"]["P1574"]) == 2


def test_a_second_run_is_already_done() -> None:
    gateway = FakeGateway()
    ad.link_item(gateway, _item(), sleep=lambda s: None)
    assert ad.link_item(gateway, _item(), sleep=lambda s: None)["status"] == "already_done"
    assert len(gateway.posts) == 1


def test_a_changed_item_is_not_edited() -> None:
    gateway = FakeGateway()
    gateway.entity["lastrevid"] = 12
    assert ad.link_item(gateway, _item(), sleep=lambda s: None)["status"] == "blocked"
    assert gateway.posts == []


def test_maxlag_waits_and_sends_again() -> None:
    gateway = FakeGateway()
    gateway.reject_next = ["maxlag"]
    assert ad.link_item(gateway, _item(), sleep=lambda s: None)["status"] == "verified"


def test_another_change_is_uncertain_and_stops_the_batch(tmp_path) -> None:
    gateway = FakeGateway()
    gateway.tamper = True
    second = {**_item(), "qid": "Q3"}
    receipts = ad.run(gateway, [_item(), second], tmp_path / "r.json")
    assert [r["status"] for r in receipts] == ["uncertain"]


def test_target_selection_keeps_only_the_named_links() -> None:
    plan = {"items": [_item("Q2", "Q5"), {**_item("Q7"), "qid": "Q8", "reasons": ["held"]}]}
    items = ad.select_items(plan, ["Q1"], ["Q2"])
    assert [(i["qid"], [a["target"] for a in i["adds"]]) for i in items] == [("Q1", ["Q2"])]
    with pytest.raises(SystemExit):
        ad.select_items(plan, ["Q8"], None)
    with pytest.raises(SystemExit):
        ad.select_items(plan, ["Q1"], ["Q99"])
