"""The removal plan finds only mentioned-work links and covered duplicate links."""

from scripts import plan_work_link_removals as pr
from scripts.redirect_own_duplicates import CREATOR


def _claim(cid: str, target: str, **qualifiers: str) -> dict:
    return {
        "id": cid,
        "mainsnak": {"datavalue": {"value": {"id": target}}},
        "qualifiers": {
            pid: [{"datavalue": {"value": value}}] for pid, value in qualifiers.items()
        },
    }


def _entity(*claims: dict) -> dict:
    return {"id": "Q1", "lastrevid": 5, "claims": {"P1574": list(claims)}}


def test_a_mentioned_work_link_is_planned_and_an_excerpt_is_not() -> None:
    entity = _entity(
        _claim("a", "Q2", P1932="זהר (מוזכר)"),
        _claim("b", "Q3", P1932="כנפי יונה (לקוטים)"),
        _claim("c", "Q4", P1932="ערמת חטים (נזכר)"),
    )
    assert [r["claim_id"] for r in pr.mentioned_claims(entity)] == ["a", "c"]


def test_the_duplicate_with_fewer_qualifiers_goes() -> None:
    entity = _entity(
        _claim("a", "Q2", P1932="דרשה"),
        _claim("b", "Q2", P1932="דרשה", P1480="x"),
        _claim("c", "Q3", P1932="אחר"),
    )
    assert [r["claim_id"] for r in pr.duplicate_claims(entity)] == ["a"]


def test_two_equal_claims_keep_one() -> None:
    entity = _entity(_claim("b", "Q2", P1932="x"), _claim("a", "Q2", P1932="x"))
    assert [r["claim_id"] for r in pr.duplicate_claims(entity)] == ["b"]


def test_links_to_the_same_work_with_other_folios_are_not_duplicates() -> None:
    entity = _entity(_claim("a", "Q2", P958="1א"), _claim("b", "Q2", P958="5ב"))
    assert pr.duplicate_claims(entity) == []


def test_an_item_of_another_account_is_held() -> None:
    entity = _entity(_claim("a", "Q2", P1932="זהר (מוזכר)"))
    assert pr.plan_item("Q1", entity, CREATOR)[0]["status"] == "ready"
    assert pr.plan_item("Q1", entity, "Someone")[0]["status"] == "held"
