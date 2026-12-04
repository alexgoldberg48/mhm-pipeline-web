"""The redirect of our own duplicate items edits only what the approved plan names."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts import redirect_own_duplicates as rd

PLAN = Path(__file__).parents[3] / "docs/audits/created-items-audit-2026-12-04/redirect_plan.json"


def _item(qid: str, revision: int, label: str = "תפלות", claims: dict | None = None) -> dict:
    return {
        "id": qid,
        "lastrevid": revision,
        "labels": {"he": {"language": "he", "value": label}} if label else {},
        "descriptions": {},
        "aliases": {},
        "claims": claims or {},
        "sitelinks": {},
    }


def _link_claim(value: str) -> dict:
    return {
        "id": "Q10$abc",
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": "P1574",
            "datatype": "wikibase-item",
            "datavalue": {
                "type": "wikibase-entityid",
                "value": {"entity-type": "item", "numeric-id": int(value[1:]), "id": value},
            },
        },
    }


class FakeGateway:
    def __init__(self) -> None:
        self.items = {
            "Q1": _item("Q1", 100),
            "Q2": _item("Q2", 200),
            "Q10": _item("Q10", 300, label="manuscript", claims={"P1574": [_link_claim("Q2")]}),
        }
        self.redirects: dict[str, str] = {}
        self.posts: list[dict] = []
        self.allowed: list[str] = []
        self.reject_next: list[str] = []
        self.latest_comment = ""

    def fetch(self, qid):
        return deepcopy(self.items[qid])

    def redirect_target(self, qid):
        return self.redirects.get(qid)

    def latest_revision(self, qid):
        return {"user": rd.CREATOR, "comment": self.latest_comment}

    def assert_allowed(self, qid):
        self.allowed.append(qid)

    def post(self, parameters):
        if self.reject_next:
            raise WriteRejectedError(
                "rejected", code=self.reject_next.pop(0), retry_after_seconds=1
            )
        self.posts.append(dict(parameters))
        action = parameters["action"]
        if action == "wbcreateredirect":
            self.redirects[parameters["from"]] = parameters["to"]
            return {"success": 1, "redirected": 1}
        qid = parameters["id"]
        item = self.items[qid]
        assert parameters["baserevid"] == item["lastrevid"]
        if parameters.get("clear"):
            self.items[qid] = _item(qid, item["lastrevid"] + 1, label="")
        else:
            claim = json.loads(parameters["data"])["claims"][0]
            item["claims"]["P1574"] = [claim]
            item["lastrevid"] += 1
        return {"success": 1, "entity": {"id": qid, "lastrevid": self.items[qid]["lastrevid"]}}


def _step() -> dict:
    return {
        "copy": "Q2",
        "target": "Q1",
        "base_revision": 200,
        "repoint_links": [
            {
                "item": "Q10",
                "base_revision": 300,
                "claim_id": "Q10$abc",
                "property": "P1574",
                "from": "Q2",
                "to": "Q1",
            }
        ],
    }


def test_the_approved_plan_has_only_the_bassani_and_work_copies() -> None:
    steps = rd.selected_steps(json.loads(PLAN.read_text(encoding="utf-8")))
    assert len(steps) == 44
    assert sum(step["target"] == "Q118924043" for step in steps) == 23
    assert sum(len(step["repoint_links"]) for step in steps) == 3
    assert "Q141754512" not in {step["copy"] for step in steps}


def test_a_copy_is_repointed_cleared_and_redirected_in_order() -> None:
    gateway = FakeGateway()
    receipt = rd.run_step(gateway, _step(), sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert [p["action"] for p in gateway.posts] == [
        "wbeditentity",
        "wbeditentity",
        "wbcreateredirect",
    ]
    assert (
        gateway.items["Q10"]["claims"]["P1574"][0]["mainsnak"]["datavalue"]["value"]["id"] == "Q1"
    )
    assert gateway.redirects == {"Q2": "Q1"}
    assert gateway.items["Q1"] == _item("Q1", 100)
    assert {"Q10", "Q2"} <= set(gateway.allowed)
    assert "Q1" not in gateway.allowed


def test_a_copy_that_changed_after_the_plan_is_not_edited() -> None:
    gateway = FakeGateway()
    gateway.items["Q2"]["lastrevid"] = 201
    step = _step()
    step["repoint_links"] = []
    receipt = rd.run_step(gateway, step, sleep=lambda s: None)
    assert receipt["status"] == "blocked" and receipt["stage"] == "clear"
    assert gateway.posts == []


def test_a_cleared_copy_continues_with_the_redirect() -> None:
    gateway = FakeGateway()
    gateway.items["Q2"] = _item("Q2", 201, label="")
    gateway.latest_comment = rd.CLEAR_SUMMARY.format(target="Q1")
    step = _step()
    step["repoint_links"] = []
    receipt = rd.run_step(gateway, step, sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert receipt["clear"]["status"] == "already_done"
    assert [p["action"] for p in gateway.posts] == ["wbcreateredirect"]


def test_an_existing_redirect_needs_no_edit() -> None:
    gateway = FakeGateway()
    gateway.redirects["Q2"] = "Q1"
    assert rd.run_step(gateway, _step(), sleep=lambda s: None)["status"] == "already_done"
    assert gateway.posts == []


def test_maxlag_waits_and_sends_again() -> None:
    gateway = FakeGateway()
    gateway.reject_next = ["maxlag"]
    waits: list[float] = []
    receipt = rd.run_step(gateway, _step(), sleep=waits.append)
    assert receipt["status"] == "verified"
    assert waits == [1]


def test_a_wrong_live_result_is_uncertain_and_stops_the_batch(tmp_path) -> None:
    gateway = FakeGateway()
    original = gateway.post

    def no_redirect(parameters):
        result = original(parameters)
        gateway.redirects.pop("Q2", None)
        return result

    gateway.post = no_redirect
    second = {**_step(), "copy": "Q99"}
    receipts = rd.run(gateway, [_step(), second], tmp_path / "receipts.json")
    assert [r["status"] for r in receipts] == ["uncertain"]


def test_the_repointed_claim_keeps_its_id_qualifiers_and_references() -> None:
    claim = _link_claim("Q2")
    claim["qualifiers"] = {"P958": [{"snaktype": "value", "property": "P958"}]}
    claim["references"] = [{"snaks": {"P248": []}}]
    after = rd.repointed_claim(claim, "Q2", "Q1")
    assert after["id"] == claim["id"]
    assert after["qualifiers"] == claim["qualifiers"] and after["references"] == claim["references"]
    assert after["mainsnak"]["datavalue"]["value"]["id"] == "Q1"
    with pytest.raises(ValueError):
        rd.repointed_claim(claim, "Q3", "Q1")


def test_a_captcha_refusal_is_a_rejection_not_an_uncertain_outcome() -> None:
    refusal = {
        "code": "failed-save",
        "messages": [
            {"name": "wikibase-api-failed-save"},
            {"name": "hcaptcha-force-show-captcha-edit"},
        ],
        "captcha": {"type": "hcaptcha", "error": "forceshowcaptcha"},
    }
    assert rd._is_captcha(refusal)
    assert rd._is_captcha({"code": "failed-save", "messages": refusal["messages"]})
    assert not rd._is_captcha(
        {"code": "failed-save", "messages": [{"name": "wikibase-api-failed-save"}]}
    )
