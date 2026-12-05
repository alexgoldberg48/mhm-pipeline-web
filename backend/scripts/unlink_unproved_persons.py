"""Replace links to unproved person items with a W-400 named unknown value.

Audit 2026-12-04, fix step 4. The persons of ``affected_persons.csv`` that are still
items (not redirects) and have no external identifier go to the deletion request.
Before that, each claim on a project item whose value is one of these persons becomes
``somevalue`` with the same claim ID, rank, qualifiers and references. The name as
stated in the catalogue stays in P1932 (Rule W-400; W-405 "manuscript mention only").

Plan mode reads public Wikidata only and writes the plan. It holds an item when:

* the account did not make the first revision (Rule W-324),
* another account edited the item (a person must look first),
* a planned claim has no single P1932 name or no reference.

Execute mode needs the live Publication credential (Heroku only). One revision-bound
``wbeditentity`` per item with only the changed claims; the script reads the item
before and after the edit and requires the exact planned result (Rule W-307).

Usage::

    python -m scripts.unlink_unproved_persons --plan-out ../docs/audits/.../unlink_plan.json
    python -m scripts.unlink_unproved_persons --site live --plan PLAN --qid Q1 --out receipts.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.pipeline.wikidata_gila_execution import (
    WriteRejectedError,
    expected_entity,
    semantic_entity,
)
from scripts.plan_wrong_authority_removals import Reader, history
from scripts.redirect_own_duplicates import (
    CREATOR,
    SITES,
    _edited_revision,
    _gateway,
    _with_rejection_retry,
    find_claim,
)

SUMMARY = (
    "Replace links to person items without an independent source with unknown value; "
    "the name as stated in the catalogue record stays in P1932 (MHM Pipeline audit 2026-12-04)"
)
_MARKER = "Replace links to person items without an independent source"
AUDIT = Path(__file__).resolve().parents[2] / "docs/audits/created-items-audit-2026-12-04"


def _entity_id(snak: Mapping[str, Any]) -> str | None:
    value = (snak.get("datavalue") or {}).get("value")
    return value.get("id") if isinstance(value, Mapping) else None


def deletion_scope(entities: Mapping[str, Mapping[str, Any]], qids: Iterable[str]) -> list[str]:
    """Persons that are still items and have no external identifier."""
    scope = []
    for qid in qids:
        entity = entities.get(qid) or {}
        if "missing" in entity or "redirects" in entity or entity.get("id") != qid:
            continue
        claims = (entity.get("claims") or {}).values()
        if any(row["mainsnak"].get("datatype") == "external-id" for rows in claims for row in rows):
            continue
        scope.append(qid)
    return scope


def unknown_claim(claim: Mapping[str, Any], person: str) -> dict[str, Any]:
    """The same claim with ``somevalue``; qualifiers, references and rank stay."""
    mainsnak = claim.get("mainsnak") or {}
    if mainsnak.get("snaktype") != "value" or _entity_id(mainsnak) != person:
        raise ValueError("The claim value is not the planned person.")
    after = deepcopy(dict(claim))
    after["mainsnak"] = {
        "snaktype": "somevalue",
        "property": mainsnak["property"],
        "datatype": mainsnak["datatype"],
    }
    return after


def claim_problems(claim: Mapping[str, Any]) -> list[str]:
    names = [s for s in (claim.get("qualifiers") or {}).get("P1932", []) if "datavalue" in s]
    problems = []
    if len(names) != 1:
        problems.append(f"{claim['id']}: the claim has {len(names)} P1932 names, not 1")
    if not claim.get("references"):
        problems.append(f"{claim['id']}: the claim has no reference")
    return problems


def plan_item(
    qid: str, entity: Mapping[str, Any], revisions: list[Mapping[str, Any]], scope: set[str]
) -> dict[str, Any]:
    changes, reasons = [], []
    for rows in (entity.get("claims") or {}).values():
        for claim in rows:
            person = _entity_id(claim.get("mainsnak") or {})
            if person not in scope:
                continue
            reasons += claim_problems(claim)
            names = [
                s["datavalue"]["value"]
                for s in claim.get("qualifiers", {}).get("P1932", [])
                if "datavalue" in s
            ]
            changes.append(
                {
                    "claim_id": claim["id"],
                    "property": claim["mainsnak"]["property"],
                    "person": person,
                    "name": names[0] if len(names) == 1 else None,
                    "before": deepcopy(claim),
                    "after": unknown_claim(claim, person),
                }
            )
    if not revisions or revisions[0].get("user") != CREATOR:
        reasons.append("the account did not make the first revision")
    others = sorted({str(r.get("user")) for r in revisions if r.get("user") != CREATOR})
    if others:
        reasons.append(f"other accounts edited the item: {', '.join(others)}")
    return {
        "item": qid,
        "lastrevid": entity.get("lastrevid"),
        "status": "held" if reasons else "ready",
        "reasons": reasons,
        "other_editors": others,
        "changes": changes,
    }


def build_plan(persons_csv: Path) -> dict[str, Any]:
    reader = Reader()
    rows = list(csv.DictReader(persons_csv.open(encoding="utf-8")))
    labels = {row["qid"]: row["label"] for row in rows}
    entities: dict[str, Any] = {}
    qids = list(labels)
    for start in range(0, len(qids), 50):
        data = reader.wiki(
            action="wbgetentities", ids="|".join(qids[start : start + 50]), props="info|claims"
        )
        entities.update(data["entities"])
        time.sleep(0.5)
    scope = set(deletion_scope(entities, qids))
    linking: dict[str, set[str]] = defaultdict(set)
    for person in sorted(scope):
        data = reader.wiki(
            action="query", list="backlinks", bltitle=person, blnamespace="0", bllimit="max"
        )
        for row in data["query"]["backlinks"]:
            linking[row["title"]].add(person)
        time.sleep(0.3)
    items = []
    for qid in sorted(linking):
        entity = reader.wiki(action="wbgetentities", ids=qid, props="info|claims")["entities"][qid]
        item = plan_item(qid, entity, history(reader, qid), scope)
        if not item["changes"]:
            item.update(
                status="held",
                reasons=[*item["reasons"], "the link is not a main value; a person must look"],
            )
        items.append(item)
        time.sleep(0.5)
    return {
        "scope": sorted(scope),
        "labels": {qid: labels[qid] for qid in sorted(scope)},
        "excluded": sorted(set(qids) - scope),
        "items": items,
    }


def markdown(plan: Mapping[str, Any]) -> str:
    items = plan["items"]
    ready = [i for i in items if i["status"] == "ready"]
    held = [i for i in items if i["status"] != "ready"]
    claims = [c for i in items for c in i["changes"]]
    linked = sorted({c["person"] for c in claims})
    lines = [
        "# Step 4 plan: links to unproved persons (dry run)",
        "",
        f"Persons in the deletion scope: {len(plan['scope'])}. "
        f"Linked from project items: {len(linked)}.",
        f"Claims: {len(claims)} on {len(items)} items. Ready: {len(ready)} items "
        f"({sum(len(i['changes']) for i in ready)} claims). Held: {len(held)} items.",
        "",
        "| Person | Label | Claims |",
        "|---|---|---|",
    ]
    for person in linked:
        count = sum(1 for c in claims if c["person"] == person)
        lines.append(f"| {person} | {plan['labels'].get(person, '')} | {count} |")
    lines += [
        "",
        "| Item | Status | Claims (property → person, P1932) | Reasons |",
        "|---|---|---|---|",
    ]
    for item in items:
        cells = "; ".join(
            f'{c["property"]} → {c["person"]}, "{c["name"]}"' for c in item["changes"]
        )
        lines.append(
            f"| {item['item']} | {item['status']} | {cells} | {'; '.join(item['reasons'])} |"
        )
    return "\n".join(lines) + "\n"


def unlink_item(
    gateway: Any, item: Mapping[str, Any], sleep: Callable[[float], None] = time.sleep
) -> dict[str, Any]:
    qid = item["item"]
    planned = {c["claim_id"]: c for c in item["changes"]}
    receipt: dict[str, Any] = {"item": qid, "claims": sorted(planned), "status": "blocked"}
    try:
        fresh = gateway.fetch(qid)
        current = {cid: find_claim(fresh, cid) for cid in planned}
        if all(
            c and semantic_entity(c) == semantic_entity(planned[cid]["after"])
            for cid, c in current.items()
        ):
            latest = gateway.latest_revision(qid)
            if latest.get("user") == CREATOR and _MARKER in str(latest.get("comment")):
                return {**receipt, "status": "already_done", "revision": fresh.get("lastrevid")}
        if fresh.get("lastrevid") != item["lastrevid"]:
            raise ValueError(f"{qid}: the item changed after the plan.")
        for cid, change in planned.items():
            if current[cid] is None or semantic_entity(current[cid]) != semantic_entity(
                change["before"]
            ):
                raise ValueError(f"{qid}: the claim {cid} is not as planned.")
            if semantic_entity(unknown_claim(current[cid], change["person"])) != semantic_entity(
                change["after"]
            ):
                raise ValueError(f"{qid}: the planned result for {cid} is not exact.")
        gateway.assert_allowed(qid)
        afters = [deepcopy(planned[cid]["after"]) for cid in sorted(planned)]
        expected = expected_entity(
            {"changes": [{"claim_id": c["id"], "after": c} for c in afters]}, fresh
        )
        result = _with_rejection_retry(
            lambda: gateway.post(
                {
                    "action": "wbeditentity",
                    "id": qid,
                    "baserevid": item["lastrevid"],
                    "data": json.dumps({"claims": afters}, ensure_ascii=False),
                    "summary": SUMMARY,
                }
            ),
            sleep,
        )
        revision = _edited_revision(result, qid)
        check = gateway.fetch(qid)
        if check.get("lastrevid") != revision or semantic_entity(check) != semantic_entity(
            expected
        ):
            raise RuntimeError(f"{qid}: the live item does not match the planned result.")
        return {**receipt, "status": "verified", "revision": revision}
    except (ValueError, WriteRejectedError) as error:
        return {**receipt, "status": "blocked", "reason": str(error)}
    except Exception as error:  # noqa: BLE001 — every outcome becomes a receipt
        return {**receipt, "status": "uncertain", "reason": f"{type(error).__name__}: {error}"}


def run(gateway: Any, items: Iterable[Mapping[str, Any]], out: Path) -> list[dict[str, Any]]:
    receipts: list[dict[str, Any]] = []
    for item in items:
        receipt = unlink_item(gateway, item)
        receipts.append(receipt)
        out.write_text(json.dumps(receipts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
        if receipt["status"] == "uncertain":
            break
    return receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--persons", type=Path, default=AUDIT / "affected_persons.csv")
    parser.add_argument("--plan-out", type=Path, help="Write a new plan (read-only).")
    parser.add_argument("--plan", type=Path, help="Run this plan.")
    parser.add_argument("--qid", action="append", help="Run only the plan for this item.")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--site", choices=["live"])
    args = parser.parse_args()
    if args.plan_out:
        plan = build_plan(args.persons)
        args.plan_out.write_text(
            json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        args.plan_out.with_suffix(".md").write_text(markdown(plan), encoding="utf-8")
        print(markdown(plan).split("\n\n")[1])
        return
    if not (args.plan and args.out and args.site):
        raise SystemExit("Give --plan-out, or --site, --plan and --out.")
    items = [
        i
        for i in json.loads(args.plan.read_text(encoding="utf-8"))["items"]
        if i["status"] == "ready"
    ]
    if args.qid:
        items = [i for i in items if i["item"] in set(args.qid)]
        if len(items) != len(set(args.qid)):
            raise SystemExit("Each --qid must name one ready item of the plan.")
    receipts = run(_gateway(SITES[args.site]), items, args.out)
    if len(receipts) != len(items) or any(
        r["status"] not in {"verified", "already_done"} for r in receipts
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
