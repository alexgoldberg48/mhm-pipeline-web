"""The removal of wrong J9U IDs edits only the planned claims of our own items."""

from copy import deepcopy

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts import remove_wrong_authority_ids as rm
from scripts.redirect_own_duplicates import CREATOR


def _claim(claim_id: str, prop: str, value: str) -> dict:
    return {
        "id": claim_id,
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": prop,
            "datavalue": {"type": "string", "value": value},
        },
    }


def _entity(revision: int = 10) -> dict:
    return {
        "id": "Q1",
        "lastrevid": revision,
        "labels": {"he": {"language": "he", "value": "שבתי מולכו"}},
        "descriptions": {},
        "aliases": {},
        "sitelinks": {},
        "claims": {
            "P8189": [_claim("Q1$j9u", "P8189", "987007000000005171")],
            "P214": [_claim("Q1$viaf", "P214", "12345")],
            "P2888": [_claim("Q1$hmo", "P2888", "https://mhm-hmo.wikibase.cloud/wiki/Item:Q9")],
        },
    }


def _item() -> dict:
    return {
        "qid": "Q1",
        "j9u": "987007000000005171",
        "lastrevid": 10,
        "status": "ready",
        "removals": [
            {"claim_id": "Q1$j9u", "property": "P8189", "value": "987007000000005171"},
            {"claim_id": "Q1$viaf", "property": "P214", "value": "12345"},
        ],
    }


class FakeGateway:
    def __init__(self) -> None:
        self.entity = _entity()
        self.posts: list[dict] = []
        self.allowed: list[str] = []
        self.reject_next: list[str] = []
        self.extra_removed: str | None = None
        self.comment = ""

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
        removed = set(parameters["claim"].split("|"))
        if self.extra_removed:
            removed.add(self.extra_removed)
        for prop in list(self.entity["claims"]):
            kept = [c for c in self.entity["claims"][prop] if c["id"] not in removed]
            self.entity["claims"][prop] = kept
            if not kept:
                del self.entity["claims"][prop]
        self.entity["lastrevid"] += 1
        self.comment = parameters["summary"]
        return {
            "success": 1,
            "pageinfo": {"lastrevid": self.entity["lastrevid"]},
            "claims": sorted(parameters["claim"].split("|")),
        }


def test_only_the_planned_claims_go_in_one_revision_bound_edit() -> None:
    gateway = FakeGateway()
    receipt = rm.remove_item(gateway, _item(), sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert len(gateway.posts) == 1
    assert gateway.posts[0]["action"] == "wbremoveclaims"
    assert gateway.posts[0]["claim"] == "Q1$j9u|Q1$viaf"
    assert set(gateway.entity["claims"]) == {"P2888"}
    assert gateway.allowed == ["Q1"]


def test_an_item_that_changed_after_the_plan_is_not_edited() -> None:
    gateway = FakeGateway()
    gateway.entity["lastrevid"] = 11
    assert rm.remove_item(gateway, _item(), sleep=lambda s: None)["status"] == "blocked"
    assert gateway.posts == []


def test_a_claim_with_another_value_is_not_removed() -> None:
    gateway = FakeGateway()
    gateway.entity["claims"]["P214"][0]["mainsnak"]["datavalue"]["value"] = "999"
    assert rm.remove_item(gateway, _item(), sleep=lambda s: None)["status"] == "blocked"
    assert gateway.posts == []


def test_a_finished_removal_is_already_done() -> None:
    gateway = FakeGateway()
    rm.remove_item(gateway, _item(), sleep=lambda s: None)
    assert rm.remove_item(gateway, _item(), sleep=lambda s: None)["status"] == "already_done"
    assert len(gateway.posts) == 1


def test_maxlag_waits_and_sends_again() -> None:
    gateway = FakeGateway()
    gateway.reject_next = ["maxlag"]
    waits: list[float] = []
    assert rm.remove_item(gateway, _item(), sleep=waits.append)["status"] == "verified"
    assert waits == [1]


def test_a_removal_of_another_claim_is_uncertain_and_stops_the_batch(tmp_path) -> None:
    gateway = FakeGateway()
    gateway.extra_removed = "Q1$hmo"
    second = {**_item(), "qid": "Q2"}
    receipts = rm.run(gateway, [_item(), second], tmp_path / "receipts.json")
    assert [r["status"] for r in receipts] == ["uncertain"]


def test_only_ready_items_with_removals_are_selected() -> None:
    plan = [_item(), {**_item(), "qid": "Q2", "removals": []}, {**_item(), "status": "not_ours"}]
    assert [item["qid"] for item in rm.selected_items(plan)] == ["Q1"]


def test_a_plan_item_can_give_its_own_summary() -> None:
    gateway = FakeGateway()
    item = {**_item(), "summary": "Remove a link (audit)", "summary_marker": "Remove a link"}
    item.pop("j9u")
    assert rm.remove_item(gateway, item, sleep=lambda s: None)["status"] == "verified"
    assert gateway.posts[0]["summary"] == "Remove a link (audit)"
    assert rm.remove_item(gateway, item, sleep=lambda s: None)["status"] == "already_done"
    assert len(gateway.posts) == 1
