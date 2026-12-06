"""Add the planned work links (P1574) to project manuscripts.

The plan comes from ``scripts.plan_missing_work_links``. For each manuscript the script
reads the item, requires the planned revision and the creator (Rule W-324), and sends
one revision-bound ``wbeditentity`` with only the new claims. It reads the item again
and requires the exact result: every earlier claim unchanged and exactly the planned
new links. A rejection before the edit (maxlag, rate limit) waits and tries again; an
uncertain outcome stops the batch (Rule W-307).

Usage (Heroku, where the Publication credentials are)::

    python -m scripts.add_missing_work_links --site live --plan PLAN --qid Q1 \
        --target Q2 --out receipts.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.pipeline.wikidata_gila_execution import WriteRejectedError, semantic_entity
from scripts.redirect_own_duplicates import (
    CREATOR,
    SITES,
    _edited_revision,
    _gateway,
    _with_rejection_retry,
)

SUMMARY = (
    "Link the work items of this manuscript as stated in the NLI catalogue record "
    "(MHM Pipeline audit 2026-12-06)"
)
_MARKER = "Link the work items of this manuscript as stated in the NLI catalogue record"


def _without_ids(entity: Mapping[str, Any]) -> Any:
    """The semantic entity with the claim IDs of P1574 removed (new claims get new IDs)."""
    copy = deepcopy(dict(entity))
    for claim in (copy.get("claims") or {}).get("P1574", []):
        claim.pop("id", None)
    return semantic_entity(copy)


def _has_link(entity: Mapping[str, Any], claim: Mapping[str, Any]) -> bool:
    wanted = semantic_entity({k: v for k, v in claim.items() if k != "id"})
    return any(
        semantic_entity({k: v for k, v in row.items() if k != "id"}) == wanted
        for row in (entity.get("claims") or {}).get("P1574", [])
    )


def expected_after(entity: Mapping[str, Any], claims: Iterable[Mapping[str, Any]]) -> Any:
    expected = deepcopy(dict(entity))
    expected.setdefault("claims", {}).setdefault("P1574", []).extend(deepcopy(list(claims)))
    return _without_ids(expected)


def link_item(
    gateway: Any, item: Mapping[str, Any], sleep: Callable[[float], None] = time.sleep
) -> dict[str, Any]:
    qid = item["qid"]
    claims = [add["claim"] for add in item["adds"]]
    receipt: dict[str, Any] = {
        "qid": qid, "targets": [add["target"] for add in item["adds"]], "status": "blocked",
    }
    try:
        if not claims:
            raise ValueError(f"{qid}: the plan has no link to add.")
        fresh = gateway.fetch(qid)
        if all(_has_link(fresh, claim) for claim in claims):
            latest = gateway.latest_revision(qid)
            if latest.get("user") == CREATOR and _MARKER in str(latest.get("comment")):
                return {**receipt, "status": "already_done", "revision": fresh.get("lastrevid")}
        if fresh.get("lastrevid") != item["lastrevid"]:
            raise ValueError(f"{qid}: the item changed after the plan.")
        gateway.assert_allowed(qid)
        expected = expected_after(fresh, claims)
        result = _with_rejection_retry(
            lambda: gateway.post(
                {
                    "action": "wbeditentity",
                    "id": qid,
                    "baserevid": item["lastrevid"],
                    "data": json.dumps({"claims": claims}, ensure_ascii=False),
                    "summary": SUMMARY,
                }
            ),
            sleep,
        )
        revision = _edited_revision(result, qid)
        check = gateway.fetch(qid)
        if check.get("lastrevid") != revision or _without_ids(check) != expected:
            raise RuntimeError(f"{qid}: the live item does not match the planned result.")
        return {**receipt, "status": "verified", "revision": revision}
    except (ValueError, WriteRejectedError) as error:
        return {**receipt, "status": "blocked", "reason": str(error)}
    except Exception as error:  # noqa: BLE001 — every outcome becomes a receipt
        return {**receipt, "status": "uncertain", "reason": f"{type(error).__name__}: {error}"}


def select_items(
    plan: Mapping[str, Any], qids: list[str] | None, targets: list[str] | None
) -> list[dict[str, Any]]:
    items = [
        dict(i) for i in plan["items"]
        if i["adds"] and not i["reasons"] and (not qids or i["qid"] in set(qids))
    ]
    if qids and len(items) != len(set(qids)):
        raise SystemExit("Each --qid must name one manuscript of the plan with links to add.")
    if targets:
        for item in items:
            item["adds"] = [a for a in item["adds"] if a["target"] in set(targets)]
        found = {a["target"] for i in items for a in i["adds"]}
        if found != set(targets):
            raise SystemExit("Each --target must name a planned link of the selected items.")
        items = [i for i in items if i["adds"]]
    return items


def run(gateway: Any, items: Iterable[Mapping[str, Any]], out: Path) -> list[dict[str, Any]]:
    receipts: list[dict[str, Any]] = []
    for item in items:
        receipt = link_item(gateway, item)
        receipts.append(receipt)
        out.write_text(json.dumps(receipts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
        if receipt["status"] == "uncertain":
            break
    return receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", choices=["live"], required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--qid", action="append", help="Run only this manuscript.")
    parser.add_argument("--target", action="append", help="Add only the link to this work.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    items = select_items(plan, args.qid, args.target)
    receipts = run(_gateway(SITES[args.site]), items, args.out)
    if len(receipts) != len(items) or any(
        r["status"] not in {"verified", "already_done"} for r in receipts
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
