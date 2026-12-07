"""Run the approved removal of wrong J9U IDs and the authority IDs derived from them.

The plan comes from ``scripts.plan_wrong_authority_removals``. Decision 2026-12-05:
each mismatch, and each partial or missing match that the review marked "remove",
loses its wrong P8189 claim and every claim proven to come from the VIAF cluster of
that J9U ID (the value is a cluster ID, or the reference cites the cluster VIAF ID).

A plan item can give its own ``summary`` and ``summary_marker`` (the work-link removals of
2026-12-07 use them); the default is the J9U summary.

One ``wbremoveclaims`` edit per item, only on items that the project account created.
Before the edit the script reads the item again, requires the planned revision and
the planned claims, and checks the creator user ID. After the edit it reads the item
and requires that only the planned claims are gone (Rule W-307). A rejection before
the edit waits and tries again; an uncertain outcome stops the batch.

Usage (Heroku, where the Publication credentials are)::

    python -m scripts.remove_wrong_authority_ids --site live \\
        --plan ../docs/audits/created-items-audit-2026-12-04/authority_plan.json \\
        --qid Q141175594 --out /tmp/receipts.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from app.pipeline.wikidata_gila_execution import WriteRejectedError
from scripts.redirect_own_duplicates import CREATOR, SITES, _gateway, _with_rejection_retry

SUMMARY = (
    "Remove a wrong NLI J9U ID ({j9u}) and the IDs derived from it: the NLI record names "
    "another person (MHM Pipeline audit 2026-12-04)"
)
_CONTENT = ("labels", "descriptions", "aliases", "sitelinks")


def selected_items(plan: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [dict(item) for item in plan if item.get("status") == "ready" and item.get("removals")]


def _claims(entity: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        claim["id"]: claim for claims in (entity.get("claims") or {}).values() for claim in claims
    }


def _value(claim: Mapping[str, Any]) -> str:
    value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
    return str(value.get("id") if isinstance(value, dict) else value)


def _kept_state(entity: Mapping[str, Any], removed: set[str]) -> dict[str, Any]:
    claims = {cid: claim for cid, claim in _claims(entity).items() if cid not in removed}
    return {**{key: entity.get(key) or {} for key in _CONTENT}, "claims": claims}


def remove_item(
    gateway: Any, item: Mapping[str, Any], sleep: Callable[[float], None] = time.sleep
) -> dict[str, Any]:
    qid = item["qid"]
    planned = {r["claim_id"]: r for r in item["removals"]}
    summary = item.get("summary") or SUMMARY.format(j9u=item.get("j9u"))
    marker = item.get("summary_marker") or "Remove a wrong NLI J9U ID"
    receipt: dict[str, Any] = {"qid": qid, "claims": sorted(planned), "status": "blocked"}
    try:
        fresh = gateway.fetch(qid)
        present = _claims(fresh)
        if not set(planned) & set(present):
            latest = gateway.latest_revision(qid)
            if latest.get("user") == CREATOR and marker in str(latest.get("comment")):
                return {**receipt, "status": "already_done", "revision": fresh.get("lastrevid")}
        if fresh.get("lastrevid") != item["lastrevid"]:
            raise ValueError(f"{qid}: the item changed after the plan.")
        for claim_id, removal in planned.items():
            claim = present.get(claim_id)
            if claim is None or _value(claim) != removal["value"]:
                raise ValueError(f"{qid}: the planned claim {claim_id} is not as planned.")
        gateway.assert_allowed(qid)
        expected = _kept_state(fresh, set(planned))
        result = _with_rejection_retry(
            lambda: gateway.post(
                {
                    "action": "wbremoveclaims",
                    "claim": "|".join(sorted(planned)),
                    "baserevid": item["lastrevid"],
                    "summary": summary,
                }
            ),
            sleep,
        )
        revision = (result.get("pageinfo") or {}).get("lastrevid")
        if result.get("success") != 1 or type(revision) is not int:
            raise RuntimeError(f"{qid}: the removal did not return a revision.")
        if set(result.get("claims") or ()) != set(planned):
            raise RuntimeError(f"{qid}: the API removed other claims than planned.")
        check = gateway.fetch(qid)
        if check.get("lastrevid") != revision or _kept_state(check, set()) != expected:
            raise RuntimeError(f"{qid}: the live item does not match the planned removal.")
        return {**receipt, "status": "verified", "revision": revision}
    except (ValueError, WriteRejectedError) as error:
        return {**receipt, "status": "blocked", "reason": str(error)}
    except Exception as error:  # noqa: BLE001 — every outcome becomes a receipt
        return {**receipt, "status": "uncertain", "reason": f"{type(error).__name__}: {error}"}


def run(gateway: Any, items: Iterable[Mapping[str, Any]], out: Path) -> list[dict[str, Any]]:
    receipts: list[dict[str, Any]] = []
    for item in items:
        receipt = remove_item(gateway, item)
        receipts.append(receipt)
        out.write_text(json.dumps(receipts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
        if receipt["status"] == "uncertain":
            break
    return receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--qid", action="append", help="Run only the plan for this item.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--site", choices=["live"], required=True)
    args = parser.parse_args()
    items = selected_items(json.loads(args.plan.read_text(encoding="utf-8")))
    if args.qid:
        items = [item for item in items if item["qid"] in set(args.qid)]
        if len(items) != len(set(args.qid)):
            raise SystemExit("Each --qid must name one approved item of the plan.")
    receipts = run(_gateway(SITES[args.site]), items, args.out)
    if len(receipts) != len(items) or any(
        r["status"] not in {"verified", "already_done"} for r in receipts
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
