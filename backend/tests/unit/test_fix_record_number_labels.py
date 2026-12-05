"""The label repair removes only the record number, with the builder's own name."""

import json
from copy import deepcopy

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts import fix_record_number_labels as fx
from scripts.redirect_own_duplicates import CREATOR


def _p31(qid: str) -> dict:
    return {
        "P31": [
            {
                "id": "Q1$t",
                "type": "statement",
                "rank": "normal",
                "mainsnak": {
                    "snaktype": "value",
                    "property": "P31",
                    "datatype": "wikibase-item",
                    "datavalue": {
                        "type": "wikibase-entityid",
                        "value": {"entity-type": "item", "id": qid},
                    },
                },
            }
        ]
    }


def _entity(
    label: str = "דיואן (MS 990001062450205171)",
    description: str = "דיואן",
    aliases: list[str] | None = None,
    kind: str = "Q47461344",
) -> dict:
    return {
        "id": "Q1",
        "lastrevid": 10,
        "labels": {"he": {"language": "he", "value": label}},
        "descriptions": {
            "he": {"language": "he", "value": description},
            "en": {"language": "en", "value": "Literary work in manuscript 990001062450205171"},
        },
        "aliases": {"he": [{"language": "he", "value": a} for a in aliases or []]}
        if aliases
        else {},
        "sitelinks": {},
        "claims": _p31(kind),
    }


def _plan(entity: dict | None = None) -> dict:
    entity = entity or _entity()
    change = fx.label_change(entity)
    return {
        "qid": "Q1",
        "lastrevid": 10,
        "status": "ready",
        "reasons": [],
        "before": {k: entity.get(k) or {} for k in ("labels", "descriptions", "aliases")},
        **{k: change[k] for k in ("kind", "labels", "descriptions", "remove_aliases")},
    }


class FakeGateway:
    def __init__(self, entity: dict | None = None) -> None:
        self.entity = entity or _entity()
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
        assert parameters["baserevid"] == self.entity["lastrevid"]
        data = json.loads(parameters["data"])
        for lang, row in data.get("labels", {}).items():
            current = self.entity["descriptions"].get(lang, {}).get("value")
            if row["value"] == current:  # Wikibase validates against the item before the edit.
                raise RuntimeError("The API returned an uncertain outcome (modification-failed).")
        self.posts.append(dict(parameters))
        for key in ("labels", "descriptions"):
            self.entity[key].update(data.get(key, {}))
        for lang, rows in data.get("aliases", {}).items():
            gone = {row["value"] for row in rows}
            kept = [a for a in self.entity["aliases"][lang] if a["value"] not in gone]
            if kept:
                self.entity["aliases"][lang] = kept
            else:
                del self.entity["aliases"][lang]
        if self.tamper:
            self.entity["claims"] = {}
        self.entity["lastrevid"] += 1
        self.comment = parameters["summary"]
        return {"success": 1, "entity": {"id": "Q1", "lastrevid": self.entity["lastrevid"]}}


def test_the_new_label_comes_from_the_builder_and_the_equal_description_changes() -> None:
    change = fx.label_change(_entity())
    assert change["labels"] == {"he": "דיואן"}
    assert change["descriptions"] == {"he": "חיבור בכתב יד 990001062450205171"}
    assert change["reasons"] == []


def test_the_collision_suffix_goes_and_an_alias_equal_to_the_label_is_removed() -> None:
    entity = _entity(
        label="סוד שם המפורש — 990000672460205171",
        description="",
        aliases=["סוד שם המפורש", "שם המפורש"],
    )
    change = fx.label_change(entity)
    assert change["labels"] == {"he": "סוד שם המפורש"}
    assert change["descriptions"] == {}
    assert change["remove_aliases"] == {"he": ["סוד שם המפורש"]}


def test_a_person_whose_description_equals_the_new_label_is_held() -> None:
    entity = _entity(label="יוסף — 990001089360205171", description="יוסף", kind="Q5")
    assert fx.label_change(entity)["reasons"] == ["the he description would equal the label"]


def test_a_description_change_goes_first_then_the_label() -> None:
    gateway = FakeGateway(_entity(aliases=["דיואן", "שירים"]))
    receipt = fx.fix_item(gateway, _plan(_entity(aliases=["דיואן", "שירים"])), sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert len(gateway.posts) == 2 and gateway.allowed == ["Q1"]
    first, second = (json.loads(p["data"]) for p in gateway.posts)
    assert set(first) == {"descriptions", "aliases"} and set(second) == {"labels"}
    assert gateway.posts[1]["baserevid"] == 11
    assert gateway.entity["descriptions"]["he"]["value"] == "חיבור בכתב יד 990001062450205171"
    assert gateway.entity["labels"]["he"]["value"] == "דיואן"
    assert [a["value"] for a in gateway.entity["aliases"]["he"]] == ["שירים"]
    assert gateway.entity["claims"] == _p31("Q47461344")


def test_a_finished_item_is_already_done() -> None:
    gateway = FakeGateway()
    fx.fix_item(gateway, _plan(), sleep=lambda s: None)
    assert fx.fix_item(gateway, _plan(), sleep=lambda s: None)["status"] == "already_done"
    assert len(gateway.posts) == 2


def test_an_item_that_changed_after_the_plan_is_not_edited() -> None:
    gateway = FakeGateway()
    gateway.entity["lastrevid"] = 11
    assert fx.fix_item(gateway, _plan(), sleep=lambda s: None)["status"] == "blocked"
    assert gateway.posts == []


def test_maxlag_waits_and_sends_again() -> None:
    gateway = FakeGateway()
    gateway.reject_next = ["maxlag"]
    waits: list[float] = []
    assert fx.fix_item(gateway, _plan(), sleep=waits.append)["status"] == "verified"
    assert waits == [1]


def test_another_change_on_the_item_is_uncertain_and_stops_the_batch(tmp_path) -> None:
    gateway = FakeGateway()
    gateway.tamper = True
    receipts = fx.run(gateway, [_plan(), {**_plan(), "qid": "Q2"}], tmp_path / "r.json")
    assert [r["status"] for r in receipts] == ["uncertain"]


def test_a_label_only_change_is_one_edit() -> None:
    entity = _entity(label="תורה (MS 990000539310205171)", description="")
    gateway = FakeGateway(deepcopy(entity))
    assert fx.fix_item(gateway, _plan(entity), sleep=lambda s: None)["status"] == "verified"
    assert len(gateway.posts) == 1
    assert set(json.loads(gateway.posts[0]["data"])) == {"labels"}


def test_a_run_that_stopped_after_the_first_edit_resumes_with_the_label() -> None:
    gateway = FakeGateway()
    plan = _plan()
    first = {"labels": {}, "descriptions": plan["descriptions"], "remove_aliases": {}}
    gateway.post(
        {
            "action": "wbeditentity",
            "id": "Q1",
            "baserevid": 10,
            "data": json.dumps(fx.edit_data(first)),
            "summary": fx.SUMMARY,
        }
    )
    receipt = fx.fix_item(gateway, plan, sleep=lambda s: None)
    assert receipt["status"] == "verified"
    assert len(gateway.posts) == 2
    assert gateway.entity["labels"]["he"]["value"] == "דיואן"
