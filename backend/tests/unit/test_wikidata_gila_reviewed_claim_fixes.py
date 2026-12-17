import asyncio
from copy import deepcopy

from app.pipeline.wikidata_gila_corpus_repair import preserves_claim_evidence
from app.pipeline.wikidata_gila_people_batch import PlannedEdit
from app.pipeline.wikidata_gila_reviewed_claim_fixes import (
    REVIEWED_CLAIM_FIXES,
    fix_patch,
    plan_reviewed_claim_fixes,
)

PLACEHOLDER = "Q141747252$F9F57552-7A50-4563-9BC2-75FCC3EA4A18"
LANGUAGE = "Q141747774$82951592-CF6C-45E2-9DDD-6FFC3752FD71"


def _claim(claim_id, value=None):
    row = REVIEWED_CLAIM_FIXES[claim_id]
    return {"id": claim_id, "rank": "normal", "references": [{"snaks": {"P3959": []}}],
            "mainsnak": {"property": row["property"], "snaktype": "value",
                         "datavalue": {"value": deepcopy(row["value"] if value is None else value)}}}


def _entity(qid, *claims):
    out = {"id": qid, "lastrevid": 9, "claims": {}}
    for claim in claims:
        out["claims"].setdefault(claim["mainsnak"]["property"], []).append(claim)
    return out


def test_a_listed_claim_with_its_exact_value_is_removed_or_gets_the_language():
    assert fix_patch(_claim(PLACEHOLDER)) == {"id": PLACEHOLDER, "remove": ""}
    fixed = fix_patch(_claim(LANGUAGE))
    assert fixed["mainsnak"]["datavalue"]["value"]["language"] == "en"
    assert fixed["references"] == _claim(LANGUAGE)["references"]


def test_another_value_or_another_claim_is_left():
    assert fix_patch(_claim(PLACEHOLDER, "Ms. EMC 167")) is None
    other = {**_claim(PLACEHOLDER), "id": "Q141747252$OTHER"}
    assert fix_patch(other) is None


def test_the_evidence_guard_accepts_only_the_reviewed_fix():
    claim = _claim(PLACEHOLDER)
    target = _entity("Q141747252", claim)
    assert preserves_claim_evidence(PlannedEdit(target, [{"id": PLACEHOLDER, "remove": ""}], [], {}))
    stranger = {**claim, "id": "Q141747252$OTHER"}
    target = _entity("Q141747252", stranger)
    assert not preserves_claim_evidence(PlannedEdit(target, [{"id": stranger["id"], "remove": ""}], [], {}))
    language = _claim(LANGUAGE)
    wrong = deepcopy(language)
    wrong["mainsnak"]["datavalue"]["value"]["language"] = "es"
    assert not preserves_claim_evidence(PlannedEdit(_entity("Q141747774", language), [wrong], [], {}))


def test_the_planner_reads_only_items_in_scope():
    class Reader:
        def _public_client(self):
            class Client:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *_):
                    return False
            return Client()

        async def fetch_batch(self, _client, qids):
            return {qid: _entity(qid, _claim(PLACEHOLDER)) for qid in qids}

    async def check():
        return None

    plans = asyncio.run(plan_reviewed_claim_fixes([{"qid": "Q141747252"}], check=check, reader=Reader()))
    assert [plan.patches for plan in plans] == [[{"id": PLACEHOLDER, "remove": ""}]]
    assert asyncio.run(plan_reviewed_claim_fixes([{"qid": "Q1"}], check=check, reader=Reader())) == []
